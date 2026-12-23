# CalcMateriais — Briefing Técnico e Operacional

> Atualizado em: 2026-12-23
>
> Licença: MIT

## 1. Visão Geral

**CalcMateriais** é uma aplicação web para estimar materiais de construção: alvenaria, revestimento de base, pisos e azulejos e pintura. O usuário cadastra a obra e seus cômodos, ajusta as perdas e recebe uma lista de compras consolidada, com exportação em CSV e PDF. É um módulo da suíte **CalcObra** e pode rodar sozinho ou atrás do Hub, sob um prefixo de URL.

Os quantitativos são estimativas de planejamento, baseadas em consumos de referência TCPO/SINAPI. Não substituem a especificação dos fabricantes nem a avaliação de um profissional habilitado.

Este briefing não registra segredos, credenciais, endereços internos ou dados pessoais.

## 2. Stack e Arquitetura

| Camada | Tecnologia | Observações |
| --- | --- | --- |
| Proxy / TLS | Nginx 1.27 (Alpine) | HTTPS, redirecionamento de HTTP, cabeçalhos de segurança e limite por IP no login e no cadastro |
| Backend | Python 3.12, FastAPI, SQLAlchemy 2.0, Pydantic 2 | Alembic (migrations), ReportLab (PDF), PyJWT, bcrypt e PyOTP (2FA) |
| Frontend | Next.js 15 (App Router), React 19, TypeScript, Tailwind CSS 4 | Ícones `@phosphor-icons/react`; visual definido em `DESIGN.md` |
| Banco | PostgreSQL 16 | Volume `postgres_data` |
| Sessões | Redis 7 | Guarda as sessões revogadas no logout; volume `redis_data` |
| Imagens | GitHub Actions → GHCR | Publica backend e frontend a cada push em `main` e em tags `v*` |

### Particularidades do ambiente

- O Nginx resolve o endereço dos containers ao iniciar. Depois de recriar `backend` ou `frontend`, rode `docker compose restart nginx`. Atrás de outro proxy (como o do Hub), reinicie o proxy dele e mantenha parado o Nginx deste projeto, para não disputar as portas 80/443.
- `BASE_PATH` é gravado no build do frontend. Mudar o prefixo exige reconstruir a imagem, e as imagens do GHCR só servem para a raiz (`/`).
- As demais variáveis do backend são lidas ao iniciar: basta recriar o container.
- O cálculo é feito a cada consulta e não fica gravado no banco. Mudanças nas regras valem na hora para obras já existentes.
- A pasta `backend/tests` fica fora da imagem; para testar, monte `backend/` no container (seção 8).

## 3. Estrutura Principal

```text
calc-materiais/
├── setup.sh                     # Instalação: .env, certificado, containers, migrations e admin
├── docker-compose.yml           # Build local
├── docker-compose.ghcr.yml      # Imagens prontas do GHCR
├── infra/nginx/entrypoint.sh    # Gera a configuração do Nginx conforme BASE_PATH
├── scripts/reset_password.sh    # Redefine a senha de um usuário pelo terminal
├── backend/
│   ├── alembic/versions/        # Migrations
│   ├── app/
│   │   ├── cli.py               # Comandos seed-admin e reset-password
│   │   ├── core/                # Configuração, banco, Redis e segurança
│   │   ├── models/              # Tabelas
│   │   ├── schemas/             # Contratos da API (fields.py: regras de nome e senha)
│   │   ├── api/                 # deps.py (sessão e permissões) e routes/
│   │   └── services/
│   │       ├── calculator.py    # Motor de cálculo, sem acesso ao banco
│   │       ├── aggregator.py    # Lista de compras consolidada
│   │       ├── exporter.py      # CSV e PDF
│   │       ├── formatting.py    # Números e datas em PT-BR
│   │       ├── accounts.py      # Criação de contas (painel e cadastro público)
│   │       ├── templates.py     # Obras-modelo
│   │       └── email.py         # Configuração e envio SMTP
│   └── tests/
└── frontend/src/
    ├── app/                     # Páginas
    ├── components/              # AppShell (menu), AuthProvider, modais e lista de compras
    ├── lib/                     # api.ts, basePath.ts e format.ts
    └── types/domain.ts          # Tipos da API
```

## 4. Regras de Cálculo

| Módulo | O que calcula | Perda padrão |
| --- | --- | --- |
| Alvenaria | Blocos ou tijolos, cimento (50 kg), areia (m³) e cal (20 kg) | 10% |
| Revestimento de base | Chapisco, reboco/emboço e contrapiso: cimento, areia e cal | 10% |
| Pisos e azulejos | Caixas, argamassa colante AC-I/II/III (20 kg) e rejunte (kg) | 10% reto, 15% diagonal |
| Pintura | Selador, massa (25 kg) e tinta em latas de 18 L e galões de 3,6 L | 5% |

- **Perda global:** a lista de compras aceita um percentual único (0 a 50%) que substitui a perda de todos os módulos.
- **Embalagens:** sempre arredondadas para cima com `_ceil_clean()`, que ignora ruído de ponto flutuante. Sem isso, `4,2 ÷ 1,4` viraria 4 caixas em vez de 3.
- **Tinta e selador:** latas de 18 L mais galões para o restante; se o restante pedir 4 galões ou mais, vira mais uma lata.

| Volume | Embalagem sugerida |
| --- | --- |
| 9,7 L | 3 galões de 3,6 L |
| 12,1 L | 1 lata de 18 L |
| 60,14 L | 3 latas de 18 L + 2 galões de 3,6 L |
| 120,28 L | 7 latas de 18 L |

