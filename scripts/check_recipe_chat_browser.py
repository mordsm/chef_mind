"""UI regression with a captured public recipe page and stubbed model replies."""
import json
import sys
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'backend'))
from app.config import Settings
from app.db import Base, make_engine
from app.main import create_app
from app.recipe_import import from_html, import_recipe
from fastapi.testclient import TestClient
from playwright.sync_api import expect, sync_playwright

URL='https://www.foodsdictionary.co.il/Recipes/3595'
OUTPUT=Path('C:/workspace/.runtime/chef-recipe-chat-20261108/browser')


def main():
    OUTPUT.mkdir(parents=True,exist_ok=True)
    source=Path('C:/workspace/.runtime/chef-recipe-chat-20261108/recipe.html').read_bytes().decode('windows-1255')
    settings=Settings(_env_file=None,database_url='sqlite+pysqlite:///:memory:',sync_enabled=False,dish_model_provider='disabled',openai_api_key='ui-test-key-not-real')
    engine=make_engine(settings.database_url);Base.metadata.create_all(engine)
    errors,external_questions=[],[]
    def acquire(body):
        if body.url==URL and body.mode=='url':return from_html(source,URL)
        return import_recipe(body)
    def external(settings,model,question):
        external_questions.append(question)
        return 'תשובת API לשאלה שנשלחה בלבד.'
    with patch('app.coach.import_recipe',acquire),patch('app.chef_assistant.local_answer',lambda settings,model,question,state:'תשובת מודל מקומי לשאלה על קציצות.'),patch('app.chef_assistant.external_answer',external),TestClient(create_app(settings,engine)) as client,sync_playwright() as p:
        browser=p.chromium.launch(channel='msedge',headless=True)
        try:
            for width in (1440,390):
                page=browser.new_page(viewport={'width':width,'height':1000},service_workers='block')
                page.on('pageerror',lambda error:errors.append(str(error)))
                def serve(route):
                    request=route.request
                    if urlsplit(request.url).netloc!='127.0.0.1:8800':route.abort();return
                    response=client.request(request.method,urlsplit(request.url).path,content=request.post_data,
                                            headers={k:v for k,v in request.headers.items() if k=='content-type'})
                    route.fulfill(status=response.status_code,body=response.content,headers={k:v for k,v in response.headers.items() if k not in {'content-length','transfer-encoding'}})
                page.route('**/*',serve);page.goto('http://127.0.0.1:8800/')
                page.locator('#custom-dish-title').fill('מנה חדשה מקישור');page.locator('#start-work').click()
                expect(page.locator('#unknown-dish-onboarding #intake-recipe_url')).to_be_visible()
                assert page.locator('#intake-recipe_url').evaluate("node => !!(node.compareDocumentPosition(document.querySelector('#import-selected-recipe')) & Node.DOCUMENT_POSITION_FOLLOWING)")
                page.locator('#intake-recipe_text').fill('אופן הכנה:\nמערבבים סלק בקערה.')
                page.locator('#intake-recipe_url').fill(URL)
                expect(page.locator('#recipe-import-mode')).to_have_value('url')
                page.locator('#import-selected-recipe').click()
                expect(page.locator('#recipe-import-preview ol li')).to_have_count(9)
                expect(page.locator('#unknown-dish-title')).not_to_contain_text('אין עדיין')
                expect(page.locator('.recipe-discovery-link')).to_be_hidden()
                page.screenshot(path=str(OUTPUT/f'preview-{width}.png'),full_page=True)
                page.locator('#adopt-imported-recipe').click()
                page.wait_for_function('() => mentor.state.custom_steps.length===9')
                expect(page.locator('#unknown-dish-onboarding')).to_have_count(0)
                expect(page.locator('.recipe-discovery-link')).to_have_count(0)
                page.locator('#mode-live').click()
                page.locator('#assistant-provider').select_option('local')
                page.locator('#assistant-model').fill('ui-local:latest')
                page.locator('#work-report').fill('למה הקציצות מתפרקות?')
                page.locator('#user-report-form button[type=submit]').click()
                expect(page.locator('#voice-explanation')).to_contain_text('תשובת מודל מקומי')
                assert page.evaluate('mentor.state.completed_step_ids.length')==0
                page.locator('#assistant-provider').select_option('openai')
                page.locator('#work-report').fill('מה ההבדל בין אידוי לבישול במים?')
                page.locator('#user-report-form button[type=submit]').click()
                expect(page.locator('#voice-explanation')).to_contain_text('אשר את שליחת השאלה בלבד')
                expect(page.locator('#work-report')).to_have_value('מה ההבדל בין אידוי לבישול במים?')
                page.locator('#assistant-external-consent').check()
                page.locator('#user-report-form button[type=submit]').click()
                expect(page.locator('#voice-explanation')).to_contain_text('תשובת API')
                assert page.evaluate('mentor.state.assistant_reply.sent_context')=='question_only'
                assert page.evaluate('mentor.state.custom_steps.length')==9
                assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                page.screenshot(path=str(OUTPUT/f'chat-{width}.png'),full_page=True)
                page.close()
        finally:browser.close()
    assert not errors,errors
    assert external_questions==['מה ההבדל בין אידוי לבישול במים?']*2
    report={'passed':True,'widths':[1440,390],'recipe':'captured public page; 21 ingredients, 9 steps','models':'stubbed UI replies; real API smoke tested separately','errors':errors}
    (OUTPUT/'result.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report))


if __name__=='__main__':main()
