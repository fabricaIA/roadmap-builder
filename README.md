# RoadmapBuilder

Gera milestones, issues e roadmap executável no GitHub para o plano de execução do processo da Fábrica.

## Aplicação web (multiusuário)

Além da CLI, há uma aplicação web (`backend/app` + `frontend/`) com login via GitHub
OAuth. Cada usuário guarda o próprio **PAT** e configurações no perfil; o roadmap é
criado com esse PAT.

### Pré-requisitos

1. **OAuth App do GitHub** (Settings → Developer settings → OAuth Apps).
   Authorization callback URL (dev): `http://localhost:8000/api/auth/github/callback`.
2. Copie `.env.example` para `.env` e preencha `GITHUB_OAUTH_CLIENT_ID/SECRET`,
   `SESSION_SECRET` e `PAT_ENCRYPTION_KEY`:
   ```bash
   python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
   ```

### Versões fixadas

| Ferramenta | Versão | Onde está fixada |
|---|---|---|
| Python | 3.12 | `.python-version`, `Dockerfile` |
| Node | 22 (aceita 20.19+ ou 22.12+, exigência do Vite 8) | `frontend/.nvmrc`, `engines` do `frontend/package.json` |
| PostgreSQL | 17 | `docker-compose.yml` |
| Dependências Python | versões exatas | `requirements.txt` e `requirements-dev.txt` (gerados) |
| Dependências do frontend | versões exatas | `frontend/package-lock.json` |

