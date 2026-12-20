"""AI reliability layer tests.

These use fake chat-completion clients, so no network, key or model is needed.
They pin retries, fallback order, JSON repair and the promise that a key never
appears in a description or an error message.
"""
import asyncio
from types import SimpleNamespace

import pytest

import ai_provider


class _Completions:
    def __init__(self, behaviours):
        self.behaviours = list(behaviours)
        self.calls = []

    async def create(self, **kwargs):
        self.calls.append(kwargs)
        if not self.behaviours:
            raise AssertionError("unexpected extra AI call")
        behaviour = self.behaviours.pop(0)
        if isinstance(behaviour, Exception):
            raise behaviour
        return behaviour


class _Client:
    def __init__(self, behaviours):
        self.completions = _Completions(behaviours)
        self.chat = SimpleNamespace(completions=self.completions)


def _response(text):
    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=text))],
        usage=SimpleNamespace(prompt_tokens=11, completion_tokens=7),
    )


def _profile(name="test", model="test-model", retries=2):
    return ai_provider.AIProfile(
        name=name,
        base_url="https://provider.invalid/v1",
        api_key="super-secret-key",
        model=model,
        timeout_seconds=5,
        max_retries=retries,
    )


def _run(provider, prompt="hello"):
    return asyncio.run(provider.generate("system", prompt))


def test_profiles_prefer_openrouter_then_custom_then_openai_then_ollama():
    openrouter = ai_provider.build_profiles({
        "OPENROUTER_API_KEY": "or-key",
        "OPENAI_API_KEY": "openai-key",
    })
    assert openrouter[0].name == "openrouter"
    assert openrouter[0].base_url == ai_provider.OPENROUTER_BASE_URL

    custom = ai_provider.build_profiles({
        "OPENAI_API_KEY": "key",
        "OPENAI_BASE_URL": "https://example.invalid/v1",
        "OPENAI_MODEL": "custom-model",
    })
    assert custom[0].base_url == "https://example.invalid/v1"
    assert custom[0].model == "custom-model"

    openai = ai_provider.build_profiles({"OPENAI_API_KEY": "key"})
    assert openai[0].name == "openai"
    assert openai[0].base_url == ai_provider.OPENAI_BASE_URL
    assert openai[0].model == ai_provider.DEFAULT_OPENAI_MODEL

    ollama = ai_provider.build_profiles({})
    assert ollama[0].name == "ollama"
    assert ollama[0].base_url == ai_provider.OLLAMA_BASE_URL


def test_fallback_model_is_added_as_a_second_profile():
    profiles = ai_provider.build_profiles({
        "OPENAI_API_KEY": "key",
        "OPENAI_MODEL": "primary-model",
        "AI_FALLBACK_MODEL": "backup-model",
    })
    assert len(profiles) == 2
    assert profiles[1].model == "backup-model"
    assert profiles[1].label == "fallback"

    partial = ai_provider.build_profiles({
        "OPENAI_API_KEY": "key",
        "AI_FALLBACK_BASE_URL": "https://fallback.invalid/v1",
    })
    assert len(partial) == 1


def test_transient_failure_is_retried_then_succeeds_and_usage_is_counted():
    err = TimeoutError("slow provider")
    client = _Client([err, err, _response("answer")])
    provider = ai_provider.AIProvider([_profile(retries=2)], clients=[client], backoff_seconds=0)

    result = _run(provider)

    assert result == "answer"
    assert len(client.completions.calls) == 3
    assert provider.usage.calls == 1
    assert provider.usage.failures == 2
    assert provider.usage.prompt_tokens == 11
    assert provider.usage.completion_tokens == 7


def test_authentication_error_is_not_retried():
    class AuthError(Exception):
        status_code = 401

    client = _Client([AuthError("bad key")])
    provider = ai_provider.AIProvider([_profile(retries=3)], clients=[client], backoff_seconds=0)

    with pytest.raises(ai_provider.AIAuthError):
        _run(provider)

    assert len(client.completions.calls) == 1


