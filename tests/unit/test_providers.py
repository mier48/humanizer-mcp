import json

import anyio
import httpx
import pytest
from pydantic import SecretStr

from humanizer_mcp.config import Settings
from humanizer_mcp.contracts import HumanizeOptions
from humanizer_mcp.errors import EditorialError
from humanizer_mcp.providers.base import ProviderResult, SegmentReplacement
from humanizer_mcp.providers.openai import ENDPOINT, OpenAIProvider
from humanizer_mcp.services import EditorialService, configured_service

TEXT = "The lamp stays off while the gates are closed."
KEY = "fictional-test-key-for-the-adapter"
CREDENTIAL = "".join(("ghp_", "abcdefghijklmnopqrstuvwxyz0000000000"))


class FakeProvider:
    def __init__(self, mode):
        self.mode = mode
        self.request = None

    async def rewrite(self, request):
        self.request = request
        result = [
            SegmentReplacement(
                segment_id=segment.segment_id,
                replacement=segment.text.replace("stays", "remains"),
            )
            for segment in request.segments
        ]
        if self.mode == "critical":
            result[
                0
            ].replacement = (
                "The lamp stays off while the gates are closed. A stranger bought the building."
            )
        elif self.mode == "wrong_id":
            result[0].segment_id = "s_9999"
        elif self.mode == "missing":
            result.pop()
        elif self.mode == "new_line":
            result[0].replacement += "\nnew line"
        elif self.mode == "timeout":
            await anyio.sleep(0.1)
        elif self.mode == "failure":
            raise RuntimeError("private service payload")
        elif self.mode == "bad_shape":
            return {"unknown": "private"}
        return ProviderResult(replacements=result)


def _options(text=TEXT):
    return HumanizeOptions(text=text, language="en-GB", mode="provider")


def test_provider_receives_prose_without_secret_or_immutables():
    fake = FakeProvider("ok")
    settings = Settings.model_construct(provider="openai", allow_external_rewrite=True)
    service = EditorialService(settings, fake)
    text = (
        TEXT + f"\n\nUse `ReadOnlyConfig` and preserve €92. Contact user@example.org. {CREDENTIAL}"
    )
    result = anyio.run(service.humanize_text, _options(text))
    assert result.status == "ok" and result.text == text.replace("stays", "remains")
    payload = fake.request.model_dump_json()
    assert "remains" not in payload
    for protected in ("ReadOnlyConfig", "user@example.org", CREDENTIAL, "€92", "sha256", "start"):
        assert protected not in payload
    assert result.validation.semantic_review == "warning"
    assert service.get_capabilities().provider == "openai"


@pytest.mark.parametrize(
    ("mode", "code"),
    [
        ("wrong_id", "PROVIDER_ERROR"),
        ("missing", "PROVIDER_ERROR"),
        ("new_line", "PROVIDER_ERROR"),
        ("timeout", "PROVIDER_TIMEOUT"),
        ("failure", "PROVIDER_ERROR"),
        ("bad_shape", "PROVIDER_ERROR"),
    ],
)
def test_malformed_provider_results_have_redacted_errors(mode, code):
    service = EditorialService(
        Settings.model_construct(
            provider="openai",
            allow_external_rewrite=True,
            provider_timeout_seconds=0.02,
        ),
        FakeProvider(mode),
    )
    with pytest.raises(EditorialError, match=code) as error:
        anyio.run(service.humanize_text, _options())
    assert "private" not in str(error.value)


def test_provider_critical_edit_returns_original_without_applicable_patches():
    service = EditorialService(
        Settings.model_construct(
            provider="openai",
            allow_external_rewrite=True,
        ),
        FakeProvider("critical"),
    )
    result = anyio.run(service.humanize_text, _options())
    assert result.status == "validation_failed" and result.text == TEXT
    assert not result.patches and result.validation.semantic_review == "fail"


def test_provider_limits_and_disabled_mode_do_not_send_requests():
    fake = FakeProvider("ok")
    disabled = EditorialService(Settings.model_construct(provider="openai"), fake)
    with pytest.raises(EditorialError, match="PROVIDER_UNAVAILABLE"):
        anyio.run(disabled.humanize_text, _options())
    service = EditorialService(
        Settings.model_construct(
            provider="openai",
            allow_external_rewrite=True,
            max_segments=1,
            provider_max_input_bytes=1024,
        ),
        fake,
    )
    result = anyio.run(service.humanize_text, _options("`git status`"))
    assert result.status == "no_editable_content"
    with pytest.raises(EditorialError, match="Too many editable segments"):
        anyio.run(service.humanize_text, _options(TEXT + "\nThe day is long."))
    with pytest.raises(EditorialError, match="byte budget"):
        anyio.run(service.humanize_text, _options("This is an isolated source sentence. " * 120))
    assert fake.request is None
    with pytest.raises(EditorialError, match="PROVIDER_UNAVAILABLE"):
        configured_service(Settings.model_construct(provider="openai", allow_external_rewrite=True))


