"""Native executable probes for local inference and trace readback."""
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import time
from urllib.error import HTTPError, URLError
from urllib.request import urlopen


def mistralrs_probe(_):
    binary = os.environ["WORKBENCH_MISTRALRS"]
    version = subprocess.check_output([binary, "--version"], text=True).strip()
    args = [binary, "run", "--token-source", "none", "-f", os.environ["WORKBENCH_GGUF"],
            "--reasoning-effort", "off", "-i", "Write exactly HELLO with no punctuation or Markdown."]
    result = subprocess.run(args, check=True, capture_output=True, text=True, timeout=60)
    assert result.stdout.splitlines()[0].strip() == "HELLO"
    return {"version": version, "mode": "one-shot GGUF", "answer": "HELLO"}


def loopback_ports(count):
    sockets = [socket.socket() for _ in range(count)]
    try:
        for handle in sockets:
            handle.bind(("127.0.0.1", 0))
        return [handle.getsockname()[1] for handle in sockets]
    finally:
        for handle in sockets:
            handle.close()


def wait_for_json(url, server, *, optional_404=False):
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        if server.poll() is not None:
            raise RuntimeError(f"Jaeger exited with code {server.returncode}")
        try:
            with urlopen(url, timeout=1) as response:
                return json.load(response)
        except HTTPError as error:
            if not optional_404 or error.code != 404:
                raise
        except URLError:
            pass
        time.sleep(0.2)
    raise TimeoutError("Jaeger did not return the expected readback")


def jaeger_probe(folder):
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import SimpleSpanProcessor

    query_port, otlp_port, grpc_port = loopback_ports(3)
    config_file = folder / "jaeger.yaml"
    config_file.write_text(f"""service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      exporters: [jaeger_storage_exporter]
  telemetry:
    metrics:
      level: none
extensions:
  jaeger_query:
    http:
      endpoint: 127.0.0.1:{query_port}
    grpc:
      endpoint: 127.0.0.1:{grpc_port}
    storage:
      traces: synthetic
  jaeger_storage:
    backends:
      synthetic:
        memory:
          max_traces: 100
receivers:
  otlp:
    protocols:
      http:
        endpoint: 127.0.0.1:{otlp_port}
exporters:
  jaeger_storage_exporter:
    trace_storage: synthetic
""")
    binary = os.environ["WORKBENCH_JAEGER"]
    version = subprocess.check_output([binary, "--version"], text=True).strip()
    with (folder / "jaeger.log").open("w+") as logs:
        server = subprocess.Popen([binary, "--config", config_file], stdout=logs, stderr=subprocess.STDOUT)
        try:
            query = f"http://127.0.0.1:{query_port}/api"
            deadline = time.monotonic() + 10
            while True:
                if server.poll() is not None or time.monotonic() >= deadline:
                    raise RuntimeError("Jaeger OTLP receiver did not start")
                try:
                    with socket.create_connection(("127.0.0.1", otlp_port), timeout=0.5):
                        break
                except OSError:
                    time.sleep(0.2)
            provider = TracerProvider(resource=Resource.create({"service.name": "workbench-fixture"}))
            exporter = OTLPSpanExporter(endpoint=f"http://127.0.0.1:{otlp_port}/v1/traces", timeout=3)
            provider.add_span_processor(SimpleSpanProcessor(exporter))
            tracer = provider.get_tracer("taxonomy")
            with tracer.start_as_current_span("job") as root:
                trace_id = f"{root.get_span_context().trace_id:032x}"
                with tracer.start_as_current_span("developer"):
                    pass
            provider.shutdown()
            reply = wait_for_json(query + "/traces/" + trace_id, server, optional_404=True)
            spans = {item["operationName"]: item for item in reply["data"][0]["spans"]}
            assert set(spans) == {"job", "developer"}
            assert any(ref["spanID"] == spans["job"]["spanID"] for ref in spans["developer"]["references"])
        except (RuntimeError, TimeoutError, URLError):
            logs.seek(0)
            print(logs.read())
            raise
        finally:
            server.terminate()
            try:
                server.wait(timeout=5)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait()
    match = re.search(r"\b\d+\.\d+\.\d+\b", version)
    return {"version": match.group() if match else version, "transport": "OTLP HTTP",
            "readback": ["job", "developer"], "parent_link": True}


def corpus_command(tool, folder):
    corpus = folder / "sample.txt"
    corpus.write_text((
        "The warehouse closes at six. The backup checklist includes a sample restore. "
        "The invoice uses whole cents and includes a delivery fee.\n"
    ) * 20)
    binary = Path(os.environ["WORKBENCH_LLAMA_BENCH"]).with_name(tool)
    return [binary, "-m", os.environ["WORKBENCH_GGUF"], "-f", corpus, "-c", "128", "--chunks", "1"]


def imatrix_probe(folder):
    from gguf import GGUFReader

    target = folder / "synthetic-imatrix.gguf"
    args = corpus_command("llama-imatrix", folder) + ["-o", target]
    subprocess.run(args, check=True, capture_output=True, timeout=45)
    reader = GGUFReader(target)
    assert reader.tensors
    return {"chunks": 1, "tensor_count": len(reader.tensors), "bytes": target.stat().st_size,
            "input": "synthetic calibration text"}


def perplexity_probe(folder):
    result = subprocess.run(corpus_command("llama-perplexity", folder), check=True,
                            capture_output=True, text=True, timeout=45)
    found = re.search(r"Final estimate: PPL =\s*([\d.]+)", result.stdout + result.stderr)
    assert found and float(found[1]) > 0, "No positive final perplexity estimate"
    return {"chunks": 1, "perplexity": float(found[1]), "input": "synthetic smoke text"}


PROBES = {"mistralrs": mistralrs_probe, "jaeger": jaeger_probe,
          "llama-imatrix": imatrix_probe, "llama-perplexity": perplexity_probe}
