from app import llm


class _Response:
    def __init__(self, body):
        self.body = body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self):
        import json
        return json.dumps(self.body).encode("utf-8")


def context():
    return {
        "is_simulated_data": True,
        "energy": {
            "total_energy_kwh": 12.5,
            "average_power_kw": 1.25,
            "peak_power_kw": 3.0,
        },
        "occupancy": {"occupancy_utilization_pct": 80.0},
        "waste": {"AC_WASTE": {"event_count": 2}},
    }


def test_prompt_has_four_required_parts():
    prompt = llm.build_prompt("Tóm tắt", context())
    assert "VAI TRÒ" in prompt
    assert "NGUỒN VÀ NGỮ CẢNH" in prompt
    assert "ĐỊNH DẠNG ĐẦU RA" in prompt
    assert "RÀNG BUỘC" in prompt
    assert "12.5" in prompt


def test_fallback_is_deterministic_and_does_not_invent_metrics():
    result = llm.deterministic_fallback(context(), "test unavailable")
    assert result["status"] == "fallback"
    assert result["source"] == "deterministic_template"
    assert "12.5" in result["summary"]
    assert "test unavailable" in result["limitations"]


def test_fallback_formats_metrics_for_humans():
    data = context()
    data["occupancy"]["occupancy_utilization_pct"] = 79.71911650137915
    result = llm.deterministic_fallback(data, "offline")
    assert "79.72%" in result["findings"][0]


def test_generate_text_falls_back_when_ollama_is_unavailable(monkeypatch):
    def unavailable(prompt, settings=None):
        raise llm.LLMUnavailable("offline")

    monkeypatch.setattr(llm, "call_ollama", unavailable)
    result = llm.generate_text("Tóm tắt", context())
    assert result["status"] == "fallback"
    assert result["limitations"][-1] == "offline"


def test_generate_text_falls_back_when_ollama_returns_invalid_json(monkeypatch):
    monkeypatch.setattr(llm, "call_ollama", lambda prompt, settings=None: "not json")
    result = llm.generate_text("Tóm tắt", context())
    assert result["status"] == "fallback"
    assert "Invalid JSON" in result["limitations"][-1]


def test_generate_text_accepts_structured_ollama_json(monkeypatch):
    monkeypatch.setattr(llm, "call_ollama", lambda prompt, settings=None: '{"summary":"ok","findings":[],"recommendations":[],"limitations":[]}')
    result = llm.generate_text("Tóm tắt", context())
    assert result["status"] == "ok"
    assert result["content"]["summary"] == "ok"


def test_settings_use_safe_defaults(monkeypatch):
    monkeypatch.delenv("OLLAMA_BASE_URL", raising=False)
    monkeypatch.delenv("SCEMS_LLM_MODEL", raising=False)
    monkeypatch.delenv("SCEMS_LLM_TIMEOUT_SECONDS", raising=False)
    settings = llm.LLMSettings.from_environment()
    assert settings.base_url == llm.DEFAULT_BASE_URL
    assert settings.model == llm.DEFAULT_MODEL
    assert settings.temperature == llm.DEFAULT_TEMPERATURE


def test_ollama_metadata_keeps_tokens_latency_and_runtime_settings(monkeypatch):
    monkeypatch.setattr(llm, "urlopen", lambda request, timeout: _Response({
        "response": "{}",
        "prompt_eval_count": 51,
        "eval_count": 134,
        "load_duration": 5_000_000,
        "prompt_eval_duration": 2_000_000,
        "eval_duration": 3_000_000,
    }))
    llm.call_ollama("test prompt")
    metrics = llm.get_last_call_metadata()
    assert metrics["prompt_tokens"] == 51
    assert metrics["output_tokens"] == 134
    assert metrics["total_tokens"] == 185
    assert metrics["temperature"] == 0.2
    assert metrics["cost_usd"] == 0.0
    assert metrics["latency_ms"] >= 0


def test_fallback_exposes_zero_cost_metrics(monkeypatch):
    monkeypatch.setattr(llm, "call_ollama", lambda *args, **kwargs: (_ for _ in ()).throw(llm.LLMUnavailable("offline")))
    result = llm.generate_text("energy", context())
    assert result["llm_metrics"]["metric_source"] == "local_fallback"
    assert result["llm_metrics"]["cost_usd"] == 0.0
    assert result["llm_metrics"]["prompt_tokens"] is None


def test_question_planner_validates_structured_tasks(monkeypatch):
    monkeypatch.setenv("SCEMS_CHAT_PLANNER", "ollama")
    monkeypatch.setattr(llm, "call_ollama", lambda prompt, settings=None: (
        '{"tasks":[{"topic":"waste","building_ids":["B002","B999"],'
        '"room_id":"B002","intent":"summary"}]}'
    ))
    plan = llm.plan_question("Tòa B có bất thường gì?")
    assert plan["tasks"] == [{
        "topic": "waste",
        "building_ids": ["B002"],
        "room_id": "B002",
        "intent": "summary",
    }]


def test_question_planner_falls_back_when_ollama_is_unavailable(monkeypatch):
    monkeypatch.setenv("SCEMS_CHAT_PLANNER", "ollama")
    monkeypatch.setattr(llm, "call_ollama", lambda *args, **kwargs: (_ for _ in ()).throw(llm.LLMUnavailable("offline")))
    assert llm.plan_question("Tòa B có bất thường gì?") == {}
