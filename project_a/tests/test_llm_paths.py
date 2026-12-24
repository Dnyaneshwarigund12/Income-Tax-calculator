import inspect

import pytest

from project_a.llm.client import LlmUnavailable, generate
from project_a.llm_compile import compile_rules
from project_a.llm_query import compute as llm_query


def test_query_time_llm_does_not_call_the_hand_engine():
    source = inspect.getsource(llm_query)
    assert "compute_tax" not in source
    assert "project_a.engine" not in source


def test_gemini_paths_fail_closed_without_a_key(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_GENAI_API_KEY", raising=False)
    with pytest.raises(LlmUnavailable):
        generate("Return JSON only.")
    with pytest.raises(LlmUnavailable):
        llm_query.compute_with_llm(
            {"tax_year": "2024-25", "age": 32, "resident": True, "basic_salary": 1200000}
        )
    with pytest.raises(LlmUnavailable):
        compile_rules.compile_year("2024-25")
