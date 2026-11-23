"""Owner-scoped recipe book with immutable originals and independent assessments."""
import hashlib
from copy import deepcopy
from datetime import UTC, datetime
from typing import Literal
from uuid import uuid4

from fastapi import Depends
from pydantic import Field
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from app.db import CookingRecord
from app.knowledge import DomainError
from app.recipe_import import RecipeSnapshot
from app.schemas import StrictModel


def key(text):
    return hashlib.sha256(text.encode()).hexdigest()


def library_record(session, owner, recipe_id):
    return session.scalar(select(CookingRecord).where(CookingRecord.owner_id == owner,
                                                     CookingRecord.cooking_id == 'library_' + key(recipe_id)))


def save_recipe(session, owner, recipe, reason='explicit_save', cooking_id=''):
    record = library_record(session, owner, recipe['id'])
    if record is None:
        record = CookingRecord(owner_id=owner, cooking_id='library_' + key(recipe['id']), revision=1,
                               state={'kind': 'recipe_library', 'recipe_id': recipe['id'], 'original': deepcopy(recipe),
                                      'saved_at': datetime.now(UTC).isoformat(), 'save_reason': reason,
                                      'favorite': False, 'assessments': [], 'versions': [], 'cooking_ids': []}, decision={})
        session.add(record)
    data = deepcopy(record.state)
    if cooking_id and cooking_id not in data['cooking_ids']:
        data['cooking_ids'] = [*data['cooking_ids'], cooking_id]
    record.state = data
    return record


class LibraryChange(StrictModel):
    action: str = Field(pattern='^(save|assess|favorite|default|version|metadata|edit)$')
    display_name: str = Field(default='', max_length=200)
    aliases: list[str] = Field(default_factory=list, max_length=30)
    recipe_id: str = Field(default='', max_length=80)
    version_id: str = Field(default='', max_length=80)
    recipe: RecipeSnapshot | None = None
    score: int | None = Field(default=None, ge=0, le=5)
    cook_again: bool | None = None
    cooking_id: str = Field(default='', max_length=80)
    favorite: bool = False
    dish: str = Field(default='', max_length=200)
    note: str = Field(default='', max_length=2000)
    expected_revision: int | None = Field(default=None, ge=1)


class PendingDecision(StrictModel):
    journey_id: str = Field(min_length=1, max_length=80)
    expected_revision: int = Field(ge=1)


class GapResearchNote(StrictModel):
    gap_id: str = Field(pattern=r'^[0-9a-f]{64}$')
    note: str = Field(min_length=1, max_length=2000)
    kind: Literal['note', 'source_checked', 'source_proposed', 'decision'] = 'note'
    expected_revision: int = Field(ge=0)


class GapSearch(StrictModel):
    gap_id: str = Field(pattern=r'^[0-9a-f]{64}$')
    expected_revision: int = Field(ge=0)


class GapProposal(StrictModel):
    gap_id: str = Field(pattern=r'^[0-9a-f]{64}$')
    source_id: str = Field(min_length=1, max_length=100)
    revision_id: str = Field(min_length=1, max_length=100)
    knowledge_id: str = Field(min_length=1, max_length=100)
    content_hash: str = Field(pattern=r'^[0-9a-f]{64}$')
    text: str = Field(min_length=1, max_length=1000)
    expected_revision: int = Field(ge=1)


class ApplyGapProposal(StrictModel):
    gap_id: str = Field(pattern=r'^[0-9a-f]{64}$')
    proposal_index: int = Field(ge=0, lt=100)
    recipe_id: str = Field(min_length=1, max_length=80)
    expected_research_revision: int = Field(ge=1)
    expected_recipe_revision: int = Field(ge=1)


def gap_record_key(gap_id):
    return 'recipe_gap_' + gap_id[:48]


def associated_recipes(state, current):
    recipes = list(state.get('recipes_seen', state.get('recipes_at_creation', [])))
    known = {item['recipe_id'] for item in recipes}
    if current:
        recipes.extend(item for item in current['recipes'] if item['recipe_id'] not in known)
    return recipes


