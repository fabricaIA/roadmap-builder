"""Verifica a instalação do GitHub App do RoadmapBuilder (T03).

Só leitura: autentica como o App, encontra a instalação na organização (ou
conta) indicada, gera um token de instalação e compara as permissões
concedidas com as exigidas em `docs/github-app.md`. Não cria nem altera nada
nos repositórios.

Uso:
    export GITHUB_APP_ID=123456
    export GITHUB_APP_PRIVATE_KEY_PATH=~/.config/roadmap-builder/app.pem
    export GITHUB_APP_OWNER=minha-org-de-teste
    python -m scripts.check_github_app

Código de saída: 0 se tudo confere, 1 se falta algo, 2 se a configuração
está incompleta.
"""

from __future__ import annotations

import os
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import httpx
import jwt

API = "https://api.github.com"

# Permissões mínimas para a interface de provedor (plano-entrega-1, 4.2 e 4.8).
REQUIRED_PERMISSIONS: dict[str, str] = {
    # repositório
    "administration": "write",  # criar repositório na org e conceder acesso
    "contents": "write",  # commit de arquivos (Template, artefatos)
    "issues": "write",  # issues por atividade
    "metadata": "read",  # obrigatória em todo App
    # organização
    "organization_projects": "write",  # Project v2 da organização
}

# Eventos de webhook usados na sincronização (T13/T43).
REQUIRED_EVENTS: set[str] = {"issues", "projects_v2_item"}

_LEVEL = {"read": 1, "write": 2, "admin": 3}


@dataclass
class Report:
    app_name: str = ""
    installation_id: int | None = None
    granted: dict[str, str] = field(default_factory=dict)
    missing_permissions: dict[str, str] = field(default_factory=dict)
    missing_events: set[str] = field(default_factory=set)
    errors: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not (self.errors or self.missing_permissions or self.missing_events)


def build_app_jwt(app_id: str, private_key_pem: str, now: int | None = None) -> str:
    """JWT RS256 que autentica o App (válido por no máximo 10 min)."""
    now = int(time.time()) if now is None else now
    payload = {
        "iat": now - 60,  # tolera relógio adiantado
        "exp": now + 9 * 60,
        "iss": str(app_id),
    }
    return jwt.encode(payload, private_key_pem, algorithm="RS256")


def missing_permissions(
    granted: dict[str, str], required: dict[str, str] = REQUIRED_PERMISSIONS
) -> dict[str, str]:
    """Permissões exigidas ausentes ou com nível abaixo do necessário."""
    out: dict[str, str] = {}
    for name, level in required.items():
        have = _LEVEL.get(granted.get(name, ""), 0)
        if have < _LEVEL[level]:
            out[name] = level
    return out


def _headers(token: str) -> dict[str, str]:
    return {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }


def check_installation(
    client: httpx.Client, app_jwt: str, owner: str
) -> Report:
    report = Report()

    app = client.get(f"{API}/app", headers=_headers(app_jwt))
    if app.status_code != 200:
        report.errors.append(
            f"Falha ao autenticar como App (HTTP {app.status_code}). "
            "Confira GITHUB_APP_ID e a chave privada."
        )
        return report
    app_data: dict[str, Any] = app.json()
    report.app_name = app_data.get("name", "")
    report.missing_events = REQUIRED_EVENTS - set(app_data.get("events") or [])

    inst = client.get(
        f"{API}/app/installations", headers=_headers(app_jwt), params={"per_page": 100}
    )
    inst.raise_for_status()
    match = next(
        (
            i
            for i in inst.json()
            if (i.get("account") or {}).get("login", "").lower() == owner.lower()
        ),
        None,
    )
    if match is None:
        report.errors.append(
            f"O App não está instalado em '{owner}'. Instale-o em "
            "Settings → Developer settings → GitHub Apps → Install App."
        )
        return report
    report.installation_id = match["id"]

    tok = client.post(
        f"{API}/app/installations/{match['id']}/access_tokens",
        headers=_headers(app_jwt),
    )
    if tok.status_code != 201:
        report.errors.append(
            f"Não foi possível gerar o token de instalação (HTTP {tok.status_code})."
        )
        return report
    report.granted = tok.json().get("permissions") or {}
    report.missing_permissions = missing_permissions(report.granted)
    return report


def _print_report(report: Report, owner: str) -> None:
    print(f"App: {report.app_name or '?'}")
    print(f"Instalação em '{owner}': {report.installation_id or 'não encontrada'}")
    if report.granted:
        print("Permissões concedidas:")
        for name in sorted(report.granted):
            print(f"  - {name}: {report.granted[name]}")
    for name, level in sorted(report.missing_permissions.items()):
        print(f"[FALTA] permissão {name}: {level}")
    for event in sorted(report.missing_events):
        print(f"[FALTA] evento de webhook: {event}")
    for err in report.errors:
        print(f"[ERRO] {err}")
    print("OK: instalação confere com docs/github-app.md" if report.ok else "Verificação falhou.")


def main() -> int:
    app_id = os.getenv("GITHUB_APP_ID", "").strip()
    key_path = os.getenv("GITHUB_APP_PRIVATE_KEY_PATH", "").strip()
    owner = os.getenv("GITHUB_APP_OWNER", "").strip()
    if not (app_id and key_path and owner):
        print(
            "Defina GITHUB_APP_ID, GITHUB_APP_PRIVATE_KEY_PATH e GITHUB_APP_OWNER.",
            file=sys.stderr,
        )
        return 2
    path = Path(key_path).expanduser()
    if not path.is_file():
        print(f"Chave privada não encontrada: {path}", file=sys.stderr)
        return 2

    app_jwt = build_app_jwt(app_id, path.read_text(encoding="utf-8"))
    with httpx.Client(timeout=20) as client:
        report = check_installation(client, app_jwt, owner)
    _print_report(report, owner)
    return 0 if report.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
