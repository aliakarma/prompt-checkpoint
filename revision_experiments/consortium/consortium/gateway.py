"""A member's consortium gateway: holds its key, knows its peers, signs and verifies."""
from __future__ import annotations

import time
from typing import Callable, Dict, Optional, Set

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)

from . import envelope as E
from .envelope import Envelope, Scope, SignedResult


class Gateway:
    def __init__(
        self,
        member_id: str,
        key: Ed25519PrivateKey,
        peers: Optional[Dict[str, Ed25519PublicKey]] = None,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self.member_id = member_id
        self._key = key
        self.public_key = key.public_key()
        self.peers: Dict[str, Ed25519PublicKey] = dict(peers or {})
        self.clock = clock
        # shortcut: in-memory replay cache, it resets on restart. Persist it
        # before any run that spans restarts.
        self.seen: Set[str] = set()

    def keys(self) -> Dict[str, Ed25519PublicKey]:
        return {**self.peers, self.member_id: self.public_key}

    def send(
        self,
        content: str,
        receiver: str,
        scope: Scope,
        *,
        parent: Optional[Envelope] = None,
        **kw,
    ) -> Envelope:
        if parent is not None:
            if parent.receiver != self.member_id:
                raise E.ChainInvalid("can only re-delegate a task addressed to this member")
            if not scope.narrows(parent.scope):
                raise E.ScopeWidened("re-delegation may not widen scope")
            kw.setdefault("task_id", parent.task_id)
            kw["parent"] = parent.to_dict()
        env = E.make_envelope(
            sender=self.member_id, receiver=receiver, scope=scope,
            content=content, now=self.clock(), **kw,
        )
        return E.sign(env, self._key)

    def receive(self, env: Envelope) -> Envelope:
        """Verify an inbound request. Raises an EnvelopeError subclass on rejection."""
        E.verify(env, self.keys(), self.member_id, self.clock(), self.seen)
        return env

    def sign_result(self, env: Envelope, result: str) -> SignedResult:
        res = SignedResult(env.task_id, env.request_id, self.member_id, E.content_hash(result))
        res.signature = self._key.sign(res.signing_bytes()).hex()
        return res

    def verify_result(self, res: SignedResult, env: Envelope, result: str) -> bool:
        pub = self.peers.get(res.signer)
        if pub is None or res.task_id != env.task_id or res.request_id != env.request_id:
            return False
        if res.signer != env.receiver or res.result_hash != E.content_hash(result):
            return False
        try:
            pub.verify(bytes.fromhex(res.signature), res.signing_bytes())
        except (InvalidSignature, ValueError):
            return False
        return True