def install_recipe_library(app, db, principal):
    @app.get('/v1/recipes/knowledge-gaps')
    def knowledge_gaps(owner=Depends(principal), session=Depends(db)):
        drafts = session.scalars(select(CookingRecord).where(
            CookingRecord.owner_id == owner.user_id,
            CookingRecord.state['kind'].as_string() == 'recipe_draft',
        ).order_by(CookingRecord.state['updated_at'].as_string().desc()).limit(101)).all()
        truncated = len(drafts) > 100
        drafts = drafts[:100]
        grouped = {}
        unassessed = 0
        for draft in drafts:
            recipe = draft.state.get('recipe', {})
            # Recompute from the validated snapshot: cached coverage can be stale or malformed.
            from app.recipe_coverage import recipe_coverage
            try:
                validated = RecipeSnapshot.model_validate(recipe)
            except ValueError:
                unassessed += 1
                continue
            steps = {step.id: step.model_dump() for step in validated.steps}
            if len(steps) != len(validated.steps):
                # Duplicate identifiers make the coverage-to-step association ambiguous.
                unassessed += 1
                continue
            coverage = recipe_coverage(validated)
            for gap in coverage.get('gaps', []):
                step = steps.get(gap['step_id'])
                if not step:
                    continue
                for field in gap['missing']:
                    normalized = ' '.join(step['text'].casefold().split())
                    identifier = key(field + ':' + normalized)
                    entry = grouped.setdefault(identifier, {'gap_id': identifier, 'field': field,
                        'step_text': step['text'], 'recipes': [], 'status': 'OPEN',
                        'wiki_checked': False, 'sources_checked': []})
                    if recipe['id'] not in [item['recipe_id'] for item in entry['recipes']]:
                        entry['recipes'].append({'recipe_id': recipe['id'], 'title': recipe['title']})
            for gap in coverage.get('action_gaps', []):
                step = steps.get(gap['step_id'])
                if not step:
                    continue
                for field in gap['missing']:
                    step_text = ' '.join(step['text'].casefold().split())
                    action_text = ' '.join(gap['action'].casefold().split())
                    identifier = key('action:' + field + ':' + step_text + ':' + str(gap['action_index']) + ':' + action_text)
                    entry = grouped.setdefault(identifier, {'gap_id': identifier, 'field': field,
                        'step_text': step['text'], 'action_text': gap['action'], 'action_index': gap['action_index'],
                        'recipes': [], 'status': 'OPEN',
                        'wiki_checked': False, 'sources_checked': []})
                    if recipe['id'] not in [item['recipe_id'] for item in entry['recipes']]:
                        entry['recipes'].append({'recipe_id': recipe['id'], 'title': recipe['title']})
        return {'items': list(grouped.values()), 'scope': 'owner_draft_snapshots_only',
                'unassessed_drafts': unassessed, 'truncated': truncated}

    def gap_candidates(current, owner, session):
        from app.retrieval import retrieve
        matches = retrieve(session, owner.user_id, ' '.join(filter(None,
                           (current['step_text'], current.get('action_text', '')))), limit=5)
        return {'items': [{'knowledge_id': unit.knowledge_id, 'title': unit.title,
                           'principle': unit.principle, 'conditions': unit.conditions,
                           'exceptions': unit.exceptions, 'safety_notes': unit.safety_notes,
                           'required_ingredients': unit.required_ingredients,
                           'source_id': source.source_id, 'revision_id': revision.id,
                           'revision_number': revision.number, 'content_hash': revision.content_hash,
                           'source_title': revision.document.get('title', ''),
                           'source_reference': revision.document.get('source_reference', '')}
                          for _, unit, revision, source in matches],
                'scope': 'owner_active_knowledge_only', 'wiki_checked': False,
                'note': 'Candidates are retrieved by similarity; applicability and safety are not established.'}

    @app.post('/v1/recipes/knowledge-gaps/search')
    def search_gap(body: GapSearch, owner=Depends(principal), session=Depends(db)):
        current = next((gap for gap in knowledge_gaps(owner, session)['items']
                        if gap['gap_id'] == body.gap_id), None)
        if current is None:
            raise DomainError('NOT_FOUND', 'Gap is not present in the current draft coverage', 404)
        record = session.scalar(select(CookingRecord).where(
            CookingRecord.owner_id == owner.user_id,
            CookingRecord.cooking_id == gap_record_key(body.gap_id)).with_for_update())
        is_new = record is None
        if is_new:
            if body.expected_revision != 0:
                raise DomainError('STATE_CONFLICT', 'Gap research changed; reload it', 409)
            record = CookingRecord(owner_id=owner.user_id, cooking_id=gap_record_key(body.gap_id),
                revision=0, state={'kind': 'recipe_gap_research', 'gap_id': body.gap_id,
                                   'field': current['field'], 'step_text': current['step_text'],
                                   'action_text': current.get('action_text', ''), 'action_index': current.get('action_index'),
                                   'recipes_at_creation': current['recipes'], 'recipes_seen': current['recipes'],
                                   'notes': [], 'searches': []}, decision={})
        elif record.state.get('kind') != 'recipe_gap_research' or record.state.get('gap_id') != body.gap_id:
            raise DomainError('STATE_CONFLICT', 'Gap identifier conflicts with an existing record', 409)
        if record.revision != body.expected_revision:
            raise DomainError('STATE_CONFLICT', 'Gap research changed; reload it', 409)
        searches = record.state.get('searches', [])
        if len(searches) >= 100:
            raise DomainError('INVALID_REQUEST', 'Gap research search limit reached', 422)
        result = gap_candidates(current, owner, session)
        from app.shared_wiki import search_shared_wiki
        query = ' '.join(filter(None, (current['step_text'], current.get('action_text', ''))))
        wiki = search_shared_wiki(app.state.settings.llm_wiki_root, query, 4)
        now = datetime.now(UTC).isoformat()
        search = {'query': query,
                  'scope': result['scope'], 'searched_at': now,
                  'method': 'local_hybrid_retrieval', 'result_limit': 5,
                  'returned_count': len(result['items']), 'wiki_checked': False,
                  'candidates': [{'source_id': item['source_id'], 'revision_id': item['revision_id'],
                                  'knowledge_id': item['knowledge_id'], 'content_hash': item['content_hash']}
                                 for item in result['items']],
                  'shared_wiki': {'status': wiki['status'], 'reason': wiki.get('reason', ''),
                                  'candidates': [{'note_path': item['note_path'],
                                                  'source_path': item['source_path'],
                                                  'source_sha256': item['source_sha256']}
                                                 for item in wiki['items']]}}
        state = {**record.state, 'recipes_seen': associated_recipes(record.state, current),
                 'searches': [*searches, search], 'updated_at': now}
        revision = body.expected_revision + 1
        try:
            if is_new:
                record.state = state
                record.revision = revision
                session.add(record)
            else:
                updated = session.execute(update(CookingRecord).where(
                    CookingRecord.id == record.id, CookingRecord.owner_id == owner.user_id,
                    CookingRecord.revision == body.expected_revision).values(state=state, revision=revision))
                if updated.rowcount != 1:
                    session.rollback()
                    raise DomainError('STATE_CONFLICT', 'Gap research changed; reload it', 409)
            session.commit()
        except IntegrityError as exc:
            session.rollback()
            raise DomainError('STATE_CONFLICT', 'Gap research changed; reload it', 409) from exc
        return {**result, 'shared_wiki': wiki, 'research_revision': revision, 'searched_at': now}

    @app.get('/v1/recipes/knowledge-gaps/research')
    def gap_research(owner=Depends(principal), session=Depends(db)):
        records = session.scalars(select(CookingRecord).where(
            CookingRecord.owner_id == owner.user_id,
            CookingRecord.state['kind'].as_string() == 'recipe_gap_research',
        ).order_by(CookingRecord.state['updated_at'].as_string().desc()).limit(101)).all()
        return {'items': [{**record.state, 'revision': record.revision} for record in records[:100]],
                'truncated': len(records) > 100,
                'note': 'Research notes are user-entered and are not verified sources or safety assessments.'}

    @app.get('/v1/recipes/knowledge-gaps/research/{gap_id}')
    def get_gap_research(gap_id: str, owner=Depends(principal), session=Depends(db)):
        if len(gap_id) != 64 or any(char not in '0123456789abcdef' for char in gap_id):
            raise DomainError('INVALID_REQUEST', 'Invalid gap identifier', 422)
        record = session.scalar(select(CookingRecord).where(
            CookingRecord.owner_id == owner.user_id,
            CookingRecord.cooking_id == gap_record_key(gap_id)))
        if record is None or record.state.get('kind') != 'recipe_gap_research' or record.state.get('gap_id') != gap_id:
            return {'item': None}
        return {'item': {**record.state, 'revision': record.revision}}

    @app.post('/v1/recipes/knowledge-gaps/research')
    def add_gap_research(body: GapResearchNote, owner=Depends(principal), session=Depends(db)):
        record = session.scalar(select(CookingRecord).where(
            CookingRecord.owner_id == owner.user_id,
            CookingRecord.cooking_id == gap_record_key(body.gap_id)).with_for_update())
        current = next((gap for gap in knowledge_gaps(owner, session)['items']
                        if gap['gap_id'] == body.gap_id), None)
        if record is None:
            if body.expected_revision != 0:
                raise DomainError('STATE_CONFLICT', 'Gap research changed; reload it', 409)
            if current is None:
                raise DomainError('NOT_FOUND', 'Gap is not present in the current draft coverage', 404)
            record = CookingRecord(owner_id=owner.user_id, cooking_id=gap_record_key(body.gap_id),
                revision=0, state={'kind': 'recipe_gap_research', 'gap_id': body.gap_id,
                                   'field': current['field'], 'step_text': current['step_text'],
                                   'action_text': current.get('action_text', ''), 'action_index': current.get('action_index'),
                                   'recipes_at_creation': current['recipes'], 'recipes_seen': current['recipes'],
                                   'notes': []}, decision={})
            session.add(record)
        elif record.state.get('gap_id') != body.gap_id or record.state.get('kind') != 'recipe_gap_research':
            raise DomainError('STATE_CONFLICT', 'Gap identifier conflicts with an existing record', 409)
        if record.revision != body.expected_revision:
            raise DomainError('STATE_CONFLICT', 'Gap research changed; reload it', 409)
        notes = record.state.get('notes', [])
        if len(notes) >= 100:
            raise DomainError('INVALID_REQUEST', 'Gap research note limit reached', 422)
        now = datetime.now(UTC).isoformat()
        state = {**record.state, 'recipes_seen': associated_recipes(record.state, current), 'notes': [*notes,
                 {'text': body.note, 'kind': body.kind, 'recorded_at': now,
                  'verification': 'USER_ENTERED_UNVERIFIED'}], 'updated_at': now}
        revision = body.expected_revision + 1
        try:
            if record in session.new:
                record.state = state
                record.revision = revision
            else:
                result = session.execute(update(CookingRecord).where(
                    CookingRecord.id == record.id, CookingRecord.owner_id == owner.user_id,
                    CookingRecord.revision == body.expected_revision).values(state=state, revision=revision))
                if result.rowcount != 1:
                    session.rollback()
                    raise DomainError('STATE_CONFLICT', 'Gap research changed; reload it', 409)
            session.commit()
        except IntegrityError as exc:
            session.rollback()
            raise DomainError('STATE_CONFLICT', 'Gap research changed; reload it', 409) from exc
        return {**state, 'revision': revision}

    @app.get('/v1/recipes/pending-decisions')
    def pending_decisions(owner=Depends(principal), session=Depends(db)):
        records = session.scalars(select(CookingRecord).where(
            CookingRecord.owner_id == owner.user_id,
            CookingRecord.state['kind'].as_string() == 'recipe_pending_decision',
            CookingRecord.state['status'].as_string() == 'pending',
        ).order_by(CookingRecord.state['updated_at'].as_string().desc()).limit(101)).all()
        return {'items': [{**record.state, 'revision': record.revision} for record in records[:100]],
                'truncated': len(records) > 100}

    @app.post('/v1/recipes/knowledge-gaps/proposals')
    def propose_gap(body: GapProposal, owner=Depends(principal), session=Depends(db)):
        current = next((gap for gap in knowledge_gaps(owner, session)['items']
                        if gap['gap_id'] == body.gap_id), None)
        if current is None:
            raise DomainError('NOT_FOUND', 'Gap is not present in the current draft coverage', 404)
        record = session.scalar(select(CookingRecord).where(
            CookingRecord.owner_id == owner.user_id,
            CookingRecord.cooking_id == gap_record_key(body.gap_id)))
        if record is None or record.state.get('gap_id') != body.gap_id:
            raise DomainError('NOT_FOUND', 'Search the personal knowledge index first', 404)
        if record.revision != body.expected_revision:
            raise DomainError('STATE_CONFLICT', 'Gap research changed; reload it', 409)
        identity = {field: getattr(body, field) for field in ('source_id', 'revision_id', 'knowledge_id', 'content_hash')}
        if not any(identity in search.get('candidates', []) for search in record.state.get('searches', [])):
            raise DomainError('INVALID_REQUEST', 'Source was not recorded in a prior search', 422)
        candidate = next((item for item in gap_candidates(current, owner, session)['items']
                          if all(item[field] == value for field, value in identity.items())), None)
        if candidate is None:
            raise DomainError('STATE_CONFLICT', 'Source is unavailable or changed; search again', 409)
        text = body.text.strip()
        if not text:
            raise DomainError('INVALID_REQUEST', 'Enter the proposed explanation', 422)
        proposals = record.state.get('proposals', [])
        if len(proposals) >= 100:
            raise DomainError('INVALID_REQUEST', 'Gap proposal limit reached', 422)
        now = datetime.now(UTC).isoformat()
        proposal = {**identity, 'text': text, 'field': current['field'], 'step_text': current['step_text'],
                    'action_text': current.get('action_text', ''), 'action_index': current.get('action_index'),
                    'recipes': current['recipes'], 'source_title': candidate['source_title'],
                    'source_reference': candidate['source_reference'], 'revision_number': candidate['revision_number'],
                    'created_at': now, 'status': 'UNVERIFIED_PROPOSAL'}
        state = {**record.state, 'recipes_seen': associated_recipes(record.state, current),
                 'proposals': [*proposals, proposal], 'updated_at': now}
        revision = body.expected_revision + 1
        result = session.execute(update(CookingRecord).where(
            CookingRecord.id == record.id, CookingRecord.owner_id == owner.user_id,
            CookingRecord.revision == body.expected_revision).values(state=state, revision=revision))
        if result.rowcount != 1:
            session.rollback()
            raise DomainError('STATE_CONFLICT', 'Gap research changed; reload it', 409)
        session.commit()
        return {'proposal': proposal, 'revision': revision}

    @app.post('/v1/recipes/knowledge-gaps/apply-proposal')
    def apply_proposal(body: ApplyGapProposal, owner=Depends(principal), session=Depends(db)):
        research = session.scalar(select(CookingRecord).where(
            CookingRecord.owner_id == owner.user_id, CookingRecord.cooking_id == gap_record_key(body.gap_id)))
        record = library_record(session, owner.user_id, body.recipe_id)
        if not research or research.state.get('gap_id') != body.gap_id or not record:
            raise DomainError('NOT_FOUND', 'Research or saved recipe was not found', 404)
        if research.revision != body.expected_research_revision or record.revision != body.expected_recipe_revision:
            raise DomainError('STATE_CONFLICT', 'Research or recipe changed; reload it', 409)
        proposals = research.state.get('proposals', [])
        if body.proposal_index >= len(proposals):
            raise DomainError('NOT_FOUND', 'Proposal was not found', 404)
        proposal = proposals[body.proposal_index]
        if proposal.get('field') not in ('why', 'how') or body.recipe_id not in {
            item['recipe_id'] for item in proposal.get('recipes', [])
        }:
            raise DomainError('INVALID_REQUEST', 'Proposal does not apply to this recipe', 422)
        current = next((gap for gap in knowledge_gaps(owner, session)['items']
                        if gap['gap_id'] == body.gap_id), None)
        identity_fields = ('source_id', 'revision_id', 'knowledge_id', 'content_hash')
        if current is None or not any(all(item[field] == proposal.get(field) for field in identity_fields)
                                      for item in gap_candidates(current, owner, session)['items']):
            raise DomainError('STATE_CONFLICT', 'Source or gap changed; search again', 409)
        data = deepcopy(record.state)
        recipe = deepcopy(data.get('edited_recipe') or data['original'])
        normalized = lambda value: ' '.join(value.casefold().split())
        steps = [step for step in recipe['steps'] if normalized(step['text']) == normalized(proposal['step_text'])]
        if len(steps) != 1:
            raise DomainError('STATE_CONFLICT', 'Recipe step changed or is ambiguous', 409)
        target = steps[0]
        if proposal.get('action_index') is not None:
            index = proposal['action_index'] - 1
            actions = target.get('action_explanations', [])
            if index < 0 or index >= len(actions) or normalized(actions[index]['action']) != normalized(proposal['action_text']):
                raise DomainError('STATE_CONFLICT', 'Recipe action changed or is ambiguous', 409)
            target = actions[index]
        field = proposal['field']
        if target.get(field):
            raise DomainError('STATE_CONFLICT', 'The explanation is already filled', 409)
        if len(proposal['text']) > (500 if proposal.get('action_index') is not None else 1000):
            raise DomainError('INVALID_REQUEST', 'Proposal is too long for the chosen action', 422)
        target[field] = proposal['text']
        target[field + '_provenance'] = {**{field: proposal[field] for field in identity_fields},
                                         'status': 'UNVERIFIED_PROPOSAL'}
        recipe['id'] = 'personal_' + uuid4().hex
        recipe['title'] = (recipe['title'] + ' — גרסה אישית').strip()[:200]
        recipe = RecipeSnapshot.model_validate(recipe).model_dump()
        data['versions'] = [*data['versions'], {'recipe': recipe, 'note': 'הצעה אישית שטרם אומתה',
                            'based_on_original_id': data['original']['id'], 'at': datetime.now(UTC).isoformat()}]
        revision = body.expected_recipe_revision + 1
        result = session.execute(update(CookingRecord).where(
            CookingRecord.id == record.id, CookingRecord.owner_id == owner.user_id,
            CookingRecord.revision == body.expected_recipe_revision).values(state=data, revision=revision))
        if result.rowcount != 1:
            session.rollback()
            raise DomainError('STATE_CONFLICT', 'Saved recipe changed; reload it', 409)
        session.commit()
        return {'recipe': recipe, 'revision': revision}

    @app.post('/v1/recipes/pending-decisions/resolve')
    def resolve_pending(body: PendingDecision, owner=Depends(principal), session=Depends(db)):
        pending_key = 'recipe_pending_' + key(body.journey_id)[:48]
        record = session.scalar(select(CookingRecord).where(
            CookingRecord.owner_id == owner.user_id, CookingRecord.cooking_id == pending_key).with_for_update())
        if record is None or record.state.get('kind') != 'recipe_pending_decision':
            raise DomainError('NOT_FOUND', 'Pending recipe decision was not found', 404)
        if record.revision != body.expected_revision:
            raise DomainError('STATE_CONFLICT', 'The reminder changed; reload it', 409)
        record.state = {**record.state, 'status': 'resolved', 'resolved_at': datetime.now(UTC).isoformat()}
        record.revision += 1
        session.commit()
        return {'resolved': True}

    @app.get('/v1/recipes/change-reviews')
    def change_reviews(owner=Depends(principal), session=Depends(db)):
        records = session.scalars(select(CookingRecord).where(
            CookingRecord.owner_id == owner.user_id,
            CookingRecord.state['kind'].as_string() == 'recipe_change_review',
        ).order_by(CookingRecord.state['updated_at'].as_string().desc()).limit(100)).all()
        return {'items': [record.state for record in records]}

    @app.get('/v1/recipes/library')
    def library(owner=Depends(principal), session=Depends(db)):
        records = session.scalars(select(CookingRecord).where(CookingRecord.owner_id == owner.user_id,
                                  CookingRecord.state['kind'].as_string() == 'recipe_library').limit(500)).all()
        defaults = session.scalars(select(CookingRecord).where(CookingRecord.owner_id == owner.user_id,
                                   CookingRecord.state['kind'].as_string() == 'dish_default').limit(200)).all()
        return {'items': [{**record.state, 'revision': record.revision} for record in records],
                'defaults': [record.state for record in defaults]}

    @app.post('/v1/recipes/library')
    def change(body: LibraryChange, owner=Depends(principal), session=Depends(db)):
        record = library_record(session, owner.user_id, body.recipe_id or (body.recipe.id if body.recipe else ''))
        if body.action == 'save' or (body.action == 'assess' and body.recipe is not None):
            if body.recipe is None:
                raise DomainError('INVALID_REQUEST', 'Choose a recipe to save', 422)
            record = save_recipe(session, owner.user_id, body.recipe.model_dump(), 'assessment' if body.action == 'assess' else 'explicit_save')
        if record is None:
            raise DomainError('NOT_FOUND', 'Saved recipe was not found', 404)
        if body.expected_revision is not None and record.revision != body.expected_revision:
            raise DomainError('STATE_CONFLICT', 'Saved recipe changed; reload it', 409)
        data = deepcopy(record.state)
        if body.action == 'metadata':
            if not body.display_name.strip() or any(not name.strip() or len(name) > 200 for name in body.aliases):
                raise DomainError('INVALID_REQUEST', 'Enter a dish name and valid alternative names', 422)
            data['display_name'] = body.display_name.strip()
            data['aliases'] = list(dict.fromkeys(name.strip() for name in body.aliases))
        elif body.action == 'assess':
            if body.score is None:
                raise DomainError('INVALID_REQUEST', 'Choose a score from zero to five', 422)
            data['assessments'] = [*data['assessments'], {'score': body.score, 'cook_again': body.cook_again,
                                   'cooking_id': body.cooking_id, 'note': body.note, 'at': datetime.now(UTC).isoformat()}]
        elif body.action == 'favorite':
            data['favorite'] = body.favorite
        elif body.action == 'edit':
            if body.recipe is None or body.recipe.id != data['recipe_id']:
                raise DomainError('INVALID_REQUEST', 'Choose the saved recipe to edit', 422)
            data['edit_history'] = [*data.get('edit_history', []), {
                'recipe': deepcopy(data.get('edited_recipe', data['original'])),
                'at': datetime.now(UTC).isoformat()}]
            data['edited_recipe'] = body.recipe.model_dump()
        elif body.action == 'version':
            if body.recipe is None:
                raise DomainError('INVALID_REQUEST', 'An edited recipe is required', 422)
            if body.recipe.id == data['recipe_id'] or any(
                version['recipe']['id'] == body.recipe.id for version in data['versions']
            ):
                raise DomainError('INVALID_REQUEST', 'Choose a unique personal version ID', 422)
            data['versions'] = [*data['versions'], {'recipe': body.recipe.model_dump(), 'note': body.note,
                                'based_on_original_id': data['original']['id'], 'at': datetime.now(UTC).isoformat()}]
        elif body.action == 'default':
            if not body.dish.strip():
                raise DomainError('INVALID_REQUEST', 'Choose a dish name', 422)
            if body.version_id and not any(version['recipe']['id'] == body.version_id for version in data['versions']):
                raise DomainError('INVALID_REQUEST', 'Choose an existing personal version', 422)
            normalized = ' '.join(body.dish.casefold().split())
            data['default_dish'] = body.dish.strip()
            default_key = 'dish_' + key(normalized)
            default = session.scalar(select(CookingRecord).where(CookingRecord.owner_id == owner.user_id,
                                                                  CookingRecord.cooking_id == default_key))
            if default is None:
                default = CookingRecord(owner_id=owner.user_id, cooking_id=default_key, revision=0, decision={})
                session.add(default)
            default.state = {'kind': 'dish_default', 'dish': body.dish.strip(), 'normalized': normalized,
                             'recipe_id': data['recipe_id'], 'version_id': body.version_id}
            default.revision += 1
        if body.expected_revision is not None and body.action != 'save' and not (
            body.action == 'assess' and body.recipe is not None
        ):
            revision = body.expected_revision + 1
            try:
                result = session.execute(update(CookingRecord).where(
                    CookingRecord.id == record.id,
                    CookingRecord.owner_id == owner.user_id,
                    CookingRecord.revision == body.expected_revision,
                ).values(state=data, revision=revision))
                if result.rowcount != 1:
                    session.rollback()
                    raise DomainError('STATE_CONFLICT', 'Saved recipe changed; reload it', 409)
                session.commit()
            except IntegrityError as exc:
                session.rollback()
                raise DomainError('STATE_CONFLICT', 'Saved recipe changed; reload it', 409) from exc
        else:
            record.state = data
            record.revision += 1
            session.commit()
            revision = record.revision
        return {**data, 'revision': revision}
