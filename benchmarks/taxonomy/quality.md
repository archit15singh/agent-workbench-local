# Retrieval, evaluation, telemetry, and reproducibility

Each leaf gives an acceptance check. **Prior trial** links to existing Workbench evidence. **Candidate** means upstream research plus a specified local test. The taxonomy index links to this round's execution receipts.

## Retrieval and memory

### Text preparation

| Tool | Role and acceptance check |
| --- | --- |
| Hugging Face Tokenizers | **Fresh probe.** [`tokenizers` receipt](trials.md#tokenizers). Further exercise. Split fixture notes containing Unicode and exact identifiers with a pinned local tokenizer. Assert deterministic boundaries, the token budget, and coverage. [Tokenizer API](https://huggingface.co/docs/tokenizers/api/tokenizer) |
| LangChain text splitters | **Fresh probe.** [`langchain-text-splitters` receipt](trials.md#langchain-text-splitters). Further exercise. Split synthetic Markdown with heading and page metadata, fix chunk size and overlap, and verify that downstream retrieval can cite the original source. [Recursive splitter](https://docs.langchain.com/oss/python/integrations/splitters/recursive_text_splitter) |

### Indexing and query

#### Sparse lexical retrieval

| Tool | Role and acceptance check |
| --- | --- |
| SQLite FTS5 | Prior trial. The embedded text index ranked the exact backup query first and returned no match for the marked paraphrase. [Trial](../open-source-tool-trials.md#workflow-recall-evaluation-and-tools) · [FTS5](https://sqlite.org/fts5.html) |
| rank-bm25 | **Fresh probe.** [`rank-bm25` receipt](trials.md#rank-bm25). Further exercise. Tokenize the same six notes and queries explicitly. Verify that the expected identifier ranks first for the exact query. Define a separate no-hit rule for queries without shared tokens, since the scoring API ranks supplied candidates. [Upstream implementation](https://github.com/dorianbrown/rank_bm25) |
| Tantivy Python | **Fresh probe.** Committed a local index and retrieved the note containing restore. [Receipt](trials.md#tantivy) · [Upstream](https://github.com/quickwit-oss/tantivy-py) |
| RapidFuzz | **Fresh probe.** A transposed-letter query ranked backup first. [Receipt](trials.md#rapidfuzz) · [Upstream](https://github.com/rapidfuzz/RapidFuzz) |

#### Embeddings and vector retrieval

| Tool | Role and acceptance check |
| --- | --- |
| Nomic Embed Text via Ollama | Prior trial. The local endpoint supplied 768-dimensional vectors for six notes and two queries. Keep document and query prefixes explicit for any repeat. [Trial](../open-source-tool-trials.md#workflow-recall-evaluation-and-tools) · [Model card](https://huggingface.co/nomic-ai/nomic-embed-text-v1.5) |
| Sentence Transformers | Candidate. Pin the embedder and cross-encoder revisions. Compare first-stage retrieval and reranking on labeled queries. Record rank changes and separate model load from retrieval timing. [Retrieve and rerank](https://www.sbert.net/examples/sentence_transformer/applications/retrieve_rerank/README.html) |
| sqlite-vec | Prior trial. Its SQLite cosine search returned the target for the marked paraphrase using Nomic vectors. A follow-up can verify updates and deletions after reopening the database. [Trial](../open-source-tool-trials.md#workflow-recall-evaluation-and-tools) · [Repository](https://github.com/asg017/sqlite-vec) |
| LanceDB Embedded | **Fresh probe.** [`lancedb` receipt](trials.md#lancedb). Further exercise. Supply fixed vectors, reopen a disk table, and assert nearest note and namespace filter. Record vector and full-text paths separately before testing hybrid rank. [Embedded repository](https://github.com/lancedb/lancedb) |
| Chroma | **Fresh probe.** [`chromadb` receipt](trials.md#chromadb). Further exercise. Create a persistent collection using supplied embeddings. Query with a supplied vector and assert the expected note and filter after reopening. [Query API](https://docs.trychroma.com/docs/querying-collections/query-and-get) · [Repository](https://github.com/chroma-core/chroma) |
| DuckDB VSS | **Fresh probe.** [`duckdb-vss` receipt](trials.md#duckdb-vss). Further exercise. Compare exact array distance ranking with HNSW on the same fixed-length vectors. Use an in-memory index for this smoke, since upstream documents persistence as experimental. [VSS extension](https://duckdb.org/docs/stable/core_extensions/vss) |
| Qdrant | **Fresh probe.** [`qdrant-client` receipt](trials.md#qdrant-client). Further exercise. Use the Python client's embedded mode for insert, query, filter, and delete. Treat service durability and network compatibility as separate checks against the standalone server. [Python client](https://github.com/qdrant/qdrant-client#local-mode) · [Local service](https://qdrant.tech/documentation/quickstart/) |
| pgvector | Candidate. With a disposable Postgres database, assert exact and indexed cosine results on the same vectors while enforcing a namespace filter. [Source and examples](https://github.com/pgvector/pgvector) |

### Offline receipt analysis

| Tool | Role and acceptance check |
| --- | --- |
| DuckDB | **Fresh probe.** [`duckdb` receipt](trials.md#duckdb). Further exercise. Query the existing synthetic task receipts, group strict pass counts by model, export the table to Parquet, and read it back with the same counts. [Parquet support](https://duckdb.org/docs/stable/data/parquet/overview) |

A fair index comparison keeps note IDs, preprocessing, namespaces, and query vectors fixed. Report top-1 accuracy and recall at a named cutoff on labeled queries. A supplied-vector smoke verifies ranking and persistence. A semantic comparison also needs a fixed model and a labeled text corpus. The earlier trial included one labeled paraphrase.

## Evaluation and validation

### Deterministic scoring

| Tool | Role and acceptance check |
| --- | --- |
| Workbench strict grader | Prior trial. The shared checker grades the expected output format and answer against synthetic references. [Paired benchmark](../README.md) |
| Inspect AI | Prior trial. Replayed 24 saved drafts through the shared strict grader with 13 passes and 11 failures. [Trial](../open-source-tool-trials.md#workflow-recall-evaluation-and-tools) · [Scorers](https://inspect.aisi.org.uk/scorers.html) |
| Promptfoo | Prior trial. Reproduced the same 13 passes and 11 failures using an offline provider and Python assertions. [Trial](../open-source-tool-trials.md#workflow-recall-evaluation-and-tools) · [Assertions](https://www.promptfoo.dev/docs/configuration/expected-outputs/) |
| pytest | **Fresh probe.** [`pytest` receipt](trials.md#pytest). Further exercise. Parameterize one case per replay row and check the grade against its expected boolean. Flip one expected boolean in a disposable fixture and confirm the failing case is identified. [Parametrization](https://docs.pytest.org/en/stable/how-to/parametrize.html) |

### Shape and edge cases

| Tool | Role and acceptance check |
| --- | --- |
| jsonschema | **Fresh probe.** [`jsonschema` receipt](trials.md#jsonschema). Further exercise. Validate one synthetic ticket. Reject a missing required field, a wrong integer type, and an extra key under a closed object schema. Use the deterministic domain grader for answer correctness. [Validator documentation](https://python-jsonschema.readthedocs.io/en/stable/validate/) |
| Pydantic | Prior trial through PydanticAI native output. An isolated follow-up can compare strict and coercive parsing of the same ticket and assert field policy. [Trial](../open-source-tool-trials.md#workflow-recall-evaluation-and-tools) · [Strict mode](https://docs.pydantic.dev/latest/concepts/strict_mode/) |
| Hypothesis | **Fresh probe.** [`hypothesis` receipt](trials.md#hypothesis). Further exercise. Generate JSON representations with reordered object keys and variable whitespace. Verify extraction and grade invariants and preserve any minimized counterexample. [Quickstart](https://hypothesis.readthedocs.io/en/latest/quickstart.html) |

### Retrieval-aware and judgment metrics

| Tool | Role and acceptance check |
| --- | --- |
| Ragas | **Fresh probe.** [`ragas` receipt](trials.md#ragas). Further exercise. Score clearly relevant and unrelated contexts with a metric that needs no model. Pin a local judge for a separate rubric trial. Record the precise metric and input schema. [Available metrics](https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/) · [Repository](https://github.com/vibrantlabsai/ragas) |
| DeepEval | **Fresh probe.** [`deepeval` receipt](trials.md#deepeval). Further exercise. Exercise exact match on two known cases first. For a rubric trial, isolate the model and verify repeated judgments against a fixed expected ordering. [Repository and examples](https://github.com/confident-ai/deepeval) |

## Telemetry

### Instrumentation

| Tool | Role and acceptance check |
| --- | --- |
| OpenTelemetry Python SDK | Prior trial. An in-memory exporter captured a job and two correctly parented role spans with synthetic attributes. [Trial](../open-source-tool-trials.md#workflow-recall-evaluation-and-tools) · [Instrumentation](https://opentelemetry.io/docs/languages/python/instrumentation/) |
| OpenTelemetry GenAI semantic conventions | Candidate. Check three synthetic spans for pinned operation, model, and token fields. Verify the export omits fixture message content by default. [GenAI conventions](https://opentelemetry.io/docs/specs/semconv/gen-ai/) |

### Transport and trace inspection

| Tool | Role and acceptance check |
| --- | --- |
| OpenTelemetry Collector | Candidate. Start a disposable loopback receiver and send the three-span fixture over OTLP. Assert that the debug exporter received the complete trace with the right parent IDs. [Collector quickstart](https://opentelemetry.io/docs/collector/quick-start/) |
| OTLP HTTP exporter | **Fresh probe.** A loopback receiver decoded both protobuf spans and verified their parent link. [Receipt](trials.md#otlp-http) · [Upstream](https://opentelemetry.io/docs/languages/python/exporters/) |
| Jaeger | **Fresh probe.** [`jaeger` receipt](trials.md#jaeger). Further exercise. Send the same trace to an isolated instance, read it back by trace ID, and verify the root and children and their attributes. [Jaeger quickstart](https://www.jaegertracing.io/docs/latest/getting-started/) · [Repository](https://github.com/jaegertracing/jaeger) |
| Phoenix server | Source-available candidate. The server uses Elastic License 2.0 and is tracked separately from OSI-approved tooling. A smoke would send synthetic OTLP to a loopback server and read it back by trace ID. [Server license](https://github.com/Arize-ai/phoenix#copyright-patent-and-license) · [Tracing setup](https://arize.com/docs/phoenix/tracing/how-to-tracing/setup-tracing) · [OSI license list](https://opensource.org/licenses) |

## Packaging and reproducibility

### Python environment and dependency resolution

| Tool | Role and acceptance check |
| --- | --- |
| CPython venv and pip | Prior trial. Workbench records a Python 3.13 recipe with separate CrewAI requirements. A clean rebuild can compare both fixture grades and exact installed versions. [Trial commands](../tool-trials/README.md#evaluation-and-workflow-trials) · [venv](https://docs.python.org/3/library/venv.html) · [pip repeatable installs](https://pip.pypa.io/en/stable/topics/repeatable-installs/) |
| uv | **Fresh probe.** [`uv` receipt](trials.md#uv). Further exercise. Lock a disposable trial project with the recorded Python and dependency set. Sync and run the fixture, then recreate it with the same lockfile and cache in offline mode. Compare installed versions and fixture output hashes. [Locking and syncing](https://docs.astral.sh/uv/concepts/projects/sync/) |
| pip-tools | **Fresh probe.** [`pip-tools` receipt](trials.md#pip-tools). Further exercise. Compile a small requirements input with hashes, install it into a second environment with pip hash checking, and rerun the fixture. [Documentation](https://pip-tools.readthedocs.io/en/stable/) |

### Release artifact and service isolation

| Tool | Role and acceptance check |
| --- | --- |
| Python build and Twine | **Fresh probe.** [`build` receipt](trials.md#build). Further exercise. Build a wheel and source distribution from a clean checkout, validate the artifacts, install the wheel in a new environment, and verify its entry point without publishing. [build](https://build.pypa.io/en/stable/) · [Twine check](https://twine.readthedocs.io/en/stable/#twine-check) |
| Podman | Candidate. Run a dependency from a pinned image with a disposable volume and loopback listener. Verify that readback survives restart and record Podman machine resources on macOS. [Podman machine](https://docs.podman.io/en/latest/markdown/podman-machine.1.html) |

Record tool and interpreter versions, input digest, fixture, command, hardware, criteria, and observed outputs in a trial receipt. Replay verifies grader consistency, while live model and service tests cover execution and persistence.
