# Agent Workbench Local

Run six logical agent roles against one shared Ollama model. Python schedules work, SQLite saves every completed stage, and Ollama keeps the model warm between requests. The default worker runs one stage at a time, with a 4,096-token context and Qwen3 4B Instruct.

## Quick start

Requires Python 3.11+ on macOS or Linux. The demo runs from a checkout with no Python dependencies or model download.

```sh
git clone https://github.com/archit15singh/agent-workbench-local.git
cd agent-workbench-local
python3 -m workbench demo
```

Install [Ollama](https://ollama.com/download) for local inference. Start it in a terminal if it is not already running. Set the server environment when you start it.

```sh
OLLAMA_NUM_PARALLEL=1 OLLAMA_MAX_LOADED_MODELS=1 OLLAMA_NO_CLOUD=1 ollama serve
```

In another terminal:

```sh
ollama pull qwen3:4b-instruct
job=$(python3 -m workbench submit \
  --task "Write a three-step backup checklist. Include a sample restore and a short record of the result." \
  --require restore --scope backup)
python3 -m workbench work
python3 -m workbench show "$job"
python3 -m workbench artifact "$job"
```

The published [Qwen3 4B Instruct weights](https://ollama.com/library/qwen3:4b-instruct) are 2.5 GB. Allow extra disk space for the download and swap, and leave RAM available for Ollama's runtime, context, and macOS. Use `--model qwen3:0.6b` after pulling that model for a smaller smoke test. You can also install the Python entry point with `python3 -m pip install .` in a virtual environment and use `workbench` in place of `python3 -m workbench`.

## How a job runs

| Role | Work |
| --- | --- |
| Researcher | Extracts constraints and assumptions from the brief and recent notes for the chosen scope. |
| Developer | Writes a finished text artifact using the brief and researcher output. |
| Reviewer | Records omissions and correctness concerns about the draft. |
| Tester | Checks for nonempty text and every case-sensitive literal supplied with `--require`. |
| Evaluator | Explains the check results and remaining review concerns. |
| Memory | Saves a short lesson for accepted jobs that opted into a memory scope. |

Model-backed roles start with a fresh message context and receive only the task data and prior outputs listed in [the workflow](workbench/worker.py). The researcher uses provided material. The developer returns text, including code if requested, for inspection or export. Review and evaluation are advisory. The tester's checks determine whether the job is accepted or rejected. Add a new brief to request a revision after reviewing results.

## Queue and recovery

- `submit --file brief.md` reads a UTF-8 brief. Higher `--priority` values run first, with submission order breaking ties among ready stages.
- `work` processes ready stages and exits when none remain. `work --watch` waits for newly submitted jobs and retries. With the default two-second initial backoff and three attempts per stage, delayed retries are eligible after two and then four seconds.
- `list` shows queue states. `show ID` includes checkpoints, check evidence, model timings and token counts when supplied by Ollama. `artifact ID` prints accepted output. Rejected drafts are visible in `show ID`.
- A process lock allows one worker for each database. If the worker dies during a stage, the next worker can rerun that stage within its retry budget. Earlier checkpoints survive. `retry ID` resets the attempt budget for a failed job and resumes from its last checkpoint.
- `--scope NAME` enables memory for that job. `memory NAME` shows its five latest saved notes. Treat scopes as project labels within a database. Use separate local databases for separate audiences or data boundaries.
- The default database is `.workbench/jobs.sqlite3`. Use `--db PATH` before the subcommand to choose another. It stores the brief, drafts, checks and notes in plaintext. Use a local filesystem and control access to the database and its sidecars.
- Keep briefs and role outputs short enough for the chosen context. By default each request allows 1,024 generated tokens within a 4,096-token context. Tune these limits with `--output-tokens` and `--context`. Larger contexts cost more memory. An Ollama response marked as truncated at the output limit is retried.

## Optional CLI fallback

`work --fallback-cli '["/path/to/adapter","--your-option"]'` invokes an operator-selected adapter if an Ollama request fails. The adapter reads one JSON object from stdin with `role`, `prompt` and `inputs`, prints the role's response to stdout, and exits zero. It can wrap a local process or a configured Codex or Claude CLI. If the adapter contacts a hosted service, it receives the role inputs shown above. The worker passes the configured argument array directly to the executable.

## Verify and measure

```sh
python3 -m unittest discover -s tests -v
```

For a hardware comparison, run the same brief and required literals with each model, using a fresh database and your chosen cache state. Record job status and elapsed seconds from `show` together with stage timings and token counts. On macOS, sample `memory_pressure -Q` and `sysctl vm.swapusage` before, during and after each run. Use `ollama ps` during inference to record model placement and context size. Server memory scales with parallel requests, so keep its parallelism at one for an initial 16 GB baseline. [Ollama concurrency and memory settings](https://docs.ollama.com/faq)

In one cold-model smoke test on a 16 GB Apple Silicon Mac mini, the backup-checklist job completed all six stages in 14.9 seconds after the model download. Ollama 0.40.6 reported 3.2 GB at 100% GPU with a 4,096-token context. The five model-backed roles produced distinct outputs, and both automated text checks passed.

The [paired 4B versus 8B benchmark](benchmarks/README.md) includes the task suite, run instructions, and Mac mini measurements.

The [open-source tool trials](benchmarks/open-source-tool-trials.md) cover alternative runtimes, orchestration, retrieval, evaluation, and native Unsloth quantization on the same Mac.

The [recursive tool taxonomy](benchmarks/taxonomy/README.md) maps the stack from model artifacts and inference through workflow, retrieval, evaluation, tracing, and packaging. It links runnable probes and researched alternatives.
