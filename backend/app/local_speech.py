"""CPU Hebrew speech. Model paths are explicit; no network or paid API at runtime."""
import io
import re
import wave
from collections import OrderedDict
from pathlib import Path
from threading import Lock

from fastapi import Request, Response
from pydantic import Field

from app.knowledge import DomainError
from app.provider import ProviderMonitor
from app.schemas import StrictModel

MODEL_ROOT = Path(__file__).resolve().parents[2] / '.runtime' / 'local-speech'


class SpeechRequest(StrictModel):
    text: str = Field(min_length=1, max_length=1000)


def spoken_numbers(text):
    from num2words import num2words
    text = re.sub(r'(?<![\d.-])(\d+(?:\.\d+)?)\s*[–-]\s*(\d+(?:\.\d+)?)(?![\d.])', r'\1 עד \2', text)
    return re.sub(r'-?\d+(?:\.\d+)?', lambda match: num2words(match[0], lang='he'), text)


class LocalSpeech:
    def __init__(self, root=MODEL_ROOT):
        self.root, self.voice, self.g2p = root, None, None

    def available(self):
        return all((self.root / name).is_file() for name in
                   ('he_IL-noa-medium.onnx', 'he_IL-noa-medium.onnx.json', 'model.onnx'))

    def create(self, text):
        import numpy as np
        import onnxruntime as ort
        from piper import PiperVoice, SynthesisConfig
        from renikud_onnx import G2P

        ort.disable_telemetry_events()
        if self.voice is None:
            self.voice = PiperVoice.load(self.root / 'he_IL-noa-medium.onnx')
            self.g2p = G2P(self.root / 'model.onnx')
        chunks, samples = [], 0
        # Short chunks keep the pronunciation model within its context window.
        for sentence in re.split(r'(?<=[.!?])\s+', spoken_numbers(text)):
            words, parts, part = sentence.split(), [], ''
            for word in words:
                if len(part) + len(word) > 200:
                    parts.append(part)
                    part = ''
                part = (part + ' ' + word).strip()
            if part:
                parts.append(part)
            for part in parts:
                phonemes = list(self.g2p.phonemize(part))
                ids = self.voice.phonemes_to_ids(phonemes)
                audio = self.voice.phoneme_ids_to_audio(ids, SynthesisConfig(speaker_id=0))
                peak = float(np.max(np.abs(audio)))
                if peak > 0:
                    audio = audio / max(1.0, peak)
                pcm = (np.clip(audio, -1, 1) * 32767).astype('<i2').tobytes()
                samples += len(pcm) // 2
                if samples > self.voice.config.sample_rate * 90:
                    raise ValueError('Speech duration limit')
                chunks.extend((pcm, bytes(int(self.voice.config.sample_rate * 0.15) * 2)))
        if not chunks:
            raise ValueError('Empty speech')
        output = io.BytesIO()
        with wave.open(output, 'wb') as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(self.voice.config.sample_rate)
            wav.writeframes(b''.join(chunks))
        return output.getvalue()


def install_local_speech(app, settings):
    engine, lock, cache = LocalSpeech(), Lock(), OrderedDict()
    monitor = ProviderMonitor(settings)

    @app.get('/v1/speech/options')
    def options():
        return {'provider': settings.speech_provider, 'available': engine.available(),
                'voice': 'noa', 'name': 'Noa — Piper מקומי', 'max_characters': 1000}

    @app.post('/v1/speech')
    def speech(body: SpeechRequest, request: Request):
        if settings.speech_provider != 'local' or not engine.available():
            raise DomainError('SPEECH_UNAVAILABLE', 'מנוע ההקראה המקומי אינו זמין כרגע.', 503)
        text = body.text.strip()
        if not text:
            raise DomainError('INVALID_REQUEST', 'אין טקסט להקראה.', 422)
        if not monitor.reserve(request.client.host if request.client else 'guest'):
            raise DomainError('RATE_LIMITED', 'המתן מעט לפני ההקראה הבאה.', 429)
        if not lock.acquire(blocking=False):
            raise DomainError('RATE_LIMITED', 'מנוע ההקראה עסוק. נסה שוב בעוד רגע.', 429)
        try:
            if text in cache:
                cache.move_to_end(text)
                return Response(cache[text], media_type='audio/wav')
            data = engine.create(text)
            cache[text] = data
            while len(cache) > 16 or sum(map(len, cache.values())) > 16 * 1024 * 1024:
                cache.popitem(last=False)
            return Response(data, media_type='audio/wav')
        except (ImportError, ValueError, RuntimeError, OSError):
            raise DomainError('SPEECH_UNAVAILABLE', 'יצירת הקול המקומי נכשלה. נסה להקריא שוב.', 503) from None
        finally:
            lock.release()
