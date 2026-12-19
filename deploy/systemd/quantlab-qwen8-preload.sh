#!/bin/sh
set -eu
# Recover the preferred runner after reboot/recreation; never restart services.
exec docker exec -i quantlab_api python - <<'PY'
import requests
r = requests.get('http://llm:8080/health', timeout=5)
r.raise_for_status()
r = requests.get('http://ollama:11434/api/ps', timeout=5)
r.raise_for_status()
models = r.json().get('models', [])
if not any(m.get('name') == 'qwen3:8b' for m in models):
    r = requests.post('http://ollama:11434/api/chat', json={
        'model': 'qwen3:8b', 'stream': False, 'keep_alive': -1,
        'options': {'num_ctx': 4096, 'num_thread': 3}
    }, timeout=240)
    r.raise_for_status()
    print('Qwen3 8B preloaded')
PY
