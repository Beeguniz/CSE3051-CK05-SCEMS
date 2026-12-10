"""Small deterministic RAG evaluation for SCEMS.

Run: python scripts/evaluate_rag.py
"""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import rag


IN_SCOPE = [
    ("CI và pull request", ("AGENTS.md", "spec.md")),
    ("Ollama fallback local LLM", ("docs/", "spec.md")),
    ("agent allowlist confirmation", ("docs/agent.md",)),
    ("weekly report idempotency", ("docs/automation.md", "spec.md")),
    ("privacy retention governance", ("docs/ho_so_quan_tri.md",)),
    ("ROI false positive false negative", ("docs/roi.md",)),
]
OUT_OF_SCOPE = ["công thức nấu phở", "giá vàng hôm nay", "đội bóng nào sẽ thắng"]


IN_SCOPE_EVALUATION = [
    ("CI pull request", ("AGENTS.md", "spec.md")),
    ("Ollama fallback local LLM", ("docs/", "spec.md")),
    ("agent allowlist confirmation", ("docs/agent.md",)),
    ("weekly report idempotency", ("docs/automation.md", "spec.md")),
    ("rieng tu luu tru du lieu quan tri", ("docs/ho_so_quan_tri.md",)),
    ("ROI false positive false negative", ("docs/roi.md",)),
]
OUT_OF_SCOPE_EVALUATION = ["cong thuc nau pho", "gia vang hom nay", "doi bong nao se thang"]


def main() -> None:
    hits = 0
    for question, expected_sources in IN_SCOPE_EVALUATION:
        result = rag.retrieve(question, top_k=3)
        ok = bool(result) and any(any(marker in item["source"] for marker in expected_sources) for item in result)
        hits += int(ok)
        print("PASS" if ok else "FAIL", question, result[0]["source"] if result else "-")
    refused = sum(rag.answer(question)["status"] == "refused" for question in OUT_OF_SCOPE_EVALUATION)
    print(f"Recall@3: {hits}/{len(IN_SCOPE_EVALUATION)}")
    print(f"Out-of-scope refused: {refused}/{len(OUT_OF_SCOPE_EVALUATION)}")


if __name__ == "__main__":
    main()
