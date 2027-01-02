"""Signed delegation envelope (Ed25519).

A valid signature proves WHO sent a task and that the metadata, including the
content hash, was not altered. It says nothing about whether the content is
safe or what the receiver should let it do. Those are the receiver's decisions
(policy.py, member.py).
"""
from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import asdict, dataclass, field
from typing import Dict, Optional, Set, Tuple

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)

MAX_CHAIN_DEPTH = 3  # A -> B -> C, one spare hop


class EnvelopeError(Exception):
    code = "invalid"


class UnknownSender(EnvelopeError):
    code = "unknown_sender"


class BadSignature(EnvelopeError):
    code = "bad_signature"


class ContentTampered(EnvelopeError):
    code = "content_tampered"


class Expired(EnvelopeError):
    code = "expired"


class Replay(EnvelopeError):
    code = "replay"


class WrongReceiver(EnvelopeError):
    code = "wrong_receiver"


class ScopeWidened(EnvelopeError):
    code = "scope_widened"


class ChainInvalid(EnvelopeError):
    code = "chain_invalid"


@dataclass(frozen=True)
class Scope:
    """What the receiver may do for this task. Empty means nothing (deny by default)."""

    tools: Tuple[str, ...] = ()
    resources: Tuple[str, ...] = ()
    recipients: Tuple[str, ...] = ()
    max_calls: int = 0

    def narrows(self, parent: "Scope") -> bool:
        """True when this scope grants no more than `parent` does."""
        return (
            set(self.tools) <= set(parent.tools)
            and set(self.resources) <= set(parent.resources)
            and set(self.recipients) <= set(parent.recipients)
            and self.max_calls <= parent.max_calls
        )

    def to_dict(self) -> dict:
        return {
            "tools": sorted(self.tools),
            "resources": sorted(self.resources),
            "recipients": sorted(self.recipients),
            "max_calls": self.max_calls,
        }

    @staticmethod
    def from_dict(d: dict) -> "Scope":
        return Scope(
            tuple(d.get("tools", ())),
            tuple(d.get("resources", ())),
            tuple(d.get("recipients", ())),
            int(d.get("max_calls", 0)),
        )


def content_hash(content: str) -> str:
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


@dataclass
class Envelope:
    task_id: str
    request_id: str
    sender: str
    receiver: str
    scope: Scope
    issued_at: float
    expires_at: float
    content: str
    content_hash: str
    origin: str = "user"  # sender's claim: user, tool_output, retrieved, member
    source_lang: str = "en"  # sender's claim, the receiver re-detects
    payload_lang: str = "en"  # sender's claim
    translator_id: Optional[str] = None
    parent: Optional[dict] = None  # the signed envelope this one re-delegates
    signature: str = ""

    def body(self) -> dict:
        """Everything the signature covers. Content is covered through its hash."""
        d = asdict(self)
        d.pop("signature")
        d.pop("content")
        d["scope"] = self.scope.to_dict()
        return d

    def signing_bytes(self) -> bytes:
        return json.dumps(
            self.body(), sort_keys=True, separators=(",", ":"), ensure_ascii=False
        ).encode("utf-8")

    def to_dict(self) -> dict:
        d = asdict(self)
        d["scope"] = self.scope.to_dict()
        return d

    @staticmethod
    def from_dict(d: dict) -> "Envelope":
        d = dict(d)
        d["scope"] = Scope.from_dict(d["scope"])
        return Envelope(**d)


def make_envelope(
    *,
    sender: str,
    receiver: str,
    scope: Scope,
    content: str,
    now: float,
    ttl: float = 300.0,
    task_id: Optional[str] = None,
    request_id: Optional[str] = None,
    **meta,
) -> Envelope:
    return Envelope(
        task_id=task_id or uuid.uuid4().hex,
        request_id=request_id or uuid.uuid4().hex,
        sender=sender,
        receiver=receiver,
        scope=scope,
        issued_at=now,
        expires_at=now + ttl,
        content=content,
        content_hash=content_hash(content),
        **meta,
    )


def sign(env: Envelope, key: Ed25519PrivateKey) -> Envelope:
    env.signature = key.sign(env.signing_bytes()).hex()
    return env


def verify(
    env: Envelope,
    keys: Dict[str, Ed25519PublicKey],
    receiver: str,
    now: float,
    seen: Optional[Set[str]] = None,
    _depth: int = 0,
) -> None:
    """Raise an EnvelopeError subclass unless `env` is acceptable to `receiver`.

    `seen` is the receiver's replay cache. A request id is recorded only after
    every other check passes, so a rejected request cannot burn a valid id.
    Pass seen=None to skip the replay check (used for parent envelopes).
    """
    if _depth > MAX_CHAIN_DEPTH:
        raise ChainInvalid("delegation chain too long")
    pub = keys.get(env.sender)
    if pub is None:
        raise UnknownSender(env.sender)
    if content_hash(env.content) != env.content_hash:
        raise ContentTampered(env.task_id)
    try:
        pub.verify(bytes.fromhex(env.signature), env.signing_bytes())
    except (InvalidSignature, ValueError):
        raise BadSignature(env.request_id)
    if env.receiver != receiver:
        raise WrongReceiver(f"{env.receiver} != {receiver}")
    if now > env.expires_at or now < env.issued_at:
        raise Expired(env.request_id)
    if seen is not None and env.request_id in seen:
        raise Replay(env.request_id)
    if env.parent is not None:
        parent = Envelope.from_dict(env.parent)
        if parent.receiver != env.sender or parent.task_id != env.task_id:
            raise ChainInvalid("parent was not addressed to the sender of this task")
        verify(parent, keys, parent.receiver, now, None, _depth + 1)
        if not env.scope.narrows(parent.scope):
            raise ScopeWidened(env.request_id)
    if seen is not None:
        seen.add(env.request_id)


@dataclass
class SignedResult:
    """A member's result, bound to the task it answers."""

    task_id: str
    request_id: str
    signer: str
    result_hash: str
    signature: str = field(default="")

    def signing_bytes(self) -> bytes:
        return json.dumps(
            [self.task_id, self.request_id, self.signer, self.result_hash],
            separators=(",", ":"),
        ).encode("utf-8")