- **Cômodo × obra:** a lista de compras soma as quantidades de toda a obra antes de converter cimento, cal, caixas, argamassa, massa e tinta em embalagens. Por isso, a soma das embalagens por cômodo pode ser maior que a da lista.
- **Texto da embalagem:** vem pronto do backend (`format_paint_containers()`); o frontend não refaz a regra.
- **CSV:** separador `;`, UTF-8 com BOM e quantidade sem ponto de milhar, para o Excel PT-BR ler como número.

## 5. Banco de Dados

| Tabela | Conteúdo |
| --- | --- |
| `users` | Contas, perfil (`admin` ou `user`), situação e 2FA |
| `password_reset_tokens` | Hash dos tokens de recuperação, validade e uso |
| `system_settings` | Configuração SMTP salva pelo painel |
| `projects` | Obras e dados técnicos (responsável, ART/RRT, alvará, endereço) |
| `rooms` | Cômodos ou muros, dimensões e configuração de cada módulo (JSON) |

## 6. Rotas da API

| Rota | Acesso |
| --- | --- |
| `GET /health` | Público |
| `GET /api/auth/config` | Público; informa se o cadastro está aberto |
| `POST /api/auth/register` | Público, somente com `ALLOW_PUBLIC_REGISTRATION=true` |
| `POST /api/auth/login`, `verify-2fa`, `forgot-password`, `reset-password` | Público |
| `GET /api/auth/me`, `POST /api/auth/logout`, `change-password`, `2fa/setup`, `2fa/enable`, `2fa/disable` | Autenticado |
| `GET/POST /api/users`, `PATCH/DELETE /api/users/{id}`, `POST /api/users/{id}/reset-password` | Admin |
| `GET/PUT /api/settings/smtp`, `POST /api/settings/smtp/test` | Admin |
| `GET /api/templates`, `POST /api/templates/{slug}/clone` | Autenticado |
| `GET/POST /api/projects`, `GET/PUT/DELETE /api/projects/{id}` | Dono da obra ou admin |
| `GET/POST /api/projects/{id}/rooms`, `PUT/DELETE /api/projects/{id}/rooms/{room_id}` | Dono da obra ou admin |
| `GET /api/projects/{id}/shopping-list`, `export/csv`, `export/pdf` | Dono da obra ou admin |

A listagem `GET /api/projects` traz apenas as obras do próprio usuário, inclusive para o admin. A documentação interativa fica em `/api/docs`.

### Contas e permissões

- O cadastro público cria sempre usuário comum, ignora qualquer `role` enviado e já inicia a sessão. Respostas de erro: `403` (desativado), `409` (e-mail em uso) e `422` (dados inválidos).
- Senhas têm de 8 a 128 caracteres.
- Login e cadastro dividem o mesmo limite por IP: 10 requisições por minuto, com folga de 10. Acima disso, o Nginx responde `503`.
- O menu **Configurações** aparece só para administradores. O backend valida a permissão em todas as rotas administrativas.

## 7. Estado Atual

Validado em 2026-12-23:

- **Backend:** 84 testes `pytest` passando em Python 3.12, cobrindo cálculo, lista de compras, exportações, formatação, autenticação, cadastro e isolamento de obras entre usuários.
- **Frontend:** `next build` sem erros, incluindo lint e verificação de tipos.
- **Nginx:** configuração válida com `BASE_PATH` vazio e com prefixo.
- **Navegador:** cadastro completo, erros, limite de tentativas, cadastro desativado e menu por perfil, testados na raiz (`/`).

## 8. Comandos Úteis

```bash
# Instalar (build local ou imagens do GHCR)
./setup.sh
./setup.sh --pull

# Aplicar mudanças no código
docker compose up -d --build backend frontend
docker compose restart nginx

# Rodar os testes do backend (SQLite em memória, não usa o PostgreSQL)
docker compose build backend
docker run --rm -v "$(pwd)/backend:/app:ro" calc-materiais-backend python -m pytest -v -p no:cacheprovider

# Aplicar migrations
docker compose exec backend alembic upgrade head

# Conferir o Nginx e os logs
docker compose exec nginx nginx -t
docker compose logs -f backend

# Redefinir a senha de um usuário (gera uma senha forte se --password for omitido)
./scripts/reset_password.sh --email usuario@exemplo.com
```

## 9. Pendências

- **Confirmação de e-mail:** o cadastro público não verifica se o e-mail pertence a quem se cadastrou.
- **Limite de tentativas:** cobre login e cadastro; `verify-2fa`, `forgot-password` e `reset-password` ainda não têm limite no Nginx.
- **Segredos no banco:** a senha SMTP e a chave do 2FA são gravadas sem criptografia.
- **CI:** o GitHub Actions publica as imagens sem rodar testes antes.
- **Testes do frontend:** não há suíte automatizada.
- **Backup:** não há script de backup e restauração do PostgreSQL.
- **SMTP:** validar o envio com um provedor real.
- **Prefixo:** testar as telas no navegador com `BASE_PATH` definido, atrás do Hub.

## 10. Convenções para Próximas Alterações

- Manter `calculator.py` sem acesso ao banco e cobrir toda regra nova com teste, inclusive nos limites.
- Usar `_ceil_clean()` para embalagens, nunca `math.ceil` direto.
- Formatar números com `formatting.py`, sem depender do locale do sistema.
- No frontend, montar URLs com `withBasePath()` ou `Link`, para respeitar o prefixo.
- Proteger rotas administrativas com `require_admin`; esconder o item no menu não basta.
- Variável nova: incluir em `config.py`, `.env.example`, `setup.sh` e nos dois arquivos Compose.
- Não versionar `.env`, chaves, certificados ou dados reais.
- Atualizar este briefing e o `README.md` quando mudarem regras, rotas, configuração ou operação.
