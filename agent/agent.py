"""PayPilot agent: smolagents ToolCallingAgent driven by Claude through LiteLLM."""

from __future__ import annotations

import json
import os
from collections.abc import Iterator
from typing import Any

from smolagents import ActionStep, FinalAnswerStep, LiteLLMModel, ToolCallingAgent
from smolagents.agents import ToolOutput
from smolagents.memory import ToolCall

from agent.prompts import INSTRUCTIONS
from agent.state import PayrollSession
from agent.tools import build_tools

MODEL_ID = os.environ.get("PAYPILOT_MODEL", "anthropic/claude-sonnet-5-5")
Message = dict[str, Any]


def has_api_key() -> bool:
    return bool(os.environ.get("ANTHROPIC_API_KEY"))


def build_model() -> LiteLLMModel:
    # tool_choice="auto": current Claude models reject forced tool choice ("required"/"any").
    return LiteLLMModel(
        model_id=MODEL_ID,
        api_key=os.environ.get("ANTHROPIC_API_KEY"),
        tool_choice="auto",
        max_tokens=8000,
    )


def build_agent(session: PayrollSession, model=None, max_steps: int = 20) -> ToolCallingAgent:
    tools = build_tools(session, actor="agent")
    agent = ToolCallingAgent(
        tools=tools,
        model=model or build_model(),
        instructions=INSTRUCTIONS,
        max_steps=max_steps,
        verbosity_level=0,
    )
    agent.paypilot_sources = tools[0].sources
    return agent


def _fmt_args(arguments: Any) -> str:
    if isinstance(arguments, str):
        try:
            arguments = json.loads(arguments)
        except ValueError:
            return arguments
    if not arguments:
        return ""
    return "```json\n" + json.dumps(arguments, ensure_ascii=False, indent=1) + "\n```\n"


def _text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, list):  # content blocks
        return "\n".join(str(b.get("text", "")) for b in value if isinstance(b, dict)).strip()
    return str(value).strip()


def stream_agent(agent: ToolCallingAgent, task: str, history: list[Message], reset: bool) -> Iterator[list[Message]]:
    """Run the agent, appending chat messages (Gradio `messages` format with metadata) to `history`.

    Yields `history` after every change so the UI can re-render live.
    """
    pending: dict[str, Message] = {}
    step_start: int | None = None  # where the current step's messages begin in `history`

    for event in agent.run(task, stream=True, reset=reset):
        if isinstance(event, ToolCall):
            if event.name == "final_answer":
                continue
            if step_start is None:
                step_start = len(history)
            msg = {"role": "assistant", "content": _fmt_args(event.arguments) + "_running…_",
                   "metadata": {"title": f"Tool · {event.name}", "status": "pending"}}
            pending[event.id] = msg
            history.append(msg)
            yield history
        elif isinstance(event, ToolOutput):
            msg = pending.pop(event.id, None)
            if msg is None:
                continue
            observation = str(event.observation or event.output or "").replace("Observation:", "").strip()
            msg["content"] = _fmt_args(event.tool_call.arguments) + observation
            msg["metadata"]["status"] = "done"
            if "APPROVAL_REQUIRED" in observation:
                msg["metadata"]["title"] = f"Tool · {event.tool_call.name} · waiting for sign-off"
            yield history
        elif isinstance(event, ActionStep):
            thought = _text(event.model_output)
            if thought and not event.is_final_answer:
                msg = {"role": "assistant", "content": thought, "metadata": {"title": "Thinking", "status": "done"}}
                history.insert(step_start if step_start is not None else len(history), msg)
            if event.error:
                history.append({"role": "assistant", "content": str(event.error),
                                "metadata": {"title": "Step failed", "status": "done"}})
            step_start = None
            yield history
        elif isinstance(event, FinalAnswerStep):
            history.append({"role": "assistant", "content": _text(event.output) or "Done."})
            yield history
