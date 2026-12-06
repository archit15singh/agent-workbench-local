"""Export an unquantized Qwen3 snapshot to native affine 4-bit MLX weights."""

import argparse
import importlib.metadata
import json
from pathlib import Path
import resource
import subprocess
import time


def weight_bytes(folder):
    return sum(file.stat().st_size for file in folder.glob("*.safetensors"))


def pressure_level():
    return int(subprocess.check_output(
        ["/usr/sbin/sysctl", "-n", "kern.memorystatus_vm_pressure_level"], text=True,
    ).strip())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="local unquantized Qwen3 snapshot")
    parser.add_argument("output", type=Path, help="new output directory")
    parser.add_argument("result", type=Path, help="quantization measurement JSON")
    args = parser.parse_args()
    source_config = json.loads((args.source / "config.json").read_text())
    if source_config.get("quantization") or source_config.get("quantization_config"):
        parser.error("source weights must be unquantized")
    if not weight_bytes(args.source) or args.output.exists():
        parser.error("source weights must be present and output must be a new directory")

    import mlx.core as mx
    import unsloth
    from unsloth import FastLanguageModel

    if not unsloth._IS_MLX:
        raise RuntimeError("This trial requires Unsloth's Apple Silicon MLX backend")
    before = pressure_level()
    start = time.perf_counter()
    model, tokenizer = FastLanguageModel.from_pretrained(
        model_name=str(args.source.resolve()), load_in_4bit=False,
        trust_remote_code=False, max_seq_length=512,
    )
    loaded = time.perf_counter()
    model.save_pretrained_merged(str(args.output.resolve()), tokenizer, save_method="merged_4bit")
    finished = time.perf_counter()
    saved_config = json.loads((args.output / "config.json").read_text())
    quantization = saved_config.get("quantization") or saved_config["quantization_config"]
    assert quantization["bits"] == 4 and weight_bytes(args.output) < weight_bytes(args.source)

    result = {
        "versions": {pkg: importlib.metadata.version(pkg) for pkg in ("unsloth", "unsloth-zoo", "mlx", "mlx-lm")},
        "backend": "MLX", "source_weight_bytes": weight_bytes(args.source),
        "output_weight_bytes": weight_bytes(args.output), "quantization": quantization,
        "load_seconds": round(loaded - start, 3), "save_seconds": round(finished - loaded, 3),
        "mlx_peak_bytes": mx.get_peak_memory(),
        "process_peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "macos_pressure_level_before": before, "macos_pressure_level_after": pressure_level(),
    }
    args.result.parent.mkdir(parents=True, exist_ok=True)
    args.result.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
