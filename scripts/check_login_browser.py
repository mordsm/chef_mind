"""Exercise real browser cookies, reload, visible account controls and logout."""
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
    token = 'browser-login-test-only-00000000001'
    settings = Settings(_env_file=None, database_url='sqlite+pysqlite:///:memory:',
                        sync_enabled=False, api_keys={token: {'user_id': 'owner', 'role': 'reviewer'}})
    engine = make_engine(settings.database_url)
    Base.metadata.create_all(engine)
    errors = []
    with TestClient(create_app(settings, engine)) as client, sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='msedge', headless=True)
        page = browser.new_page(service_workers='block', viewport={'width':412,'height':915}, is_mobile=True, has_touch=True)
        page.on('pageerror', lambda error: errors.append(str(error)))
        held_inventory = []
        hold_inventory = False
        block_cookie = False
        hold_login = False
        held_login = []

        def serve(route):
            request = route.request
            if hold_login and urlsplit(request.url).path == '/v1/auth/remember':
                held_login.append(route)
                return
            if hold_inventory and urlsplit(request.url).path == '/v1/inventory':
                held_inventory.append(route)
                return
            client.cookies.clear()
            response = client.request(request.method, urlsplit(request.url).path,
                                      headers=request.all_headers(), content=request.post_data)
            route.fulfill(status=response.status_code, body=response.content,
                          headers={k: v for k, v in response.headers.items()
                                   if k not in ('content-length', 'transfer-encoding')
                                   and not (block_cookie and k == 'set-cookie')})

        page.route('http://127.0.0.1:8800/**', serve)
        page.goto('http://127.0.0.1:8800/')
        expect(page.locator('#account-access')).to_be_visible()
        page.locator('#account-access').click()
        page.locator('#token').fill('wrong-test-code')
        page.locator('#connect-form button[data-i18n=connect]').click()
        expect(page.locator('#account-dialog')).to_contain_text('קוד ההתחברות לא התקבל')
        expect(page.locator('#connect-form button[data-i18n=connect]')).to_be_enabled()
        hold_login = True
        page.locator('#token').fill(token)
        page.locator('#connect-form button[data-i18n=connect]').click()
        expect(page.locator('#connect-form button[data-i18n=connect]')).to_have_text('מתחבר…')
        expect(page.locator('#account-dialog')).to_contain_text('השרת לא ענה בזמן', timeout=20000)
        expect(page.locator('#connect-form button[data-i18n=connect]')).to_be_enabled()
        hold_login = False
        for route in held_login:
            route.abort()
        block_cookie = True
        page.locator('#token').fill(token)
        page.locator('#connect-form button[data-i18n=connect]').click()
        expect(page.locator('#account-dialog')).to_contain_text('החיבור לא נשמר בדפדפן')
        assert not page.evaluate('identityUser')
        block_cookie = False
        hold_inventory = True
        page.locator('#token').fill(token)
        page.locator('#connect-form button[data-i18n=connect]').click()
        page.wait_for_function("() => identityUser === 'owner'", timeout=30000)
        expect(page.locator('#account-dialog')).not_to_be_visible()
        expect(page.locator('#connect-form button[data-i18n=connect]')).to_be_enabled()
        hold_inventory = False
        for route in held_inventory:
            serve(route)
        cookies = page.context.cookies()
        login = next(cookie for cookie in cookies if cookie['name'] == 'chef_login')
        assert login['httpOnly'] and login['expires'] > 0
        assert token not in page.evaluate('JSON.stringify(localStorage)')
        assert 'chef_login' not in page.evaluate('document.cookie')
        page.reload()
        page.wait_for_function("() => identityUser === 'owner'", timeout=30000)
        expect(page.locator('#account-access')).to_contain_text('מחובר')
        page.goto('http://127.0.0.1:8800/report/')
        expect(page.locator('#identity')).to_contain_text('מחובר לסנכרון', timeout=30000)
        page.goto('http://127.0.0.1:8800/')
        page.wait_for_function("() => identityUser === 'owner'", timeout=30000)
        page.locator('#account-access').click()
        expect(page.locator('#google-login')).to_be_disabled()
        page.locator('#disconnect').click()
        page.wait_for_function("() => identityUser === ''")
        page.reload()
        expect(page.locator('#account-access')).to_have_text('התחברות')
        assert not any(cookie['name'] == 'chef_login' for cookie in page.context.cookies())
        assert not errors, errors
        browser.close()
    engine.dispose()
    print('Passed: mobile login, invalid code, timeout/retry, blocked cookie, delayed inventory, reload and logout')


if __name__ == '__main__':
    main()
