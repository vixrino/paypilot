"""Agent loop with a scripted fake model (no network): checks tool wiring, streaming and HITL resume."""

import json

from smolagents.models import ChatMessage, ChatMessageToolCall, ChatMessageToolCallFunction, Model

from agent.pipeline import run_agent
from agent.state import PayrollSession


class FakeModel(Model):
    def __init__(self, script):
        super().__init__(model_id="fake")
        self.script = list(script)
        self.calls = 0

    def generate(self, messages, stop_sequences=None, response_format=None, tools_to_call_from=None, **kwargs):
        name, args = self.script.pop(0)
        self.calls += 1
        call = ChatMessageToolCall(id=f"call_{self.calls}", type="function",
                                   function=ChatMessageToolCallFunction(name=name, arguments=json.dumps(args)))
        return ChatMessage(role="assistant", content=f"Next: {name}", tool_calls=[call])


def drain(gen):
    for _ in gen:
        pass


def test_agent_pauses_at_gate_and_resumes(tmp_path):
    s = PayrollSession(out_dir=tmp_path)
    model = FakeModel([
        ("load_hr_data", {}), ("validate_inputs", {}), ("compute_payroll", {"country": "FR"}),
        ("detect_anomalies", {}), ("generate_payslips", {}), ("create_sepa_file", {}),
        ("final_answer", {"answer": "Please approve payment."}),
        ("create_sepa_file", {}), ("post_journal_entries", {}),
        ("final_answer", {"answer": "Please approve accounting."}),
        ("post_journal_entries", {}), ("reconcile_bank", {}), ("generate_report", {}),
        ("final_answer", {"answer": "All done."}),
    ])
    history = []
    drain(run_agent(s, history, model=model))
    assert s.pending_gate() == "payment"
    assert history[-1]["content"] == "Please approve payment."
    tools = [m for m in history if m.get("metadata", {}).get("title", "").startswith(("🛠️", "⏸️"))]
    assert all(m["metadata"]["status"] == "done" for m in tools)
    assert any("approval required" in m["metadata"]["title"] for m in tools)

    s.approve("payment")
    drain(run_agent(s, history))
    assert s.sepa is not None and s.pending_gate() == "accounting"

    s.approve("accounting")
    drain(run_agent(s, history))
    assert all(v == "done" for v in s.stages.values())
    assert history[-1]["content"] == "All done."
    assert {e.actor for e in s.audit.entries} == {"agent", "human"}
