"""Exercise guest and authenticated recipe edits against an isolated real API."""
import json
import sys
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'backend'))

from app.config import Settings
from app.db import Base, make_engine
from app.main import create_app
from app.recipe_import import snapshot
from fastapi.testclient import TestClient
from playwright.sync_api import expect, sync_playwright


def main():
    token = 'recipe-edit-disposable-test-token-0001'
    settings = Settings(_env_file=None, database_url='sqlite+pysqlite:///:memory:',
                        sync_enabled=False, api_keys={token: {'user_id': 'owner', 'role': 'reviewer'}})
    engine = make_engine(settings.database_url)
    Base.metadata.create_all(engine)
    recipe = snapshot('סלט בדיקה', '', ['2 מלפפונים'], ['חתוך את המלפפונים.'], 'pasted').model_dump()
    shell = '''<!doctype html><html lang="he" dir="rtl"><meta charset="utf-8">
    <body><main><nav></nav></main><script>
    let identityUser='',authEpoch=0,mentor={state:null},testToken='';
    const $=id=>document.getElementById(id);
    function el(tag,text='',className=''){const n=document.createElement(tag);n.textContent=text;n.className=className;return n;}
    function show(id){$(id).hidden=false;}
    async function api(path,method='GET',body){const r=await fetch(path,{method,
      headers:{Authorization:'Bearer '+testToken,'Content-Type':'application/json'},
      body:body?JSON.stringify(body):undefined});const data=await r.json();
      if(!r.ok)throw Error(data.message||'request failed');return data;}
    </script><script src="/assets/personal-recipes.js"></script></body></html>'''
    with TestClient(create_app(settings, engine)) as client, sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='msedge', headless=True)
        for signed_in in (False, True):
            context = browser.new_context(viewport={'width': 412, 'height': 915})
            page = context.new_page()
            errors = []
            page.on('pageerror', lambda error, errors=errors: errors.append(str(error)))

            def serve(route):
                request = route.request
                path = urlsplit(request.url).path
                if path == '/':
                    route.fulfill(body=shell, content_type='text/html; charset=utf-8')
                    return
                response = client.request(request.method, path, headers=request.all_headers(),
                                          content=request.post_data)
                if path == '/v1/recipes/knowledge-gaps/search' and response.status_code == 200:
                    data = response.json()
                    data['items'] = [{'title': 'מקור בדיקה', 'principle': 'עיקרון לדוגמה',
                        'conditions': ['תנאי בדיקה'], 'exceptions': ['חריג בדיקה'],
                        'safety_notes': ['זהירות בדיקה'], 'required_ingredients': ['מלפפון'],
                        'source_title': 'מסמך בדיקה', 'source_reference': 'מקור פנימי לדוגמה', 'revision_number': 1}]
                    route.fulfill(status=200, body=json.dumps(data, ensure_ascii=False), content_type='application/json')
                    return
                route.fulfill(status=response.status_code, body=response.content,
                              headers={k: v for k, v in response.headers.items()
                                       if k not in ('content-length', 'transfer-encoding')})

            page.route('http://localhost:8800/**', serve)
            page.goto('http://localhost:8800/')
            if not signed_in:
                count = page.evaluate('''async recipe=>{
                  const frame=document.createElement('iframe');frame.src='/';document.body.append(frame);
                  await new Promise((resolve,reject)=>{frame.onload=resolve;frame.onerror=reject;});
                  await Promise.all([
                    chefSaveGuestRecipe({...recipe,id:'concurrent-first'}),
                    frame.contentWindow.chefSaveGuestRecipe({...recipe,id:'concurrent-second'})
                  ]);
                  const count=JSON.parse(localStorage.getItem('chef-personal-recipes-v1')).items.length;
                  localStorage.removeItem('chef-personal-recipes-v1');frame.remove();return count;
                }''', recipe)
                assert count == 2
            if signed_in:
                page.evaluate('value=>{identityUser="owner";testToken=value;}', token)
                page.evaluate("recipe=>api('/v1/recipes/library','POST',{action:'save',recipe})", recipe)
                page.evaluate("""async recipe=>{const start=await api('/v1/coach/events','POST',
                  {action:'start_custom',dish_title:recipe.title,assistant_provider:'rules'});
                  await api('/v1/coach/events','POST',{action:'attach_recipe',journey_id:start.id,
                  expected_revision:start.revision,recipe_snapshot:recipe,assistant_provider:'rules'});}""", recipe)
            else:
                page.evaluate('async recipe=>{await chefSaveGuestRecipe(recipe);mentor.state={recipe_snapshot:recipe};}', recipe)
                page.evaluate('recipe=>localStorage.setItem("chef-change-reviews-guest-v1",JSON.stringify([{recipe_id:recipe.id,changes:[{kind:"quantity",before:"2 מלפפונים",after:"3 מלפפונים",disposition:"personal"}]}]))', recipe)
            page.get_by_role('button', name='ספר המתכונים', exact=True).click()
            page.locator('#personal-knowledge-gaps summary').click()
            if signed_in:
                expect(page.locator('#personal-knowledge-gaps')).to_contain_text('הוויקי והמקורות לא נבדקו')
                expect(page.locator('#personal-knowledge-gaps')).to_contain_text('חתוך את המלפפונים')
                gap_section = page.locator('#personal-knowledge-gaps section').first
                gap_section.get_by_role('button', name='חפש בידע האישי הפעיל').click()
                expect(gap_section).to_contain_text('הוויקי לא נבדק')
                expect(gap_section).to_contain_text('חריג בדיקה')
                expect(gap_section).to_contain_text('זהירות בדיקה')
                expect(gap_section).to_contain_text('מלפפון')
                gap_section.get_by_role('textbox', name='הערת מחקר לפער חתוך את המלפפונים.').fill('לבדוק מקור מקצועי לפני החלטה')
                gap_section.get_by_role('button', name='שמור הערה פרטית').click()
                expect(gap_section).to_contain_text('ההערה נשמרה באופן פרטי')
                page.get_by_role('button', name='רענן מתכונים', exact=True).click()
                expect(page.locator('#personal-knowledge-gaps')).to_contain_text('לבדוק מקור מקצועי לפני החלטה')
            else:
                expect(page.locator('#personal-knowledge-gaps')).to_contain_text('נשמרות במכשיר הזה בלבד')
                guest_gap = page.locator('#personal-knowledge-gaps section').first
                guest_gap.locator('textarea').fill('הערה פרטית במכשיר')
                guest_gap.get_by_role('button', name='שמור הערה במכשיר').click()
                expect(guest_gap).to_contain_text('ההערה נשמרה במכשיר בלבד')
                page.get_by_role('button', name='רענן מתכונים', exact=True).click()
                expect(page.locator('#personal-knowledge-gaps')).to_contain_text('הערה פרטית במכשיר')
                guest_gap = page.locator('#personal-knowledge-gaps section').first
                guest_gap.locator('textarea').fill('טקסט שלא ייאבד')
                page.evaluate('()=>{window.originalStorageSet=Storage.prototype.setItem;Storage.prototype.setItem=function(){throw new Error("quota");};}')
                guest_gap.get_by_role('button', name='שמור הערה במכשיר').click()
                expect(guest_gap).to_contain_text('ההערה לא נשמרה')
                expect(guest_gap.locator('textarea')).to_have_value('טקסט שלא ייאבד')
                page.evaluate('()=>{Storage.prototype.setItem=window.originalStorageSet;}')
                page.evaluate("Object.defineProperty(crypto,'randomUUID',{value:undefined,configurable:true})")
                guest_gap.locator('textarea').fill('הערה גם בדפדפן ללא randomUUID')
                guest_gap.get_by_role('button', name='שמור הערה במכשיר').click()
                expect(guest_gap.locator('textarea')).to_have_value('')
                page.evaluate('delete crypto.randomUUID')
                second = context.new_page()
                second.route('http://localhost:8800/**', serve)
                second.goto('http://localhost:8800/')
                second.evaluate('recipe=>{mentor.state={recipe_snapshot:recipe};}', recipe)
                second.get_by_role('button', name='ספר המתכונים', exact=True).click()
                second.locator('#personal-knowledge-gaps summary').click()
                other_gap = second.locator('#personal-knowledge-gaps section').first
                guest_gap.locator('textarea').fill('לשמור מחלון ראשון')
                other_gap.locator('textarea').fill('לשמור מחלון שני')
                page.evaluate('()=>{window.guestLockReady=false;navigator.locks.request("chef-guest-gap-notes-v1",()=>new Promise(resolve=>{window.releaseGuestLock=resolve;window.guestLockReady=true;}));}')
                page.wait_for_function('() => window.guestLockReady')
                guest_gap.get_by_role('button', name='שמור הערה במכשיר').click()
                other_gap.get_by_role('button', name='שמור הערה במכשיר').click()
                page.evaluate('()=>window.releaseGuestLock()')
                expect(guest_gap.locator('textarea')).to_have_value('')
                expect(other_gap.locator('textarea')).to_have_value('')
                expect(guest_gap).to_contain_text('ההערה נשמרה במכשיר בלבד')
                expect(other_gap).to_contain_text('ההערה נשמרה במכשיר בלבד')
                page.wait_for_function("""() => {const items=Object.keys(localStorage).filter(key=>key.startsWith('chef-guest-gap-entry-v1:')).map(key=>JSON.parse(localStorage.getItem(key)).text);return items.includes('לשמור מחלון ראשון')&&items.includes('לשמור מחלון שני');}""")
                second.close()
                page.evaluate("Object.defineProperty(navigator, 'locks', {value: undefined, configurable: true})")
                page.get_by_role('button', name='רענן מתכונים', exact=True).click()
                expect(page.locator('#personal-knowledge-gaps')).to_contain_text('ערוך בכרטיסייה אחת בכל פעם')
                page.evaluate("delete navigator.locks")
            if not signed_in:
                page.locator('#personal-change-reviews summary').click()
                page.get_by_role('button', name='הוסף לטיוטת גרסה אישית').click()
                expect(page.get_by_role('textbox', name='רכיבים לגרסה אישית של סלט בדיקה')).to_have_value('3 מלפפונים')
                saved_original = page.evaluate("JSON.parse(localStorage.getItem('chef-personal-recipes-v1')).items[0].original")
                assert saved_original == recipe
                page.get_by_role('button', name='שמור כגרסה אישית', exact=True).click()
                expect(page.locator('#personal-recipes')).to_contain_text('השינויים נשמרו')
                saved_version = page.evaluate("JSON.parse(localStorage.getItem('chef-personal-recipes-v1')).items[0].versions[0].recipe")
                assert saved_version['ingredients'] == ['3 מלפפונים']
                assert page.evaluate("JSON.parse(localStorage.getItem('chef-personal-recipes-v1')).items[0].original") == recipe
                page.get_by_role('button', name='רענן מתכונים', exact=True).click()
            editor = page.locator('.recipe-content-editor')
            editor.locator('summary').click()
            page.get_by_role('textbox', name='רכיבי המתכון', exact=True).fill('3 מלפפונים\n1 עגבנייה')
            page.get_by_role('textbox', name='שלבי הכנה', exact=True).fill('חתוך את הירקות.\n\nערבב בקערה.')
            page.get_by_role('button', name='שמור שינויים במתכון', exact=True).click()
            expect(page.locator('#personal-recipes')).to_contain_text('השינויים נשמרו')

            def saved(page=page):
                return page.evaluate("async()=>identityUser?(await api('/v1/recipes/library')).items[0]:JSON.parse(localStorage.getItem('chef-personal-recipes-v1')).items[0]")

            row = saved()
            assert row['original'] == recipe
            assert row['edited_recipe']['id'] == recipe['id']
            assert row['edited_recipe']['ingredients'] == ['3 מלפפונים', '1 עגבנייה']
            assert len(row['edited_recipe']['steps']) == 2
            assert row['edit_history'][0]['recipe'] == recipe
            page.get_by_role('button', name='רענן מתכונים', exact=True).click()
            editor.locator('summary').click()
            expect(page.get_by_role('textbox', name='רכיבי המתכון', exact=True)).to_have_value('3 מלפפונים\n1 עגבנייה')
            version = page.locator('details').filter(has=page.locator('summary', has_text='צור גרסה אישית מהמקור'))
            version.locator('summary').click()
            expect(page.get_by_role('textbox', name='רכיבים לגרסה אישית של סלט בדיקה', exact=True)).to_have_value('2 מלפפונים')
            page.get_by_role('button', name='שמור כגרסה אישית', exact=True).click()
            expect(page.locator('#personal-recipes')).to_contain_text('השינויים נשמרו')
            row = saved()
            assert row['versions'][-1]['recipe']['id'] != recipe['id']
            assert row['versions'][-1]['recipe']['ingredients'] == recipe['ingredients']
            assert row['original'] == recipe
            history = page.get_by_text('היסטוריית עריכות ושחזור', exact=True)
            history.click()
            page.get_by_text('גרסה קודמת ·', exact=False).first.click()
            page.get_by_role('button', name='שחזר גרסה זו למתכון האישי').first.click()
            page.wait_for_function('''async recipe=>{
              const row=identityUser?(await api('/v1/recipes/library')).items[0]:JSON.parse(localStorage.getItem('chef-personal-recipes-v1')).items[0];
              return JSON.stringify(row.edited_recipe)===JSON.stringify(recipe);
            }''', arg=recipe)
            row = saved()
            assert row['edited_recipe'] == recipe
            assert row['edit_history'][-1]['recipe']['ingredients'] == ['3 מלפפונים', '1 עגבנייה']
            assert row['original'] == recipe
            if not signed_in:
                page.evaluate("""recipe=>{const copy=structuredClone(recipe);copy.steps=Array.from({length:11},(_,i)=>({id:'step-'+i,text:'פעולה '+i,action_type:'',why:'',how:''}));mentor.state.recipe_snapshot=copy;}""", recipe)
                page.get_by_role('button', name='רענן מתכונים', exact=True).click()
                expect(page.locator('#personal-knowledge-gaps section')).to_have_count(30)
                page.get_by_role('button', name='הצג עוד פערים').click()
                expect(page.locator('#personal-knowledge-gaps section')).to_have_count(33)
                page.evaluate('recipe=>{mentor.state.recipe_snapshot=recipe;}', recipe)
                page.get_by_role('button', name='רענן מתכונים', exact=True).click()
                page.evaluate('value=>{identityUser="owner";testToken=value;authEpoch++;document.dispatchEvent(new Event("chef-auth-changed"));}', token)
                expect(page.locator('#personal-knowledge-gaps')).to_contain_text('הוויקי והמקורות לא נבדקו')
                expect(page.locator('#personal-knowledge-gaps')).not_to_contain_text('הערה פרטית במכשיר')
                page.evaluate('()=>{identityUser="";testToken="";authEpoch++;document.dispatchEvent(new Event("chef-auth-changed"));}')
                expect(page.locator('#personal-knowledge-gaps')).to_contain_text('הערה פרטית במכשיר')
            assert not errors, errors
            context.close()
        browser.close()
    engine.dispose()
    print('Passed guest and signed-in recipe edits, original/history preservation, refresh and original-based versions')


if __name__ == '__main__':
    main()
