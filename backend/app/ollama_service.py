"""Start the installed loopback Ollama service on actual site use; never download models."""
import os
import shutil
import subprocess
import threading
import time
from http.client import HTTPConnection, HTTPException
from pathlib import Path

_lock = threading.Lock()
_process = None


def available():
    connection = HTTPConnection('127.0.0.1', 11434, timeout=0.5)
    try:
        connection.request('GET', '/api/tags')
        response = connection.getresponse()
        response.read(65536)
        return response.status == 200
    except (OSError, HTTPException):
        return False
    finally:
        connection.close()


def ensure_running():
    global _process
    if available():
        return True
    with _lock:
        if available():
            return True
        executable = shutil.which('ollama')
        if not executable and os.name == 'nt':
            candidate = Path(os.environ.get('LOCALAPPDATA', '')) / 'Programs/Ollama/ollama.exe'
            if candidate.is_file():
                executable = str(candidate)
        if not executable:
            return False
        try:
            if _process is None or _process.poll() is not None:
                environment = dict(os.environ, OLLAMA_HOST='127.0.0.1:11434')
                # Keep models tied to the configured server user's directory,
                # including when the launcher runs with a restricted token.
                environment.setdefault('OLLAMA_MODELS', str(Path.home() / '.ollama/models'))
                _process = subprocess.Popen(
                    [executable, 'serve'], env=environment,
                    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                    creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0),
                )
            deadline = time.monotonic() + 8
            while time.monotonic() < deadline:
                if available():
                    return True
                time.sleep(0.2)
        except OSError:
            return False
    return False
