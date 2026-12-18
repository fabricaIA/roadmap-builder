# GitHub App do RoadmapBuilder (T03)

Na Entrega 1 o app deixa de usar o PAT de cada usuário e passa a agir como um **GitHub App** instalado na organização onde os projetos são criados (plano-entrega-1, 4.2 e 4.8; T11). Este documento descreve como criar e instalar o App, as permissões exigidas e onde guardar a chave.

## 1. Onde instalar

| Ambiente | Organização | Situação |
|---|---|---|
| Provas de conceito (T11–T13) e teste de ponta a ponta (T62) | organização de teste | **a criar por um administrador** |
| Produção | organização configurável (`GITHUB_APP_OWNER`) | a definir |

**Conta pessoal só serve em parte.** Dá para instalar o App num repositório pessoal para testar issues e arquivos, mas um GitHub App **não acessa Projects v2 de conta pessoal**: a permissão de Projects existe só no nível de organização. Para testar o Project é preciso uma organização. Qualquer pessoa pode criar uma organização gratuita e ser administradora dela, o que basta enquanto a organização oficial de teste não existe.

## 2. Criar o App

1. Na organização: *Settings* → *Developer settings* → *GitHub Apps* → *New GitHub App*. Numa conta pessoal, o caminho é o mesmo em *Settings* do usuário.
2. Preencha:
   - **GitHub App name:** `roadmap-builder-<ambiente>` (ex.: `roadmap-builder-teste`). O nome é único em todo o GitHub.
   - **Homepage URL:** URL do repositório.
   - **Callback URL / Request user authorization:** em branco por enquanto. O login de usuários continua no OAuth App atual.
   - **Webhook:** desmarque *Active* até a T13. Quando ativar, use uma URL pública (em dev, um túnel como smee.io) e um **Webhook secret** forte.
3. **Permissions** (seção 3 abaixo).
4. **Subscribe to events:** `Issues` e `Projects v2 item`.
5. **Where can this GitHub App be installed?** *Only on this account*.
6. *Create GitHub App*. Anote o **App ID**.

## 3. Permissões

Princípio: o mínimo para a interface de provedor da Entrega 1. Cada permissão a mais precisa de justificativa nesta tabela.

| Nível | Permissão | Acesso | Para quê (método do provedor) |
|---|---|---|---|
| Repositório | Administration | Read and write | `create_repository` na organização; `grant_access` (colaboradores) |
| Repositório | Contents | Read and write | `commit_files`: arquivos do Template e artefatos em `docs/processo/` |
| Repositório | Issues | Read and write | `create_issue`, `update_issue`, `list_changes` |
| Repositório | Metadata | Read-only | obrigatória em todo App |
| Organização | Projects | Read and write | `create_board`, `set_board_fields` |

| Evento de webhook | Para quê |
|---|---|
| `issues` | refletir mudanças feitas direto no GitHub (T13, T43) |
| `projects_v2_item` | mudanças de campos no Project (T13, T43) |

Pontos a confirmar nas provas de conceito (T11–T13):
- Criar repositório a partir do Template e preencher variáveis no servidor (T12) pode exigir permissões extras; registre aqui se acontecer.
- O GitHub aceita, para criar repositório em organização, `Administration` **ou** a permissão mais restrita `Repository creation` (write). Se ela estiver disponível para Apps, prefira-a e reduza `Administration`.
- Fases seguintes (pull requests, Actions, environments) vão pedir permissões novas; elas não entram agora.

## 4. Chave privada (fora do repositório)

1. Na página do App: *Private keys* → *Generate a private key*. O navegador baixa um `.pem`.
2. Guarde **fora** da pasta do projeto, por exemplo `~/.config/roadmap-builder/roadmap-builder-teste.pem`, com acesso só para o seu usuário (`chmod 600` no Linux/macOS).
3. No `.env` (que não é versionado):
   ```bash
   GITHUB_APP_ID=123456
   GITHUB_APP_PRIVATE_KEY_PATH=~/.config/roadmap-builder/roadmap-builder-teste.pem
   GITHUB_APP_WEBHOOK_SECRET=
   GITHUB_APP_OWNER=minha-org-de-teste
   ```
4. Nunca cole a chave em issue, chat ou commit. O `.gitignore` ignora `*.pem` e o `.dockerignore` impede que ela entre na imagem.
5. Em produção, a chave fica no cofre de segredos da hospedagem (variável de ambiente), nunca no repositório.
6. Se a chave vazar: gere outra no App e **apague** a antiga em *Private keys*.

## 5. Instalar e verificar

1. Na página do App: *Install App* → escolha a organização → *All repositories* (o app criará repositórios novos) ou *Only select repositories* (teste em repositório existente).
2. Rode o verificador, que só lê e não altera nada:
   ```bash
   python -m scripts.check_github_app
   # ou: docker compose run --rm -v ~/.config/roadmap-builder:/keys:ro \
   #       -e GITHUB_APP_PRIVATE_KEY_PATH=/keys/roadmap-builder-teste.pem backend \
   #       python -m scripts.check_github_app
   ```
   Ele autentica como o App, encontra a instalação em `GITHUB_APP_OWNER`, gera um token de instalação e compara as permissões e eventos com as tabelas acima. Saída `0` = confere; `1` = falta algo (lista o quê); `2` = configuração incompleta.

## 6. Critério de aceite da T03

- [ ] Organização de teste criada (administrador).
- [ ] App criado com as permissões e eventos da seção 3.
- [ ] App instalado na organização de teste.
- [ ] `python -m scripts.check_github_app` termina com `OK`.
- [x] Permissões documentadas (este arquivo).
- [x] Chave fora do repositório (`*.pem` no `.gitignore` e no `.dockerignore`; caminho por variável de ambiente).
