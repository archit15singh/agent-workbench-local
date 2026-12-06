"""Check whether a previously measured oMLX prefix survived a server restart."""

import json
import time

from trial_common import TRIAL_DIR, request

URL = "http://127.0.0.1:11520"
prefix = "\n".join(f"Reference entry {n}: The inventory note identifies one historical warehouse shipment."
                   for n in range(96))
model = request(URL, "/v1/models")["data"][0]["id"]
started = time.monotonic()
reply = request(URL, "/v1/chat/completions", {
    "model": model,
    "messages": [{"role": "system", "content": prefix},
                 {"role": "user", "content": "Output exactly REF-523."}],
    "temperature": 0, "max_tokens": 32,
})
actual = reply["choices"][0]["message"]["content"].strip()
result = {"seconds": round(time.monotonic() - started, 3), "usage": reply["usage"], "pass": actual == "REF-523"}
assert result["pass"], actual
(TRIAL_DIR / "omlx-prefix-restart.json").write_text(json.dumps(result, indent=2) + "\n")
print(json.dumps(result))
