"""Persistent voice navigation, separate from reported cooking execution."""
from copy import deepcopy
from time import perf_counter
from uuid import uuid4

from app.knowledge import DomainError
from app.voice_context import normalize, quantity_reply, recipe_context
from app.voice_intents import route_intent


def prepared_action_explanations(step, field):
    actions = step.get('action_explanations', [])
    if not actions:
        return ''
    missing = 'אין עדיין הסבר מוכן לפעולה זו.'
    return 'הסברים אישיים שלא נבדקו: ' + ' '.join(
        f"{item['action']}: {item.get(field) or missing}" for item in actions)


def apply_voice(state, command, now, problem_rules, method_policy):
    from app.coach import apply_command, say
    started = perf_counter()
    state = deepcopy(state)
    context = recipe_context(state)
    steps, index = context['steps'], context['active_index']
    current = steps[index] if 0 <= index < len(steps) else None
    before_completed = list(state.get('completed_step_ids', []))
    before_skipped = list(state.get('skipped_step_ids', []))
    navigation = state.setdefault('voice_navigation', {})
    binding = [context['recipe_id'], context['version'], current['id'] if current else '', state['revision']]
    pending = navigation.get('pending_confirmation')
    routed = {'intent': command.voice_signal.upper()} if command.voice_signal else route_intent(command.message, command.voice_confidence)
    intent, text, channel = routed['intent'], '', 'local'
    selected = None
    citation = ''
    if intent == 'CLARIFY':
        text = routed['text']
    elif intent == 'START_COOKING':
        selected = current['id'] if current else None
        text = current['instruction'] if current and state['status'] == 'active' else 'בחר מתכון פעיל לפני תחילת הבישול.'
        if current and state['status'] == 'active':
            navigation['pending_confirmation'] = binding[:-1] + [state['revision'] + 1]
    elif intent == 'DISMISS_TIP':
        preferences = state.setdefault('voice_preferences', {})
        identities = preferences.get('last_tip_ids', [])
        preferences['dismissed_tip_ids'] = list(dict.fromkeys([*preferences.get('dismissed_tip_ids', []), *identities]))[-100:]
        text = 'לא אחזור על הטיפ הזה בבישול הנוכחי.' if identities else 'עדיין לא הושמע טיפ שאפשר להסתיר.'
    elif intent == 'TIMER':
        timers = state.setdefault('voice_timers', [])
        if state['status'] != 'active':
            text = 'חדש את הבישול לפני הפעלת טיימר.'
        elif len([timer for timer in timers if timer['status'] == 'running']) >= 10:
            text = 'כבר פועלים עשרה טיימרים. בטל טיימר לפני הוספת אחד נוסף.'
        else:
            running = [timer for timer in timers if timer['status'] == 'running']
            finished = [timer for timer in timers if timer['status'] != 'running']
            state['voice_timers'] = [*finished[-(19-len(running)):], *running, {'id': 'vt_' + uuid4().hex, 'label': routed['label'],
                                        'deadline': now + routed['seconds'], 'seconds': routed['seconds'],
                                        'status': 'running', 'step_id': current['id'] if current else ''}]
            text = 'הופעל טיימר: ' + routed['label'] + ', ' + str(routed['seconds']) + ' שניות. בסיום נבדוק את הבישול; הזמן אינו הוכחת מוכנות.'
    elif intent == 'TIMER_CANCEL':
        timers = [timer for timer in state.get('voice_timers', []) if timer['status'] == 'running'
                  and (not routed['label'] or routed['label'] == timer['label'])]
        if len(timers) == 1:
            timers[0]['status'] = 'cancelled'
            text = 'הטיימר בוטל. הבישול נשאר במקומו.'
        else:
            text = 'איזה טיימר לבטל? אמור את שמו.' if timers else 'לא נמצא טיימר פעיל בשם הזה.'
    elif intent == 'TIMER_STATUS':
        timers = [timer for timer in state.get('voice_timers', []) if timer['status'] == 'running']
        text = '; '.join(timer['label'] + ': ' + str(max(0, round(timer['deadline'] - now))) + ' שניות נותרו' for timer in timers) or 'אין טיימרים קוליים פעילים.'
    elif intent == 'TIMER_DUE':
        timer = next((timer for timer in state.get('voice_timers', []) if timer['id'] == command.voice_timer_id), None)
        if not timer or timer['status'] != 'running' or timer['deadline'] > now:
            state['voice_reply'] = {'intent': intent, 'text': '', 'route': 'local', 'noop': True}
            return state
        timer['status'] = 'expired'
        text = 'הטיימר הסתיים: ' + timer['label'] + '. בדוק את הבישול לפני שממשיכים; הזמן אינו אומר שהמנה מוכנה.'
    elif intent in ('REVIEWED_KNOWLEDGE', 'REQUESTED_TIP'):
        selected = current['id'] if current else None
        # Read the same persisted, source-checked notes displayed for this operation.
        from app.current_tips import current_tips, tip_identity
        tips = current_tips(state, current)
        recipe = state.get('recipe_snapshot') or {}
        source_step = next((step for step in recipe.get('steps', []) if current and step['id'] == current['id']), {})
        if intent == 'REQUESTED_TIP' and source_step.get('before_tip') and recipe.get('url'):
            note = {'text': source_step['before_tip'], 'source': recipe['url']}
            if tip_identity(note) not in state.get('voice_preferences', {}).get('dismissed_tip_ids', []):
                tips = [note, *tips][:3]
        if intent == 'REQUESTED_TIP':
            shown = set(state.get('voice_preferences', {}).get('requested_tip_ids', [])) | {row['id'] for row in state.get('voice_tip_history', [])}
            tips = [tip for tip in tips if tip_identity(tip) not in shown]
            if not tips and current and state['status'] == 'active' and not state.get('safety_hold') and not state.get('method_warning'):
                personal = [change for change in state.get('cooking_changes', [])
                            if change.get('kind') == 'personal_tip' and change.get('recipe_id') == recipe.get('id')
                            and change.get('step_id') == current['id']]
                for change in personal:
                    note = {'text': 'טיפ אישי שרשמת, שלא נבדק: ' + change['after'], 'source': 'טיפ אישי שלא נבדק'}
                    if tip_identity(note) not in shown and tip_identity(note) not in state.get('voice_preferences', {}).get('dismissed_tip_ids', []):
                        tips = [note]
                        break
        if tips:
            chosen = tips if intent == 'REVIEWED_KNOWLEDGE' else tips[:1]
            text = ' '.join(tip['text'] for tip in chosen)
            citation = '; '.join(tip['source'] for tip in chosen)
            state.setdefault('voice_preferences', {})['last_tip_ids'] = [tip_identity(tip) for tip in chosen]
            if intent == 'REQUESTED_TIP':
                preferences = state['voice_preferences']
                preferences['requested_tip_ids'] = list(dict.fromkeys([*preferences.get('requested_tip_ids', []), *preferences['last_tip_ids']]))[-100:]
        else:
            text = 'אין כרגע ידע שנבדק שמתאים לפעולה הנוכחית.' if intent == 'REVIEWED_KNOWLEDGE' else 'אין כרגע טיפ בדוק שמתאים לפעולה הנוכחית.'
    elif intent == 'TIP_REQUEST':
        from app.voice_proactive import proactive_tip
        tip = proactive_tip(state, now)
        if not tip:
            state['voice_reply'] = {'intent': intent, 'text': '', 'route': 'local', 'noop': True}
            return state
        state['voice_tip_history'] = [*state.get('voice_tip_history', [])[-99:],
                                     {'id': tip['id'], 'step_id': tip['step_id'], 'at': now, 'source': tip['source']}]
        text = tip['text']
        citation = tip['source']
        state.setdefault('voice_preferences', {})['last_tip_ids'] = [tip['id']]
    elif intent == 'TIP_PREFERENCE':
        state.setdefault('voice_preferences', {})['tips'] = routed['value']
        text = 'עודכנה תדירות הטיפים. טיימרים ושאלות שלך ימשיכו לקבל מענה.'
    elif intent in ('GUIDANCE_BEGINNER', 'GUIDANCE_INTERMEDIATE', 'GUIDANCE_EXPERIENCED'):
        level = {'GUIDANCE_BEGINNER': 'beginner', 'GUIDANCE_INTERMEDIATE': 'intermediate',
                 'GUIDANCE_EXPERIENCED': 'experienced'}[intent]
        state.setdefault('voice_preferences', {})['guidance_level'] = level
        text = 'רמת ההדרכה עודכנה. ההתקדמות במתכון לא השתנתה.'
    elif intent == 'SAVE_RECIPE':
        state['recipe_save_requested'] = bool(state.get('recipe_snapshot'))
        text = 'המתכון נשמר לספר המתכונים.' if state['recipe_save_requested'] else 'צרף מתכון לפני בקשת שמירה.'
    elif intent == 'CANCEL_COOK':
        state = apply_command(state, command.model_copy(update={'action': 'finish', 'assistant_provider': 'rules'}), now, problem_rules, method_policy)
        state['cooking_cancelled'] = True
        for timer in state.get('voice_timers', []):
            if timer['status'] == 'running':
                timer['status'] = 'cancelled'
        text = 'אירוע הבישול בוטל. המתכון לא נמחק.'
    elif intent == 'STOP_SPEECH':
        text = 'ההקראה נעצרה.'
    elif intent in ('PAUSE_COOKING', 'RESUME_COOKING'):
        action = 'pause' if intent == 'PAUSE_COOKING' else 'resume'
        previous_status = state['status']
        state = apply_command(state, command.model_copy(update={'action': action, 'assistant_provider': 'rules'}), now, problem_rules, method_policy)
        navigation = state.setdefault('voice_navigation', {})
        navigation.pop('pending_confirmation', None)
        pending = None
        text = (state['messages'][-1]['text'] if state['status'] != previous_status else
                'הליווי כבר מושהה.' if action == 'pause' else 'הליווי כבר פעיל.')
    elif intent == 'LIST_INGREDIENTS':
        text = 'המצרכים במתכון: ' + '; '.join(context['ingredients']) if context['ingredients'] else 'אין עדיין רשימת מצרכים במתכון. צרף מתכון כדי שאוכל להקריא אותה.'
    elif intent == 'LIST_QUANTITIES':
        amounts = context['step_amounts']
        text = ('הכמויות לשלב הזה, לפי המתכון: ' + '; '.join(' '.join([item['quantity'], item['unit'], item['ingredient']]).strip() for item in amounts)
                if amounts else 'אין במתכון כמויות מוגדרות לשלב הזה. אפשר לשאול על כמות של רכיב מסוים בכל המתכון.')
    elif intent == 'INGREDIENT_QUANTITY':
        navigation['last_quantity'] = routed['ingredient']
        text = quantity_reply(context, routed['ingredient'], routed['scope'])
    elif intent == 'QUANTITY_SCOPE':
        ingredient = navigation.get('last_quantity')
        text = quantity_reply(context, ingredient, routed['scope']) if ingredient else 'על איזה רכיב שאלת? אמור למשל כמה מלח בכל המתכון.'
    elif intent == 'GUIDANCE_READ':
        if current:
            navigation['pending_confirmation'] = binding[:-1] + [state['revision'] + 1]
            text = 'סיימת את השלב הנוכחי? אמור כן, סיימתי; לא; או דלגי.'
        else:
            text = 'אין שלב פעיל. צרף מתכון או בחר שלב.'
    elif (intent in ('NEXT_STEP', 'CONFIRM_DONE') and current and state.get('workflow') == 'user'
          and navigation.get('revisit_step_id') == current['id'] and current['id'] in before_completed
          and (intent == 'NEXT_STEP' or pending == binding)):
        if state['status'] != 'active' or state.get('safety_hold') or state.get('method_warning'):
            raise DomainError('SAFETY_HOLD', 'יש לחדש את הבישול ולטפל בחסימה לפני מעבר לשלב הבא.', 422)
        target = index + 1
        navigation.pop('pending_confirmation', None)
        pending = None
        if target < len(steps):
            state = apply_command(state, command.model_copy(update={'action': 'select_step', 'step_id': steps[target]['id'], 'assistant_provider': 'rules'}), now, problem_rules, method_policy)
            selected = steps[target]['id']
            nav = state.setdefault('voice_navigation', {})
            if selected in before_completed:
                nav['revisit_step_id'] = selected
            else:
                nav.pop('revisit_step_id', None)
            text = steps[target]['instruction']
        else:
            state['current_step'] = len(steps)
            navigation.pop('revisit_step_id', None)
            text = 'אין פעולות נוספות. השלמת הפעולות אינה אישור לבטיחות המזון.'
    elif intent in ('NEXT_STEP', 'CONFIRM_DONE', 'NOT_DONE'):
        if not current:
            text = 'אין שלב פעיל. צרף מתכון או בחר שלב.'
            navigation.pop('pending_confirmation', None)
        elif intent != 'NEXT_STEP' and (not pending or pending != binding):
            text = 'אין בקשת מעבר ממתינה לשלב הזה. אמור השלב הבא כדי לבדוק מעבר.'
            navigation.pop('pending_confirmation', None)
        elif intent == 'NOT_DONE':
            navigation['pending_confirmation'] = binding[:-1] + [state['revision'] + 1]
            text = 'נשארים בשלב הנוכחי. שום שלב לא סומן כהושלם.'
        else:
            if state['status'] != 'active' or state.get('safety_hold') or state.get('method_warning'):
                raise DomainError('SAFETY_HOLD', 'יש לחדש את הבישול ולטפל בחסימה לפני מעבר לשלב הבא.', 422)
            navigation.pop('pending_confirmation', None)
            state = apply_command(state, command.model_copy(update={'action': 'complete', 'assistant_provider': 'rules'}),
                                  now, problem_rules, method_policy)
            text = state['messages'][-1]['text']
            next_context = recipe_context(state)
            if before_completed != state.get('completed_step_ids', []) and next_context['active_index'] < len(steps):
                selected = steps[next_context['active_index']]['id']
                if state['status'] == 'active':
                    next_binding = [next_context['recipe_id'], next_context['version'], selected, state['revision']]
                    state.setdefault('voice_navigation', {})['pending_confirmation'] = next_binding
                    if intent == 'CONFIRM_DONE':
                        text += ' סיימת את השלב? אמור כן, סיימתי; או עוד לא.'
    elif intent == 'SKIP_STEP':
        if state.get('workflow') != 'user':
            text = 'דילוג קולי זמין כרגע במתכון שבחרת; מסלול ההדגמה לא שונה.'
        elif state['status'] != 'active' or state.get('safety_hold') or state.get('method_warning'):
            raise DomainError('SAFETY_HOLD', 'לא ניתן לדלג כאשר הבישול מושהה או קיימת חסימת בטיחות.', 422)
        elif not current:
            text = 'אין שלב פעיל לדילוג.'
        elif current['id'] in before_completed:
            text = 'השלב כבר תועד כהושלם. אפשר לעבור לשלב הבא בלי לשנות את היסטוריית הביצוע.'
        else:
            from app.dish_discovery import raw_review_warning
            from app.dish_plans import active_plan
            if active_plan(state)[1] or current.get('minimum_temperature') is not None or raw_review_warning(state):
                raise DomainError('SAFETY_HOLD', 'לא מדלגים בקול על שלב במסלול עם בדיקות ביצוע מאומתות. אפשר להשמיע שלב אחר בלי לשנות את הביצוע.', 422)
            skipped = state.setdefault('skipped_step_ids', [])
            if current['id'] not in skipped:
                skipped.append(current['id'])
            navigation.pop('pending_confirmation', None)
            next_index = next((i for i, step in enumerate(steps) if step['id'] not in
                               [*state['completed_step_ids'], *skipped]), None)
            if next_index is not None:
                state['current_step'] = next_index
                selected = steps[next_index]['id']
                state['stage_valid'] = False
                state['step_started_at'] = now
                state['measured_temperature'] = state['measured_rest_seconds'] = None
                state['timer_deadline'] = state['check_due_at'] = state['paused_remaining'] = None
            else:
                state['current_step'] = len(steps)
            text = 'השלב דולג ולא סומן כהושלם. ' + (steps[next_index]['instruction'] if next_index is not None else 'אין פעולות נוספות. דילוג אינו אישור שהמנה מוכנה לאכילה.')
            from app.cooking_intake import attach_intake
            attach_intake(state)
    elif intent == 'PREVIOUS_STEP' and state.get('workflow') == 'user' and steps:
        target = max(0, min(index, len(steps)) - 1)
        if state['status'] != 'active' or state.get('safety_hold') or state.get('method_warning'):
            raise DomainError('SAFETY_HOLD', 'יש לחדש את הבישול ולטפל בחסימה לפני מעבר לשלב קודם.', 422)
        state = apply_command(state, command.model_copy(update={'action': 'select_step', 'step_id': steps[target]['id'], 'assistant_provider': 'rules'}), now, problem_rules, method_policy)
        selected = steps[target]['id']
        state.setdefault('voice_navigation', {}).pop('pending_confirmation', None)
        state['voice_navigation']['revisit_step_id'] = selected
        pending = None
        text = f'שלב {target + 1}: ' + steps[target]['instruction']
    elif intent in ('CURRENT_STEP', 'PREVIOUS_STEP', 'REPEAT_STEP'):
        spoken = navigation.get('last_spoken_step_id')
        last_index = next((i for i, step in enumerate(steps) if step['id'] == spoken), index)
        target = max(0, last_index - 1) if intent == 'PREVIOUS_STEP' else last_index if intent == 'REPEAT_STEP' else index
        if 0 <= target < len(steps):
            selected = steps[target]['id']
            text = ('להשמעה בלבד. ' if target != index else '') + f'שלב {target + 1}: ' + steps[target]['instruction']
        else:
            text = 'אין עדיין שלבים במתכון.'
    elif intent in ('EXPAND_CURRENT', 'BRIEF_CURRENT'):
        if not current:
            text = 'אין שלב פעיל. צרף מתכון או בחר שלב.'
        else:
            recipe = state.get('recipe_snapshot') or {}
            source_step = next((step for step in recipe.get('steps', []) if step['id'] == current['id']), {})
            text = current['instruction']
            if intent == 'EXPAND_CURRENT':
                detail = source_step.get('how') or prepared_action_explanations(source_step, 'how')
                if source_step.get('how') and source_step.get('how_provenance'):
                    detail = 'הצעה אישית שלא אומתה: ' + detail
                text += (' ' + detail) if detail else ' אין עדיין פירוט נוסף שנשמר לשלב הזה.'
            else:
                text += ' זו ההוראה המלאה הזמינה לשלב; אין גרסה מקוצרת שנבדקה.'
    elif intent == 'HOW':
        recipe = state.get('recipe_snapshot') or {}
        source_step = next((step for step in recipe.get('steps', []) if current and step['id'] == current['id']), {})
        text = source_step.get('how') or prepared_action_explanations(source_step, 'how') or 'אין עדיין הסבר מעשי מוכן לשלב הזה. אפשר לעיין בהוראה המקורית או לבקש עזרה נוספת.'
        if source_step.get('how') and source_step.get('how_provenance'):
            text = 'הצעה אישית שלא אומתה: ' + text
    elif intent == 'EXPLAIN' and current and (current.get('why') or state.get('recipe_snapshot')):
        recipe = state.get('recipe_snapshot') or {}
        source_step = next((step for step in recipe.get('steps', []) if step['id'] == current['id']), {})
        if source_step:
            text = source_step.get('why') or prepared_action_explanations(source_step, 'why') or 'אין עדיין הסבר מוכן למטרת הפעולה בשלב הזה.'
            if source_step.get('why') and source_step.get('why_provenance'):
                text = 'הצעה אישית שלא אומתה: ' + text
            if not source_step.get('why') and not source_step.get('action_explanations') and source_step.get('before_tip'):
                text += ' טיפ מהמתכון: ' + source_step['before_tip']
        else:
            text = current['why']
    elif intent == 'EXPLAIN' and normalize(command.message) in ('למה', 'למה עושים את זה'):
        text = 'אין עדיין הסבר מוכן לשלב הזה. אפשר לבקש עזרה נוספת או לצרף מקור.'
    else:
        channel, text = 'llm', 'בודק את השאלה לפי המתכון והשלב הנוכחי.'
    if (selected and intent in ('START_COOKING', 'NEXT_STEP', 'CONFIRM_DONE', 'PREVIOUS_STEP', 'CURRENT_STEP', 'REPEAT_STEP')
            and not state.get('safety_hold') and not state.get('method_warning')):
        selected_step = next((step for step in steps if step['id'] == selected), None)
        source_step = next((step for step in (state.get('recipe_snapshot') or {}).get('steps', [])
                            if step['id'] == selected), None)
        if selected_step and source_step and selected_step['instruction'] in text:
            level = state.get('voice_preferences', {}).get('guidance_level', 'intermediate')
            extra = (source_step.get('guidance_beginner') or source_step.get('how')) if level == 'beginner' else (
                source_step.get('guidance_intermediate') if level == 'intermediate' else '')
            if extra and extra not in text:
                text += ' ' + extra
    # Canonical completion increments its own revision. Read-only voice interactions
    # still persist their hearing position and bounded telemetry.
    if state['revision'] == command.expected_revision:
        state['revision'] += 1
    confirmation_followups = (
        'LIST_INGREDIENTS', 'INGREDIENT_QUANTITY', 'QUANTITY_SCOPE', 'REPEAT_STEP', 'CURRENT_STEP',
        'PREVIOUS_STEP', 'LIST_QUANTITIES', 'CLARIFY', 'NOT_DONE', 'TIMER', 'TIMER_STATUS', 'TIMER_CANCEL', 'TIMER_DUE',
        'TIP_REQUEST', 'TIP_PREFERENCE', 'GUIDANCE_BEGINNER', 'GUIDANCE_INTERMEDIATE', 'GUIDANCE_EXPERIENCED', 'DISMISS_TIP', 'START_COOKING', 'EXPLAIN', 'HOW', 'EXPAND_CURRENT', 'BRIEF_CURRENT', 'REVIEWED_KNOWLEDGE', 'REQUESTED_TIP',
    )
    if pending == binding and intent in confirmation_followups:
        navigation['pending_confirmation'] = binding[:-1] + [state['revision']]
    if selected:
        state.setdefault('voice_navigation', {})['last_spoken_step_id'] = selected
    if intent not in ('GUIDANCE_READ', 'NEXT_STEP', 'CONFIRM_DONE') and intent not in confirmation_followups:
        state.setdefault('voice_navigation', {}).pop('pending_confirmation', None)
    state['voice_reply'] = {'intent': intent, 'text': text, 'route': channel, 'question': command.message,
                            'step_id': selected or '', 'source': citation, 'latency_ms': round((perf_counter() - started) * 1000, 2)}
    events = state.setdefault('voice_events', [])
    events.append({'intent': intent, 'route': channel, 'at': now, 'revision': state['revision'],
                   'step_id': current['id'] if current else '',
                   'execution_changed': before_completed != state.get('completed_step_ids', []) or before_skipped != state.get('skipped_step_ids', []),
                   'kind': 'reported_action' if before_completed != state.get('completed_step_ids', []) or before_skipped != state.get('skipped_step_ids', []) else 'navigation_or_question'})
    state['voice_events'] = events[-100:]
    metrics = state.setdefault('voice_metrics', {})
    category = 'automatic' if command.voice_signal else channel
    metrics[category] = metrics.get(category, 0) + 1
    metrics['last_router_ms'] = state['voice_reply']['latency_ms']
    from app.current_tips import refresh_tip_view
    refresh_tip_view(state)
    say(state, text)
    return state
