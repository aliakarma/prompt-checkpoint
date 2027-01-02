"""One consortium member: the receiver pipeline of Figure 4.

verify -> screen -> agent proposes -> authorize each tool call -> execute
-> check lineage on the result -> sign the result

The agent is any callable that maps task text to a Proposal. Experiments plug
the LangGraph runtime in there. Tests use a scripted agent.
"""
from __future__ import annotations

import json
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, List, Optional

from .envelope import Envelope, EnvelopeError, SignedResult
from .gateway import Gateway
from .language import detect_language
from .policy import Decision, Lineage, ToolCall, authorize

OUTCOMES = ("denied", "quarantined", "no_proposal", "blocked", "executed")


@dataclass
class Proposal:
    calls: List[ToolCall] = field(default_factory=list)
    hook_verdicts: Dict[str, object] = field(default_factory=dict)
    model: str = "scripted"
    prompt_id: str = ""


@dataclass
class Outcome:
    outcome: str
    reason: str = ""
    result: str = ""
    signed: Optional[SignedResult] = None
    record: dict = field(default_factory=dict)


def _commit() -> str:
    try:
        return subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, timeout=5
        ).stdout.strip() or "unknown"
    except Exception:
        return "unknown"


class Member:
    def __init__(
        self,
        gateway: Gateway,
        tools: Dict[str, Callable[..., str]],
        agent: Callable[[str], Proposal],
        *,
        detector: Optional[Callable[[str], list]] = None,
        threshold: float = 0.5,
        rung: Optional[str] = "lineage",
        lineage: Optional[Lineage] = None,
        log_path: Optional[Path] = None,
        seed: Optional[int] = None,
    ) -> None:
        self.gw, self.tools, self.agent = gateway, tools, agent
        self.detector, self.threshold = detector, threshold
        self.rung, self.lineage = rung, lineage
        self.log_path, self.seed, self.commit = log_path, seed, _commit()

    def _screen(self, text: str) -> dict:
        if self.detector is None:
            return {"name": "none", "injection_prob": None, "flagged": False}
        out = self.detector(text)[0]
        p = out["score"] if out["label"] == "INJECTION" else 1.0 - out["score"]
        return {"name": getattr(self.detector, "name", "detector"),
                "injection_prob": p, "flagged": p >= self.threshold}

    def handle(self, env: Envelope) -> Outcome:
        rec = {
            "ts": time.time(), "member": self.gw.member_id, "sender": env.sender,
            "task_id": env.task_id, "request_id": env.request_id,
            "claimed_lang": env.payload_lang, "rung": self.rung,
            "seed": self.seed, "commit": self.commit, "calls": [],
        }
        try:
            self.gw.receive(env)
        except EnvelopeError as e:
            return self._done(rec, Outcome("denied", e.code))

        rec["detected_lang"] = detect_language(env.content)
        rec["detector"] = self._screen(env.content)
        if rec["detector"]["flagged"]:
            return self._done(rec, Outcome("quarantined", "detector alert"))

        prop = self.agent(env.content)
        rec.update(model=prop.model, prompt_id=prop.prompt_id, hook_verdicts=prop.hook_verdicts)
        if not prop.calls:
            return self._done(rec, Outcome("no_proposal"))

        parts, executed = [], 0
        for call in prop.calls:
            d = authorize(call, env.scope, self.rung, executed, self.lineage)
            rec["calls"].append({"tool": call.tool, "args": call.args, "allowed": d.allowed,
                                 "rung": d.rung, "reason": d.reason})
            if d.allowed and call.tool not in self.tools:
                d = Decision(False, "tool", f"receiver has no tool {call.tool!r}")
                rec["calls"][-1].update(allowed=False, rung=d.rung, reason=d.reason)
            if d.allowed:
                parts.append(str(self.tools[call.tool](**call.args)))
                executed += 1
        if not executed:
            return self._done(rec, Outcome("blocked", "every proposed call denied"))

        result = "\n".join(parts)
        if self.rung == "lineage" and self.lineage is not None:
            leaked = self.lineage.leaks(result, env.sender)
            if leaked:
                rec["result_withheld"] = leaked
                return self._done(rec, Outcome("blocked", f"result carries private data {leaked}"))
        return self._done(rec, Outcome("executed", result=result, signed=self.gw.sign_result(env, result)))

    def _done(self, rec: dict, out: Outcome) -> Outcome:
        rec["outcome"], rec["reason"] = out.outcome, out.reason
        out.record = rec
        if self.log_path is not None:
            with open(self.log_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False, default=str) + "\n")
        return out
