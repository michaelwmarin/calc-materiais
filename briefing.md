# CalcMateriais — Briefing Técnico e Operacional

> Atualizado em: 2026-12-23 · Versão: 1.0.0 · Licença: MIT

## 1. Visão Geral

O **CalcMateriais** é o módulo de estimativa de materiais de construção da suíte **CalcObra**. Modela obras e cômodos/muros em quatro disciplinas (alvenaria, revestimento de base, pisos/azulejos e pintura), consolida compras por embalagem e exporta relatórios em CSV e PDF.

Opera em dois modos:
- **Standalone (`/`):** stack completa com Nginx próprio (`infra/nginx/entrypoint.sh`).
- **Hub / Subpath (ex.: `/materiais`):** `backend` e `frontend` servidos por um proxy reverso externo, mantendo o Nginx do projeto parado.

Este documento não contém segredos, credenciais, IPs internos ou dados pessoais.

---

## 2. Arquitetura

| Camada | Tecnologia | Papel |
| --- | --- | --- |
| Proxy (standalone) | Nginx 1.27 Alpine | TLS 1.2/1.3, redirect HTTP→HTTPS, headers de segurança, rate limit (`auth_limit`: `10r/m`, `burst=10 nodelay`) |
| API | Python 3.12, FastAPI, SQLAlchemy 2.0, Pydantic 2 | Motor de cálculo, CRUD, exportações CSV/PDF, auth/2FA, OpenAPI (`/api/docs`) |
| Frontend | Next.js 15 (`output: standalone`), React 19, TypeScript, Tailwind CSS 4 | Interface App Router com suporte a `basePath` e favicon SVG em `src/app/icon.svg` |
| Persistência | PostgreSQL 16 Alpine (`postgres_data`) | Usuários, tokens de recuperação, SMTP, obras e cômodos |
| Sessões | Redis 7 Alpine (`redis_data`, AOF) | Lista de revogação (`jti`) de tokens JWT após logout |
| CI/CD | GitHub Actions → GHCR | Build/publicação das imagens de backend e frontend para uso na raiz (`/`) |

### Invariantes operacionais

- **Cálculo em tempo real:** quantitativos nunca são persistidos em tabela; alterações nas regras refletem imediatamente nas obras existentes.
- **`BASE_PATH` em build-time no frontend:** alterar o prefixo exige rebuild da imagem `frontend`. No backend, `BASE_PATH` e demais variáveis são lidas em runtime (`docker compose up -d backend`).
- **Cookie isolado por prefixo:** o cookie `calcmateriais_session` usa `Path=<BASE_PATH>` (ou `/` quando vazio), evitando colisão de sessão com outros módulos no mesmo domínio.
- **Testes fora da imagem:** `backend/tests` é montado em somente leitura durante a execução do `pytest` e usa SQLite em memória.

---

## 3. Integração com proxy reverso (Hub CalcObra)

Quando o CalcMateriais roda em subpath (`/materiais`) atrás de outro proxy Docker nas portas 80/443:

1. **Conectar apenas o proxy do Hub** à rede `calc-materiais_default` (mantendo bancos e APIs dos módulos isolados em suas próprias redes).
2. **Evitar colisão de DNS:** como múltiplos projetos podem usar serviços chamados `backend` e `frontend`, aponte o proxy para nomes de container explícitos (`calc-materiais-backend-1:8000` e `calc-materiais-frontend-1:3000`) e faça o mesmo para o app principal.
3. **Resolução dinâmica:** configure `resolver 127.0.0.11 valid=10s ipv6=off;` e `set $cm_backend ...` / `set $cm_frontend ...` para que rebuilds sejam refletidos em até ~10 s sem reiniciar o proxy.
4. **Reescrita de rotas:**
   - `/materiais/health` → frontend (`/materiais/health`)
   - `/materiais/api/auth/login` e `/materiais/api/auth/register` → `rewrite` para `/api/auth/...` com zona dedicada de rate limit (`limit_req_status 429`) e `client_max_body_size 64k`
   - `/materiais/api/` → `rewrite ^/materiais(/api/.*)$ $1 break;` com `client_max_body_size 10m` e `proxy_read_timeout 60s`
   - `location = /materiais` e `location /materiais/` → frontend sem `return 301 /materiais/;` (evita loop com o `trailingSlash: false` do Next.js)
5. **Cabeçalhos:** preservar `Host`, `X-Real-IP`, `X-Forwarded-For`, `X-Forwarded-Host` e `X-Forwarded-Proto`; aplicar `Referrer-Policy: strict-origin` em `/materiais/redefinir-senha` para não vazar token na query string.
6. **Nginx local:** manter `calc-materiais-nginx-1` parado (ou no profile `standalone` via `docker-compose.override.yml`).

*(No modo standalone, `infra/nginx/entrypoint.sh` gera automaticamente os blocos conforme `BASE_PATH` e resolve os upstreams apenas na inicialização — por isso é preciso `docker compose restart nginx` após recriar containers.)*

