"""Local UI acceptance for unknown dishes, recipe extraction and reusable drafts."""
import argparse
import json
import sys
from pathlib import Path
from urllib.parse import urlsplit

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'backend'))
from app.config import Settings
from app.db import Base, make_engine
from app.main import create_app
from fastapi.testclient import TestClient
from playwright.sync_api import expect, sync_playwright

TEXT='מצרכים:\n200 גרם סלק\n1 כף שמן זית\nמלח לפי הטעם\nאופן הכנה:\nחותכים את הסלק לפרוסות על קרש חיתוך.\nמסדרים בצלחת ומתבלים.'


def main(output,live_url=None):
    output.mkdir(parents=True,exist_ok=True)
    settings=Settings(_env_file=None,database_url='sqlite+pysqlite:///:memory:',sync_enabled=False,dish_model_provider='disabled',model_enabled=False)
    engine=make_engine(settings.database_url)
    Base.metadata.create_all(engine)
    errors=[]
    with TestClient(create_app(settings,engine)) as client, sync_playwright() as p:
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
                    route.fulfill(status=response.status_code,body=response.content,
                                  headers={k:v for k,v in response.headers.items() if k not in {'content-length','transfer-encoding'}})
                if not live_url:page.route('**/*',serve)
                page.goto(live_url or 'http://127.0.0.1:8800/',timeout=45000)
                if not live_url:
                    page.locator('#custom-dish-title').fill('טשולנט')
                    expect(page.locator('#method-policy-info')).to_contain_text('מרקים ותבשילים')
                    expect(page.locator('#custom-method')).to_be_enabled()
                    assert page.locator('#custom-method option').evaluate_all(
                        "nodes => nodes.map(node => node.value)"
                    ) == ['', 'boil_simmer', 'braise']
                page.locator('#custom-dish-title').fill('קרפצ׳יו')
                page.locator('#start-work').click()
                expect(page.locator('#intake-source')).to_have_attribute('open','',timeout=60000)
                expect(page.locator('#unknown-dish-title')).to_contain_text('אין עדיין במאגר תוכנית מוכנה')
                expect(page.locator('#unknown-dish-onboarding')).to_be_in_viewport()
                expect(page.locator('#unknown-dish-onboarding #intake-recipe_text')).to_be_in_viewport()
                assert page.locator('.station-current-action:visible').count()==0
                expect(page.locator('#recipe-safety-warning')).to_be_visible()
                expect(page.locator('#intake-source')).to_contain_text('The Silver Spoon')
                page.screenshot(path=str(output/f'unknown-{width}.png'),full_page=True)
                page.locator('#intake-recipe_text').fill(TEXT)
                page.locator('#import-recipe-title').fill('קרפצ׳יו סלק')
                page.locator('#import-selected-recipe').click()
                expect(page.locator('#recipe-import-preview')).to_contain_text('200 גרם סלק',timeout=30000)
                expect(page.locator('#recipe-import-preview ol li')).to_have_count(2)
                assert page.evaluate('mentor.state.recipe_snapshot === null')
                page.locator('#adopt-imported-recipe').click()
                page.wait_for_function('() => mentor.state.recipe_snapshot?.ingredients.length === 3')
                assert page.evaluate('mentor.state.completed_step_ids.length')==0
                expect(page.locator('#unknown-dish-onboarding')).to_have_count(0)
                page.locator('#mode-live').click()
                expect(page.locator('#cooking-live-stage .station-current-action')).to_be_visible()
                expect(page.locator('#ux-cooking-reference .station-full-protocol')).not_to_have_attribute('open','')
                assert page.locator('.station-block h4').evaluate_all("nodes => nodes.every(node => !/^[1-6]\\./.test(node.textContent))")
                page.reload()
                page.wait_for_function('() => mentor.state.recipe_snapshot?.ingredients.length === 3')
                expect(page.locator('#attached-recipe')).to_contain_text('קרפצ׳יו סלק')
                source=page.locator('#intake-source')
                if not source.evaluate('node=>node.open'):source.locator(':scope > summary').click()
                page.locator('#recipe-draft-library > summary').click()
                expect(page.locator('#recipe-draft-library button')).to_have_count(1)
                expect(page.locator('#recipe-draft-library')).to_contain_text('קרפצ׳יו סלק')
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                page.screenshot(path=str(output/f'discovery-{width}.png'),full_page=True)
                page.evaluate("async () => await coachCommand('start_custom',{dish_title:'קרפצ׳יו בקר',ingredients:['בקר']})")
                expect(page.locator('#unknown-dish-title')).to_contain_text('קרפצ׳יו בקר')
                expect(page.locator('#unknown-dish-onboarding #intake-recipe_text')).to_be_in_viewport()
                page.close()
        finally:browser.close()
    assert not errors,errors
    report={'passed':True,'widths':[1440,390],'environment':'live guest' if live_url else 'local TestClient; model disabled; not deployed','url':live_url,
            'unknown_dish_prompt':True,'raw_safety_visible':True,'recipe_preview_before_adoption':True,
            'ingredient_step_separation':True,'draft_reuse_after_refresh':True,'errors':errors}
    (output/'result.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--url')
    parser.add_argument('--output',type=Path,default=Path('C:/workspace/.runtime/chef-dish-discovery-20261107'))
    args=parser.parse_args()
    main(args.output,args.url)
