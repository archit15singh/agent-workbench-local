"""Run fixed direct prompts against a native MLX checkpoint or a local GGUF server."""

import argparse
import json
from pathlib import Path
import time

from benchmarks.benchmark import CASES, check_draft
from trial_common import request

SANITY_PROMPT = "Write exactly HELLO with no punctuation or Markdown."


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("format", choices=("mlx", "gguf"))
    parser.add_argument("source", type=Path, help="source tokenizer directory")
    parser.add_argument("result", type=Path)
    parser.add_argument("--weights", type=Path, help="MLX checkpoint directory")
    parser.add_argument("--url", default="http://127.0.0.1:11521", help="llama.cpp URL")
    args = parser.parse_args()

    if args.format == "mlx":
        from mlx_lm import load, stream_generate
        from mlx_lm.sample_utils import make_sampler

        model, tokenizer = load(str(args.weights or args.source), tokenizer_config={"trust_remote_code": False})
        sampler = make_sampler(temp=0.0)

        def generate(prompt):
            chunks = list(stream_generate(model, tokenizer, prompt=prompt, max_tokens=256, sampler=sampler))
            final = chunks[-1]
            return "".join(chunk.text for chunk in chunks), final.generation_tokens
    else:
        from transformers import AutoTokenizer

        tokenizer = AutoTokenizer.from_pretrained(str(args.source), local_files_only=True, trust_remote_code=False)

        def generate(prompt):
            reply = request(args.url, "/completion", {
                "prompt": prompt, "n_predict": 256, "temperature": 0, "seed": 42,
                "stop": ["<|im_end|>", "<|im_start|>"], "cache_prompt": False,
            })
            return reply["content"], reply["timings"]["predicted_n"]

    def run(case, brief, grade):
        prompt = tokenizer.apply_chat_template(
            [{"role": "user", "content": brief}], tokenize=False,
            add_generation_prompt=True, enable_thinking=False,
        )
        started = time.perf_counter()
        text, tokens = generate(prompt)
        answer = text.strip()
        return {"case": case, "strict_pass": grade(answer), "seconds": round(time.perf_counter() - started, 3),
                "tokens": tokens, "answer": answer}

    sanity = run("sanity", SANITY_PROMPT, lambda answer: answer == "HELLO")
    rows = [run(case["name"], case["task"], lambda answer: check_draft(case, answer)) for case in CASES]
    result = {"format": args.format, "sanity": sanity, "strict_pass": sum(r["strict_pass"] for r in rows),
              "cases": rows}
    args.result.parent.mkdir(parents=True, exist_ok=True)
    args.result.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps({"format": args.format, "sanity": sanity, "strict_pass": result["strict_pass"],
                      "case_count": len(rows)}))


if __name__ == "__main__":
    main()
