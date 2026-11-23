"""Verify remembered login through the running gateway without printing credentials."""
import argparse
import json
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def main(base):
    if base not in ('http://127.0.0.1:8800', 'https://chef-mind-gateway.chef-mind.workers.dev'):
        raise ValueError('Expected the existing local or permanent Chef gateway')
    value = next(line.partition('=')[2].strip() for line in (ROOT / '.env').read_text(encoding='utf-8-sig').splitlines()
                 if line.startswith('CHEF_API_KEYS='))
    if value[:1] in ('"', "'") and value[-1:] == value[:1]:
        value = value[1:-1]
    keys = json.loads(value)
    token = next(key for key, owner in keys.items() if owner['user_id'] == 'owner')
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='msedge', headless=True)
        page = browser.new_page()
        page.goto(base + '/', timeout=45000, wait_until='domcontentloaded')
        expect(page.locator('#account-access')).to_be_visible(timeout=30000)
        page.locator('#account-access').click()
        page.locator('#token').fill(token)
        page.locator('#connect-form button[data-i18n=connect]').click()
        page.wait_for_function("() => identityUser === 'owner'", timeout=45000)
        cookie = next(cookie for cookie in page.context.cookies() if cookie['name'] == 'chef_login')
        assert cookie['httpOnly']
        if base.startswith('https:'):
            assert cookie['secure']
        page.reload(wait_until='domcontentloaded')
        page.wait_for_function("() => identityUser === 'owner'", timeout=45000)
        expect(page.locator('#account-access')).to_contain_text('מחובר')
        page.locator('#account-access').click()
        page.locator('#disconnect').click()
        page.wait_for_function("() => identityUser === ''")
        page.reload(wait_until='domcontentloaded')
        expect(page.locator('#account-access')).to_have_text('התחברות')
        assert not any(cookie['name'] == 'chef_login' for cookie in page.context.cookies())
        browser.close()
    print('Passed live login, cookie transport, reload restore and logout:', base)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', default='http://127.0.0.1:8800')
    main(parser.parse_args().base)
