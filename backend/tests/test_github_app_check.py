"""Testes do verificador do GitHub App (T03), sem chamadas reais ao GitHub."""

from __future__ import annotations

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from scripts import check_github_app as chk


@pytest.fixture(scope="module")
def keypair() -> tuple[str, str]:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    private_pem = key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode()
    public_pem = key.public_key().public_bytes(
        serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode()
    return private_pem, public_pem


def test_app_jwt_claims(keypair):
    private_pem, public_pem = keypair
    token = chk.build_app_jwt("42", private_pem, now=1_000_000)
    claims = jwt.decode(
        token, public_pem, algorithms=["RS256"], options={"verify_exp": False}
    )
    assert claims == {"iss": "42", "iat": 999_940, "exp": 1_000_540}
    assert jwt.get_unverified_header(token)["alg"] == "RS256"


def test_missing_permissions_levels():
    granted = {
        "administration": "write",
        "contents": "read",  # abaixo do exigido
        "issues": "admin",  # acima do exigido também serve
        "metadata": "read",
    }
    assert chk.missing_permissions(granted) == {
        "contents": "write",
        "organization_projects": "write",
    }


ALL_GRANTED = {**chk.REQUIRED_PERMISSIONS}


def _client(*, events, installations, permissions, app_status=200):
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["Authorization"] == "Bearer app-jwt"
        path = request.url.path
        if path == "/app":
            return httpx.Response(app_status, json={"name": "rmb-test", "events": events})
        if path == "/app/installations":
            return httpx.Response(200, json=installations)
        if path.endswith("/access_tokens") and request.method == "POST":
            return httpx.Response(201, json={"token": "x", "permissions": permissions})
        return httpx.Response(404)

    return httpx.Client(transport=httpx.MockTransport(handler))


def test_check_ok():
    client = _client(
        events=["issues", "projects_v2_item", "push"],
        installations=[{"id": 7, "account": {"login": "Org-Teste"}}],
        permissions=ALL_GRANTED,
    )
    report = chk.check_installation(client, "app-jwt", "org-teste")
    assert report.ok
    assert report.installation_id == 7
    assert report.app_name == "rmb-test"


def test_check_reports_missing_permission_and_event():
    perms = {k: v for k, v in ALL_GRANTED.items() if k != "organization_projects"}
    client = _client(
        events=["issues"],
        installations=[{"id": 7, "account": {"login": "org-teste"}}],
        permissions=perms,
    )
    report = chk.check_installation(client, "app-jwt", "org-teste")
    assert not report.ok
    assert report.missing_permissions == {"organization_projects": "write"}
    assert report.missing_events == {"projects_v2_item"}


def test_check_not_installed_in_owner():
    client = _client(
        events=list(chk.REQUIRED_EVENTS),
        installations=[{"id": 9, "account": {"login": "outra-org"}}],
        permissions=ALL_GRANTED,
    )
    report = chk.check_installation(client, "app-jwt", "org-teste")
    assert not report.ok
    assert report.installation_id is None
    assert "não está instalado" in report.errors[0]


def test_check_bad_credentials():
    client = _client(events=[], installations=[], permissions={}, app_status=401)
    report = chk.check_installation(client, "app-jwt", "org-teste")
    assert not report.ok
    assert "HTTP 401" in report.errors[0]


def test_main_requires_config(monkeypatch, capsys):
    for var in ("GITHUB_APP_ID", "GITHUB_APP_PRIVATE_KEY_PATH", "GITHUB_APP_OWNER"):
        monkeypatch.delenv(var, raising=False)
    assert chk.main() == 2
    assert "GITHUB_APP_ID" in capsys.readouterr().err
