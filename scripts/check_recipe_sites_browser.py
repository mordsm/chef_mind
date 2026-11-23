"""Real import UI/parser with synthetic publisher HTTP responses; no external calls."""
import json
import sys
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'backend'))

from app.config import Settings
from app.db import Base, make_engine
from app.main import create_app
from fastapi.testclient import TestClient
from playwright.sync_api import expect, sync_playwright


def main():
    settings = Settings(_env_file=None, database_url='sqlite+pysqlite:///:memory:', sync_enabled=False,
                        dish_model_provider='disabled', model_user_calls_per_minute=30)
    engine = make_engine(settings.database_url)
    Base.metadata.create_all(engine)
    recipe = {'@type': 'Recipe', 'name': 'סלט בדיקת ייבוא', 'recipeIngredient': ['2 עגבניות', 'כף שמן'],
              'recipeInstructions': ['חותכים את העגבניות.', 'מערבבים בקערה.']}
    html = '<script type="application/ld+json">' + json.dumps(recipe) + '</script>'

    def publisher(request):
        if request.url.host == 'www.mako.co.il':
            return httpx.Response(302, headers={'location': 'https://validate.perfdrive.com/'})
        if request.url.host == 'www.hashulchan.co.il':
            return httpx.Response(403)
        assert request.url.host in ('www.10dakot.co.il', 'foody.co.il')
        return httpx.Response(200, text=html)

    original = httpx.Client
    transport = httpx.MockTransport(publisher)
    errors = []
    with TestClient(create_app(settings, engine)) as client, sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='msedge', headless=True)
        with patch('httpx.Client', lambda **kwargs: original(transport=transport, **kwargs)):
            for width in (1440, 390):
                page = browser.new_page(viewport={'width': width, 'height': 1000}, service_workers='block')
                page.on('pageerror', lambda error: errors.append(str(error)))
                page.add_init_script("localStorage.setItem('chef-assistant-external-default-v2','1');localStorage.setItem('chef-assistant-preference-v1',JSON.stringify({provider:'rules'}));")

                def serve(route):
                    request = route.request
                    assert urlsplit(request.url).netloc == '127.0.0.1:8800'
                    response = client.request(request.method, urlsplit(request.url).path,
                                              content=request.post_data, headers=request.all_headers())
                    route.fulfill(status=response.status_code, body=response.content,
                                  headers={k: v for k, v in response.headers.items()
                                           if k not in ('content-length', 'transfer-encoding')})

                page.route('**/*', serve)
                page.goto('http://127.0.0.1:8800/')
                page.evaluate("coachCommand('start_custom',{dish_title:'מנה חדשה לבדיקה',assistant_provider:'rules'})")
                page.wait_for_function('() => !!mentor.state && !mentor.busy')
                assert page.locator('a[href*="site%3A10dakot.co.il"]').count() > 0
                assert page.locator('a[href*="site%3Afoody.co.il"]').count() > 0
                for host in ('www.10dakot.co.il', 'foody.co.il'):
                    page.locator('#intake-recipe_url').fill('https://' + host + '/recipe/test')
                    page.locator('#import-selected-recipe').click()
                    expect(page.locator('#recipe-import-preview ol li')).to_have_count(2)
                    expect(page.locator('#recipe-coverage-review summary')).to_contain_text('מידע להכנה שטרם הושלם')
                    page.locator('#recipe-coverage-review summary').click()
                    expect(page.locator('#recipe-coverage-review')).to_contain_text('הוויקי והמקורות עדיין לא נבדקו')
                for host in ('www.mako.co.il', 'www.hashulchan.co.il'):
                    page.locator('#intake-recipe_url').fill('https://' + host + '/recipe/test')
                    page.locator('#import-selected-recipe').click()
                    expect(page.locator('#recipe-import-status')).to_contain_text('אתר המתכון מוכר')
                    expect(page.locator('#recipe-import-preview')).to_be_empty()
                    assert page.evaluate('mentor.state.recipe_snapshot') is None
                formats = [
                    '<h3>המרכיבים</h3><ul><li><span>1.5</span><span>כוסות</span><span>קמח</span></li><li><span>1/2</span><span>כוס</span><span>מים</span></li></ul>',
                    '<h3>החומרים</h3><table><tr><td>1.5</td><td>כוסות</td><td>קמח</td></tr><tr><td>1/2</td><td>כוס</td><td>מים</td></tr></table>',
                ]
                paste = """(node, html) => {
                    const data=new DataTransfer();data.setData('text/html',html);
                    data.setData('text/plain','clipboard formatting lost');
                    node.dispatchEvent(new ClipboardEvent('paste',{clipboardData:data,bubbles:true,cancelable:true}));
                }"""
                for ingredients_html in formats:
                    text = page.locator('#intake-recipe_text')
                    text.fill('')
                    text.evaluate(paste, ingredients_html + '<h3>אופן ההכנה</h3><ol><li>מערבבים בקערה.</li><li>מעבירים לתבנית.</li></ol><script>window.clipboardExecuted=true</script>')
                    assert '1.5 כוסות קמח' in text.input_value()
                    assert '1/2 כוס מים' in text.input_value()
                    assert page.evaluate('window.clipboardExecuted') is None
                    expect(page.locator('#recipe-import-mode')).to_have_value('text')
                    page.locator('#import-selected-recipe').click()
                    page.wait_for_function("() => !document.querySelector('#import-selected-recipe').disabled")
                    expect(page.locator('#recipe-import-preview ol li')).to_have_count(2)
                    expect(page.locator('#recipe-import-preview ul li').first).to_have_text('1.5 כוסות קמח')
                text.fill('טקסט קיים')
                text.evaluate(paste, '<p>' + 'x' * 21000 + '</p>')
                expect(text).to_have_value('טקסט קיים')
                expect(page.locator('#recipe-import-status')).to_contain_text('ארוך מדי')
                editor = page.locator('#recipe-import-preview ol > li').first.locator('details')
                editor.locator('summary').click()
                editor.get_by_role('textbox', name='למה לשלב 1').fill('כדי להכין את התערובת')
                editor.get_by_role('textbox', name='איך לשלב 1').fill('מערבבים בקערה')
                editor.get_by_role('button', name='הוסף פעולה', exact=True).click()
                editor.get_by_role('textbox', name='למה מבצעים את הפעולה בשלב 1').fill('כדי לאחד את החומרים')
                page.locator('#adopt-imported-recipe').click()
                expect(page.locator('#recipe-import-status')).to_contain_text('יש למלא שם לכל פעולה')
                editor.get_by_role('textbox', name='שם הפעולה בשלב 1').fill('ערבוב')
                editor.get_by_role('textbox', name='איך מבצעים את הפעולה בשלב 1').fill('מערבבים בקערה')
                page.locator('#adopt-imported-recipe').click()
                page.wait_for_function("() => mentor.state?.recipe_snapshot?.steps[0]?.action_explanations?.length === 1")
                action = page.evaluate('mentor.state.recipe_snapshot.steps[0].action_explanations[0]')
                assert action['action'] == 'ערבוב' and action['origin'] == 'USER_SUPPLIED_UNVERIFIED'
                assert action['why'] == 'כדי לאחד את החומרים'
                assert page.evaluate('mentor.state.recipe_snapshot.steps[0].why') == 'כדי להכין את התערובת'
                assert page.evaluate('mentor.state.recipe_snapshot.steps[0].how') == 'מערבבים בקערה'
                prior = page.evaluate('structuredClone(mentor.state.recipe_snapshot)')
                page.evaluate("async()=>{const r=structuredClone(mentor.state.recipe_snapshot);r.steps[0].action_explanations[0].why='הסבר מעודכן';await coachCommand('attach_recipe',{recipe_snapshot:r});}")
                archive = page.evaluate("Object.keys(localStorage).filter(k=>k.startsWith('chef-guest-draft-entry-v1:')).map(k=>JSON.parse(localStorage.getItem(k)))")
                assert any(item['recipe'] == prior for item in archive)
                stored = page.evaluate("JSON.parse(localStorage.getItem('chef-recipe-drafts-v1'))[0]")
                assert stored['steps'][0]['action_explanations'][0]['why'] == 'הסבר מעודכן'
                page.evaluate("()=>{window.savedSet=Storage.prototype.setItem;Storage.prototype.setItem=function(k,v){if(k.startsWith('chef-guest-draft-entry-v1:'))throw Error('quota');return window.savedSet.call(this,k,v);};}")
                page.evaluate("async()=>{const r=structuredClone(mentor.state.recipe_snapshot);r.steps[0].action_explanations[0].why='לא לשמור על חשבון הישן';await coachCommand('attach_recipe',{recipe_snapshot:r});}")
                page.evaluate('()=>{Storage.prototype.setItem=window.savedSet;}')
                assert page.evaluate("JSON.parse(localStorage.getItem('chef-recipe-drafts-v1'))[0]") == stored
                expect(page.locator('#coach-notice')).to_contain_text('לא ניתן היה לעדכן את הטיוטות')
                page.locator('#mode-prepare').click()
                if not page.locator('#intake-source').evaluate('(node)=>node.open'):
                    page.locator('#intake-source > summary').click()
                library = page.locator('#recipe-draft-library')
                library.locator(':scope > summary').click()
                history = library.locator('details').filter(has=page.locator('summary', has_text='גרסאות קודמות של'))
                history.locator('summary').click()
                history.get_by_role('button', name='השתמש בגרסה מתאריך').first.click()
                page.wait_for_function("() => mentor.state?.recipe_snapshot?.steps[0]?.action_explanations?.[0]?.why === 'כדי לאחד את החומרים'")
                page.evaluate("""recipe=>{localStorage.setItem('chef-recipe-drafts-v1','[]');for(let i=0;i<31;i++){const copy=structuredClone(recipe);copy.title='Recovery '+i;localStorage.setItem('chef-guest-draft-entry-v1:test-'+i,JSON.stringify({recipe:copy,saved_at:'test'}));}renderCoach();}""", prior)
                page.locator('#mode-prepare').click()
                if not page.locator('#intake-source').evaluate('(node)=>node.open'):
                    page.locator('#intake-source > summary').click()
                library = page.locator('#recipe-draft-library')
                library.locator(':scope > summary').click()
                recovery = library.locator('details').filter(has=page.locator('summary', has_text='טיוטות שמורות שניתן לשחזר'))
                recovery.locator('summary').click()
                recovery.get_by_role('button', name='הצג עוד עותקים').click()
                assert recovery.get_by_role('button', name='שחזר').count() > 30
                recovery.get_by_role('button', name='שחזר').first.click()
                page.wait_for_function("() => JSON.parse(localStorage.getItem('chef-recipe-drafts-v1')).length > 0")
                page.evaluate('()=>{identityUser="another-user";authEpoch++;document.dispatchEvent(new Event("chef-auth-changed"));}')
                assert page.locator('#recipe-draft-library').evaluate('(node)=>node.querySelectorAll("details,button").length') == 0
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                page.close()
        browser.close()
    assert not errors, errors
    print('Passed desktop/mobile sites, import previews, blocks, list/table clipboard paste and paste bounds')


if __name__ == '__main__':
    main()
