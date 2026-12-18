"""Run inside the API container on the Compose network. Uses synthetic inputs."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
import time
import requests

def batch(models):
    ready = Barrier(len(models))
    def ask(pair):
        index, model = pair
        ready.wait(timeout=15)
        start = time.monotonic()
        response = requests.post(
            "http://ollama:11434/api/chat",
            json=dict(model=model, think=False, stream=False,
                      messages=[dict(role="user", content=f"Responde solo con el número {index+41}.")],
                      options=dict(num_ctx=4096, num_thread=3, num_predict=12, temperature=0)),
            timeout=240,
        )
        response.raise_for_status()
        data = response.json()
        assert data["done"] and data["message"]["content"].strip(), data.get("error")
        print(model, index, response.status_code, repr(data["message"]["content"][:32]),
              round(time.monotonic()-start, 2), "s", flush=True)
    with ThreadPoolExecutor(max_workers=len(models)) as pool:
        list(pool.map(ask, enumerate(models)))

if __name__ == "__main__":
    models = ["qwen3:1.7b", "qwen3:8b"]
    for model in models:
        batch([model])
    batch(models * 2)
