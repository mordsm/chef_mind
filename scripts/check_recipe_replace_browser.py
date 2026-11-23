"""A replacement recipe must reach every view even when model advice fails."""
import sys
from pathlib import Path
from unittest.mock import patch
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
    settings = Settings(_env_file=None, database_url='sqlite+pysqlite:///:memory:', sync_enabled=False,
                        dish_model_provider='disabled')
    engine = make_engine(settings.database_url)
    Base.metadata.create_all(engine)
    recipe = snapshot('סלט הבננה החדש', 'https://www.foodsdictionary.co.il/Recipes/3595',
                      ['בננה', 'יוגורט'], ['חותכים בננה בקערה.', 'מוסיפים יוגורט ומערבבים.'], 'structured_web')

    def unavailable(*args):
        raise OSError('Deliberately unavailable model')

    errors = []
    with patch('app.coach.import_recipe', lambda body: recipe), patch('app.chef_assistant.local_answer', unavailable), \
            TestClient(create_app(settings, engine)) as client, sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='msedge', headless=True)
        page = browser.new_page(viewport={'width': 1440, 'height': 1000})
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.add_init_script("localStorage.setItem('chef-assistant-external-default-v2','1');localStorage.setItem('chef-assistant-preference-v1',JSON.stringify({provider:'rules'}))")

        def serve(route):
            request = route.request
            response = client.request(request.method, urlsplit(request.url).path,
                                      headers=request.headers, content=request.post_data)
            route.fulfill(status=response.status_code, body=response.content,
                          headers={k: v for k, v in response.headers.items()
                                   if k not in ('content-length', 'transfer-encoding')})

        page.route('http://127.0.0.1:8800/**', serve)
        page.goto('http://127.0.0.1:8800/')
        page.wait_for_function('() => mentor.recipes.length>0')
        page.evaluate("coachCommand('start_custom',{dish_title:'המתכון הישן',ingredients:['גזר'],assistant_provider:'rules'})")
        page.evaluate("coachCommand('add_step',{step_title:'פעולה ישנה',step_instruction:'חותכים גזר מהמנה הישנה.'})")
        page.evaluate("document.getElementById('intake-source').open=true")
        page.locator('#intake-recipe_url').fill(recipe.url)
        page.locator('#import-selected-recipe').click()
        expect(page.locator('#recipe-import-preview ol li')).to_have_count(2)
        page.locator('#assistant-provider').select_option('local')
        page.locator('#adopt-imported-recipe').click()
        page.wait_for_function("() => mentor.state.recipe_snapshot?.title==='סלט הבננה החדש'", timeout=15000)
        expect(page.locator('#cooking-live-stage .live-dish')).to_have_text(recipe.title)
        expect(page.locator('#cooking-live-stage .cooking-stepper')).not_to_contain_text('גזר')
        assert page.evaluate('mentor.state.ingredients') == recipe.ingredients
        assert page.locator('#custom-dish-title').input_value() == recipe.title
        page.wait_for_function("() => mentor.state.assistant_tips?.status==='unavailable'", timeout=15000)
        expect(page.locator('#voice-explanation')).to_be_hidden()
        expect(page.locator('#chef-assistant-tips')).to_be_visible()
        assert page.evaluate('mentor.state.recipe_snapshot.id') == recipe.id
        assert page.evaluate('mentor.state.custom_steps.length') == 2
        expect(page.locator('#account-access')).to_be_visible()
        page.locator('#account-access').click()
        expect(page.locator('#account-dialog')).to_be_visible()
        expect(page.locator('#token')).to_be_visible()
        page.locator('#close-account').click()
        expect(page.locator('#account-access')).to_be_focused()
        with patch('app.chef_assistant.local_answer', lambda settings, model, question, state:
                   'טיפ נפרד לקערה.' if question.startswith('בדוק') else 'זו תשובה ישירה לשאלה.'):
            page.evaluate("coachCommand('ask',{message:'באיזו קערה לערבב?',assistant_provider:'local'})")
            expect(page.locator('#voice-explanation')).to_have_text('זו תשובה ישירה לשאלה.')
            page.evaluate("coachCommand('select_step',{step_id:mentor.state.custom_steps[1].id,assistant_provider:'local'})")
            expect(page.locator('#voice-explanation')).to_have_text('זו תשובה ישירה לשאלה.')
            expect(page.locator('#chef-assistant-tips')).to_contain_text('טיפ נפרד לקערה.')
        assert page.evaluate("JSON.parse(localStorage.getItem('chef-recipe-drafts-v1'))[0].id") == recipe.id
        with page.expect_download() as download:
            page.locator('#export-cooking-note').click()
        assert download.value.suggested_filename == 'chef-recipe.md'
        fresh = browser.new_page()
        fresh.route('http://127.0.0.1:8800/**', serve)
        fresh.goto('http://127.0.0.1:8800/')
        fresh.wait_for_function("() => typeof window.chefAssistantCommand === 'function'")
        assert fresh.evaluate('window.chefAssistantCommand().assistant_provider') == 'openai'
        fresh.close()
        assert not errors, errors
        browser.close()
    engine.dispose()
    print('Passed: URL import replaces old recipe across views before model advice; model failure preserves new recipe')


if __name__ == '__main__':
    main()
