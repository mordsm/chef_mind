from types import SimpleNamespace

from app import ollama_service


def test_reuses_running_service(monkeypatch):
    monkeypatch.setattr(ollama_service, 'available', lambda: True)
    monkeypatch.setattr(ollama_service.subprocess, 'Popen', lambda *a, **k: (_ for _ in ()).throw(AssertionError('duplicate process')))
    assert ollama_service.ensure_running()


def test_starts_loopback_without_downloading(monkeypatch):
    states = iter([False, False, True])
    monkeypatch.setattr(ollama_service, 'available', lambda: next(states))
    monkeypatch.setattr(ollama_service, '_process', None)
    monkeypatch.setattr(ollama_service.shutil, 'which', lambda name: 'ollama.exe')
    calls = []
    monkeypatch.setattr(ollama_service.subprocess, 'Popen', lambda *a, **k: calls.append((a, k)) or SimpleNamespace(poll=lambda: None))
    assert ollama_service.ensure_running()
    assert calls[0][0][0] == ['ollama.exe', 'serve']
    assert calls[0][1]['env']['OLLAMA_HOST'] == '127.0.0.1:11434'


def test_missing_executable_reports_unavailable(monkeypatch):
    monkeypatch.setattr(ollama_service, 'available', lambda: False)
    monkeypatch.setattr(ollama_service.shutil, 'which', lambda name: None)
    monkeypatch.setattr(ollama_service.Path, 'is_file', lambda path: False)
    assert not ollama_service.ensure_running()