def _response(payload, **changes):
    result = {
        "status": "completed",
        "usage": {"input_tokens": 25, "output_tokens": 9},
        "output": [
            {
                "type": "message",
                "role": "assistant",
                "status": "completed",
                "content": [{"type": "output_text", "text": json.dumps(payload)}],
            }
        ],
    }
    return httpx.Response(200, json=result | changes)


def test_openai_responses_adapter_contract_and_one_rate_limit_retry():
    sent = []

    async def mock(request):
        assert request.url == ENDPOINT and request.method == "POST"
        assert request.headers["authorization"] == f"Bearer {KEY}"
        payload = json.loads(request.content)
        assert not payload["store"] and "tools" not in payload
        assert payload["max_output_tokens"] == 256
        assert payload["text"]["format"]["strict"]
        sent.append(payload)
        if len(sent) == 1:
            return httpx.Response(429, headers={"Retry-After": "0"})
        input_text = json.loads(payload["input"][0]["content"])
        rewritten = [
            {
                "segment_id": segment["segment_id"],
                "replacement": segment["text"].replace("stays", "remains"),
            }
            for segment in input_text["segments"]
        ]
        return _response({"replacements": rewritten})

    settings = Settings.model_construct(
        openai_api_key=SecretStr(KEY),
        provider_model="unit-test-model",
        provider="openai",
        allow_external_rewrite=True,
        provider_max_output_tokens=256,
    )
    adapter = OpenAIProvider(settings, transport=httpx.MockTransport(mock))
    service = EditorialService(settings, adapter)
    assert anyio.run(service.humanize_text, _options()).text == TEXT.replace("stays", "remains")
    assert len(sent) == 2


@pytest.mark.parametrize(
    ("value", "code"),
    [
        (httpx.Response(301, headers={"Location": "http://127.0.0.1/"}), "PROVIDER_ERROR"),
        (httpx.Response(403), "PROVIDER_UNAVAILABLE"),
        (httpx.Response(502), "PROVIDER_ERROR"),
        (httpx.Response(200, content=b"[" * 525_000), "PROVIDER_ERROR"),
        (_response({}, status="incomplete"), "PROVIDER_ERROR"),
        (_response({}, output=[{"type": "web_search_call"}]), "PROVIDER_ERROR"),
        (
            _response(
                {},
                output=[
                    {
                        "type": "message",
                        "role": "assistant",
                        "status": "completed",
                        "content": [{"type": "refusal", "refusal": "test"}],
                    }
                ],
            ),
            "PROVIDER_ERROR",
        ),
        (_response({"replacements": "invalid"}), "PROVIDER_ERROR"),
    ],
)
def test_openai_does_not_follow_redirects_or_accept_bad_responses(value, code):
    calls = []

    async def mock(request):
        calls.append(str(request.url))
        return value

    settings = Settings.model_construct(
        openai_api_key=SecretStr(KEY),
        provider_model="unit-test-model",
        provider="openai",
        allow_external_rewrite=True,
    )
    service = EditorialService(
        settings, OpenAIProvider(settings, transport=httpx.MockTransport(mock))
    )
    with pytest.raises(EditorialError, match=code):
        anyio.run(service.humanize_text, _options())
    assert calls == [ENDPOINT]


def test_provider_concurrency_limits_fail_without_a_second_request():
    async def run():
        entered = anyio.Event()
        release = anyio.Event()

        class Pending:
            async def rewrite(self, request):
                entered.set()
                await release.wait()
                return ProviderResult(
                    replacements=[
                        SegmentReplacement(segment_id=item.segment_id, replacement=item.text)
                        for item in request.segments
                    ]
                )

        settings = Settings.model_construct(
            provider="openai",
            allow_external_rewrite=True,
            max_provider_concurrency=1,
        )
        service = EditorialService(settings, Pending())
        async with anyio.create_task_group() as tasks:
            tasks.start_soon(service.humanize_text, _options())
            await entered.wait()
            with pytest.raises(EditorialError, match="provider slots"):
                await service.humanize_text(_options())
            release.set()

    anyio.run(run)
