#!/bin/sh
set -eu
docker exec quantlab_ollama nvidia-smi --query-gpu=name --format=csv,noheader >/dev/null
check_and_load() {
    io_pressure=$(awk '$1=="full" {split($2,a,"="); print a[2]}' /proc/pressure/io)
    docker exec -e QL_HOST_IO_FULL="$io_pressure" -i quantlab_api python - <<'PY'
import requests
import os
import sys
import time
base = 'http://ollama:11434'
r = requests.get('http://llm:8080/health', timeout=10)
r.raise_for_status()
def current():
    r = requests.get(base + '/api/ps', timeout=10)
    r.raise_for_status()
    return next((m for m in r.json().get('models', []) if m.get('name') == 'qwen3:8b'), None)
for attempt in range(15):
    try:
        m = current()
        break
    except requests.RequestException:
        if attempt == 14:
            raise
        time.sleep(2)
if (m is None or not m.get('size_vram', 0)) and float(os.environ['QL_HOST_IO_FULL']) > 30:
    print('Storage pressure too high; defer GPU preload to next timer run', flush=True)
    sys.exit(75)
if m is None:
    r = requests.post(base + '/api/chat', json={
        'model': 'qwen3:8b', 'stream': False, 'keep_alive': -1,
        'options': {'num_ctx': 4096, 'num_thread': 3}
    }, timeout=240)
    r.raise_for_status()
    m = current()
if not m:
    raise SystemExit('Qwen3 8B missing after preload')
if not m.get('size_vram', 0):
    print('Qwen3 8B loaded on CPU; CUDA discovery recovery required', flush=True)
    sys.exit(42)
if m.get('size_vram', 0) < m.get('size', 0):
    raise SystemExit('Qwen3 8B is partially offloaded; check shared VRAM capacity')
print('Qwen3 8B verified: fully resident on GPU')
PY
}
status=0
check_and_load || status=$?
[ "$status" -ne 75 ] || exit 0
[ "$status" -eq 42 ] || exit "$status"
# One recovery per boot only: never loop restarts or evict partially GPU models.
state_dir="$HOME/.cache/quantlab-qwen8"
mkdir -p "$state_dir"
boot_id=$(cat /proc/sys/kernel/random/boot_id)
marker="$state_dir/recovered-$boot_id"
if [ -e "$marker" ]; then
    echo 'CUDA recovery already attempted this boot; manual inspection required' >&2
    exit 1
fi
(umask 077; set -C; : > "$marker")
docker restart quantlab_ollama
check_and_load
