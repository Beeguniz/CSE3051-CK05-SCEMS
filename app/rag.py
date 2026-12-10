"""Retrieval-augmented answers for SCEMS project knowledge.

The retriever is deliberately usable without Ollama so CI and offline demos
remain reproducible. Ollama is only used to phrase an answer from retrieved
chunks; it is not allowed to invent sources or bypass the retrieval threshold.
"""

from __future__ import annotations

import json
import math
import os
import re
import unicodedata
from collections import Counter
from functools import lru_cache
from pathlib import Path
from typing import Any

from app import llm

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_TOP_K = 3
DEFAULT_THRESHOLD = 0.08
SOURCE_FILES = (
    "AGENTS.md",
    "spec.md",
    "docs/SRS.md",
    "docs/kien_truc.md",
    "docs/chi_so.md",
    "docs/data_card.md",
    "docs/agent.md",
    "docs/automation.md",
    "docs/ho_so_quan_tri.md",
    "docs/roi.md",
    "docs/huong_dan_su_dung.md",
)
STOPWORDS = set("là và có cho của trong theo một những các với được hiện tại hãy như nào bao nhiêu gì".split())


DOMAIN_TERMS = set(
    "scems energy management nang luong dien kwh kw building room toa phong "
    "occupancy waste lang phi alert canh bao detection event weekly report roi "
    "llm ollama rag agent tool api dashboard ci github pull request branch test "
    "governance privacy dataset metric automation fallback sql"
    .split()
)


def _normalize(value: str) -> str:
    return unicodedata.normalize("NFC", value.casefold())


def _tokens(value: str) -> list[str]:
    return [token for token in re.findall(r"[\w]+", _normalize(value)) if token not in STOPWORDS]


def _query_tokens(value: str) -> Counter[str]:
    tokens = _tokens(value)
    token_set = set(tokens)
    expansions: list[str] = []
    if {"ci", "pull", "request"}.intersection(token_set):
        expansions.extend("agents workflow branch review test".split())
    if {"rieng", "tu", "luu", "tru", "quan", "tri"}.intersection(token_set):
        expansions.extend("privacy retention governance ho so quan tri".split())
    return Counter(tokens + expansions)


def _chunks(path: Path) -> list[dict[str, str]]:
    text = path.read_text(encoding="utf-8")
    headings = list(re.finditer(r"(?m)^#{1,3}\s+.+$", text))
    if not headings:
        return [{"source": path.as_posix(), "heading": path.name, "text": text[:1800]}]
    output: list[dict[str, str]] = []
    for index, match in enumerate(headings):
        end = headings[index + 1].start() if index + 1 < len(headings) else len(text)
        body = text[match.start():end].strip()
        if body:
            output.append({
                "source": path.as_posix(),
                "heading": match.group(0).strip("# "),
                "text": body[:1800],
            })
    return output


def _corpus_version() -> tuple[tuple[str, int], ...]:
    versions = []
    for relative in SOURCE_FILES:
        path = PROJECT_ROOT / relative
        if path.exists():
            versions.append((relative, path.stat().st_mtime_ns))
    return tuple(versions)


@lru_cache(maxsize=4)
def build_index(version: tuple[tuple[str, int], ...] | None = None) -> dict[str, Any]:
    del version
    chunks = []
    for relative in SOURCE_FILES:
        path = PROJECT_ROOT / relative
        if path.exists():
            chunks.extend(_chunks(path))
    document_frequency = Counter()
    for chunk in chunks:
        document_frequency.update(set(_tokens(chunk["text"])))
    total = len(chunks) or 1
    idf = {token: math.log((1 + total) / (1 + count)) + 1 for token, count in document_frequency.items()}
    return {"chunks": chunks, "idf": idf}


def retrieve(question: str, top_k: int = DEFAULT_TOP_K) -> list[dict[str, Any]]:
    if not question.strip():
        return []
    index = build_index(_corpus_version())
    query_tokens = _query_tokens(question)
    scored = []
    for chunk in index["chunks"]:
        tokens = Counter(_tokens(chunk["text"]))
        if not tokens:
            continue
        score = sum(
            min(query_count, tokens[token]) * index["idf"].get(token, 1.0)
            for token, query_count in query_tokens.items()
        )
        if "privacy" in query_tokens and "ho_so_quan_tri" in chunk["source"]:
            score += 2.0
        norm = math.sqrt(sum(value * value for value in tokens.values()))
        score = score / norm if norm else 0.0
        scored.append({"score": round(score, 4), **chunk})
    return sorted(scored, key=lambda item: (-item["score"], item["source"], item["heading"]))[:top_k]


def _fallback(question: str, retrieved: list[dict[str, Any]]) -> dict[str, Any]:
    snippets = [
        f"[S{index}] {item['heading']}: {item['text'][:500]}"
        for index, item in enumerate(retrieved, start=1)
    ]
    return {
        "status": "ok",
        "mode": "offline_extractive",
        "answer": "Dựa trên tài liệu SCEMS:\n" + "\n\n".join(snippets),
        "sources": [
            {"id": f"S{index}", "source": item["source"], "heading": item["heading"], "score": item["score"]}
            for index, item in enumerate(retrieved, start=1)
        ],
        "grounded": True,
        "question": question,
    }


def answer(question: str, top_k: int = DEFAULT_TOP_K, threshold: float = DEFAULT_THRESHOLD) -> dict[str, Any]:
    # Generic words can inflate a lexical score, so require SCEMS vocabulary
    # before searching the corpus and presenting a grounded answer.
    if not set(_tokens(question)).intersection(DOMAIN_TERMS):
        return {
            "status": "refused",
            "mode": "out_of_scope",
            "answer": "Câu hỏi chưa đủ liên quan đến tài liệu SCEMS để trả lời có căn cứ.",
            "sources": [],
            "grounded": True,
            "question": question,
        }
    retrieved = retrieve(question, top_k)
    if not retrieved or retrieved[0]["score"] < threshold:
        return {
            "status": "refused",
            "mode": "retrieval_threshold",
            "answer": "Câu hỏi chưa đủ liên quan đến tài liệu SCEMS để trả lời có căn cứ.",
            "sources": [],
            "grounded": True,
            "question": question,
        }

    fallback = _fallback(question, retrieved)
    if os.getenv("SCEMS_RAG_USE_OLLAMA", "0") != "1":
        return fallback
    context = "\n\n".join(f"[S{i}] {item['text']}" for i, item in enumerate(retrieved, start=1))
    prompt = (
        "Bạn là trợ lý tài liệu SCEMS. Chỉ trả lời dựa trên CONTEXT, không bịa. "
        "Trích ít nhất một nguồn dạng [S1]. Nếu context không đủ, nói không đủ dữ liệu.\n"
        f"CONTEXT:\n{context}\nCÂU HỎI: {question}"
    )
    try:
        text = llm.call_ollama(prompt)
        citations = set(re.findall(r"\[S(\d+)\]", text))
        if citations:
            fallback.update({"mode": "ollama_grounded", "answer": text, "model_output": True})
    except Exception:
        pass
    return fallback
