"""Observe public guest UI without changing server configuration or deploying."""

import argparse
import hashlib
import json
import time
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import sync_playwright


def main(url, output):
    parsed = urlsplit(url)
    if parsed.scheme != 'https' or parsed.hostname != 'chef-mind-gateway.chef-mind.workers.dev':
        raise ValueError('Expected the documented Chef HTTPS origin')
    output.mkdir(parents=True, exist_ok=True)
    result = {'url': url, 'environment': 'live public guest; no deployment', 'cases': [], 'errors': []}
    with sync_playwright() as p:
        browser = p.chromium.launch(channel='msedge', headless=True)
        try:
            for width in (1440, 390):
                page = browser.new_page(viewport={'width': width, 'height': 1000})
                page.on('pageerror', lambda error: result['errors'].append(str(error)))
                page.goto(url, timeout=45000)
                page.wait_for_function("typeof coachCommand === 'function'")
                assets = page.evaluate("async () => {const r=await fetch('/assets/cooking-support.js');return await r.text();}")
                result['cooking_support_sha256'] = hashlib.sha256(assets.encode()).hexdigest()
                result['new_loading_feedback_present'] = 'report-load-status' in assets
                for title, method in [('תרד', 'steam'), ('חסה רומית', 'steam'), ('חזה עוף', 'oven_roast'), ('דניס', 'boil_simmer')]:
                    page.locator('#custom-dish-title').fill(title)
                    page.wait_for_timeout(1000)
                    options = page.evaluate("() => [...document.querySelector('#custom-method').options].map(o=>({value:o.value,text:o.textContent}))")
                    state = page.evaluate("async data => await coachCommand('start_custom',data)", {'dish_title': title, 'method': method, 'ingredients': [title]})
                    case = {'width': width, 'title': title, 'requested_method': method, 'options': options,
                            'state': state, 'notice': page.locator('#coach-notice').inner_text()}
                    if state:
                        page.locator('#mode-live').click()
                        tools = page.locator('#ux-report-tools')
                        if tools.count() and not tools.evaluate('node => node.open'):
                            tools.locator(':scope > summary').click()
                        frame = page.frame_locator('#action-report-frame')
                        started = time.monotonic()
                        try:
                            frame.locator('#workspace').wait_for(state='visible', timeout=20000)
                            case['reporter_workspace_visible'] = True
                        except PlaywrightTimeoutError as error:
                            case['reporter_workspace_visible'] = False
                            case['reporter_error'] = str(error).split('Call log:')[0]
                        case['reporter_wait_seconds'] = round(time.monotonic() - started, 2)
                    case['visible_text'] = page.locator('body').inner_text()
                    page.screenshot(path=str(output / f'{width}-{len(result["cases"])}.png'), full_page=True)
                    result['cases'].append(case)
                    # Each case gets fresh guest state and a fresh setup form.
                    page.evaluate('localStorage.clear()')
                    page.reload()
                    page.wait_for_function("typeof coachCommand === 'function'")
                for query in ('שליקת דגים', 'fish poaching'):
                    state = page.evaluate("async title => await coachCommand('start_custom',{dish_title:title,ingredients:['דניס'],method:''})", query)
                    result.setdefault('public_retrieval', []).append({'width': width, 'query': query, 'state': state})
                page.close()
        finally:
            browser.close()
            (output / 'result.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'cases': len(result['cases']), 'errors': result['errors'], 'new_loading_feedback_present': result.get('new_loading_feedback_present')}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--url', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    main(args.url.rstrip('/'), args.output)
