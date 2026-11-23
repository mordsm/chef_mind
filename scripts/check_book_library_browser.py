"""Check the library UI against the real API with disposable test credentials."""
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
    test_token = 'library-browser-only-test-token-0001'
    settings = Settings(_env_file=None, database_url='sqlite+pysqlite:///:memory:',
                        vault_root=ROOT / 'vault', sync_enabled=False,
                        api_keys={test_token: {'user_id': 'owner', 'role': 'reviewer'}})
    engine = make_engine(settings.database_url)
    Base.metadata.create_all(engine)
    shell = '''<!doctype html><html dir="rtl"><meta charset="utf-8"><body>
    <button id="refresh-sources">רענון</button><div id="sources"></div>
    <script>let identityUser='',testToken='';
    function el(tag,text='',className=''){const n=document.createElement(tag);n.textContent=text;n.className=className;return n;}
    async function api(path){const r=await fetch(path,{headers:{Authorization:'Bearer '+testToken}});if(!r.ok)throw Error('request failed');return r.json();}
    </script><script src="/assets/book-library.js"></script></body></html>'''
    with TestClient(create_app(settings, engine)) as client, sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='msedge', headless=True)
        page = browser.new_page(viewport={'width': 1280, 'height': 900})
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))

        def serve(route):
            request = route.request
            path = urlsplit(request.url).path
            if path == '/':
                route.fulfill(status=200, body=shell, content_type='text/html; charset=utf-8')
                return
            response = client.request(request.method, path, headers=request.headers)
            route.fulfill(status=response.status_code, body=response.content,
                          headers={k: v for k, v in response.headers.items()
                                   if k not in ('content-length', 'transfer-encoding')})

        page.route('http://library.test/**', serve)
        page.goto('http://library.test/')
        expect(page.locator('#book-library .card')).to_have_count(0)
        page.evaluate("value=>{testToken=value;identityUser='owner';document.dispatchEvent(new Event('chef-auth-changed'));}", test_token)
        expect(page.locator('#book-library .card')).to_have_count(4, timeout=30000)
        expect(page.locator('#book-library .card').nth(3)).to_contain_text('פרסום, לא הספר')
        card = page.locator('#book-library .card').nth(1)
        card.locator('select').select_option('SRC-SUE-QUINN-SUGAR-FREE-SEC-005')
        card.locator('button').click()
        expect(card.locator('pre')).to_contain_text('INTRODUCTION', timeout=60000)
        page.evaluate("identityUser='';testToken='';document.dispatchEvent(new Event('chef-auth-changed'))")
        expect(page.locator('#book-library .card')).to_have_count(0)
        assert not errors, errors
        browser.close()
    engine.dispose()
    print('Passed: sign-in required, four books, invalid PDF warning, authenticated source reading and logout clearing')


if __name__ == '__main__':
    main()