As dependências Python diretas ficam em `requirements.in` (produção) e
`requirements-dev.in` (testes). Os `.txt` são gerados com o
[pip-tools](https://pip-tools.readthedocs.io/) e **não devem ser editados à mão**.
Para adicionar ou atualizar uma dependência, edite o `.in` e regenere em Python 3.12:

```bash
docker run --rm -v "$PWD:/src" -w /src python:3.12-slim sh -c \
  "pip install -q pip-tools==7.5.2 && \
   pip-compile -q --strip-extras --no-emit-index-url -o requirements.txt requirements.in && \
   pip-compile -q --strip-extras --no-emit-index-url -o requirements-dev.txt requirements-dev.in"
```

### Rodar (dev) com Docker — recomendado

Pré-requisito: Docker com Compose v2.24+.

```bash
cp .env.example .env              # opcional: preencha OAuth e segredos para fazer login
docker compose up --build         # PostgreSQL + backend (:8000) + frontend (:5173)
```

- Abra `http://localhost:5173`. O backend aplica as migrações ao subir.
- Testes do backend: `docker compose run --rm backend pytest`
- Migrações no PostgreSQL: `docker compose run --rm backend alembic upgrade head`
- Parar: `docker compose down` (o banco fica no volume `pgdata`; `down -v` apaga).
- Portas ocupadas? Use `POSTGRES_PORT`, `BACKEND_PORT` ou `FRONTEND_PORT`
  (ex.: `POSTGRES_PORT=5433 docker compose up`).

### Rodar (dev) sem Docker

Requer Python 3.12 e Node 22.

```bash
# backend
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
python -m pip install -r requirements-dev.txt
pytest                                     # testes do backend
alembic upgrade head                       # SQLite por padrão; veja DATABASE_URL no .env
uvicorn backend.app.main:app --reload --port 8000

# frontend (outro terminal) — o Vite faz proxy de /api para :8000
cd frontend && npm ci && npm run dev
```

Para usar o PostgreSQL do compose com o backend local: `docker compose up -d db` e,
no `.env`, `DATABASE_URL=postgresql+psycopg://roadmap:roadmap@localhost:5432/roadmap`.

Abra `http://localhost:5173`, entre com o GitHub, configure o PAT no perfil
(`repo` + `project`) e crie o roadmap pelo wizard.

### Verificações do frontend

```bash
cd frontend
npm run lint           # ESLint
npm run format:check   # Prettier
npm run build          # build de produção
```

As mesmas verificações e os testes do backend rodam na integração contínua
(`.github/workflows/ci.yml`); veja `docs/ci.md`.

### Multi-tenant e dashboards

O tenant é a **organização do GitHub**: no login (escopo `read:org`) o app
sincroniza suas orgs e o papel (`admin` → coordenador, `member` → dev).
Selecione a org no cabeçalho. Cada usuário vê:

- **Minhas issues** — issues (autor/assignee) nos projetos de roadmap da org.
- **Issues da organização** — todas as issues dos projetos da org.
- **Devs** (só coordenador) — progresso por desenvolvedor e por fase.

Os números são buscados live no GitHub (cache de 60s). Se o PAT não tiver
`read:org`, sincronize manualmente pelo perfil.

Testes do backend: `pytest`.

## Automação por linha de comando (CLI)

Para facilitar a criação do **Project (quadro)**, **milestones** e **issues**, este repositório inclui:

- `backlog_github_project.json`: backlog e estrutura de labels/marcos.
- `scripts/roadmap_builder.py`: automação principal para provisionar no GitHub.
- `scripts/bootstrap_github_project.py`: wrapper de compatibilidade para comandos antigos.

### 1) Simular (dry-run)

```bash
python3 scripts/roadmap_builder.py --owner <OWNER_REPO> --repo <NOME_REPO>
```

### 2) Aplicar de fato no GitHub

```bash
export GITHUB_TOKEN=<SEU_TOKEN>
python3 scripts/roadmap_builder.py --owner <OWNER_REPO> --repo <NOME_REPO> --apply
```

### Criar apenas as issues de uma fase

`--phase` cria só as issues do milestone indicado (repita para várias). As
milestones e labels continuam sendo garantidas por inteiro. É idempotente:
reexecutar não duplica issues (as existentes são atualizadas).

```bash
python3 scripts/roadmap_builder.py --owner <OWNER> --repo <REPO> --apply --phase M1
# depois:
python3 scripts/roadmap_builder.py --owner <OWNER> --repo <REPO> --apply --phase M2
```

Na aplicação web isso aparece no detalhe do projeto (botão "Aplicar Fase" por
fase, com aviso ou no-op quando a fase já existe).

### Definir cronograma estimado

Informe a data prevista de início do projeto para o script calcular as datas em sequência:

```bash
python3 scripts/roadmap_builder.py --owner <OWNER_REPO> --repo <NOME_REPO> --project-start-date 2026-05-01
```

Ao usar `--apply`, o script:

- calcula janelas sequenciais para os milestones, na ordem definida em `milestones`;
- preenche a data alvo (`due_on`) de cada milestone com a data final calculada;
- inclui no corpo de cada issue a data prevista de início e fim conforme o milestone;
- ao usar Project v2, cria/usa campos de data e preenche as datas dos itens para visualização no Roadmap.

As durações dos milestones e os campos usados no Project podem ser configurados no `backlog_github_project.json`:

```json
{
  "schedule": {
    "project_start_date": "2026-05-01",
    "project_date_fields": {
      "start": "Início previsto",
      "end": "Fim previsto"
    },
    "milestone_durations": {
      "M1": {"value": 15, "unit": "days"},
      "M2": {"value": 1, "unit": "months"},
      "M3": {"value": 3, "unit": "months"},
      "M4": {"value": 1, "unit": "months"},
      "M5": {"value": 15, "unit": "days"}
    }
  },
  "milestones": [
    {"key": "M1", "title": "M1 - Exploração"},
    {"key": "M2", "title": "M2 - Viabilidade e Concepção"}
  ]
}
```

Com essa configuração, todas as issues de um milestone recebem a mesma janela prevista:

- issues de `M1`: início na data inicial do projeto e fim no prazo calculado para `M1`;
- issues de `M2`: início no dia seguinte ao fim de `M1` e fim após a duração prevista de `M2`;
- e assim sucessivamente até `M5`.

### 3) Criar também um Project v2 vinculado ao repositório

```bash
export GITHUB_TOKEN=<SEU_TOKEN>
python3 scripts/roadmap_builder.py --owner <OWNER_REPO> --repo <NOME_REPO> --apply --create-project --project-title "RoadmapBuilder"
```

O GitHub Projects v2 exige que o Project seja criado sob um owner (`User` ou `Organization`). Depois de criar o Project, o script o vincula ao repositório com `linkProjectV2ToRepository`, para que ele fique associado ao repo em vez de ficar solto apenas na conta do usuário.

### 4) Usar um Project v2 já existente e vinculá-lo ao repositório

```bash
export GITHUB_TOKEN=<SEU_TOKEN>
python3 scripts/roadmap_builder.py --owner <OWNER_REPO> --repo <NOME_REPO> --apply --project-number <NUMERO_PROJECT>
```

### Permissões necessárias do token (`GITHUB_TOKEN`)

Para automações que criam/atualizam **milestones**, **issues** e **Project v2** via API do GitHub, use um token com as permissões abaixo.

#### Fine-grained Personal Access Token (recomendado)

- **Repository permissions**
  - `Issues: Read and write`
  - `Metadata: Read-only`
- **Account/Organization permissions** (quando houver operação com Project v2)
  - `Projects: Read and write`

#### Classic Personal Access Token

- `repo` (repositórios privados)
- `project` (Project v2)
- `read:org` (se o repositório pertencer a uma organização)

> Observações:
> - Se a organização usa SSO/SAML, é necessário autorizar o token na organização.
> - Se não for manipular Project v2, a permissão de `Projects` não é necessária.
> - Se o token tiver apenas `repo` e `workflow`, consultas de organização no GraphQL podem falhar com `INSUFFICIENT_SCOPES`.
