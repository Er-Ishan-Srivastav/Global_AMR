"""Zero-dependency local BM25 document retriever for Wave 2 grounded assistant.

Indexes versioned repository markdown documentation (README, architecture, data dictionary,
Gold register, cloud deployment guide, and extraction notes) by heading section.
No external LLM API, no network call, no vector-database service required.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from amr_platform.config import PROJECT_ROOT

_TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9_\-./]*")
_STOPWORDS = frozenset(
    {
        "the",
        "and",
        "for",
        "with",
        "that",
        "this",
        "from",
        "are",
        "was",
        "were",
        "what",
        "which",
        "how",
        "does",
        "did",
        "can",
        "about",
        "into",
        "over",
        "your",
        "have",
        "has",
        "its",
        "not",
        "but",
        "all",
        "any",
        "show",
        "tell",
        "explain",
    }
)

INDEXED_DOC_GLOBS: tuple[str, ...] = (
    "README.md",
    "docs/architecture.md",
    "docs/data_dictionary.md",
    "docs/GOLD_MODEL_TO_MART_REGISTER.md",
    "docs/cloud_deployment.md",
    "docs/DEMO_STATUS_2026-12-31.md",
    "docs/extraction_notes/*.md",
)


@dataclass(frozen=True)
class DocChunk:
    doc_path: str
    heading: str
    text: str
    tokens: tuple[str, ...]


def _tokenize(text: str) -> list[str]:
    return [t for t in _TOKEN_RE.findall(text.casefold()) if len(t) > 1 and t not in _STOPWORDS]


def _chunk_markdown(doc_path: str, content: str) -> list[DocChunk]:
    chunks: list[DocChunk] = []
    heading = "Overview"
    buf: list[str] = []

    def flush() -> None:
        raw = "\n".join(buf).strip()
        if len(raw) < 40:
            return
        # Cap individual chunk length so excerpts stay crisp and citable
        excerpt = raw[:900].strip()
        toks = tuple(_tokenize(f"{heading} {excerpt}"))
        if toks:
            chunks.append(DocChunk(doc_path=doc_path, heading=heading, text=excerpt, tokens=toks))

    for line in content.splitlines():
        if line.startswith("## ") or line.startswith("### "):
            flush()
            heading = re.sub(r"^#{2,3}\s+", "", line).strip()
            buf = []
        else:
            buf.append(line)
    flush()
    return chunks


def build_doc_chunks(root: Path = PROJECT_ROOT) -> list[DocChunk]:
    chunks: list[DocChunk] = []
    seen: set[Path] = set()
    for pattern in INDEXED_DOC_GLOBS:
        for path in sorted(root.glob(pattern)):
            if path in seen or not path.is_file():
                continue
            seen.add(path)
            rel = path.relative_to(root).as_posix()
            try:
                content = path.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            chunks.extend(_chunk_markdown(rel, content))
    return chunks


@lru_cache(maxsize=1)
def _cached_default_chunks() -> tuple[DocChunk, ...]:
    return tuple(build_doc_chunks(PROJECT_ROOT))


def search_docs_bm25(
    query: str,
    *,
    chunks: list[DocChunk] | tuple[DocChunk, ...] | None = None,
    top_k: int = 3,
    k1: float = 1.5,
    b: float = 0.75,
) -> list[dict[str, object]]:
    """Return top_k BM25-ranked documentation sections with file#heading citations."""
    corpus = chunks if chunks is not None else _cached_default_chunks()
    q_tokens = _tokenize(query)
    if not corpus or not q_tokens:
        return []

    n_docs = len(corpus)
    avgdl = sum(len(c.tokens) for c in corpus) / n_docs
    df: Counter[str] = Counter()
    for c in corpus:
        for term in set(c.tokens):
            df[term] += 1

    scored: list[tuple[float, DocChunk]] = []
    for c in corpus:
        tf = Counter(c.tokens)
        dl = len(c.tokens)
        score = 0.0
        for qt in q_tokens:
            freq = tf.get(qt, 0)
            if freq == 0:
                continue
            doc_freq = df.get(qt, 0)
            idf = math.log(1.0 + (n_docs - doc_freq + 0.5) / (doc_freq + 0.5))
            denom = freq + k1 * (1.0 - b + b * dl / max(avgdl, 1.0))
            score += idf * (freq * (k1 + 1.0)) / denom
        if score > 0:
            scored.append((score, c))

    scored.sort(key=lambda item: item[0], reverse=True)
    return [
        {
            "citation": f"{chunk.doc_path}#{re.sub(r'[^a-z0-9]+', '-', chunk.heading.casefold()).strip('-')}",
            "doc_path": chunk.doc_path,
            "heading": chunk.heading,
            "score": round(score, 3),
            "excerpt": chunk.text,
        }
        for score, chunk in scored[:top_k]
    ]
