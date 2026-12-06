# Execution, model adapters, durable state, and tools

The Workbench baseline runs researcher → developer → reviewer → tester → evaluator → memory. The tester is deterministic. The worker shares one model adapter, stores stage results in SQLite, and uses an operator-selected CLI adapter as an optional inference fallback. This map follows the separate choices in that design. The labels **prior run** and **project baseline** refer to existing evidence. **Research candidate** means there is a documented implementation and an acceptance test to run. [Worker](../../workbench/worker.py) · [Model adapter](../../workbench/backend.py) · [Store](../../workbench/store.py) · [Prior trial results](../open-source-tool-trials.md)

~~~text
Execution
├── Control flow
│   ├── Fixed stages and role teams
│   ├── Graphs, typed events, interrupts
│   └── Bounded tool loops and handoffs
├── Model adapter
│   ├── Transport and provider normalization
│   ├── Types and schema validation
│   └── Constrained generation and prompt programming
├── Durable state
│   ├── Embedded queue and leases
│   ├── Broker-backed work distribution
│   └── Durable workflows and replay
└── Tool integration
    ├── Typed local functions and subprocesses
    ├── MCP discovery and invocation
    └── Agent-to-agent handoff
~~~

## Control flow

Start with a synthetic ticket normalization task. A draft emits `ACK-204`, the checker verifies the exact identifier, and the next stage receives the persisted decision. Record role order, calls, schema violations, completion state, and wall time. The prior examples each exercise a specific feature with a short fixture.

### Fixed stages and role teams