def test_fallback_profile_is_used_after_the_primary_is_exhausted():
    primary = _Client([TimeoutError("down"), TimeoutError("down")])
    fallback = _Client([_response("from fallback")])
    provider = ai_provider.AIProvider(
        [_profile(name="primary", retries=1), _profile(name="fallback", retries=0)],
        clients=[primary, fallback],
        backoff_seconds=0,
    )

    assert _run(provider) == "from fallback"
    assert len(primary.completions.calls) == 2
    assert len(fallback.completions.calls) == 1


def test_exhausted_provider_raises_a_safe_error_without_the_key():
    client = _Client([TimeoutError("down"), TimeoutError("down")])
    provider = ai_provider.AIProvider([_profile(retries=1)], clients=[client], backoff_seconds=0)

    with pytest.raises(ai_provider.AITimeoutError) as exc_info:
        _run(provider)

    text = str(exc_info.value)
    assert "super-secret-key" not in text
    assert "timed out" in text.lower()


def test_empty_response_is_retried_once():
    client = _Client([_response(""), _response("second try")])
    provider = ai_provider.AIProvider([_profile(retries=1)], clients=[client], backoff_seconds=0)

    assert _run(provider) == "second try"
    assert len(client.completions.calls) == 2


def test_generate_json_repairs_malformed_output():
    client = _Client([_response("not json"), _response('{"weeks": []}')])
    provider = ai_provider.AIProvider([_profile(retries=0)], clients=[client], backoff_seconds=0)

    data = asyncio.run(provider.generate_json("system", "prompt", validator=lambda value: value.get("weeks")))

    assert data == {"weeks": []}
    assert len(client.completions.calls) == 2
    assert "corrected JSON" in client.completions.calls[1]["messages"][1]["content"]


def test_generate_json_raises_after_a_failed_repair():
    client = _Client([_response("nope"), _response("still nope")])
    provider = ai_provider.AIProvider([_profile(retries=0)], clients=[client], backoff_seconds=0)

    with pytest.raises(ai_provider.AIInvalidJSONError):
        asyncio.run(provider.generate_json("system", "prompt", max_repairs=1))


def test_generate_json_runs_the_validator_and_rejects_bad_shapes():
    client = _Client([_response('{"weeks": []}'), _response('{"weeks": []}')])
    provider = ai_provider.AIProvider([_profile(retries=0)], clients=[client], backoff_seconds=0)

    def validator(data):
        raise ValueError("weeks must not be empty")

    with pytest.raises(ai_provider.AIInvalidJSONError):
        asyncio.run(provider.generate_json("system", "prompt", validator=validator))


class _Stream:
    def __init__(self, chunks, fail_after=None):
        self.chunks = chunks
        self.fail_after = fail_after

    async def _gen(self):
        for index, chunk in enumerate(self.chunks):
            if self.fail_after is not None and index >= self.fail_after:
                raise RuntimeError("stream broke")
            yield SimpleNamespace(choices=[SimpleNamespace(delta=SimpleNamespace(content=chunk))])

    def __aiter__(self):
        return self._gen()


class _StreamClient:
    def __init__(self, stream):
        self.stream = stream
        self.completions = SimpleNamespace()

        async def create(**kwargs):
            return self.stream

        self.completions.create = create
        self.chat = SimpleNamespace(completions=self.completions)


def test_stream_yields_text_chunks():
    client = _StreamClient(_Stream(["Hel", "lo"]))
    provider = ai_provider.AIProvider([_profile()], clients=[client], backoff_seconds=0)

    async def collect():
        return [chunk async for chunk in provider.stream("system", "prompt")]

    assert asyncio.run(collect()) == ["Hel", "lo"]


def test_stream_failure_after_text_is_not_retried():
    client = _StreamClient(_Stream(["partial", "never"], fail_after=1))
    provider = ai_provider.AIProvider([_profile(retries=2)], clients=[client], backoff_seconds=0)

    async def collect():
        return [chunk async for chunk in provider.stream("system", "prompt")]

    with pytest.raises(ai_provider.AIUnavailableError):
        asyncio.run(collect())


def test_describe_never_includes_the_api_key():
    provider = ai_provider.AIProvider([_profile()], clients=[_Client([])], backoff_seconds=0)
    description = provider.describe()
    assert description["configured"] is True
    assert "super-secret-key" not in str(description)
    assert description["profiles"][0]["model"] == "test-model"
