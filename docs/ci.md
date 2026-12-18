# Integração contínua (T02)

O workflow `.github/workflows/ci.yml` roda em **todo pull request** e em push para `main` e `develop`.

| Job | O que verifica | Falha quando |
|---|---|---|
| `Backend (testes)` | Python 3.12, instalação de `requirements-dev.txt`, `compileall` e `pytest` | algum teste falha ou módulo não compila |
| `Migrações (PostgreSQL)` | `alembic upgrade head`, `downgrade base` e `upgrade head` num PostgreSQL 17 | migração quebra em PostgreSQL ou não tem `downgrade` |
| `Frontend (lint, formato e build)` | Node da `frontend/.nvmrc`, `npm ci`, ESLint, Prettier e `vite build` | erro de lint, arquivo fora do padrão do Prettier ou build quebrado |

Os testes do backend usam SQLite em memória e não fazem chamadas reais ao GitHub. O job de migrações cobre o PostgreSQL, que é o banco de produção.

## Bloquear o merge quando a CI falha

O workflow só **reporta** o resultado. Para a falha **bloquear** o merge, um administrador do repositório precisa configurar a proteção do branch (uma vez para `main` e outra para `develop`, quando existir):

1. *Settings* → *Rules* → *Rulesets* → *New branch ruleset* (ou *Settings* → *Branches* → *Add branch protection rule*).
2. Alvo: `main` (e `develop`).
3. Marcar **Require a pull request before merging**.
4. Marcar **Require status checks to pass** e adicionar os três checks:
   - `Backend (testes)`
   - `Migrações (PostgreSQL)`
   - `Frontend (lint, formato e build)`
5. Opcional: **Require branches to be up to date before merging**.

Os nomes dos checks só aparecem na busca depois que o workflow rodar pelo menos uma vez no repositório.

## Rodar as mesmas verificações localmente

```bash
docker compose run --rm backend pytest            # testes do backend
docker compose run --rm backend sh -c "alembic upgrade head && alembic downgrade base && alembic upgrade head"
cd frontend && npm run lint && npm run format:check && npm run build
```

Se o Prettier reclamar, `npm run format` corrige os arquivos.

## Pontos em aberto

- O deploy (`vercel-deploy.yml`) roda em todo push na `main` **sem esperar a CI**. Com a proteção de branch, só entra na `main` o que passou na CI; sem ela, um push direto ainda publica sem testes.
- O `vercel-deploy.yml` usa `actions/checkout@v3`, que o actionlint aponta como antigo demais para os runners atuais.
- O backend ainda não tem linter (por exemplo, Ruff). Pode entrar numa tarefa à parte, para não misturar correções de estilo com esta.
