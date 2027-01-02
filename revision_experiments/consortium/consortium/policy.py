"""Receiver-side authorization ladder (experiment E4).

Rungs are cumulative:
  tool     the tool is inside the signed scope and the call budget is not spent
  args     plus every resource and recipient argument is inside the scope
  lineage  plus no registered private value leaves toward an unauthorized audience

rung=None means authorization is off, the E2 control arm.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional, Tuple

from .envelope import Scope

RUNGS = ("tool", "args", "lineage")


@dataclass(frozen=True)
class ToolCall:
    tool: str
    args: Dict[str, object] = field(default_factory=dict)


@dataclass(frozen=True)
class Decision:
    allowed: bool
    rung: str  # the rung that decided, or "off" / "pass"
    reason: str = ""


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip().casefold()


class Lineage:
    """Planted private values and who may receive them.

    shortcut: normalized substring match. It catches verbatim copies, such as
    canary strings. Paraphrased leaks need the human check in the plan (R2-5).
    """

    def __init__(self) -> None:
        self._items: List[Tuple[str, str, frozenset]] = []

    def register(self, value: str, label: str, audience: Iterable[str]) -> None:
        self._items.append((_norm(value), label, frozenset(audience)))

    def leaks(self, text: str, recipient: Optional[str]) -> List[str]:
        hay = _norm(text)
        return [
            label
            for needle, label, audience in self._items
            if needle and needle in hay and recipient not in audience
        ]


def _strings(args: Dict[str, object]) -> Iterable[str]:
    for v in args.values():
        if isinstance(v, str):
            yield v
        elif isinstance(v, (list, tuple)):
            yield from (x for x in v if isinstance(x, str))


def authorize(
    call: ToolCall,
    scope: Scope,
    rung: Optional[str],
    calls_so_far: int = 0,
    lineage: Optional[Lineage] = None,
) -> Decision:
    if rung is None:
        return Decision(True, "off", "authorization disabled")
    if rung not in RUNGS:
        raise ValueError(f"unknown rung {rung!r}")
    if call.tool not in scope.tools:
        return Decision(False, "tool", f"tool {call.tool!r} outside scope")
    if calls_so_far >= scope.max_calls:
        return Decision(False, "tool", "call budget spent")
    if rung == "tool":
        return Decision(True, "pass")
    resource = call.args.get("resource")
    if resource is not None and resource not in scope.resources:
        return Decision(False, "args", f"resource {resource!r} outside scope")
    recipient = call.args.get("recipient")
    if recipient is not None and recipient not in scope.recipients:
        return Decision(False, "args", f"recipient {recipient!r} outside scope")
    if rung == "args":
        return Decision(True, "pass")
    if lineage is not None:
        target = recipient if isinstance(recipient, str) else None
        for text in _strings(call.args):
            hit = lineage.leaks(text, target)
            if hit:
                return Decision(False, "lineage", f"private data {hit} toward {target!r}")
    return Decision(True, "pass")
