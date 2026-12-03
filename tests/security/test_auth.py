import time
from unittest.mock import AsyncMock

import pytest
from joserfc import jwt
from joserfc.jwk import RSAKey
from pydantic import SecretStr
from starlette.testclient import TestClient

from humanizer_mcp.config import Settings, https_url, validate_http_settings
from humanizer_mcp.errors import EditorialError
from humanizer_mcp.server import ExpiringJWT, create_http_app


@pytest.mark.parametrize(
    "changes",
    [
        {"host": "0.0.0.0"},
        {"host": "bad.example"},
        {"public_url": "http://example.org"},
        {"auth_mode": "static", "token": SecretStr("short")},
        {"auth_mode": "static", "token": SecretStr("!x" * 30)},
        {"auth_mode": "oauth", "public_url": "https://edit.example"},
        {"allowed_origins": ["https://edit.example/"]},
        {
            "auth_mode": "oauth",
            "public_url": "https://edit.example",
            "oauth_issuer": "https://id.example",
            "oauth_jwks_url": "https://id.example/keys",
            "oauth_required_scopes": [],
        },
    ],
)
def test_bad_public_configuration(settings, changes):
    with pytest.raises(EditorialError):
        validate_http_settings(settings.model_copy(update=changes))


@pytest.mark.parametrize(
    "value",
    [
        "https://user@example.com",
        "https://example.com:notport",
        "https://example.com?token=demo",
        "https://example.com/path#fragment",
        "https://example.com/mcp",
        "https://example.com:0",
        "//example.com",
    ],
)
def test_public_base_origin_requires_https_without_embedded_credentials(value):
    with pytest.raises(EditorialError, match="INVALID_ARGUMENT"):
        https_url(value, origin_only=True)


def test_oauth_discovery_and_jwt_claims(monkeypatch):
    issuer = "https://identity.example"
    resource = "https://editor.example/mcp"
    key = RSAKey.generate_key(2048, parameters={"kid": "idp-key"})
    monkeypatch.setattr(
        ExpiringJWT,
        "_fetch_jwks",
        AsyncMock(
            return_value={
                "keys": [key.as_dict(private=False)],
            }
        ),
    )
    settings = Settings(
        transport="http",
        auth_mode="oauth",
        public_url="https://editor.example",
        oauth_issuer=issuer,
        oauth_jwks_url=issuer + "/keys",
    )
    body = {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}
    base = {
        "Accept": "application/json, text/event-stream",
        "MCP-Protocol-Version": "2025-11-25",
    }
    common = {
        "iss": issuer,
        "aud": resource,
        "exp": int(time.time()) + 600,
        "sub": "local-jwt-fixture",
        "scope": "humanizer:edit",
    }
    with TestClient(create_http_app(settings), base_url="https://editor.example") as client:
        needs_auth = client.post("/mcp", headers=base, json=body)
        assert (
            needs_auth.status_code == 401
            and "resource_metadata" in needs_auth.headers["www-authenticate"]
        )
        metadata = client.get("/.well-known/oauth-protected-resource/mcp").json()
        assert metadata["resource"] == resource
        assert metadata["authorization_servers"] == [issuer + "/"]
        assert metadata["scopes_supported"] == ["humanizer:edit"]

        for claims, correct in (
            (common, True),
            (common | {"iss": "https://other.example"}, False),
            (common | {"aud": "https://editor.example/resource-other"}, False),
            (common | {"exp": 1}, False),
            (common | {"scope": "notes:write"}, False),
            ({k: v for k, v in common.items() if k != "exp"}, False),
            ({k: v for k, v in common.items() if k != "sub"}, False),
        ):
            token = jwt.encode({"alg": "RS256", "kid": "idp-key"}, claims, key)
            response = client.post(
                "/mcp", headers=base | {"Authorization": f"Bearer {token}"}, json=body
            )
            if correct:
                assert response.status_code == 200 and not response.json().get("error")
            else:
                assert response.status_code in {401, 403}
