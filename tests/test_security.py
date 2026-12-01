import base64
import os

import httpx
import pytest

from mi_health.security import check_outbound_request, safe_error, validate_xiaomi_url
from mi_health.xiaomi.client import MiFitnessCloudAdapter


@pytest.mark.parametrize("url", [
    "http://account.xiaomi.com/login", "https://evil.example/",
    "https://account.xiaomi.com.evil.example/", "https://evil.example@account.xiaomi.com/",
    "https://account.xiaomi.com:444/", "https://127.0.0.1/",
    "https://account.xiaomi.com/#fragment", "file:///etc/passwd",
])
def test_rejects_untrusted_urls(url):
    with pytest.raises(ValueError):
        validate_xiaomi_url(url)


@pytest.mark.parametrize("host", [
    "account.xiaomi.com", "sgp.account.xiaomi.com", "sts-hlth.io.mi.com",
    "sts.api.io.mi.com", "us.hlth.io.mi.com", "hlth.io.mi.com",
])
def test_allows_expected_xiaomi_hosts(host):
    assert validate_xiaomi_url(f"https://{host}/").host == host


@pytest.mark.parametrize("region", ["evil.example/", "us@evil.example/", "..", "US"])
def test_region_injection_rejected(region):
    with pytest.raises(ValueError):
        MiFitnessCloudAdapter(region=region)


@pytest.mark.asyncio
async def test_dynamic_sts_blocked_before_network():
    seen = []

    def respond(request):
        seen.append(request.url.host)
        return httpx.Response(200, text="&&&START&&&" + __import__("json").dumps({
            "passToken": "synthetic-only", "userId": "synthetic-user",
            "ssecurity": base64.b64encode(b"synthetic-secret").decode(),
            "location": "https://evil.example/?ticket=synthetic-only",
        }))

    adapter = MiFitnessCloudAdapter("synthetic-user", "synthetic-only", "us")
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(respond),
        event_hooks={"request": [check_outbound_request]},
    ) as client:
        adapter._client = client
        with pytest.raises(ValueError, match="allowlist"):
            await adapter._login_with_token("synthetic-user", "synthetic-only")
    assert seen == ["account.xiaomi.com"]


def test_error_does_not_expose_ticket():
    response = httpx.Response(403, request=httpx.Request("GET", "https://account.xiaomi.com/?ticket=secret"))
    exc = httpx.HTTPStatusError("ticket=secret", request=response.request, response=response)
    assert safe_error(exc) == "Xiaomi HTTP error (403)"
    assert "secret" not in safe_error(RuntimeError("passToken=secret"))


def test_database_is_private(ctx):
    settings, _, _ = ctx
    if os.name == "posix":
        assert settings.db_path.stat().st_mode & 0o777 == 0o600


def test_credentials_repr_redacts_token(ctx):
    _, _, store = ctx
    assert "pass-token" not in repr(store.get())


def test_host_header_protects_entire_api(ctx):
    from fastapi.testclient import TestClient

    from mi_health.api.app import create_app
    settings, db, store = ctx
    client = TestClient(create_app(settings, db, store))
    assert client.get("/healthz").status_code == 200
    assert client.get("/healthz", headers={"Host": "evil.example"}).status_code == 400
