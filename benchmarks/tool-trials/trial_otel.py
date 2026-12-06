from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

exporter = InMemorySpanExporter()
provider = TracerProvider()
provider.add_span_processor(SimpleSpanProcessor(exporter))
trace = provider.get_tracer("workbench.trial")
with trace.start_as_current_span("job"):
    with trace.start_as_current_span("developer") as span:
        span.set_attribute("workbench.model", "qwen3:4b-instruct")
    with trace.start_as_current_span("tester") as span:
        span.set_attribute("workbench.passed", True)
spans = exporter.get_finished_spans()
assert [span.name for span in spans] == ["developer", "tester", "job"]
assert all(span.parent.span_id == spans[-1].get_span_context().span_id for span in spans[:2])
assert spans[1].attributes["workbench.passed"] is True
print("OpenTelemetry captured and exported three linked spans locally")
