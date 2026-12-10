from app import rag


def test_retrieve_returns_scems_sources():
    result = rag.retrieve("LLM fallback và Ollama", top_k=3)
    assert result
    assert any("docs/" in item["source"] or item["source"] == "spec.md" for item in result)


def test_rag_answers_with_citations_in_offline_mode(monkeypatch):
    monkeypatch.delenv("SCEMS_RAG_USE_OLLAMA", raising=False)
    result = rag.answer("agent allowlist và confirmation", top_k=3, threshold=0)
    assert result["status"] == "ok"
    assert result["grounded"] is True
    assert result["sources"]
    assert "[S1]" in result["answer"]


def test_rag_refuses_unrelated_question():
    result = rag.answer("công thức nấu phở", top_k=3)
    assert result["status"] == "refused"
    assert result["sources"] == []


def test_rag_ollama_output_requires_citation(monkeypatch):
    monkeypatch.setenv("SCEMS_RAG_USE_OLLAMA", "1")
    monkeypatch.setattr(rag.llm, "call_ollama", lambda prompt: "Câu trả lời không có nguồn")
    result = rag.answer("CI và pull request", top_k=3, threshold=0)
    assert result["mode"] == "offline_extractive"


def test_rag_accepts_grounded_ollama_output(monkeypatch):
    monkeypatch.setenv("SCEMS_RAG_USE_OLLAMA", "1")
    monkeypatch.setattr(rag.llm, "call_ollama", lambda prompt: "CI được chạy trên PR [S1].")
    result = rag.answer("CI pull request", top_k=3, threshold=0)
    assert result["mode"] == "ollama_grounded"
    assert result["answer"] == "CI được chạy trên PR [S1]."
