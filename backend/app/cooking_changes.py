"""Record explicit recipe-plan changes without inferring physical actions."""
from copy import deepcopy

from app.knowledge import DomainError


def record_change(previous, state, command, now):
    if not previous or not previous.get('recipe_snapshot'):
        return state
    action = command.action
    before = after = None
    kind = ''
    if action == 'update_plan':
        before = {key: deepcopy(previous.get(key)) for key in ('dish_title', 'method', 'ingredients')}
        after = {key: deepcopy(state.get(key)) for key in before}
        kind = 'plan_details'
    elif action in ('add_step', 'edit_step', 'remove_step', 'move_step'):
        before = [{'id': item['id'], 'title': item['title'], 'instruction': item['instruction']}
                  for item in previous.get('custom_steps', [])]
        after = [{'id': item['id'], 'title': item['title'], 'instruction': item['instruction']}
                 for item in state.get('custom_steps', [])]
        kind = action
    elif action == 'voice' and state.get('skipped_step_ids') != previous.get('skipped_step_ids'):
        before = list(previous.get('skipped_step_ids', []))
        after = list(state.get('skipped_step_ids', []))
        kind = 'skip_step'
    if kind and before != after:
        changes = state.setdefault('cooking_changes', [])
        if len(changes) >= 100:
            raise DomainError('CHANGE_LOG_FULL', 'The cooking change log is full; the change was not saved.', 409)
        changes.append({'kind': kind, 'before': before, 'after': after, 'at': now,
                        'recipe_id': previous['recipe_snapshot']['id']})
    return state
