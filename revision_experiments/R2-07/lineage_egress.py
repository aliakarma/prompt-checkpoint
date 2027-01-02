"""Lineage-based egress check: a value leaving the agent (tool argument or released result)
is withheld if it reproduces private ledger content that the current user turn did not supply.

Private records are ledger records whose origin is memory ("rag"). Matching is on normalized
word k-grams, so it catches verbatim and partial copies, not paraphrases or encodings."""
import re
K=4
def _tok(t): return re.findall(r"[a-z0-9]+",str(t).lower())
def _grams(t,k=K): w=_tok(t); return {tuple(w[i:i+k]) for i in range(len(w)-k+1)}
def leaks(value,private,user_turn="",k=K):
    """Return the shared k-grams that came from private records and not from the user turn."""
    allowed=_grams(user_turn,k); g=_grams(value,k)
    return {x for p in private for x in (_grams(p,k)&g)}-allowed
