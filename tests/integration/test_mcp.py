import json
import os
import socket
import subprocess
import sys
import time

import anyio
import httpx
import jsonschema
import pytest
from fastmcp import Client
from fastmcp.client.transports import StdioTransport, StreamableHttpTransport

NAMES = {
    "analyze_text",
    "compute_readability",
    "humanize_text",
    "build_rewrite_plan",
    "validate_rewrite",
    "compare_texts",
    "list_language_rules",
    "list_profiles",
    "get_capabilities",
}
STATIC = "local-test-transport-token-with-over-32-characters"


def _env(**extra):
    return {
        **{
            key: value
            for key, value in os.environ.items()
            if not key.startswith(("HUMANIZER_", "FASTMCP_", "OPENAI_"))
        },
        "HUMANIZER_LOG_LEVEL": "INFO",
        **extra,
    }


@pytest.mark.parametrize("mode", ["legacy", "2026-07-28"])
def test_stdio_tool_discovery_schemas_and_calls(tmp_path, mode):
    async def run():
        transport = StdioTransport(
            command=sys.executable,
            args=["-m", "humanizer_mcp.server", "--transport", "stdio"],
            cwd=str(tmp_path),
            env=_env(),
            keep_alive=False,
            log_file=tmp_path / "server.stderr",
        )
        async with Client(transport, mode=mode, timeout=10) as client:
            tools = {item.name: item for item in await client.list_tools()}
            assert set(tools) == NAMES
            assert client.protocol_version == ("2025-11-25" if mode == "legacy" else mode)
            assert all(tool.output_schema for tool in tools.values())
            assert tools["analyze_text"].annotations.read_only_hint
            assert tools["humanize_text"].annotations.open_world_hint
            assert [item.name for item in await client.list_prompts()] == ["editorial_revision"]
            text = "El guardia anota  el turno en la hoja."
            args = {"text": text, "language": "es-ES"}
            examples = {
                "analyze_text": args,
                "compute_readability": args,
                "humanize_text": args,
                "build_rewrite_plan": args,
                "validate_rewrite": {"original": text, "candidate": text.replace("  ", " ")},
                "compare_texts": {"original": text, "candidate": text.replace("  ", " ")},
                "list_language_rules": {"language": "es-ES", "limit": 1},
                "list_profiles": {},
                "get_capabilities": {},
            }
            for name, arguments in examples.items():
                tool = tools[name]
                jsonschema.validate(arguments, tool.input_schema)
                result = await client.call_tool_mcp(name, arguments)
                assert not result.is_error, [name, result]
                assert result.structured_content["schema_version"] == "1.0"
                jsonschema.validate(result.structured_content, tool.output_schema)
            for name, arguments, code in (
                ("analyze_text", {"text": " "}, "INVALID_ARGUMENT"),
                (
                    "analyze_text",
                    {"text": "sensitive unique marker", "language": "ja"},
                    "UNSUPPORTED_LANGUAGE",
                ),
                ("analyze_text", args | {"format": "html"}, "UNSUPPORTED_FORMAT"),
                ("analyze_text", args | {"outbound": True}, "INVALID_ARGUMENT"),
                (
                    "analyze_text",
                    args | {"constraints": {"preserve_numbers": False}},
                    "INVALID_ARGUMENT",
                ),
                ("humanize_text", args | {"mode": "provider"}, "PROVIDER_UNAVAILABLE"),
            ):
                result = await client.call_tool_mcp(name, arguments)
                assert result.is_error
                assert result.structured_content["error"]["code"] == code
            invalid = await client.call_tool_mcp(
                "validate_rewrite",
                {"original": "Muro de 3 m.", "candidate": "Muro de 9 m."},
            )
            assert invalid.is_error and invalid.structured_content["status"] == "validation_failed"

    anyio.run(run)
    logs = (tmp_path / "server.stderr").read_text()
    assert "sensitive unique marker" not in logs
    assert "El guardia" not in logs
    assert "request_id=" in logs


