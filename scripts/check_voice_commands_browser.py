"""Real UI/API with simulated Hebrew STT/TTS; not a microphone field test."""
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
    settings = Settings(_env_file=None, database_url='sqlite+pysqlite:///:memory:', sync_enabled=False)
    engine = make_engine(settings.database_url)
    Base.metadata.create_all(engine)
    recipe = snapshot('סלט קולי', '', ['2 כפיות מלח', '3 כפות שמן זית'],
                      ['חתוך את הירקות.', 'הוסף מלח ושמן.', 'ערבב בקערה.'], 'pasted')
    recipe.steps[0].how = 'השתמש בסכין בזהירות.'
    recipe.steps[0].guidance_intermediate = 'חתוך על קרש יציב.'
    errors = []
    with TestClient(create_app(settings, engine)) as client, sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='msedge', headless=True)
        page = browser.new_page(service_workers='block', viewport={'width':412,'height':915}, is_mobile=True, has_touch=True)
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.add_init_script("""
          localStorage.setItem('chef-assistant-external-default-v2','1');
          if(!localStorage.getItem('chef-speech-preferences-v1'))localStorage.setItem('chef-speech-preferences-v1',JSON.stringify({engine:'browser'}));
          localStorage.setItem('chef-assistant-preference-v1',JSON.stringify({provider:'rules'}));
          localStorage.setItem('chef-guidance-default-v1:guest','beginner');
          window.heardSpeech=[];
          window.wakeRequests=0;
          Object.defineProperty(navigator,'wakeLock',{value:{async request(){wakeRequests++;return {released:false,async release(){this.released=true;}};}}});
          window.SpeechSynthesisUtterance=class {constructor(text){this.text=text;}};
          window.cancelCount=0;
          Object.defineProperty(window,'speechSynthesis',{value:{getVoices:()=>[{name:'Microsoft Asaf',voiceURI:'asaf',lang:'he-IL',localService:true},{name:'Hebrew Natural Online',voiceURI:'natural',lang:'he-IL',localService:false}],cancel(){cancelCount++;},speak(u){heardSpeech.push(u.text);window.activeUtterance=u;if(!window.holdSpeech)setTimeout(()=>u.onend?.(),20);}}});
          window.SpeechRecognition=class {
            constructor(){this.results=[];}
            start(){window.mockRecognizer=this;this.onstart?.();}
            abort(){if(window.mockRecognizer===this)window.mockRecognizer=null;}
            emit(text){const row=[{transcript:text,confidence:window.mockConfidence??0}];row.isFinal=true;this.results.push(row);this.onresult({results:this.results,resultIndex:this.results.length-1});}
          };
        """)

        def serve(route):
            request = route.request
            response = client.request(request.method, urlsplit(request.url).path,
                                      headers=request.all_headers(), content=request.post_data)
            route.fulfill(status=response.status_code, body=response.content,
                          headers={k: v for k, v in response.headers.items()
                                   if k not in ('content-length', 'transfer-encoding')})

        page.route('http://127.0.0.1:8800/**', serve)
        page.goto('http://127.0.0.1:8800/')
        page.wait_for_function('() => typeof window.chefVoiceCommand === "function"')
        page.evaluate("coachCommand('start_custom',{dish_title:'סלט קולי',assistant_provider:'rules'})")
        page.wait_for_function("() => mentor.state?.voice_preferences?.guidance_level === 'beginner'")
        page.evaluate("recipe=>coachCommand('attach_recipe',{recipe_snapshot:recipe,assistant_provider:'rules'})", recipe.model_dump())
        page.wait_for_function('() => !mentor.busy')
        page.locator('#mode-live').click()
        expect(page.locator('#live-ingredients')).to_contain_text('2 כפיות מלח')
        expect(page.locator('#live-ingredients')).to_contain_text('3 כפות שמן זית')
        current_tip = 'חתוך את הירקות לחתיכות בגודל דומה.'
        future_tip = 'ערבב את התיבול בקערה בסוף.'
        page.evaluate("mentor.state.assistant_tips={text:'GENERAL-PLANNING-ADVICE',model:'test'}")
        page.evaluate('tips => {mentor.state.context.tips=tips;renderCoach();}', [
            {'title': 'טיפ נוכחי', 'text': current_tip, 'source': 'TEST-SOURCE-CURRENT',
             'source_ids': ['test-current'], 'practical': True, 'step_keywords': ['חתוך']},
            {'title': 'טיפ מאוחר', 'text': future_tip, 'source': 'TEST-SOURCE-FUTURE',
             'source_ids': ['test-future'], 'practical': True, 'step_keywords': ['ערבב']},
        ])
        # Resolve the injected fixture through the same server projection as real notes.
        page.evaluate("coachCommand('voice',{message:'מה השלב הנוכחי',assistant_provider:'rules'})")
        expect(page.locator('.step-knowledge-tips').first).to_contain_text(current_tip)
        assert 'TEST-SOURCE' not in page.locator('#cooking-live-stage').inner_text()
        assert future_tip not in page.locator('#cooking-live-stage').inner_text()
        expect(page.locator('#chef-assistant-tips')).to_have_count(0)
        for button, intent in [('#live-reviewed-knowledge', 'REVIEWED_KNOWLEDGE'), ('#live-request-tip', 'REQUESTED_TIP')]:
            page.locator(button).click()
            page.wait_for_function('(intent) => !mentor.busy && mentor.state.voice_reply?.intent === intent', arg=intent)
            expect(page.locator('.requested-cooking-info')).to_be_visible()
            expect(page.locator('.requested-cooking-info')).to_have_text(current_tip)
            assert page.evaluate('mentor.state.completed_step_ids.length') == 0
            page.wait_for_function('() => !window.chefVoiceRuntime.speaking')
        page.locator('#live-microphone').click()
        page.wait_for_function('() => !!window.mockRecognizer')
        page.evaluate("window.mockRecognizer.emit('רכיבים')")
        page.wait_for_function("() => mentor.state.voice_reply?.intent === 'LIST_INGREDIENTS' && !mentor.busy")
        expect(page.locator('.requested-cooking-info')).to_contain_text('2 כפיות מלח')
        page.wait_for_function('() => !window.chefVoiceRuntime.speaking')
        page.locator('#voice-command-toggle').scroll_into_view_if_needed()
        assert page.evaluate('innerWidth') == 412
        assert page.evaluate('document.documentElement.scrollWidth') <= 412
        page.locator('#voice-command-toggle').click()
        page.wait_for_function('() => window.wakeRequests === 1')
        page.wait_for_function('() => window.heardSpeech.length > 0')
        assert page.evaluate('window.activeUtterance.voice.voiceURI') == 'natural'
        page.locator('#voice-command-settings-toggle').click()
        assert page.locator('#voice-guidance-level').input_value() == 'beginner'
        assert page.locator('#voice-guidance-default').input_value() == 'beginner'
        page.locator('#voice-synthesis-voice').select_option('asaf')
        page.locator('#voice-synthesis-rate').fill('0.85')
        revision = page.evaluate('mentor.state.revision')
        spoken = page.evaluate('window.heardSpeech.length')
        page.locator('#voice-synthesis-sample').click()
        page.wait_for_function('(count) => window.heardSpeech.length > count', arg=spoken)
        assert page.evaluate('window.activeUtterance.voice.voiceURI') == 'asaf'
        assert page.evaluate('window.activeUtterance.rate') == .85
        assert page.evaluate('mentor.state.revision') == revision
        page.wait_for_function('() => !window.chefVoiceRuntime.speaking && !mentor.busy')
        page.evaluate("coachCommand('select_step',{step_id:mentor.state.custom_steps[0].id,assistant_provider:'rules'})")
        page.wait_for_function('() => !mentor.busy && !window.chefVoiceRuntime.speaking')
        before_level = page.evaluate('window.heardSpeech.length')
        page.locator('#voice-guidance-level').select_option('intermediate')
        page.wait_for_function("(count) => mentor.state.voice_preferences.guidance_level === 'intermediate' && window.heardSpeech.slice(count).some(text=>text.includes('רמת ההדרכה עודכנה'))", arg=before_level)
        page.wait_for_function('() => !window.chefVoiceRuntime.speaking && !mentor.busy')
        spoken = page.evaluate('window.heardSpeech.length')
        page.locator('#voice-command-read').click()
        page.wait_for_function('(count) => window.heardSpeech.length > count', arg=spoken)
        assert page.evaluate("window.heardSpeech.at(-1).includes('חתוך על קרש יציב')"), page.evaluate("({heard:window.heardSpeech.at(-1),source:mentor.state.recipe_snapshot.steps[0],step:mentor.state.custom_steps[0],station:mentor.state.station_protocol.current_action})")
        assert page.evaluate("window.heardSpeech.at(-1).includes('חתוך את הירקות')")
        page.wait_for_function('() => !window.chefVoiceRuntime.speaking && !mentor.busy')
        page.set_viewport_size({'width':1440,'height':1000})
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        preview = ROOT.parent / '.runtime' / 'chef-speech-20261115'
        preview.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(preview / 'desktop-settings.png'), full_page=True)
        page.set_viewport_size({'width':412,'height':915})
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        spoken = page.evaluate('window.heardSpeech.length')
        page.evaluate('voiceRead.click()')
        page.wait_for_function('(count) => window.heardSpeech.length > count', arg=spoken)
        assert page.evaluate("window.heardSpeech.some(text => text.includes('השתמש בסכין בזהירות'))")
        assert page.evaluate('window.activeUtterance.voice.voiceURI') == 'asaf'
        assert page.evaluate('window.activeUtterance.rate') == .85
        page.locator('#voice-command-settings-toggle').click()
        spoken = page.evaluate('window.heardSpeech.length')
        page.evaluate('renderCoach()')
        page.wait_for_timeout(100)
        assert page.evaluate('window.heardSpeech.length') == spoken
        page.locator('#voice-command-read').click()
        page.wait_for_function('(count) => window.heardSpeech.length > count', arg=spoken)

        def utter(text):
            page.wait_for_function('() => !!window.mockRecognizer && !mentor.busy')
            page.evaluate('(text)=>window.mockRecognizer.emit(text)', text)
            page.wait_for_function('(text)=>mentor.state.voice_reply?.question===text && !mentor.busy', arg=text)

        utter('לא')
        assert page.evaluate('mentor.state.current_step') == 0
        assert page.evaluate('mentor.state.completed_step_ids.length') == 0
        utter('כן')
        assert page.evaluate('mentor.state.current_step') == 1
        page.wait_for_function('() => !mentor.busy && !window.chefVoiceRuntime.busy')
        if not page.locator('.voice-question-editor').evaluate('(node) => node.open'):
            page.locator('.voice-question-editor > summary').click()
        page.locator('#work-report').fill('השלב הבא')
        page.locator('#user-report-form button[type="submit"]').click()
        page.wait_for_function("() => !mentor.busy && mentor.state.voice_reply?.question === 'השלב הבא'")
        assert page.evaluate('mentor.state.current_step') == 2
        expect(page.locator('.live-step-counter')).to_have_text('שלב 3 מתוך 3')
        assert '?' not in page.evaluate('mentor.state.voice_reply.text')
        page.evaluate("coachCommand('ask',{message:'רכיבים',assistant_provider:'rules'})")
        assert page.evaluate('mentor.state.voice_reply.intent') == 'LIST_INGREDIENTS'
        expect(page.locator('.requested-cooking-info')).to_contain_text('2 כפיות מלח')
        # Reset for the existing navigation, timer and echo checks.
        page.evaluate("recipe=>coachCommand('attach_recipe',{recipe_snapshot:recipe,assistant_provider:'rules'})", recipe.model_dump())
        utter('רכיבים')
        expect(page.locator('#voice-command-status')).to_contain_text('2 כפיות מלח')
        page.evaluate('window.mockConfidence=.2')
        utter('הבא')
        assert page.evaluate('mentor.state.voice_reply.intent') == 'CLARIFY'
        assert page.evaluate('mentor.state.voice_navigation.pending_confirmation')
        page.evaluate('window.mockConfidence=0')
        utter('ארבעה')
        assert page.evaluate('mentor.state.voice_reply.route') == 'llm'
        utter('כמה מלח')
        expect(page.locator('#voice-command-status')).to_contain_text('לפי המקור')
        utter('הבא')
        assert page.evaluate('mentor.state.completed_step_ids.length') == 1
        assert '?' not in page.evaluate('mentor.state.voice_reply.text')
        assert page.evaluate('mentor.state.current_step') == 1
        utter('השלב הקודם')
        assert page.evaluate('mentor.state.current_step') == 0
        assert page.evaluate('mentor.state.completed_step_ids.length') == 1
        utter('הבא')
        assert page.evaluate('mentor.state.current_step') == 1
        utter('דלגי')
        assert page.evaluate('mentor.state.skipped_step_ids.length') == 1
        assert page.evaluate('mentor.state.current_step') == 2
        utter('תפעילי טיימר לשתי שניות')
        page.wait_for_function("() => mentor.state.voice_timers?.[0]?.status === 'expired'", timeout=15000)
        assert page.evaluate('mentor.state.completed_step_ids.length') == 1
        utter('שמרי את המתכון')
        assert page.evaluate("JSON.parse(localStorage.getItem('chef-personal-recipes-v1')).items.length") == 1
        page.locator('#voice-command-settings-toggle').click()
        page.locator('#voice-interrupt').check()
        page.evaluate('window.holdSpeech=true')
        utter('רכיבים')
        page.wait_for_function('() => window.chefVoiceRuntime.speaking && !!window.mockRecognizer')
        revision = page.evaluate('mentor.state.revision')
        page.evaluate("window.mockRecognizer.emit('הבא')")
        page.wait_for_timeout(100)
        assert page.evaluate('mentor.state.revision') == revision  # Playback echo cannot execute a step command.
        page.evaluate("window.mockRecognizer.emit('שף עצור')")
        page.wait_for_function('() => !window.chefVoiceRuntime.speaking')
        assert page.evaluate('mentor.state.revision') == revision
        page.evaluate('window.holdSpeech=false')
        page.get_by_role('button', name='ספר המתכונים', exact=True).click()
        expect(page.locator('#personal-recipes')).to_contain_text('סלט קולי')
        page.get_by_role('textbox', name='שם המנה', exact=True).fill('כנפי הודו')
        page.get_by_role('textbox', name='שמות חלופיים למנה', exact=True).fill('כנפיים הודו, כנפיים שלי')
        page.get_by_role('button', name='שמור שם ושמות חלופיים', exact=True).click()
        expect(page.locator('#personal-recipes')).to_contain_text('השינויים נשמרו')
        page.get_by_role('searchbox', name='חיפוש בספר המתכונים').fill('כנפיים הוידו')
        expect(page.locator('#personal-recipes article')).to_have_count(1)
        page.get_by_role('button', name='קבע כברירת מחדל למנה', exact=True).click()
        expect(page.locator('#personal-recipes')).to_contain_text('ברירת מחדל עבור: כנפי הודו')
        page.get_by_role('button', name='רענן מתכונים', exact=True).click()
        expect(page.get_by_role('textbox', name='שם המנה', exact=True)).to_have_value('כנפי הודו')
        expect(page.get_by_role('textbox', name='שמות חלופיים למנה', exact=True)).to_have_value('כנפיים הודו, כנפיים שלי')
        page.reload()
        page.wait_for_function('() => mentor.state?.skipped_step_ids?.length === 1')
        assert page.evaluate('window.chefSpeech.preferences.voice') == 'asaf'
        assert page.evaluate('window.chefSpeech.preferences.rate') == .85
        assert page.evaluate('mentor.state.current_step') == 2
        # A restored dish must not lend its main ingredient to a different dish's recommendations.
        page.evaluate("coachCommand('start_custom',{dish_title:'קורקבנים',ingredients:['קורקבנים'],assistant_provider:'rules'})")
        page.wait_for_function("() => !mentor.busy && ingredientInput.value === 'קורקבנים'")
        inherited = page.evaluate("""async () => {
          const result=await publicApi('/v1/coach/method-policy/options',
            {dish_title:'כנפי הודו',ingredients:['קורקבנים']});
          return result.allowed.map(method=>method.id);
        }""")
        assert set(inherited) == {'braise', 'boil_simmer'}
        page.evaluate("customTitle.value='כנפי הודו';customTitle.dispatchEvent(new Event('input'))")
        page.wait_for_function("() => !customMethod.disabled && [...customMethod.options].some(o => o.value === 'oven_roast')")
        assert page.evaluate('ingredientInput.value') == ''
        assert page.evaluate('mentor.state.dish_title') == 'קורקבנים'  # Only the new draft changes.
        # Voice mode must read a recipe selected through the UI, without a spoken command.
        page.locator('#voice-command-toggle').click()
        page.wait_for_function('() => window.chefVoiceRuntime.enabled')
        shakshuka = snapshot('שקשוקה', '', ['2 ביצים', 'עגבניות'],
                             ['חתוך את העגבניות.', 'הוסף את הביצים לפי המתכון.'], 'pasted')
        await_start = "() => coachCommand('start_custom',{dish_title:'שקשוקה',assistant_provider:'rules'})"
        page.evaluate(await_start)
        page.wait_for_function('() => !mentor.busy && !window.chefVoiceRuntime.busy')
        spoken = page.evaluate('window.heardSpeech.length')
        page.evaluate("recipe=>coachCommand('attach_recipe',{recipe_snapshot:recipe,assistant_provider:'rules'})",
                      shakshuka.model_dump())
        page.wait_for_function('() => mentor.state.custom_steps.length === 2 && !mentor.busy')
        page.wait_for_function('(count) => window.heardSpeech.length > count', arg=spoken)
        assert page.evaluate('mentor.state.completed_step_ids.length') == 0
        # A repeated render must not cancel or repeat an instruction already being read.
        page.evaluate('window.holdSpeech=true')
        page.locator('#voice-command-read').click()
        page.wait_for_function('() => window.chefVoiceRuntime.speaking && !mentor.busy')
        spoken = page.evaluate('window.heardSpeech.length')
        cancelled = page.evaluate('window.cancelCount')
        page.evaluate("renderCoach();document.dispatchEvent(new CustomEvent('coach-guidance',{detail:{instruction:'unchanged'}}))")
        page.wait_for_timeout(100)
        assert page.evaluate('window.heardSpeech.length') == spoken
        assert page.evaluate('window.cancelCount') == cancelled
        page.locator('#voice-command-stop').click()
        assert not page.evaluate('window.chefVoiceRuntime.speaking')
        page.evaluate('window.holdSpeech=false')
        spoken = page.evaluate('window.heardSpeech.length')
        page.evaluate("coachCommand('select_step',{step_id:mentor.state.custom_steps[1].id,assistant_provider:'rules'})")
        page.wait_for_function('(count) => window.heardSpeech.length > count', arg=spoken)
        assert page.evaluate('mentor.state.current_step') == 1
        assert page.evaluate('mentor.state.completed_step_ids.length') == 0
        page.locator('#voice-command-toggle').click()
        spoken = page.evaluate('window.heardSpeech.length')
        page.evaluate("coachCommand('select_step',{step_id:mentor.state.custom_steps[0].id,assistant_provider:'rules'})")
        page.wait_for_timeout(100)
        assert page.evaluate('window.heardSpeech.length') == spoken
        page.evaluate("coachCommand('edit_step',{step_id:mentor.state.custom_steps[0].id,step_title:'חיתוך',step_instruction:'חתוך בעדינות.',assistant_provider:'rules'})")
        page.wait_for_function("() => mentor.state?.cooking_changes?.length === 1 && !mentor.busy")
        page.locator('#cooking-change-form select').select_option('quantity')
        page.get_by_role('textbox', name='לפני השינוי').fill('2 ביצים')
        page.get_by_role('textbox', name='אחרי השינוי').fill('3 ביצים')
        page.get_by_role('button', name='תעד שינוי').click()
        page.wait_for_function("() => mentor.state?.cooking_changes?.length === 2 && !mentor.busy")
        page.evaluate("coachCommand('finish',{assistant_provider:'rules'})")
        page.wait_for_function("() => mentor.state?.status === 'completed' && !mentor.busy")
        expect(page.locator('#work-debrief')).to_contain_text('שינויים שתועדו בבישול')
        page.locator('#work-debrief details summary').click()
        expect(page.locator('#work-debrief')).to_contain_text('חתוך בעדינות')
        expect(page.locator('#work-debrief')).to_contain_text('3 ביצים')
        page.get_by_label('בחירה לשינוי 1').select_option('personal')
        page.get_by_label('בחירה לשינוי 2').select_option('shared_proposal')
        page.get_by_role('button', name='שמור בחירות').click()
        page.wait_for_function("() => !mentor.busy && mentor.state?.cooking_changes?.[1]?.disposition === 'shared_proposal'")
        assert page.evaluate("JSON.parse(localStorage.getItem('chef-change-reviews-guest-v1'))[0].changes.length") == 2
        assert page.evaluate("mentor.state.recipe_snapshot.steps[0].text") == 'חתוך את העגבניות.'
        page.reload()
        page.wait_for_function("() => mentor.state?.cooking_changes?.length === 2")
        assert page.evaluate("mentor.state.cooking_changes[0].disposition") == 'personal'
        page.evaluate("show('cook')")
        expect(page.locator('#pending-recipes')).to_contain_text('מתכונים שממתינים להחלטה')
        page.get_by_role('button', name='החלטה מאוחר יותר').click()
        expect(page.locator('#pending-recipes')).to_be_hidden()
        page.reload()
        page.evaluate("show('cook')")
        expect(page.locator('#pending-recipes')).to_be_visible()
        page.get_by_role('button', name='טיפלתי בתזכורת').click()
        expect(page.locator('#pending-recipes')).to_be_hidden()
        page.get_by_role('button', name='ספר המתכונים', exact=True).click()
        page.locator('#personal-change-reviews summary').click()
        expect(page.locator('#personal-change-reviews')).to_contain_text('הצעה פרטית שלא פורסמה')
        expect(page.locator('#personal-change-reviews')).to_contain_text('3 ביצים')
        assert not errors, errors
        browser.close()
    engine.dispose()
    print('Passed simulated STT/TTS: navigation, named timers, save, echo suppression, interrupt, recipe book and reload')


if __name__ == '__main__':
    main()
