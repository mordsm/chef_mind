"""Source-adapted recipes, separate from independently reviewed knowledge."""
from app.recipe_import import snapshot
from app.voice_context import normalize


def starter_recipe(title):
    if normalize(title) not in {'חצילים בטחינה', 'חציל בטחינה', 'סלט חצילים בטחינה'}:
        return None
    recipe = snapshot(
        title.strip(), 'https://www.10dakot.co.il/recipe/חצילים-בטחינה/',
        ['2 חצילים גדולים', 'חצי כוס טחינה גולמית (כ־10 כפות)', '1 שן שום כתושה',
         '6 כפות מיץ לימון', 'שליש כוס מים', 'רבע עד שליש כפית מלח', '2 כפות פטרוזיליה קצוצה'],
        ['חמם תנור ל־220 מעלות. נקב את החצילים במזלג והנח על רשת אמצעית עם תבנית מתחת.',
         'צלה כ־40–45 דקות. בדוק שהקליפה התקמטה ושהחציל רך כשנועצים בו מזלג. הזמן הוא אומדן מהמתכון.',
         'הנח לחצילים להתקרר. בינתיים ערבב בקערה טחינה, שום, לימון, מים ומלח לפי רשימת הרכיבים.',
         'חצה בזהירות את החצילים שהתקררו, הוצא את הבשר וקצוץ. הוסף את הטחינה בהדרגה, ערבב וטעם. פזר פטרוזיליה.'],
        'source_adapted',
    )
    recipe.steps[1].before_tip = 'בדוק את רכות החציל במזלג; אל תסתמך רק על זמן הצלייה.'
    recipe.steps[1].after_check = 'הקליפה התקמטה והחציל רך בנעיצת מזלג.'
    return recipe


def attach_starter(state, command, now=None, problem_rules=None, method_policy=None):
    if state.get('recipe_snapshot') or command.ingredients or command.method:
        return state
    recipe = starter_recipe(command.dish_title)
    if not recipe:
        return state
    from app.coach import apply_command
    return apply_command(state, command.model_copy(update={
        'action': 'attach_recipe', 'recipe_snapshot': recipe, 'expected_revision': state['revision'],
    }), now, problem_rules, method_policy)
