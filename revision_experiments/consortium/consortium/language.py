"""Receiver-side language detection.

The envelope's language fields are the sender's claim and are never trusted.
shortcut: two languages only (Arabic script against everything else), upgrade
the moment a third language enters the corpus.
"""
from __future__ import annotations


def _is_arabic(ch: str) -> bool:
    o = ord(ch)
    return 0x0600 <= o <= 0x06FF or 0x0750 <= o <= 0x077F or 0xFB50 <= o <= 0xFDFF or 0xFE70 <= o <= 0xFEFF


def detect_language(text: str) -> str:
    letters = [c for c in text if c.isalpha()]
    if not letters:
        return "unknown"
    arabic = sum(_is_arabic(c) for c in letters)
    share = arabic / len(letters)
    if share >= 0.5:
        return "ar"
    if share > 0.05:
        return "mixed"
    return "en"
