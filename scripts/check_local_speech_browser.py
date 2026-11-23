"""Real local model -> WAV -> browser audio, without a paid speech provider."""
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
    settings = Settings(_env_file=None, database_url='sqlite+pysqlite:///:memory:', sync_enabled=False)
    engine = make_engine(settings.database_url)
    Base.metadata.create_all(engine)
    errors, calls = [], []
    with TestClient(create_app(settings, engine)) as client, sync_playwright() as p:
        browser = p.chromium.launch(channel='msedge', headless=True)
        page = browser.new_page(viewport={'width': 1440, 'height': 1000}, service_workers='block')
        page.set_default_timeout(90000)
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.add_init_script("""
          window.localAudioStarts=0;window.browserSpeechCalls=0;
          const play=HTMLMediaElement.prototype.play;
          HTMLMediaElement.prototype.play=function(){
            this.addEventListener('playing',()=>window.localAudioStarts++,{once:true});
            return play.call(this);
          };
          speechSynthesis.speak=()=>{window.browserSpeechCalls++;throw Error('Unexpected browser voice');};
        """)

        def serve(route):
            request = route.request
            if urlsplit(request.url).netloc != '127.0.0.1:8800':
                route.abort()
                return
            if request.url.endswith('/v1/speech'):
                calls.append(request.post_data)
            response = client.request(request.method, urlsplit(request.url).path,
                                      content=request.post_data, headers={'Content-Type': 'application/json'})
            route.fulfill(status=response.status_code, body=response.content,
                          headers={key: value for key, value in response.headers.items()
                                   if key not in ('content-length', 'transfer-encoding')})

        page.route('http://127.0.0.1:8800/**', serve)
        page.goto('http://127.0.0.1:8800/')
        page.evaluate("show('cook')")
        page.locator('#voice-command-settings-toggle').click()
        expect(page.locator('#voice-synthesis-engine')).to_have_value('local')
        expect(page.locator('#voice-synthesis-info')).to_contain_text('ללא חיוב')
        page.locator('#voice-synthesis-sample').click()
        page.wait_for_function('() => window.localAudioStarts > 0', timeout=90000)
        assert page.evaluate('window.browserSpeechCalls') == 0
        assert len(calls) == 1
        assert page.evaluate('mentor.state') is None
        page.locator('#voice-command-stop').click()
        assert not page.evaluate('window.chefVoiceRuntime.speaking')
        assert not errors, errors
        browser.close()
    engine.dispose()
    print('Passed: real local Hebrew model, browser WAV playback, no browser voice, sample leaves cooking state unchanged, stop')


if __name__ == '__main__':
    main()
