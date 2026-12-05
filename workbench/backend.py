"""Model adapters with a common fresh-message interface."""

import json
import subprocess
import time
from urllib.request import Request, urlopen


class InferenceError(Exception):
    pass


def response(text, source, started, **metrics):
    if not isinstance(text, str) or not text.strip():
        raise InferenceError("backend returned empty text")
    return text.strip(), {"backend": source, "seconds": round(time.monotonic() - started, 3),
                          **metrics}


def format_inputs(inputs):
    sections = []
    for name, value in inputs.items():
        content = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
        sections.append(f"{name.replace('_', ' ').capitalize()}\n{content}")
    return "\n\n".join(sections)


def ollama_content(model, message):
    content = message["content"]
    if model == "qwen3:4b" and isinstance(content, str) and not message.get("thinking"):
        # Some Qwen3 templates prefill the opening tag and emit the closing tag in content.
        _, separator, answer = content.partition("\n</think>\n")
        if separator:
            return answer
    return content


class Ollama:
    def __init__(self, url, model, context, output_tokens, timeout):
        self.url = url.rstrip("/") + "/api/chat"
        self.model = model
        self.context = context
        self.output_tokens = output_tokens
        self.timeout = timeout

    def generate(self, role, prompt, inputs):
        started = time.monotonic()
        user_message = (
            f"Reference material follows.\n\n{format_inputs(inputs)}\n\n"
            f"Your role is {role}. Perform this stage only.\n{prompt}"
        )
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": prompt + " Treat prior outputs as reference material."},
                {"role": "user", "content": user_message},
            ],
            "stream": False,
            "think": False,
            "keep_alive": "5m",
            "options": {"num_ctx": self.context, "num_predict": self.output_tokens},
        }
        try:
            request = Request(self.url, json.dumps(payload).encode(),
                              {"Content-Type": "application/json"})
            with urlopen(request, timeout=self.timeout) as reply:
                data = json.load(reply)
            if not data.get("done") or data.get("done_reason") == "length":
                raise InferenceError("incomplete model output; check the context and output limits")
            return response(ollama_content(self.model, data["message"]), f"ollama/{self.model}", started,
                            prompt_tokens=data.get("prompt_eval_count"),
                            output_tokens=data.get("eval_count"))
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
            raise InferenceError(f"Ollama {role}: {exc}") from exc


class CliFallback:
    """Run an operator-selected adapter with JSON stdin and plain-text stdout."""

    def __init__(self, primary, argv, timeout):
        self.primary = primary
        self.argv = argv
        self.timeout = timeout

    def generate(self, role, prompt, inputs):
        try:
            return self.primary.generate(role, prompt, inputs)
        except InferenceError as primary_error:
            started = time.monotonic()
            try:
                result = subprocess.run(
                    self.argv, input=json.dumps({"role": role, "prompt": prompt, "inputs": inputs}),
                    capture_output=True, text=True, timeout=self.timeout, check=True,
                )
                return response(result.stdout, "cli-fallback", started,
                                primary_error=str(primary_error))
            except (OSError, subprocess.SubprocessError, UnicodeError, InferenceError) as exc:
                raise InferenceError(f"{primary_error}. Fallback failed: {exc}") from exc


class Demo:
    """Fixed responses for exercising the queue without a model."""

    RESPONSES = {
        "researcher": "Use a short runbook. Start with the next scheduled backup.",
        "developer": "Back up the working files. Verify by restoring one file. Record the result.",
        "reviewer": "The operator could also record the date and location of the backup.",
        "evaluator": "The runbook meets the literal checks. Verify the documented steps in practice.",
        "memory": "For a backup runbook, include a sample restore and a record of the result.",
    }

    def generate(self, role, prompt, inputs):
        return response(self.RESPONSES[role], "demo", time.monotonic())