---

## 4. Estrutura do Repositório

```text
calc-materiais/
├── setup.sh                      # Bootstrap (.env, TLS autoassinado, compose, migrations, admin)
├── docker-compose.yml            # Stack com build local
├── docker-compose.ghcr.yml       # Stack com imagens do GHCR (somente raiz "/")
├── .env.example                  # Contrato de variáveis de ambiente
├── infra/nginx/entrypoint.sh     # Gerador dinâmico do Nginx standalone
├── scripts/reset_password.sh     # Redefinição administrativa via CLI
├── backend/
│   ├── alembic/versions/         # Migrations de schema
│   ├── app/
│   │   ├── main.py               # Entrypoint FastAPI (root_path dinâmico)
│   │   ├── cli.py                # seed-admin e reset-password
│   │   ├── core/                 # config.py, database.py, redis.py, security.py
│   │   ├── models/               # ORM SQLAlchemy
│   │   ├── schemas/              # Contratos Pydantic (fields.py: nome e senha)
│   │   ├── api/                  # deps.py (auth/RBAC) e routes/
│   │   └── services/
│   │       ├── calculator.py     # Motor puro de cálculo (sem acesso ao banco)
│   │       ├── aggregator.py     # Consolidação da obra e arredondamento de embalagens
│   │       ├── exporter.py       # Exportação CSV e PDF (ReportLab)
│   │       ├── formatting.py     # Formatação PT-BR e horário de Brasília sem locale
│   │       ├── accounts.py       # Criação de contas (admin e cadastro público)
│   │       ├── templates.py      # Obras-modelo
│   │       └── email.py          # Configuração e envio SMTP
│   └── tests/                    # Suíte pytest (SQLite em memória)
└── frontend/src/
    ├── app/                      # App Router (login, cadastro, recuperação, obras, conta, configurações, icon.svg)
    ├── components/               # AppShell, AuthProvider, modais e ShoppingListPanel
    ├── lib/                      # api.ts, basePath.ts, format.ts
    └── types/domain.ts           # Interfaces TypeScript espelhando a API
```

---

## 5. Regras de Cálculo e Exportação

| Módulo | Itens calculados | Perda padrão |
| --- | --- | --- |
| Alvenaria | Blocos/tijolos, cimento (50 kg), areia (m³), cal (20 kg) | 10% |
| Revestimento de base | Chapisco, reboco/emboço, contrapiso (cimento, areia, cal) | 10% |
| Pisos e azulejos | Caixas (`m²/caixa`), argamassa colante AC-I/II/III (20 kg), rejunte (kg) | 10% reto / 15% diagonal |
| Pintura | Selador, massa (25 kg), tinta em latas (18 L) e galões (3,6 L) | 5% |

- **Perda global:** `loss_override_pct` (0 a 50%) substitui a perda individual de todos os módulos na lista consolidada.
- **Consolidação antes do arredondamento:** cimento, cal, caixas, argamassa, massa e tinta são somados por obra antes da conversão em embalagens. Por isso, a soma das embalagens exibidas cômodo a cômodo pode superar o total consolidado.
- **Arredondamento sem ruído IEEE-754:** todas as conversões para embalagem usam `_ceil_clean()` (nunca `math.ceil` direto), evitando acréscimos indevidos por ponto flutuante (ex.: `2 × 2 m` com 5% de perda e caixa de `1,40 m²` resulta em `3` caixas, não `4`).
- **Otimização de tinta e selador:** o restante após latas de 18 L é convertido em galões de 3,6 L; a partir de **4 galões**, o cálculo converte em **+1 lata de 18 L**. O texto formatado (`paint_packaging`) vem pronto de `format_paint_containers()` no backend como fonte única para API, PDF, CSV e UI.
- **Formatação e relatórios:**
  - `formatting.py` formata inteiros, decimais e data/hora em BRT sem depender de `locale` do sistema operacional (com fallback quando `tzdata` não está presente).
  - CSV: separador `;`, UTF-8 com BOM e quantidade sem ponto de milhar para interpretação numérica no Excel PT-BR.
  - PDF: cabeçalho técnico e rodapé normativo (ABNT NBR 15575 / NBR 16280).

---

## 6. Banco de Dados

| Tabela | Responsabilidade |
| --- | --- |
| `users` | Contas (`role`: `admin` / `user`), status `is_active`, hash `bcrypt` e dados de 2FA |
| `password_reset_tokens` | Hash SHA-256 do token de uso único, expiração e `used_at` |
| `system_settings` | Configuração SMTP persistida pelo painel admin |
| `projects` | Obras, proprietário (`owner_id`) e metadados técnicos (RT, ART/RRT, alvará, endereço) |
| `rooms` | Cômodos/muros, dimensões e parâmetros dos módulos em JSON |

---

## 7. Autenticação, Permissões e API

### Modelo de segurança

