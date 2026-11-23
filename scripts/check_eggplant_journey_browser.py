"""Isolated acceptance audit. FAIL records product gaps; no live data or paid models."""
import argparse
import hashlib
import io
import json
import sys
import traceback
import wave
from array import array
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'backend'))

from app.config import Settings
from app.db import Base, make_engine
from app.main import create_app
from app.starter_recipes import starter_recipe
from fastapi.testclient import TestClient
from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import sync_playwright


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, default=ROOT.parent / '.runtime/chef-e2e-20261117')
    parser.add_argument('--channel', choices=('msedge', 'chromium'), default='msedge')
    parser.add_argument('--skip-real-tts', action='store_true', help='Explicit CI skip when local voice assets are absent')
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    fixture = json.loads((ROOT / 'tests/fixtures/eggplant_tahini_journey.json').read_text(encoding='utf-8'))
    settings = Settings(_env_file=None, database_url='sqlite+pysqlite:///:memory:', sync_enabled=False,
                        dish_model_provider='disabled', model_user_calls_per_minute=100)
    engine = make_engine(settings.database_url)
    Base.metadata.create_all(engine)
    results, requests, errors = [], [], []
    recipe = starter_recipe(fixture['title'])
    fixture = {'title': recipe.title, 'ingredients': recipe.ingredients,
               'instructions': [step.text for step in recipe.steps],
               'scope': 'Source-adapted 10dakot recipe; not independently reviewed knowledge',
               'source': recipe.url}
    with TestClient(create_app(settings, engine)) as client, sync_playwright() as p:
        browser = p.chromium.launch(channel='msedge' if args.channel == 'msedge' else None, headless=True)
        context = browser.new_context(service_workers='block', viewport={'width': 1440, 'height': 1000})
        context.tracing.start(screenshots=True, snapshots=True, sources=True)
        page = context.new_page()
        page.set_default_timeout(15000)
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.add_init_script("""
          localStorage.setItem('chef-assistant-external-default-v2','1');
          localStorage.setItem('chef-assistant-preference-v1',JSON.stringify({provider:'rules'}));
          localStorage.setItem('chef-speech-preferences-v1',JSON.stringify({engine:'browser'}));
          window.utterances=[];window.realAudioStarts=0;
          const play=HTMLMediaElement.prototype.play;
          HTMLMediaElement.prototype.play=function(){this.addEventListener('playing',()=>realAudioStarts++,{once:true});return play.call(this);};
          window.SpeechSynthesisUtterance=class {constructor(text){this.text=text;}};
          Object.defineProperty(window,'speechSynthesis',{value:{getVoices:()=>[{name:'Test Hebrew',voiceURI:'test',lang:'he-IL'}],cancel(){},speak(u){utterances.push(u.text);queueMicrotask(()=>u.onend?.());}}});
          window.SpeechRecognition=class {start(){window.recognizer=this;this.onstart?.();}abort(){if(window.recognizer===this)window.recognizer=null;}emit(text,confidence=1){const row=[{transcript:text,confidence}];row.isFinal=true;this.onresult({results:[row],resultIndex:0});}};
        """)
        speech_failure = False
        coach_failure = False
        hold_coach = False
        held_routes = []
        speech_records = []

        def serve(route):
            request = route.request
            path = urlsplit(request.url).path
            if urlsplit(request.url).netloc != '127.0.0.1:8800':
                route.abort()
                raise AssertionError('External request attempted')
            if path == '/v1/speech' and speech_failure:
                route.fulfill(status=503, content_type='application/json', body='{"message":"synthetic speech unavailable"}')
                return
            if path == '/v1/coach/preview' and coach_failure:
                route.fulfill(status=503, content_type='application/json', body='{"message":"synthetic coach unavailable"}')
                return
            if path == '/v1/coach/preview' and hold_coach:
                held_routes.append(route)
                return
            response = client.request(request.method, path, content=request.post_data,
                                      headers={'Content-Type': 'application/json'})
            requests.append({'method': request.method, 'path': path, 'status': response.status_code})
            if path == '/v1/speech' and response.status_code == 200:
                text = json.loads(request.post_data)['text']
                target = output / 'eggplant-instruction.wav'
                target.write_bytes(response.content)
                speech_records.append({'text': text, 'text_sha256': hashlib.sha256(text.encode()).hexdigest(),
                                       'bytes': len(response.content), 'path': str(target)})
            route.fulfill(status=response.status_code, body=response.content,
                          headers={k: v for k, v in response.headers.items()
                                   if k not in ('content-length', 'transfer-encoding')})

        page.route('**/*', serve)

        def case(name, level, check):
            try:
                detail = check()
                results.append({'case': name, 'level': level, 'status': 'PASS', 'detail': detail})
            except (AssertionError, PlaywrightError, ValueError, KeyError, OSError, TypeError) as error:
                filename = output / (name + '.png')
                page.screenshot(path=str(filename), full_page=True)
                results.append({'case': name, 'level': level, 'status': 'FAIL', 'reason': str(error),
                                'screenshot': str(filename), 'traceback': traceback.format_exc()})
            print(name + ': ' + results[-1]['status'], flush=True)

        def command(text):
            page.wait_for_function('() => !mentor.busy && !chefVoiceRuntime.speaking')
            if not page.locator('#voice-command-text').is_visible():
                page.locator('#voice-command-settings-toggle').click()
            page.locator('#voice-command-text').fill(text)
            page.get_by_role('button', name='בצע פקודה מתוקנת', exact=True).click()
            page.wait_for_function('(text) => !mentor.busy && mentor.state.voice_reply?.question===text', arg=text)
            return page.evaluate('mentor.state.voice_reply')

        page.goto('http://127.0.0.1:8800/')
        page.wait_for_function('() => typeof chefVoiceCommand === "function"')

        def startup():
            page.locator('#voice-command-toggle').click()
            page.wait_for_function('() => !!window.recognizer')
            page.evaluate("recognizer.emit('אני רוצה להכין חצילים בטחינה')")
            page.wait_for_function('() => !!mentor.state && !mentor.busy && !chefVoiceRuntime.speaking')
            page.locator('#voice-command-toggle').click()
            assert page.evaluate('mentor.state') is not None, 'Voice command rejects missing journey; cannot request a dish from home.'
        case('voice_dish_request_from_home', 'simulated transcript', startup)

        def acquisition():
            assert page.evaluate('!!mentor.state.recipe_snapshot'), 'No automatically acquired recipe in deterministic mode; manual recipe import required.'
        case('automatic_recipe_acquisition', 'UI/rules', acquisition)
        page.locator('#mode-live').click()

        def fixture_render():
            assert page.locator('.live-dish').inner_text() == fixture['title']
            assert page.locator('#live-ingredients li').all_text_contents() == fixture['ingredients']
            assert page.evaluate('mentor.state.custom_steps.map(s=>s.instruction)') == fixture['instructions']
            return {'recipe_origin': fixture['scope'], 'steps': len(recipe.steps)}
        case('acquired_title_ingredients_order', 'UI/source-adapted recipe', fixture_render)

        def start_cooking():
            reply = command('התחל')
            assert reply['route'] == 'local', 'Explicit start command is routed as a general question, not cooking control.'
            assert page.evaluate('mentor.state.current_step') == 0
        case('explicit_start_command', 'UI/text command', start_cooking)

        def advance():
            command('השלב הבא')
            assert page.evaluate('mentor.state.current_step') == 1
            assert page.evaluate('mentor.state.completed_step_ids.length') == 1
            assert 'שלב 2' in page.locator('.live-step-counter').inner_text()
            page.reload()
            page.wait_for_function('() => mentor.state?.current_step === 1')
            page.locator('#mode-live').click()
            assert page.evaluate('mentor.state.completed_step_ids.length') == 1
        case('single_next_and_reload', 'UI', advance)

        def relevant_tip():
            reply = command('תן לי טיפ')
            (output / 'tip-reply.json').write_text(json.dumps(reply, ensure_ascii=False, indent=2), encoding='utf-8')
            assert reply['route'] == 'local'
            assert 'אין כרגע' not in reply['text'], 'No current roasting tip available.'
            assert 'לפני הצלייה' not in reply['text'], 'Pre-roasting salting tip offered while current operation is roasting.'
            return {'text': reply['text']}
        case('roasting_tip_temporal_relevance', 'UI/knowledge', relevant_tip)

        def no_repeat():
            before = page.evaluate('mentor.state.current_step')
            original = page.evaluate('mentor.state.voice_reply.text')
            dismissal = command('הבנתי, אל תחזור על זה')
            assert dismissal['route'] == 'local', 'Tip dismissal is routed to general question handling, not remembered deterministically.'
            page.reload()
            page.wait_for_function('() => !!mentor.state && !mentor.busy')
            page.locator('#mode-live').click()
            reply = command('תן לי טיפ')
            assert reply['text'] != original, 'Dismissed tip repeated after reload.'
            assert 'לפני הצלייה' not in reply['text'], 'Dismissal not remembered; same tip is offered again.'
            assert page.evaluate('mentor.state.current_step') == before
        case('remember_tip_dismissal', 'UI/knowledge', no_repeat)

        def simulated_stt():
            page.locator('#live-microphone').click()
            page.wait_for_function('() => !!window.recognizer')
            page.evaluate("recognizer.emit('רכיבים')")
            page.wait_for_function("() => !mentor.busy && mentor.state.voice_reply?.intent==='LIST_INGREDIENTS'")
            assert page.evaluate('mentor.state.current_step') == 1
            assert fixture['ingredients'][1] in page.evaluate('mentor.state.voice_reply.text')
            page.wait_for_function('() => !chefVoiceRuntime.speaking')
            page.locator('#live-microphone').click()
            page.wait_for_function('() => !!window.recognizer')
            page.evaluate("recognizer.emit('השלב הבא',0.2)")
            page.wait_for_function("() => !mentor.busy && mentor.state.voice_reply?.intent==='CLARIFY'")
            assert page.evaluate('mentor.state.current_step') == 1
            return 'Injected final transcripts only; no speech-to-text audio evaluated.'
        case('simulated_stt_and_low_confidence', 'simulated STT', simulated_stt)

        def denied_mic():
            page.wait_for_function('() => !chefVoiceRuntime.speaking')
            page.locator('#live-microphone').click()
            page.wait_for_function('() => !!window.recognizer')
            page.evaluate("recognizer.onerror({error:'not-allowed'})")
            assert 'הרשאה' in page.locator('#voice-status').inner_text()
            assert page.evaluate('mentor.state.current_step') == 1
        case('microphone_denied', 'simulated browser error', denied_mic)

        def duplicate_next():
            page.evaluate("Promise.all([chefVoiceCommand('השלב הבא'),chefVoiceCommand('השלב הבא')])")
            assert page.evaluate('mentor.state.current_step') == 2
            assert page.evaluate('mentor.state.completed_step_ids.length') == 2
        case('concurrent_next_only_once', 'UI', duplicate_next)

        speech_failure = True
        def failed_tts():
            page.wait_for_function('() => !chefVoiceRuntime.speaking')
            page.evaluate("chefSpeech.setPreferences({engine:'local'})")
            page.evaluate("chefVoiceRuntime.speak('בדיקת תקלה בהקראה')")
            page.wait_for_function('() => !chefVoiceRuntime.speaking')
            assert page.evaluate('mentor.state.current_step') == 2
            assert 'נכשל' in page.locator('#voice-command-status').inner_text() or 'synthetic' in page.locator('#voice-command-status').inner_text()
        case('tts_service_failure_preserves_state', 'simulated TTS error', failed_tts)
        speech_failure = False

        def real_tts():
            text = fixture['instructions'][2]
            page.evaluate('(text)=>chefVoiceRuntime.speak(text)', text)
            page.wait_for_function('() => realAudioStarts > 0', timeout=90000)
            assert speech_records and speech_records[-1]['text'] == text
            raw = Path(speech_records[-1]['path']).read_bytes()
            with wave.open(io.BytesIO(raw)) as audio:
                assert audio.getsampwidth() == 2 and audio.getnframes() > 0
                samples = array('h', audio.readframes(audio.getnframes()))
                assert max(map(abs, samples)) > 0
                duration = audio.getnframes() / audio.getframerate()
            page.locator('#voice-command-stop').click()
            assert not page.evaluate('chefVoiceRuntime.speaking')
            assert page.evaluate('mentor.state.current_step') == 2
            return {**speech_records[-1], 'seconds': duration, 'browser_playing_event': True,
                    'auditory_quality': 'NOT_EVALUATED'}
        if args.skip_real_tts:
            results.append({'case': 'actual_local_wav_playback_stop', 'status': 'SKIP',
                            'reason': 'Explicit --skip-real-tts: CI has no local voice model assets.'})
        else:
            case('actual_local_wav_playback_stop', 'real local TTS/browser playback', real_tts)

        def failed_coach():
            nonlocal coach_failure
            page.evaluate("chefSpeech.setPreferences({engine:'browser'})")
            before = page.evaluate('mentor.state.current_step')
            coach_failure = True
            try:
                page.evaluate("chefVoiceCommand('השלב הבא')")
                assert page.evaluate('mentor.state.current_step') == before
                assert page.locator('#voice-command-status').inner_text()
            finally:
                coach_failure = False
        case('coach_service_failure_preserves_state', 'simulated API failure', failed_coach)

        def delayed_coach():
            nonlocal hold_coach
            page.wait_for_function('() => !chefVoiceRuntime.speaking')
            before = page.evaluate('mentor.state.current_step')
            hold_coach = True
            page.evaluate("void chefVoiceCommand('השלב הבא')")
            page.wait_for_function('() => mentor.busy')
            page.evaluate("void chefVoiceCommand('השלב הבא')")
            assert page.evaluate('mentor.state.current_step') == before
            hold_coach = False
            assert len(held_routes) == 1
            serve(held_routes.pop())
            page.wait_for_function('() => !mentor.busy')
            assert page.evaluate('mentor.state.current_step') == before + 1
        case('slow_api_blocks_duplicate_transition', 'controlled pending API response', delayed_coach)
        page.screenshot(path=str(output / 'final-desktop.png'), full_page=True)
        page.set_viewport_size({'width': 390, 'height': 900})
        case('mobile_width', 'UI', lambda: assert_width(page))
        page.screenshot(path=str(output / 'final-mobile.png'), full_page=True)

        def saved_home_voice():
            page.wait_for_function('() => !mentor.busy && !chefVoiceRuntime.speaking')
            saved = recipe.model_dump()
            saved['id'] = 'personal_eggplant_acceptance'
            saved['steps'][0]['text'] = 'הכן את הקערה למתכון האישי השמור.'
            page.evaluate("""recipe=>{
              localStorage.setItem('chef-personal-recipes-v1',JSON.stringify({
                items:[{recipe_id:recipe.id,original:recipe,versions:[]}],
                defaults:[{normalized:recipe.title,recipe_id:recipe.id}]}));
              localStorage.removeItem('chef-coach-guest-v1');
            }""", saved)
            page.reload()
            page.wait_for_function('() => typeof chefVoiceCommand === "function" && !mentor.state')
            page.evaluate("chefVoiceCommand('אני רוצה להכין חצילים בטחינה')")
            assert page.evaluate('mentor.state.recipe_snapshot.id') == saved['id']
            assert page.evaluate('mentor.state.custom_steps[0].instruction') == saved['steps'][0]['text']
        case('home_voice_prefers_personal_default', 'UI/disposable guest library', saved_home_voice)
        context.tracing.stop(path=str(output / 'browser-trace.zip'))
        browser.close()
    engine.dispose()
    for name, reason in [('controlled_audio_stt', 'No offline audio-to-text recognizer configured; browser STT provider not exercised.'),
                         ('physical_microphone', 'Headless browser with synthetic recognition; no human microphone capture.'),
                         ('hebrew_voice_quality', 'No human listening or agreed intelligibility metric.'),
                         ('proactive_workflow_optimization', 'No source-backed parallel tahini-preparation suggestion implemented for this fixture.')]:
        results.append({'case': name, 'status': 'SKIP', 'reason': reason})
    report = {'fixture': fixture, 'cases': results, 'page_errors': errors, 'requests': requests,
              'scope': 'Isolated in-memory app, no production writes/model requests/deployment'}
    (output / 'acceptance.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'results': {status: sum(r['status'] == status for r in results) for status in ('PASS', 'FAIL', 'SKIP')},
                      'report': str(output / 'acceptance.json')}, ensure_ascii=True))
    return int(any(result['status'] == 'FAIL' for result in results) or bool(errors))


def assert_width(page):
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')


if __name__ == '__main__':
    raise SystemExit(main())