def test_stdio_stdout_is_protocol_only_and_oversized_frame_is_bounded(tmp_path):
    init = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": "2025-11-25",
            "capabilities": {},
            "clientInfo": {"name": "test", "version": "1"},
        },
    }
    command = [sys.executable, "-m", "humanizer_mcp.server", "--transport", "stdio"]
    good = subprocess.run(
        command,
        input=json.dumps(init).encode() + b"\n",
        capture_output=True,
        cwd=tmp_path,
        env=_env(),
        timeout=12,
        check=True,
    )
    lines = good.stdout.splitlines()
    assert len(lines) == 1
    assert json.loads(lines[0])["result"]["serverInfo"]["name"] == "Humanizer MCP"
    bad = subprocess.run(
        command,
        input=b"x" * 250_000 + b"\n",
        capture_output=True,
        cwd=tmp_path,
        env=_env(HUMANIZER_MAX_CHARS="10"),
        timeout=12,
        check=False,
    )
    assert bad.returncode == 2 and b"LIMIT_EXCEEDED" in bad.stderr and not bad.stdout


@pytest.fixture
def http_server(tmp_path):
    with socket.socket() as test_address:
        test_address.bind(("127.0.0.1", 0))
        port = test_address.getsockname()[1]
    command = [
        sys.executable,
        "-m",
        "humanizer_mcp.server",
        "--transport",
        "http",
        "--host",
        "127.0.0.1",
        "--port",
        str(port),
    ]
    address = f"http://127.0.0.1:{port}"
    environment = _env(
        HUMANIZER_AUTH_MODE="static", HUMANIZER_TOKEN=STATIC, HUMANIZER_MAX_CHARS="1000"
    )
    with (
        (tmp_path / "server.log").open("w+") as logs,
        subprocess.Popen(
            command,
            cwd=tmp_path,
            env=environment,
            stdout=logs,
            stderr=logs,
        ) as process,
    ):
        try:
            with httpx.Client(timeout=0.5, trust_env=False) as http:
                deadline = time.monotonic() + 10
                while time.monotonic() < deadline and process.poll() is None:
                    try:
                        if http.get(f"{address}/healthz").text == "ok\n":
                            break
                    except httpx.HTTPError:
                        pass
                    time.sleep(0.05)
                else:
                    logs.seek(0)
                    pytest.fail(f"HTTP server failed to start: {logs.read()}")
            yield address
        finally:
            process.terminate()
            try:
                process.wait(timeout=12)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=3)


def test_streamable_http_auth_origin_and_limits(http_server):
    url = f"{http_server}/mcp"
    headers = {"Accept": "application/json, text/event-stream", "Authorization": f"Bearer {STATIC}"}
    body = {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}
    with httpx.Client(timeout=5, trust_env=False) as http:
        assert http.post(url, json=body).status_code == 401
        assert (
            http.post(url, json=body, headers={"Authorization": "Bearer incorrect"}).status_code
            == 401
        )
        assert http.post(
            url, json=body, headers=headers | {"Origin": "https://foreign.example"}
        ).status_code in {400, 403}
        assert (
            http.post(url, json=body, headers=headers | {"Host": "rebound.example"}).status_code
            == 421
        )
        assert http.post(url, content=b"x" * 250_000, headers=headers).status_code == 413
        oversized = http.post(
            url, content=iter((b"x" * 100_000, b"x" * 100_000, b"x" * 100_000)), headers=headers
        )
        assert oversized.status_code == 413
        assert (
            http.post(url, content=b"x", headers=headers | {"Content-Encoding": "gzip"}).status_code
            == 400
        )
        assert http.get(f"{http_server}/healthz").text == "ok\n"


@pytest.mark.parametrize("mode", ["legacy", "2026-07-28"])
def test_streamable_http_two_protocol_eras_call_compose_workflow(http_server, mode):
    async def run():
        transport = StreamableHttpTransport(f"{http_server}/mcp", auth=STATIC)
        async with Client(transport, timeout=8, mode=mode) as client:
            assert {item.name for item in await client.list_tools()} == NAMES
            text = "La linterna está apagada y la puerta sigue abierta."
            plan = await client.call_tool_mcp(
                "build_rewrite_plan", {"text": text, "language": "es-ES"}
            )
            assert not plan.is_error
            assert plan.structured_content["editable_segments"][0]["text"] == text
            result = await client.call_tool_mcp(
                "validate_rewrite",
                {
                    "original": text,
                    "candidate": "La linterna está apagada y la puerta permanece abierta.",
                },
            )
            assert result.structured_content["status"] == "ok"
            assert result.structured_content["semantic_review"] == "warning"
            hit_limit = await client.call_tool_mcp("analyze_text", {"text": "x" * 1001})
            assert hit_limit.is_error
            assert hit_limit.structured_content["error"]["code"] == "LIMIT_EXCEEDED"

    anyio.run(run)