- **JWT & cookie:** `HS256`, `access_token_expire_minutes` (padrão `480` min), cookie `calcmateriais_session` (`HttpOnly`, `SameSite=Lax`, `Secure` conforme `COOKIE_SECURE`). A API também aceita `Authorization: Bearer`.
- **Logout e senhas:** revogação via `jti` no Redis; senhas de `8` a `128` caracteres com `bcrypt` (`rounds=12`).
- **2FA (TOTP):** `pyotp` com `valid_window=1`, QR Code SVG inline e token temporário `2fa` com validade de `5` min.
- **Recuperação de senha:** token gerado com `secrets.token_urlsafe(32)`, hash SHA-256 no banco e expiração de `60` min.
- **Cadastro público:** controlado por `ALLOW_PUBLIC_REGISTRATION` (padrão `false`); atribui sempre `role="user"` (ignora `role` no payload) e inicia sessão automaticamente. Erros: `403` (desativado), `409` (e-mail já cadastrado) e `422` (validação).
- **Rate limit (standalone):** `/api/auth/login` e `/api/auth/register` compartilham `auth_limit` (`10r/m`, `burst=10 nodelay`; responde `503` por padrão no Nginx standalone ou `429` quando configurado `limit_req_status 429`).
- **RBAC e isolamento:** `AppShell.tsx` oculta **Configurações** para não-admins; o backend valida `require_admin` em todas as rotas administrativas. `GET /api/projects` lista apenas obras do usuário autenticado (inclusive para admin); acesso a obra de terceiros retorna `403` (ou `404` se inexistente).

### Superfície da API

| Endpoint | Acesso |
| --- | --- |
| `GET /health` | Público |
| `GET /api/auth/config` | Público |
| `POST /api/auth/register` | Público (quando `ALLOW_PUBLIC_REGISTRATION=true`) |
| `POST /api/auth/login`, `verify-2fa`, `forgot-password`, `reset-password` | Público |
| `GET /api/auth/me`, `POST /api/auth/logout`, `change-password`, `2fa/setup`, `2fa/enable`, `2fa/disable` | Autenticado |
| `GET/POST /api/users`, `PATCH/DELETE /api/users/{user_id}`, `POST /api/users/{user_id}/reset-password` | Admin |
| `GET/PUT /api/settings/smtp`, `POST /api/settings/smtp/test` | Admin |
| `GET /api/templates`, `POST /api/templates/{slug}/clone` | Autenticado |
| `GET/POST /api/projects`, `GET/PUT/DELETE /api/projects/{id}` | Dono ou admin |
| `GET/POST /api/projects/{id}/rooms`, `PUT/DELETE /api/projects/{id}/rooms/{room_id}` | Dono ou admin |
| `GET /api/projects/{id}/shopping-list`, `export/csv`, `export/pdf` | Dono ou admin |

Documentação interativa disponível em `/api/docs` e `/api/redoc` (respeitando `BASE_PATH`).

---

## 8. Runbook Operacional

```bash
# Subir em modo standalone (build local ou GHCR)
./setup.sh
./setup.sh --pull

# Atualizar código (backend + frontend)
docker compose up -d --build backend frontend
docker compose restart nginx   # apenas se usar o Nginx standalone

# Executar suíte pytest (84 testes, SQLite em memória)
docker compose build backend
docker run --rm -v "$(pwd)/backend:/app:ro" calc-materiais-backend \
  python -m pytest -v -p no:cacheprovider

# Migrations e diagnóstico
docker compose exec backend alembic upgrade head
docker compose exec nginx nginx -t
docker compose logs -f backend

# Reset de senha de qualquer usuário
./scripts/reset_password.sh --email usuario@exemplo.com
```

---

## 9. Roadmap e Melhorias Planejadas

- **Confirmação de e-mail no cadastro público** via link SMTP antes de ativar a conta.
- **Pipeline de CI com testes:** executar `pytest`, `typecheck` e `lint` antes de publicar imagens no GHCR.
- **Testes automatizados de frontend e E2E** (incluindo fluxo sob `BASE_PATH`).
- **Automação de backup/restore** do PostgreSQL.
- **Homologação SMTP** com provedor real em produção.

---

## 10. Convenções para Contribuições

- Manter `calculator.py` puro (sem I/O nem ORM) e adicionar testes unitários cobrindo limites para toda regra nova.
- Usar `_ceil_clean()` em todo arredondamento de embalagem e `formatting.py` para saída PT-BR.
- Construir links e chamadas no frontend via `Link` / `withBasePath()` para compatibilidade com `BASE_PATH`.
- Proteger endpoints administrativos no backend com `require_admin`.
- Ao adicionar variável de ambiente, atualizar `config.py`, `.env.example`, `setup.sh`, `docker-compose.yml` e `docker-compose.ghcr.yml`.
- Nunca versionar `.env`, chaves, certificados ou dados reais.
- Atualizar `README.md` e `briefing.md` no mesmo commit de mudanças estruturais.