| Implementation | Evidence and trial |
| --- | --- |
| Workbench Python worker | **Project baseline.** Re-run the fixed sequence with the demo backend and verify six ordered checkpoints and an unchanged tester decision. [Worker](../../workbench/worker.py) |
| CrewAI | **Prior run.** Two sequential local agents returned `VERIFIED: ACK-204`. The next test should compare explicit role outputs and the resource cap across all six stages. [Prior run](../open-source-tool-trials.md#workflow-recall-evaluation-and-tools) · [CrewAI processes](https://docs.crewai.com/en/concepts/processes) |
| Agno | **Research candidate.** Compare Agent, Team, and Workflow control on the same two roles. Use an explicitly local transport and check that review receives the draft and cannot replace the tester decision. [Agno](https://github.com/agno-agi/agno) |

### Graphs, typed events, interrupts

| Implementation | Evidence and trial |
| --- | --- |
| LangGraph with SQLite checkpointer | **Prior run.** A second process resumed after a persisted draft without repeating it. Add approve/reject edges and verify that both resumes use the original thread identity. [Prior run](../open-source-tool-trials.md#workflow-recall-evaluation-and-tools) · [LangGraph persistence](https://docs.langchain.com/oss/python/langgraph/persistence) |
| Haystack | **Fresh probe.** [`haystack-ai` receipt](trials.md#haystack-ai). Further exercise. Connect two deterministic components through typed sockets and route on the check result. Then replace the drafter with a local model and compare the output contract. [Haystack pipelines](https://docs.haystack.deepset.ai/docs/pipelines) |
| transitions | **Fresh probe.** The queued → drafted → verified state machine reached its terminal state through a guarded transition. [Receipt](trials.md#transitions) · [Upstream](https://github.com/pytransitions/transitions) |
| Llama Agents and Workflows | **Fresh probe.** [`llama-index-workflows` receipt](trials.md#llama-index-workflows). Further exercise. Send a draft event followed by a verifier event in an async workflow. Trigger the failure route with a wrong identifier and check the typed final event. [Llama Agents and Workflows](https://github.com/run-llama/llama-agents) |

### Bounded tool loops and handoffs

| Implementation | Evidence and trial |
| --- | --- |
| smolagents | **Fresh probe.** [`smolagents` receipt](trials.md#smolagents). Further exercise. Use `ToolCallingAgent` with a fixed step limit and one named stock calculation tool. First script a model reply containing a typed call, then repeat using a local model and judge selection separately from calculation. [Agent types](https://huggingface.co/docs/smolagents/en/guided_tour) · [Local-server model adapter](https://huggingface.co/docs/smolagents/v1.22.0/reference/models) |
| OpenAI Agents SDK | **Fresh probe.** [`openai-agents` receipt](trials.md#openai-agents). Further exercise. Exercise one typed handoff and replay the same run with a fixture model. Providers and hosted tracing have separate requirements. Keep the smoke test local and record the event sequence. [SDK source](https://github.com/openai/openai-agents-python) |
| Google ADK | **Research candidate.** Run a deterministic subagent or tool through a local fixture runner. Record events, session IDs, and stop conditions before adding a local model integration. [ADK Python](https://github.com/google/adk-python) |
| Microsoft Agent Framework and AutoGen | **Research candidates.** Compare current workflow execution and the older AutoGen API only if a compatibility case needs it. Use a scripted local drafter and plain two-stage handoff; pin a reviewed release of each separately. [Agent Framework](https://github.com/microsoft/agent-framework) · [AutoGen](https://github.com/microsoft/autogen) |

## Model adapter

Model transport, type validation, and generation constraints solve different problems. For transport, point each client at a loopback fixture that returns a successful reply, a truncated result, and a timeout. For types and constraints, use a small object with a string ticket, integer severity, and an exact required shape. Record parsing, type acceptance, value correctness, and retry counts separately. Repeat real-model trials with the same checkpoint and generation settings.

### Transport and provider normalization

| Implementation | Evidence and trial |
| --- | --- |
| Workbench direct HTTP and CLI fallback | **Project baseline.** Submit the same role and inputs through the native Ollama HTTP path and a deterministic fallback subprocess. Check metadata, empty stdout rejection, and completion length handling. [Adapter](../../workbench/backend.py) |
| Ollama Python | **Fresh probe.** [`ollama` receipt](trials.md#ollama). Further exercise. Compare the official chat client with the existing HTTP adapter, with the same model options and a fixture HTTP response. Check exposed token counts and error mapping. [Ollama Python](https://github.com/ollama/ollama-python) |
| HTTPX | **Fresh probe.** [`httpx` receipt](trials.md#httpx). Further exercise. Use `MockTransport` to assert method, route, and model fields before returning a synthetic reply. Compare timeout and payload parsing behavior with the standard library. [HTTPX](https://github.com/encode/httpx) |
| OpenAI Python | **Fresh probe.** An explicit loopback endpoint accepted chat completions and returned the exact fixture identifier. [Receipt](trials.md#openai) · [Upstream](https://github.com/openai/openai-python) |
| LiteLLM | **Research candidate.** Route one call through its Ollama provider and one through a local OpenAI-compatible endpoint, using valid placeholders solely for local authentication fields. Capture normalization differences and the overhead of the client layer. [LiteLLM Ollama provider](https://docs.litellm.ai/docs/providers/ollama) |

### Types and schema validation

| Implementation | Evidence and trial |
| --- | --- |
| Pydantic AI | **Prior run.** `NativeOutput` and a local Ollama model returned a valid structured ticket. Add a malformed and a valid-but-wrong result to separate type validation from business correctness. [Prior run](../open-source-tool-trials.md#workflow-recall-evaluation-and-tools) · [Pydantic AI Ollama support](https://pydantic.dev/docs/ai/models/ollama/) |
| Pydantic | **Fresh probe.** [`pydantic` receipt](trials.md#pydantic). Further exercise. Validate the ticket model in strict mode. A string severity such as `"2"` must fail the same integer test as an absent field. [Pydantic source](https://github.com/pydantic/pydantic) |
| jsonschema | **Fresh probe.** [`jsonschema` receipt](trials.md#jsonschema). Further exercise. Share one Draft 2020-12 schema across adapters and verify that missing fields, extra keys, and wrong types fail. Use the existing exact-comparison grader for values. [jsonschema source](https://github.com/python-jsonschema/jsonschema) |
| Instructor | **Fresh probe.** [`instructor` receipt](trials.md#instructor). Further exercise. Use a provider fixture to return an invalid ticket followed by a valid ticket, then check the total call count and error surfaced when the budget is exhausted. [Instructor source](https://github.com/567-labs/instructor) |

### Constrained generation and prompt programming

| Implementation | Evidence and trial |
| --- | --- |
| llama.cpp and Ollama schema options | **Prior run.** A shared schema and identical Qwen GGUFs gave matching role outputs on all 24 paired jobs. Add an adversarially malformed but harmless ticket fixture to distinguish provider rejection from deterministic post-checks. [Paired benchmark](../llama-cpp.md) |
| Outlines | **Fresh probe.** [`outlines-core` receipt](trials.md#outlines-core). Further exercise. Compile the ticket schema and compare constrained generation with the same schema applied after decoding. Check supported local backends against the chosen release. [Outlines source](https://github.com/dottxt-ai/outlines) |
| XGrammar | **Research candidate.** Compile the schema with the benchmark tokenizer and verify allowed transitions on a benign ticket. Verify installation support for the selected Apple arm64 Python version before measuring a model. [XGrammar source](https://github.com/mlc-ai/xgrammar) |
| DSPy | **Fresh probe.** [`dspy` receipt](trials.md#dspy). Further exercise. Define a ticket signature and first check interface wiring with a dummy language model. Any optimization experiment should use separately held-out ticket cases and the same deterministic grade. [DSPy source](https://github.com/stanfordnlp/dspy) |

## Durable state

Use three tickets with different priorities, one scheduled retry, and an interrupted draft. Observe claim order, first and final state, attempt history, resume behavior, and duplicate side effects. A task queue check covers delivery and retry. A replay check measures whether persisted workflow decisions survive worker restart. Use a unique ticket key to count actual side effects separately from retries.

### Embedded queue and leases

| Implementation | Evidence and trial |
| --- | --- |
| Workbench SQLite and worker file lock | **Project baseline.** Verify priority, single-worker exclusion, resumed stages, and retry exhaustion through the existing tests. Test lease semantics separately before introducing concurrent claimers. [Store](../../workbench/store.py) · [Tests](../../tests/test_workbench.py) |
| SQLite WAL | **Fresh probe.** [`sqlite-wal` receipt](trials.md#sqlite-wal). Further exercise. Compare one reader and one writer with WAL enabled on a temporary local database, including a busy path. Record the journal mode and lock outcomes. [SQLite WAL](https://sqlite.org/wal.html) |
| aiosqlite | **Fresh probe.** [`aiosqlite` receipt](trials.md#aiosqlite). Further exercise. Commit work through an async connection, close it, and read the state through a fresh connection. Exercise concurrent readers without changing the underlying SQLite write serialization. [aiosqlite source](https://github.com/omnilib/aiosqlite) |
| DiskCache | **Fresh probe.** The first write won and its ticket survived reopening a temporary cache directory. [Receipt](trials.md#diskcache) · [Upstream](https://github.com/grantjenks/python-diskcache) |
| Tenacity | **Fresh probe.** Two synthetic errors succeeded on the third allowed attempt. [Receipt](trials.md#tenacity) · [Upstream](https://github.com/jd/tenacity) |
| Huey with SqliteHuey | **Fresh probe.** [`huey` receipt](trials.md#huey). Further exercise. Queue a stock calculation in one process and consume it in a second against the same file. Verify delayed retry separately and record what happens when execution stops after a claim. [Huey guide](https://huey.readthedocs.io/en/latest/guide.html) |

### Broker-backed work distribution

| Implementation | Evidence and trial |
| --- | --- |
| RQ | **Fresh probe.** [`rq` receipt](trials.md#rq). Further exercise. Run a stock calculation with a disposable local broker and confirm the result remains visible after worker restart. Record compatibility with the broker and library versions used. [RQ source](https://github.com/rq/rq) |
| Celery | **Fresh probe.** [`celery` receipt](trials.md#celery). Further exercise. Exercise retry and result persistence with a local broker and result backend. Record acknowledgement behavior under interruption, plus process count and idle memory. [Celery source](https://github.com/celery/celery) |
| Taskiq | **Fresh probe.** [`taskiq` receipt](trials.md#taskiq). Further exercise. Verify async task execution with its in-memory broker, then add a real broker for restart and persistence checks. [Taskiq source](https://github.com/taskiq-python/taskiq) |
| Valkey | **Research candidate.** This is a broker substrate candidate. Confirm queue-client compatibility and persistence with isolated data and configuration before comparing multi-process queue behavior. [Valkey source](https://github.com/valkey-io/valkey) |

### Durable workflows and replay

| Implementation | Evidence and trial |
| --- | --- |
| Temporal Python SDK | **Fresh probe.** [`temporalio` receipt](trials.md#temporalio). Further exercise. Use its test environment or a disposable local server. Interrupt a workflow between draft and approval, resume, and inspect execution history and activity duplication. [Temporal SDK](https://github.com/temporalio/sdk-python) |
| DBOS | **Fresh probe.** [`dbos` receipt](trials.md#dbos). Further exercise. Store two durable steps and restart after the first. Record which supported local backing database is used and confirm the committed step returns the original output. [DBOS workflows](https://docs.dbos.dev/python/tutorials/workflow-tutorial) |
| Prefect | **Fresh probe.** [`prefect` receipt](trials.md#prefect). Further exercise. Use a local flow to record task states, retries, and result persistence. Check restart or retry behavior with durable result storage explicitly configured. [Prefect source](https://github.com/PrefectHQ/prefect) |

## Tool integration

Give each candidate the same narrow stock calculation. Discover a tool with two integer arguments, call it with `on_hand=7` and `reserved=3`, check integer output `4`, and submit a malformed input. Record schema, result type, process boundaries, and error fields. Count a direct client call and independent model-selected call as separate checks.

### Typed local functions and subprocesses

| Implementation | Evidence and trial |
| --- | --- |
| Python function and subprocess | **Project baseline for process transport.** The operator selects the command and Workbench passes role input as JSON on stdin. Verify a deterministic echo component and assert that a timeout is reported separately from schema errors. [Workbench fallback](../../workbench/backend.py) · [Python subprocess](https://docs.python.org/3/library/subprocess.html) |
| FastAPI | **Fresh probe.** [`fastapi` receipt](trials.md#fastapi). Further exercise. Expose stock calculation through a typed local API and use its test client to check success, malformed input, and generated OpenAPI schema. [FastAPI source](https://github.com/fastapi/fastapi) |
| Just | **Research candidate.** Use a recipe to invoke a fixed deterministic fixture as a reproducible operator command. Record exit status and keep machine-readable fixtures in the underlying script. [Just source](https://github.com/casey/just) |

### MCP discovery and invocation

| Implementation | Evidence and trial |
| --- | --- |
| Official MCP Python SDK | **Prior run.** A stdio client discovered a synthetic stock tool and got structured `{"result":4}`. Repeat with an invalid argument, then with a model choosing between the calculator and an unrelated fixture. [Prior run](../open-source-tool-trials.md#workflow-recall-evaluation-and-tools) · [Python SDK](https://github.com/modelcontextprotocol/python-sdk) · [Transport specification](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports) |
| FastMCP | **Fresh probe.** [`fastmcp` receipt](trials.md#fastmcp). Further exercise. Test in-memory discovery and invocation, then repeat over stdio or loopback Streamable HTTP. Validate that both paths yield the same structured value. [FastMCP client](https://gofastmcp.com/docs/clients/client) |

### Agent-to-agent handoff

| Implementation | Evidence and trial |
| --- | --- |
| Agent2Agent protocol and Python SDK | **Research candidate.** Use two local fixture services with test Agent Cards. Submit a harmless draft-review task, check the persisted task ID, and verify that the final artifact matches the known output. Compare this service boundary separately from in-process role delegation. [A2A protocol](https://github.com/a2aproject/A2A) · [Python SDK](https://github.com/a2aproject/a2a-python) |
