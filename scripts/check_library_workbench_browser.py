"""Verify old-book filtering, ingredient affinities and real recipe adoption."""
import sys
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'backend'))

from app.config import Settings
from app.db import Base, make_engine
from app.main import create_app
from fastapi.testclient import TestClient
from playwright.sync_api import expect, sync_playwright


def main():
    token = 'workbench-browser-test-token-0000001'
    settings = Settings(_env_file=None, database_url='sqlite+pysqlite:///:memory:',
                        vault_root=ROOT / 'vault', sync_enabled=False, dish_model_provider='disabled',
                        api_keys={token: {'user_id': 'owner', 'role': 'reviewer'}})
    engine = make_engine(settings.database_url)
    Base.metadata.create_all(engine)
    errors = []
    with TestClient(create_app(settings, engine)) as client, sync_playwright() as playwright:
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
        page.evaluate("key=>{token=key;role='reviewer';identityUser='owner';document.dispatchEvent(new Event('chef-auth-changed'));show('knowledge');}", token)
        panel = page.locator('#library-workbench')
        expect(panel.locator('#library-workbench-results > .card')).to_have_count(60, timeout=30000)
        panel.locator('select[aria-label="ספר"]').select_option('SRC-NOSRAT-2017')
        expect(panel.locator('#library-workbench-results > .card')).to_have_count(1)
        panel.locator('button').first.click()
        expect(panel.locator('.library-recipe-preview')).to_contain_text('5 כפות שמן זית')
        panel.get_by_role('button', name='בחר במתכון והצג פעולות').click()
        expect(page.locator('#cooking-live-stage .live-dish')).to_have_text('רוטב לימון ושמן זית — נוסראט', timeout=30000)
        page.wait_for_function("() => mentor.state?.recipe_snapshot?.acquisition === 'local_book'")
        assert page.evaluate('mentor.state.recipe_snapshot.acquisition') == 'local_book'
        assert page.evaluate('mentor.state.custom_steps.length') == 4
        page.evaluate("show('knowledge')")
        panel.locator('select[aria-label="ספר"]').select_option('')
        panel.locator('select[aria-label="סוג ידע מהספרים"]').select_option('affinities')
        panel.locator('input').fill('פטריות קרמיני')
        expect(panel.locator('#library-workbench-results')).to_contain_text('אגוזי מלך')
        page.evaluate('disconnect()')
        expect(panel.locator('#library-workbench-results > .card')).to_have_count(0)
        assert not errors, errors
        browser.close()
    engine.dispose()
    print('Passed: previous books, ingredient search, source-based recipe adoption and logout clearing')


if __name__ == '__main__':
    main()
