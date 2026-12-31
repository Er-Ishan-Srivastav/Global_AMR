"""Optional grounded LLM synthesis layer for the Global AMR Evidence Assistant.

Design invariants:
  - Strictly OPT-IN via LLM_PROVIDER=ollama (free local) or LLM_PROVIDER=openai_compat.
  - Zero mandatory paid services, zero new pip dependencies (uses stdlib urllib).
  - Never invoked before clinical prescribing/diagnosis refusal checks.
  - Only receives verified, allowlisted DuckDB Gold rows or local BM25 doc excerpts.
  - Fails gracefully to the deterministic grounded response if no LLM endpoint is reachable.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any

SYSTEM_PROMPT = (
    "You are the Global AMR Data Hub research assistant. "
    "Answer ONLY using the provided VERIFIED_EVIDENCE JSON. "
    "Do NOT invent numbers, sources, or studies. "
    "Preserve exact grains and denominators: clinical surveillance, AST observations, "
    "antimicrobial consumption (DDD), genomic gene hits (incl. zero-hit isolates), "
    "contig co-occurrence (descriptive/non-causal), ICMR % Susceptible (S%, NOT % Resistant), "
    "and CARD/ARO reference vocabulary must never be blended. "
    "NEVER diagnose, prescribe, recommend doses, or forecast outbreaks. "
    "Cite every file/table source explicitly in your concise answer."
)


def _post_json(
    url: str, payload: dict[str, Any], headers: dict[str, str], timeout_s: float = 20.0
) -> dict[str, Any]:
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json", **headers},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout_s) as resp:
        return json.loads(resp.read().decode("utf-8"))


def synthesize_grounded_answer(
    question: str,
    evidence_summary: str,
    evidence_rows: list[dict[str, Any]],
    citations: list[str],
    *,
    timeout_s: float = 20.0,
) -> tuple[str, str] | None:
    """Optionally synthesize a grounded prose answer using local Ollama or OpenAI-compat API.

    Returns ``(synthesized_text, provider_label)`` or ``None`` if disabled/unreachable.
    """
    provider = os.environ.get("LLM_PROVIDER", "none").strip().casefold()
    if provider in {"", "none", "mock", "off"}:
        return None

    context_payload = json.dumps(
        {
            "summary": evidence_summary[:2500],
            "sample_rows": evidence_rows[:12],
            "citations": citations[:8],
        },
        ensure_ascii=False,
    )
    user_msg = f"QUESTION:\n{question}\n\nVERIFIED_EVIDENCE:\n{context_payload}"

    try:
        if provider == "ollama":
            base = os.environ.get("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
            if base.endswith("/v1"):
                base = base[:-3]
            model = os.environ.get("OLLAMA_MODEL", "llama3.2").strip()
            resp = _post_json(
                f"{base}/api/chat",
                {
                    "model": model,
                    "stream": False,
                    "messages": [
                        {"role": "system", "content": SYSTEM_PROMPT},
                        {"role": "user", "content": user_msg},
                    ],
                },
                headers={},
                timeout_s=timeout_s,
            )
            content = ((resp.get("message") or {}).get("content") or "").strip()
            if content:
                return content, f"ollama:{model}"
            return None

        if provider in {"openai_compat", "openai"}:
            base = os.environ.get("LLM_BASE_URL", "https://api.openai.com/v1").rstrip("/")
            api_key = os.environ.get("LLM_API_KEY", "").strip()
            model = os.environ.get("LLM_MODEL", "gpt-4o-mini").strip()
            if not api_key and "127.0.0.1" not in base and "localhost" not in base:
                return None
            headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
            resp = _post_json(
                f"{base}/chat/completions",
                {
                    "model": model,
                    "temperature": 0.1,
                    "messages": [
                        {"role": "system", "content": SYSTEM_PROMPT},
                        {"role": "user", "content": user_msg},
                    ],
                },
                headers=headers,
                timeout_s=timeout_s,
            )
            choices = resp.get("choices") or []
            if choices:
                content = ((choices[0].get("message") or {}).get("content") or "").strip()
                if content:
                    return content, f"openai_compat:{model}"
            return None
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError, ValueError):
        return None

    return None
