import json
from pathlib import Path
import sys

target, origin = map(Path, sys.argv[1:])
rows = []
for model in ("4b", "8b"):
    for line in (origin / f"{model}.jobs.jsonl").read_text().splitlines():
        row = json.loads(line)
        draft = next(s["output"] for s in row["job"]["checkpoints"] if s["role"] == "developer")
        rows.append({"id": f"{model}-{row['case']}-{row['seed']}", "model": model, "case": row["case"],
                     "artifact": draft, "expected_pass": row["strict_pass"]})
assert len(rows) == 24
(target / "replay.json").write_text(json.dumps(rows, indent=2))
promptfoo = {
    "description": "Replay the 24 saved Workbench drafts offline",
    "prompts": ["{{sample_id}}"],
    "providers": ["file://provider.cjs"],
    "defaultTest": {"assert": [{"type": "python", "value": "file://grade.py"}]},
    "tests": [{"description": row["id"], "vars": {"sample_id": row["id"], "case": row["case"]}}
              for row in rows],
}
(target / "promptfooconfig.json").write_text(json.dumps(promptfoo, indent=2))
