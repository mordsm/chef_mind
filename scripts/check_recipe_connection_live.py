"""Read-only live service checks plus recipe edits in an isolated guest browser."""
from playwright.sync_api import expect, sync_playwright

BASE = 'https://chef-mind-gateway.chef-mind.workers.dev'


def main():
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='msedge', headless=True)
        for mobile in (False, True):
            context = browser.new_context(
                viewport={'width': 412 if mobile else 1280, 'height': 915},
                is_mobile=mobile, has_touch=mobile,
                user_agent=('Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 '
                            '(KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36') if mobile else None,
            )
            page = context.new_page()
            response = page.goto(BASE + '/', timeout=60000, wait_until='domcontentloaded')
            assert response.status == 200
            page.wait_for_function("typeof chefSaveGuestRecipe === 'function'", timeout=60000)
            assert 'personal-recipes.js?v=20261109-11' in page.content()
            assert page.evaluate("""async () => {
                const schema=await (await fetch('/openapi.json')).json();
                return schema.components.schemas.LibraryChange.properties.action.pattern.includes('metadata');
            }""")
            page.evaluate("""chefSaveGuestRecipe({id:'isolated-live-browser-check',title:'כנפי הודו',
                ingredients:['לבדיקת ממשק בלבד'],steps:[{id:'check-step',text:'בדיקת ממשק'}]})""")
            page.get_by_role('button', name='ספר המתכונים', exact=True).click()
            page.get_by_role('textbox', name='שם המנה', exact=True).fill('הכנפיים שלי')
            page.get_by_role('textbox', name='שמות חלופיים למנה', exact=True).fill('כנפי הודו, כנפיים הודו')
            page.get_by_role('button', name='שמור שם ושמות חלופיים', exact=True).click()
            expect(page.locator('#personal-recipes')).to_contain_text('השינויים נשמרו')
            page.get_by_role('searchbox', name='חיפוש בספר המתכונים').fill('כנפיים הוידו')
            expect(page.locator('#personal-recipes article')).to_have_count(1)
            page.get_by_role('button', name='קבע כברירת מחדל למנה', exact=True).click()
            expect(page.locator('#personal-recipes')).to_contain_text('ברירת מחדל עבור: הכנפיים שלי')
            page.reload(wait_until='domcontentloaded')
            page.get_by_role('button', name='ספר המתכונים', exact=True).click()
            expect(page.get_by_role('textbox', name='שם המנה', exact=True)).to_have_value('הכנפיים שלי')
            assert page.evaluate("document.querySelector('#cook').firstElementChild.id") == 'voice-command-prominent'
            for _ in range(3):
                assert page.evaluate("""async () => {
                    const response=await fetch('/health',{cache:'no-store',signal:AbortSignal.timeout(20000)});
                    return response.status===200 && (await response.json()).service==='chef-core';
                }""")
            print('Passed live Android emulation' if mobile else 'Passed live desktop', flush=True)
            context.close()
        browser.close()


if __name__ == '__main__':
    main()
