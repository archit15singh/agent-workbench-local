import json
import os
from pathlib import Path
from urllib.request import Request, urlopen

MODEL = "qwen3:4b-instruct"
OLLAMA_URL = "http://127.0.0.1:11518"
TRIAL_DIR = Path(os.environ.get("WORKBENCH_TRIAL_DIR", ".workbench/tool-trials")).resolve()

def request(url, path, body=None):
    data = None if body is None else json.dumps(body, ensure_ascii=False).encode()
    with urlopen(Request(url + path, data, {"Content-Type": "application/json"}), timeout=90) as resp:
        return json.load(resp)

def local_chat(prompt, options=None):
    response = request(OLLAMA_URL, "/api/chat", {
        "model": MODEL, "stream": False, "messages": [{"role": "user", "content": prompt}],
        "options": {"num_ctx": 4096, "num_predict": 256, "temperature": 0, **(options or {})},
    })
    return response["message"]["content"]
