"""Deterministic coverage checks; absence from a snapshot is not absence of evidence."""


def recipe_coverage(recipe):
    gaps = []
    action_gaps = []
    for index, step in enumerate(recipe.steps, 1):
        missing = []
        if not step.action_type:
            missing.append('technique')
        if not step.why:
            missing.append('why')
        if not step.how:
            missing.append('how')
        if missing:
            gaps.append({'step_id': step.id, 'step_number': index, 'missing': missing})
        for action_index, action in enumerate(step.action_explanations, 1):
            action_missing = [field for field in ('why', 'how') if not getattr(action, field)]
            if action_missing:
                action_gaps.append({'step_id': step.id, 'step_number': index,
                                    'action': action.action, 'action_index': action_index, 'missing': action_missing})
    return {'recipe_id': recipe.id, 'gaps': gaps, 'action_gaps': action_gaps, 'wiki_checked': False,
            'source_search_performed': False,
            'note': 'Coverage checks inspect the supplied snapshot only; sources and food safety have not been verified.'}
