import io
import wave

from app.local_speech import spoken_numbers


def wav_bytes():
    result = io.BytesIO()
    with wave.open(result, 'wb') as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(22050)
        wav.writeframes(bytes(4410))
    return result.getvalue()


def test_numbers_preserve_temperature_signs_and_decimal_ranges():
    assert spoken_numbers('74') == 'שבעים וארבע'
    assert spoken_numbers('-18') == 'מינוס שמונה עשרה'
    assert spoken_numbers('0.5') == 'אפס נקודה חמש'
    assert spoken_numbers('1.5-2.5') == 'אחת נקודה חמש עד שתיים נקודה חמש'


def test_local_audio_cache_validation_and_limits(env, monkeypatch):
    calls, payload = [], wav_bytes()
    monkeypatch.setattr('app.local_speech.LocalSpeech.available', lambda self: True)
    monkeypatch.setattr('app.local_speech.LocalSpeech.create', lambda self, text: calls.append(text) or payload)
    client = env['client']
    assert client.get('/v1/speech/options').json()['provider'] == 'local'
    for _ in range(2):
        response = client.post('/v1/speech', json={'text': 'ערבב בעדינות.'})
        assert response.status_code == 200
        assert response.headers['content-type'] == 'audio/wav'
        assert response.content == payload
    assert calls == ['ערבב בעדינות.']
    assert client.post('/v1/speech', json={'text': 'x' * 1001}).status_code == 422
    assert client.post('/v1/speech', json={'text': '   '}).status_code == 422
    env['app'].state.settings.model_user_calls_per_minute = 2
    assert client.post('/v1/speech', json={'text': 'ערבב בעדינות.'}).status_code == 429


def test_local_generation_failure_is_explicit(env, monkeypatch):
    monkeypatch.setattr('app.local_speech.LocalSpeech.available', lambda self: True)
    def fail(self, text):
        raise RuntimeError('Internal model error')
    monkeypatch.setattr('app.local_speech.LocalSpeech.create', fail)
    response = env['client'].post('/v1/speech', json={'text': 'בדיקה'})
    assert response.status_code == 503
    assert response.json()['code'] == 'SPEECH_UNAVAILABLE'
    assert 'Internal model error' not in response.text
