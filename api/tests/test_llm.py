from unittest.mock import Mock

import pytest

from app import llm


@pytest.mark.parametrize(
    ("provider", "client"), [("groq", "ChatGroq"), ("google", "ChatGoogleGenerativeAI")]
)
def test_provider(monkeypatch, provider, client):
    monkeypatch.setenv(provider.upper() + "_API_KEY", "dummy")
    stub = Mock()
    stub.return_value.invoke.return_value.text = (
        "```sql\nSELECT * FROM transactions\n```"
    )
    monkeypatch.setattr(llm, client, stub)
    tokens = []
    stub.return_value.invoke.return_value.usage_metadata = {"total_tokens": 123}
    assert (
        llm.generate_sql("question", provider=provider, observe=tokens.append)
        == "SELECT * FROM transactions"
    )
    assert tokens == [123]
    assert stub.call_args.kwargs["model"] == llm.model_name(provider)
    assert stub.call_args.kwargs["max_tokens"] == 256
    stub.return_value.invoke.side_effect = RuntimeError("secret")
    with pytest.raises(llm.ModelUnavailable) as error:
        llm.generate_sql("question", provider=provider)
    assert "secret" not in str(error.value)
