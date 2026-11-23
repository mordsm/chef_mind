"""Compare method options on desktop/mobile and private/public policies without writes."""
import json
from pathlib import Path

from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
value = next(line.partition('=')[2].strip() for line in (root / '.env').read_text(encoding='utf-8-sig').splitlines()
             if line.startswith('CHEF_API_KEYS='))
if value[:1] in ('"', "'") and value[-1:] == value[:1]:
    value = value[1:-1]
token = next(key for key, owner in json.loads(value).items() if owner['user_id'] == 'owner')
with sync_playwright() as playwright:
    browser = playwright.chromium.launch(channel='msedge', headless=True)
    for mobile in (False, True):
        context = browser.new_context(viewport={'width': 412 if mobile else 1400, 'height': 915},
                                      is_mobile=mobile, has_touch=mobile)
        page = context.new_page()
        page.goto('https://chef-mind-gateway.chef-mind.workers.dev/', timeout=45000)
        page.wait_for_function("() => typeof refreshMethodChoices === 'function'")
        assert 'workbench.js?v=20261109-9' in page.content()
        assert page.evaluate("() => typeof prepareNewDishDraft === 'function'")
        page.locator('#custom-dish-title').fill('כנפי הודו')
        page.wait_for_function("() => !customMethod.disabled")
        print('mobile' if mobile else 'desktop', page.locator('#custom-method option').all_text_contents())
        result = page.evaluate("""async token => {
          const body={dish_title:'כנפי הודו',ingredients:[]};
          const response=await fetch('/v1/coach/method-policy/my-options',{method:'POST',
            headers:{Authorization:'Bearer '+token,'Content-Type':'application/json'},body:JSON.stringify(body)});
          const result=await response.json();return {status:response.status,profile:result.profile_id,allowed:result.allowed};
        }""", token)
        print('private', result)
        page.locator('#start-work').click()
        page.wait_for_function("() => !!mentor.state && !mentor.busy", timeout=90000)
        print('started', page.evaluate("""() => ({title:mentor.state.dish_title,
          family:mentor.state.dish_context?.family,
          options:mentor.state.method_recommendations?.allowed,
          questions:mentor.state.decision_questions,
          messages:mentor.state.messages.slice(-2)})"""))
        context.close()
    browser.close()
