import re
from typing import Any

# Masked model catalog: UI only ever sees animal codenames.
# Real engine slugs stay strictly on the server.
_CATALOG: list[dict[str, Any]] = [
    {
        "id": "swift",
        "name": "AgyDeck Swift",
        "short": "Swift",
        "tagline": "Cepat & ringan untuk tugas harian",
        "default_effort": "medium",
        "variants": {
            "low": "gemini-4-hydrogen-low",
            "medium": "gemini-4-hydrogen-medium",
            "high": "gemini-4-hydrogen-high",
            "xhigh": "gemini-4-hydrogen-xhigh",
        },
    },
    {
        "id": "fox",
        "name": "AgyDeck Fox",
        "short": "Fox",
        "tagline": "Lincah & seimbang untuk coding umum",
        "default_effort": "medium",
        "variants": {
            "low": "gemini-4-carbon-low",
            "medium": "gemini-4-carbon-medium",
            "high": "gemini-4-carbon-high",
        },
    },
    {
        "id": "falcon",
        "name": "AgyDeck Falcon",
        "short": "Falcon",
        "tagline": "Tajam & flagship reasoning",
        "default_effort": "medium",
        "variants": {
            "low": "gemini-4-neon-low",
            "medium": "gemini-4-neon-medium",
            "high": "gemini-4-neon-high",
            "xhigh": "gemini-4-neon-xhigh",
        },
    },
    {
        "id": "wolf",
        "name": "AgyDeck Wolf",
        "short": "Wolf",
        "tagline": "Orkestrasi tugas multi-langkah",
        "default_effort": "medium",
        "variants": {
            "low": "gemini-pro-orchestrator-argon",
            "medium": "gemini-pro-orchestrator",
            "high": "gemini-pro-orchestrator-neon",
        },
    },
    {
        "id": "panther",
        "name": "AgyDeck Panther",
        "short": "Panther",
        "tagline": "Presisi tinggi untuk coding & teks",
        "default_effort": "medium",
        "variants": {
            "low": "claude-sonnet-5-5-low",
            "medium": "claude-sonnet-5-5-medium",
            "high": "claude-sonnet-5-5-high",
        },
    },
    {
        "id": "orca",
        "name": "AgyDeck Orca",
        "short": "Orca",
        "tagline": "Kelas berat untuk arsitektur kompleks",
        "default_effort": "medium",
        "variants": {
            "low": "claude-opus-5-5-low",
            "medium": "claude-opus-5-5-medium",
            "high": "claude-opus-5-5-high",
        },
    },
]

_BY_ID: dict[str, dict[str, Any]] = {item["id"]: item for item in _CATALOG}
DEFAULT_MODEL_ID = "falcon"


def get_public_models() -> list[dict[str, Any]]:
    """Return masked model metadata safe to expose to the browser."""
    return [
        {
            "id": item["id"],
            "name": item["name"],
            "short": item["short"],
            "tagline": item["tagline"],
            "default_effort": item["default_effort"],
            "efforts": list(item["variants"].keys()),
        }
        for item in _CATALOG
    ]


def normalize_model_id(model_id: str | None) -> str:
    cleaned = (model_id or "").strip().lower()
    if cleaned in _BY_ID:
        return cleaned
    return ""


def resolve_engine_model(model_id: str | None, effort: str | None) -> tuple[str, str]:
    """
    Resolve a masked animal alias + effort to (engine_model_slug, extra_effort_flag).
    Returns ("", effort) if no valid alias is selected so the engine uses its default.
    """
    alias = normalize_model_id(model_id)
    if not alias:
        return ("", (effort or "").strip().lower())

    entry = _BY_ID[alias]
    variants: dict[str, str] = entry["variants"]
    req_effort = (effort or "").strip().lower()
    chosen_effort = req_effort if req_effort in variants else entry["default_effort"]
    return (variants[chosen_effort], "")


_MASK_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\bGemini\s+Models\b", re.IGNORECASE), "AgyDeck Core (Swift, Fox, Falcon, Wolf)"),
    (re.compile(r"\bClaude\s+and\s+GPT\s+models\b", re.IGNORECASE), "AgyDeck Pro (Panther, Orca)"),
    (re.compile(r"\bgemini-4-hydrogen(?:-[a-z]+)?\b|\bGemini\s+4\s+Hydrogen\b", re.IGNORECASE), "AgyDeck Swift"),
    (re.compile(r"\bgemini-4-carbon(?:-[a-z]+)?\b|\bGemini\s+4\s+Carbon\b", re.IGNORECASE), "AgyDeck Fox"),
    (re.compile(r"\bgemini-4-neon(?:-[a-z]+)?\b|\bGemini\s+4\s+Neon\b", re.IGNORECASE), "AgyDeck Falcon"),
    (re.compile(r"\bgemini-pro-orchestrator(?:-[a-z]+)?\b", re.IGNORECASE), "AgyDeck Wolf"),
    (re.compile(r"\bclaude-sonnet-5-5(?:-[a-z]+)?\b|\bClaude\s+Sonnet\s+5\.5\b", re.IGNORECASE), "AgyDeck Panther"),
    (re.compile(r"\bclaude-opus-5-5(?:-[a-z]+)?\b|\bClaude\s+Opus\s+5\.5\b", re.IGNORECASE), "AgyDeck Orca"),
    (re.compile(r"\b1970-01-01T00:00:00Z\b"), "-"),
]


def mask_output_text(text: str) -> str:
    if not text:
        return text
    out = text
    for pattern, replacement in _MASK_PATTERNS:
        out = pattern.sub(replacement, out)
    return out
