# Server maintenance — 2026-12-18

## Shared T4 inference

The installed llama.cpp server selected four parallel slots automatically.
The main model is Qwen2.5-14B-Instruct-Q4_K_M; LAYA also uses the Tesla T4.
The override fixes llama.cpp to one slot and caps its host prompt cache at
1024 MiB. The existing 8192-token context, model and GPU layers are unchanged.
Requests are serialized; this favors predictable resource use over concurrency.

Ollama is an auxiliary CPU service: the override selects the runc runtime,
hides CUDA devices and limits it to one loaded model, one parallel request,
4 GiB RAM and two CPU cores. Large models may exceed this memory limit;
use the main llama.cpp endpoint for the 14B model.

Validate and apply from the project directory:

```sh
docker compose config --quiet
docker compose up -d --no-deps --no-build --pull never llm ollama
```

When using explicit Compose files, include both:

```sh
docker compose -f docker-compose.yml -f docker-compose.override.yml config --quiet
```

Passing only `-f docker-compose.yml` bypasses the override.

### Verification

Check the main endpoint from the API container:

```sh
docker exec quantlab_api python -c 'import urllib.request; print(urllib.request.urlopen("http://llm:8080/health", timeout=10).read().decode())'
docker exec quantlab_api python -c 'import json,urllib.request; print(json.load(urllib.request.urlopen("http://llm:8080/props", timeout=10))["total_slots"])'
docker exec quantlab_ollama ollama ps
nvidia-smi
```

### Rollback

Recreate just these services with the base configuration:

```sh
docker compose -f docker-compose.yml up -d --no-deps --no-build --pull never llm ollama
```

This bypasses the override for that invocation. Revert the override commit
to make rollback persistent. Model files and database volumes are unaffected.

## UPS

The owner confirmed the UPS is not administrable. NUT was already configured
with MODE=none and no UPS definition, but nut-server and nut-monitor were
enabled and failed repeatedly. Both services were disabled and their failed
state cleared. Packages and configuration were retained.

Only if a supported, configured UPS is installed later:

```sh
sudo systemctl enable --now nut-server.service nut-monitor.service
```

## Remaining observations

- The hp DVD-RAM GHB0N on ata1.01 repeatedly renegotiates its SATA link.
  Inspect its cable, power and drive during planned hardware maintenance.
  No SATA controller reset or device removal was attempted.
- Only the 512 GB NVMe is visible; the additional 1 TB SSD is still absent.
- Bitcoin was processing new blocks and using several CPU cores.
  It was left running.
- Jupyter GPU and market GPU remain available; this change does not implement
  mutual exclusion between training and inference.
- Existing uncommitted application changes were preserved and excluded
  from this maintenance commit.

## Validation after deployment

- Compose configuration validation passed.
- Both inference containers were recreated without rebuilding or pulling images.
- llama.cpp /health returned status=ok and /props reported total_slots=1.
- Startup logs confirmed a 1024 MiB prompt cache.
- A synthetic chat request returned OK in 1.76 s (baseline: 1.75 s).
  These single requests are smoke checks, not a performance benchmark.
- Total measured GPU memory remained 9795 MiB; no VRAM reduction is claimed.
- Ollama runtime was runc with a 4294967296-byte memory limit and two CPU cores.
- The public site returned HTTP 200.
- systemctl --failed reported zero failed units.
- LAYA remained healthy. Its installed API identifies itself as laya-serve,
  with /v1/systemone and /v1/systemone/batch decision endpoints, rather than
  an OpenAI-compatible chat endpoint. It was not reconfigured.
