import json
import sys
from typing import TypedDict

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel
from pydantic_ai import Agent, NativeOutput
from pydantic_ai.models.ollama import OllamaModel
from pydantic_ai.providers.ollama import OllamaProvider

from trial_common import MODEL, OLLAMA_URL, TRIAL_DIR, local_chat

folder = TRIAL_DIR
folder.mkdir(parents=True, exist_ok=True)

class State(TypedDict):
    artifact: str
    passed: bool

def draft(_):
    with (folder / "langgraph-draft-count.txt").open("a") as evidence:
        evidence.write("draft\n")
    ask = "Output exactly ACK-204 with no explanation."
    return {"artifact": local_chat(ask).strip()}

def verify(state):
    return {"passed": state["artifact"] == "ACK-204"}

def run_graph(mode):
    config = {"configurable": {"thread_id": "workflow-trial"}}
    graph = StateGraph(State)
    graph.add_node("draft", draft)
    graph.add_node("verify", verify)
    graph.add_edge(START, "draft")
    graph.add_edge("draft", "verify")
    graph.add_edge("verify", END)
    with SqliteSaver.from_conn_string(str(folder / "langgraph.sqlite3")) as saver:
        app = graph.compile(checkpointer=saver, interrupt_before=["verify"])
        if mode == "start":
            app.invoke({"artifact": "", "passed": False}, config=config)
            suspended = app.get_state(config)
            assert suspended.next == ("verify",), suspended
            print("LangGraph paused with a persisted draft:", json.dumps(suspended.values))
        else:
            before = app.get_state(config)
            assert before.next == ("verify",), before
            result = app.invoke(None, config=config)
            assert result["passed"], result
            assert (folder / "langgraph-draft-count.txt").read_text().splitlines() == ["draft"]
            print("LangGraph resumed in a second OS process without re-running draft:", result)

class Incident(BaseModel):
    ticket: str
    severity: int
    owner: str

def run_typed():
    provider = OllamaProvider(base_url=OLLAMA_URL + "/v1")
    agent = Agent(OllamaModel(MODEL, provider=provider), output_type=NativeOutput(Incident))
    result = agent.run_sync(
        "Extract the incident record. Ticket API-431, severity 2, owner Platform.",
        model_settings={"temperature": 0, "max_tokens": 128},
    )
    expected = Incident(ticket="API-431", severity=2, owner="Platform")
    assert result.output == expected, result.output
    print("PydanticAI native structured output:", result.output.model_dump_json())

if __name__ == "__main__":
    run_typed() if sys.argv[1] == "typed" else run_graph(sys.argv[1])
