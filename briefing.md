# CalcMateriais — Briefing Técnico e Operacional

> Atualizado em: 2026-12-27
>
> Licença: MIT

## 1. Visão Geral

**CalcMateriais** é uma plataforma web para estimar materiais de construção em nove etapas (concreto, alvenaria, telhado, revestimento de base, impermeabilização, pisos e azulejos, forro e paredes de drywall, rodapés com soleiras e peitoris, e pintura), com consumos de referência **TCPO/SINAPI**, margens de perda ajustáveis, lista de compras consolidada por embalagem e exportação em PDF e CSV com referência às normas **ABNT NBR 15575** e **ABNT NBR 16280**. Administradores contam com um painel para gerenciar contas e configurar o SMTP. É um módulo da suíte **CalcObra** e opera sozinho (standalone) ou atrás do proxy reverso do Hub, em `/materiais`.

O repositório está configurado com licença MIT. Identificadores de exemplo e configurações distribuídas são sanitizados. O briefing não registra segredos, credenciais, domínios internos ou dados pessoais.

## 2. Stack e Arquitetura

| Camada | Tecnologia | Observações |
| --- | --- | --- |
| Proxy / TLS | Nginx `1.27` (Alpine) | Terminação HTTPS (TLS 1.2 e 1.3), redirecionamento de HTTP, cabeçalhos de segurança, proxy `/api` → `backend` e limite por IP nas rotas públicas de autenticação. Configuração gerada por `infra/nginx/entrypoint.sh` |
| Backend | Python `3.12` (`python:3.12-slim`), FastAPI, SQLAlchemy 2.0 síncrono, Pydantic 2 | ReportLab (PDF A4 retrato), Pillow (logo), PyJWT (sessão), `cryptography` (segredos salvos), `bcrypt` (senhas), `pyotp` e `qrcode` (TOTP e QR Code) e Alembic (migrations) |
| Frontend | Node `22` (`node:22-alpine`), Next.js 15 (`output: standalone`), React 19, TypeScript, Tailwind CSS 4 | Tema claro (fundo `#F6F7F8`, cards brancos, terracota `#C2410C`), ícones `@phosphor-icons/react`, sem emojis, favicon em `src/app/icon.svg` |
| Banco | PostgreSQL 16 (serviço `postgres`) | Credenciais gerenciadas por ambiente e não registradas neste documento |
| Sessões | Redis 7 com AOF (serviço `redis`) | Identificadores (`jti`) dos tokens encerrados no logout, até a expiração, e contadores de tentativas de autenticação |
| Rede | `calc-materiais_default` | Somente o Nginx publica portas. Atrás do Hub, o proxy externo entra nesta rede |
| Volumes | `calc-materiais_postgres_data` e `calc-materiais_redis_data` | Dados do banco e do Redis |
| Testes | `pytest` no estágio `test` da imagem do backend, com `backend/` montado | Suíte backend com **1049 testes**, em SQLite na memória |
| Testes de interface | Playwright `1.66` e Chromium do Alpine, em `e2e/` | 18 cenários em 3 larguras (**54 testes**), contra as imagens finais, com PostgreSQL e Redis descartáveis. Fora do `check.sh` |
| CI | GitHub Actions (`ci.yml`) | Executa `scripts/check.sh` em pull requests e antes de cada publicação |
| CI, sob demanda | GitHub Actions (`e2e.yml`) | Executa `scripts/check-e2e.sh`, só por disparo manual |
| Publicação | GitHub Actions (`docker-publish.yml`) | Constrói e publica as imagens no GHCR, para `amd64` e `arm64`, somente se o `ci.yml` passar |

### Modos de Operação

| | Standalone | Atrás do proxy do Hub |
| --- | --- | --- |
| `BASE_PATH` | vazio | `/materiais` |
| Entrada | Nginx deste projeto, nas portas 80 e 443 | Proxy externo; o Nginx deste projeto fica parado |
| Endereço dos containers | Resolvido uma vez, quando o Nginx inicia | DNS dinâmico, renovado a cada 10 s |
| Após recriar containers | `docker compose restart nginx` | Nenhuma ação |
| Limite nas rotas de autenticação | `auth_limit`: 10 por minuto, folga de 10, corpo de até 64 KB, resposta `429` | Definido no proxy do Hub (exemplo no `README.md`) |
| Imagens | GHCR ou build local | Somente build local |

Rotas que o proxy externo deve atender:

| Rota externa | Destino | Tratamento |
| --- | --- | --- |
| `/materiais/api/auth/login` e `/materiais/api/auth/register` | `calc-materiais-backend-1:8000` | Remove `/materiais` e aplica o limite por IP |
| `/materiais/api/` | `calc-materiais-backend-1:8000` | Remove `/materiais`; corpo de até 10 MB |
| `= /materiais` e `/materiais/` | `calc-materiais-frontend-1:3000` | Mantém o caminho. Inclui `/materiais/health` e `/materiais/icon.svg` |

- **DNS dinâmico:** `resolver` do Docker com `valid=10s` e destino em variável (`set $cm_backend ...`). Com destino fixo, o proxy guardaria o endereço antigo dos containers.
- **Nomes de container:** usar os nomes completos. `backend` e `frontend` se repetem entre os módulos e podem resolver para o container errado.
- **Barra final:** o Next.js redireciona `/materiais/` para `/materiais` (`308`). O proxy não deve fazer o redirecionamento contrário, para não criar um loop. A raiz do módulo leva a `/materiais/obras` (`307`).
- **Cabeçalhos:** repassar `Host`, `X-Real-IP`, `X-Forwarded-For` e `X-Forwarded-Proto`.

A configuração completa de exemplo está no `README.md`, em "Atrás do proxy do Hub".

### Particularidades do Ambiente

- `pytest`, ESLint e TypeScript podem rodar em containers Docker; não é preciso ter as dependências do projeto no host.
- `backend/tests` não entra na imagem. Para testar, monte `backend/` no container (seção 7).
- Containers do Compose: `postgres`, `redis`, `backend`, `frontend` e `nginx`. Atrás do Hub, `nginx` fica parado.
- `BASE_PATH` é gravado no build do frontend: mudar o prefixo exige `docker compose up -d --build frontend`. No backend, todas as variáveis são lidas ao iniciar, e basta recriar o container.
- `PUBLIC_APP_URL` e `CORS_ORIGINS` não levam o prefixo: o backend acrescenta o `BASE_PATH` aos links de redefinição.
- O cookie `calcmateriais_session` usa o `BASE_PATH` como `Path`, o que o separa dos cookies de outros módulos no mesmo domínio.
- O cálculo é refeito a cada consulta e não é gravado. Mudanças nas regras valem imediatamente para as obras existentes. As exceções são o orçado das compras e as revisões salvas, que ficam congelados.
- Atrás do Hub, não execute `./setup.sh`, `docker compose restart nginx` nem `docker compose up -d` sem nomes de serviço: eles subiriam o Nginx local. Um `docker-compose.override.yml` não versionado, com `profiles: ["standalone"]` no `nginx`, evita o acidente.
- Após edições diretas no GitHub, sincronizar o ambiente antes de trabalhar novamente com `git pull --rebase origin main`.
- Variáveis sensíveis ficam apenas em `.env` (não versionar nem exibir valores em logs ou comandos).
- O `SECRET_KEY` assina os tokens de sessão. Se for trocado, as sessões e os segredos salvos são invalidados: os usuários precisam entrar de novo, e a senha SMTP e o 2FA precisam ser recadastrados.

## 3. Estrutura Principal

```text
calc-materiais/
├── .github/workflows/ci.yml             # Verificações
├── .github/workflows/docker-publish.yml # Imagens no GHCR, depois das verificações
├── setup.sh                             # Instalação em um comando (.env, certificado, containers, migrations e admin inicial); --pull usa o GHCR
├── docker-compose.yml                   # Os 5 serviços, com build local
├── docker-compose.ghcr.yml              # Os 5 serviços, com imagens prontas do GHCR (somente na raiz)
├── backend/
│   ├── alembic/versions/                # Migrations (0001 a 0011)
│   ├── app/
│   │   ├── main.py                      # Criação da aplicação, CORS e registro de routers
│   │   ├── cli.py                       # seed-admin, reset-password e purge-audit
│   │   ├── core/
│   │   │   ├── config.py                # Variáveis de ambiente e normalização do BASE_PATH
│   │   │   ├── security.py              # bcrypt, JWT, TOTP e hash dos tokens de redefinição
│   │   │   ├── crypto.py                # Criptografia dos segredos salvos no banco
│   │   │   ├── redis.py                 # Sessões encerradas e contadores de tentativas
│   │   │   ├── audit.py                 # audit(): log de texto e envio do evento para a tabela
│   │   │   ├── audit_store.py           # Fila, gravação, proteção contra enxurrada e retenção
│   │   │   └── database.py              # Conexão com o PostgreSQL
│   │   ├── models/                      # user.py, project.py, room.py, element.py, setting.py, reset_token.py, audit_event.py, purchase.py, branding.py, legal.py e instance.py
│   │   ├── schemas/
│   │   │   ├── fields.py                # Regras de nome e senha compartilhadas
│   │   │   ├── calculation.py           # Configuração e resultado dos módulos, dos vãos e da lista
│   │   │   ├── element.py               # Elementos fora dos cômodos: tipos e concreto
│   │   │   ├── roof.py                  # Telhado: configuração, geometria e resultado
│   │   │   └── auth.py, user.py, project.py, room.py, setting.py, audit.py, purchase.py, comparison.py, revision.py, branding.py, legal.py, instance.py
│   │   ├── api/
│   │   │   ├── deps.py                  # Sessão, cookie e require_admin
│   │   │   └── routes/                  # auth.py, users.py, settings.py, templates.py, projects.py, rooms.py, elements.py, purchases.py, comparisons.py, revisions.py, branding.py, legal.py, public.py, audit_logs.py e health.py
│   │   └── services/
│   │       ├── calculator.py            # Motor de cálculo e embalagens de tinta
│   │       ├── finishes.py              # Lista de vãos, rodapés, soleiras e peitoris
│   │       ├── waterproofing.py         # Impermeabilização: áreas, sistemas e proteção mecânica
│   │       ├── drywall.py               # Forro e paredes de drywall: chapas, estrutura, juntas e acessórios
│   │       ├── concrete.py              # Concreto sem aço: volumes, traços, usinado e aviso estrutural
│   │       ├── elements.py              # Elementos fora dos cômodos: cópia, serialização e parcelas
│   │       ├── roof.py                  # Telhado: demandas, produtos e aviso
│   │       ├── mortar.py                # Traços e camadas de argamassa, comuns aos módulos
│   │       ├── rounding.py              # _ceil_clean() e demais arredondamentos
│   │       ├── aggregator.py            # Lista de compras consolidada por categoria
│   │       ├── memory.py                # Memória de cálculo: parcelas, partes e água do contrapiso e do concreto
│   │       ├── stages.py                # Registro único das etapas da obra
│   │       ├── rooms.py                 # Lista única dos campos do cômodo, cópia e serialização
│   │       ├── units.py                 # Unidades de compra no singular e no plural
│   │       ├── whatsapp.py              # Texto da lista para WhatsApp
│   │       ├── purchases.py             # Orçado × Comprado: orçado fixado, resumo e desvios
│   │       ├── comparison.py            # Duas listas de materiais lado a lado; cenários calculados sem banco
│   │       ├── revisions.py             # Snapshot da obra e o que mudou entre dois deles
│   │       ├── branding.py              # Tratamento da logo e marca do dono da obra
│   │       ├── legal.py, legal_preset.py # Textos legais em vigor (banco → `LEGAL_*`) e modelo open source
│   │       ├── instance.py              # Cadastro público em vigor (banco → `.env`)
│   │       ├── singleton.py             # Tabelas de uma linha só: leitura com trava e primeira gravação
│   │       ├── openings.py              # Portas e janelas em texto, para o PDF: detalhamento e resumo
│   │       ├── exporter.py              # PDF (ReportLab) e CSV
│   │       ├── formatting.py            # Números e datas em PT-BR, sem depender do locale
│   │       ├── accounts.py              # Criação de contas pelo painel e pelo cadastro público
│   │       ├── templates.py             # 3 obras-modelo e 5 modelos de cômodo
│   │       └── email.py                 # Configuração e envio SMTP
│   └── tests/                           # 34 arquivos de teste pytest
├── frontend/src/
│   ├── app/
│   │   ├── page.tsx                     # Redireciona para /obras
│   │   ├── login/page.tsx               # Login, etapa do código 2FA e link de cadastro
│   │   ├── cadastro/page.tsx            # Cadastro público, ou aviso quando desativado
│   │   ├── privacidade/page.tsx, termos/page.tsx # Textos legais, fora do AppShell
│   │   ├── recuperar-senha/page.tsx     # Pedido de link
│   │   ├── redefinir-senha/page.tsx     # Nova senha a partir do link
│   │   ├── obras/page.tsx               # Lista de obras, nova obra, duplicação e obras-modelo
│   │   ├── obras/[id]/page.tsx          # Cômodos, elementos fora deles, lista e compras
│   │   ├── obras/[id]/comparar/page.tsx # Comparativo de cenários
│   │   ├── obras/[id]/revisoes/page.tsx # Revisões: salvar, listar, comparar, restaurar e excluir
│   │   ├── conta/page.tsx               # Senha, 2FA e identidade no PDF (BrandingSection)
│   │   ├── configuracoes/page.tsx       # Abas Usuários, SMTP / E-mail, Termos e Privacidade e Auditoria (admin)
│   │   ├── health/route.ts              # Verificação de saúde do frontend
│   │   └── icon.svg                     # Favicon
│   ├── components/
│   │   ├── AppShell.tsx                 # Cabeçalho, menu por perfil e aviso de acesso restrito
│   │   ├── AuthProvider.tsx             # Usuário atual e logout
│   │   ├── ShoppingListPanel.tsx        # Lista de compras, perda global e exportação
│   │   ├── StageFilter.tsx              # Filtros por etapa e por situação
│   │   ├── PurchasePanel.tsx            # Modo loja: resumo, filtros e cartões (PurchaseCard, PurchaseFormModal)
│   │   ├── AuditLogPanel.tsx            # Aba Auditoria: filtros, tabela ou cartões e paginação
│   │   ├── RoomFormModal.tsx            # Cômodo e configuração dos módulos
│   │   ├── room-form/                   # Partes do formulário: medidas, vãos, modelos, um arquivo por módulo e padrões
│   │   ├── ElementsPanel.tsx            # Aba Fora dos Cômodos: seções Concreto e Telhado
│   │   ├── ElementFormModal.tsx         # Elemento novo ou em edição; os campos ficam em element-form/
│   │   ├── FinishesSummary.tsx          # Rodapés, soleiras e peitoris no cartão do cômodo
│   │   ├── WaterproofingSummary.tsx     # Impermeabilização no cartão do cômodo
│   │   ├── DrywallCeilingSummary.tsx, DrywallWallSummary.tsx # Forro e parede de drywall no cartão do cômodo
│   │   ├── legal/                       # Rodapé, páginas de texto, LegalTextRenderer (texto puro em JSX) e LegalSettingsSection (painel)
│   │   ├── settings/                    # PublicRegistrationCard: interruptor do cadastro público
│   │   ├── compare/                     # Comparativo: atalhos, campos de cada cenário e resultado
│   │   ├── revisions/                   # Revisões: formulário, lista, comparação, mudanças nas medidas e aviso da restauração
│   │   ├── MaterialDiffTable.tsx        # Duas listas de materiais lado a lado, sem saber de onde vêm
│   │   ├── RoomPlan.tsx                 # Prévia 2D em SVG, no formulário e no cartão do cômodo
│   │   └── ProjectFormModal.tsx, Modal.tsx
│   ├── lib/api.ts                       # Wrapper fetch e endereços de exportação
│   ├── lib/publicConfig.ts              # /auth/config, pedida uma vez por carregamento
│   ├── lib/basePath.ts                  # withBasePath() para o prefixo de URL
│   ├── lib/format.ts                    # Formatação numérica e rótulos
│   ├── lib/stages.ts                    # Etapas da obra: espelho de stages.py
│   ├── lib/concrete.ts                  # Concreto: rótulos, limites, padrões e prévia do volume
│   ├── lib/roof.ts                      # Telhado: rótulos, limites, padrões e prévia da área
│   ├── lib/floorPlan.ts                 # Geometria da prévia 2D: funções puras, sem rede nem DOM
│   ├── lib/pricing.ts                   # Preços digitados na comparação, só no navegador
│   ├── lib/loss.ts                      # Ajuste global de perda, comum à lista e ao modo loja
│   └── types/domain.ts                  # Tipos da API
├── infra/nginx/entrypoint.sh            # Gera a configuração do Nginx conforme o BASE_PATH
├── e2e/                                 # Testes de interface, com package.json próprio
│   ├── tests/                           # Um arquivo por fluxo
│   ├── support/                         # Login, vigia do console e obra de exemplo
│   ├── seed.py                          # Contas de teste; recusa qualquer outro banco
│   └── nginx.conf                       # Proxy com /materiais, só na rede dos testes
├── scripts/check.sh                     # Testes, tipos, lint e build, no local e no CI
├── scripts/check-e2e.sh                 # Sobe o ambiente descartável e roda os testes de interface
├── scripts/reset_password.sh            # Nova senha pelo terminal
├── scripts/backup-local.sh              # Backup do banco, com validação e retenção
├── scripts/restore-local.sh             # Restauração, só com o nome do banco confirmado
├── docs/PADRAO_PRIVACIDADE.md           # Modelo de privacidade e termos para outros projetos da suíte
└── docs/screenshots/                    # Capturas de tela com obras-modelo
```

## 4. Banco de Dados (Tabelas Principais)

* **`users`**: `id` (UUID), `email` (único), `full_name` (160), `hashed_password`, `role` (`admin` ou `user`), `is_active`, `totp_enabled`, `totp_secret` (nulo), `token_version`, `terms_accepted_at` e `terms_version` (migração `0009`, nulos fora do cadastro público), `created_at`, `updated_at`. Administrador é quem tem `role = 'admin'`; o e-mail não concede acesso.
* **`password_reset_tokens`**: `id`, `user_id` (FK `CASCADE`), `token_hash` (SHA-256, único), `expires_at`, `used_at` (nulo), `created_at`.
* **`system_settings`**: pares `key` e `value` (JSON). Guarda a configuração SMTP salva pelo painel.
* **`audit_events`** (migração `0003`): `id`, `created_at`, `event_type`, `status` (`success`, `failure` ou `blocked`), `actor_user_id` (FK `SET NULL`), `actor_label` (e-mail mascarado), `ip_address` (completo), `resource_type`, `resource_id`, `resource_label` e `details` (JSON pequeno). Retenção de **90 dias**.
* **`purchase_plans`** (migração `0004`): uma linha por obra com compras iniciadas (`project_id`, `started_at`, `budgeted_at`).
* **`purchase_items`** (`0004`): o orçado fixado, único por `(project_id, item_key)`: etapa, material, especificação, unidade, embalagem, `budgeted_quantity`, `planned_unit_price` (opcional) e `checked`.
* **`purchase_entries`** (`0004`): compras parciais: `quantity`, `unit_price` (só quando foi o valor informado), `total_paid`, `purchased_on`, `supplier` e `note`. Quantidades e valores usam `Numeric`. As três tabelas seguem a exclusão da obra por `ON DELETE CASCADE`, sem `relationship` em `Project`.
* **`user_branding`** (migração `0005`): `user_id` (chave primária, FK `CASCADE`), `company_name`, `phone`, `email`, `website`, `registration`, `logo_bytes` (até 1 MB no envio, regravada em no máximo 800x400 px), `logo_content_type`, `logo_updated_at` e `updated_at`. Sem `relationship` em `User`.
* **`legal_settings`** (migração `0010`): linha única (`id = 1`, com `CHECK`), criada no primeiro salvamento. `operator_name` (160), `contact_email` (254), `contact_url` (500), `document` (40), `version` (40; a API aceita 32), `terms_body` e `privacy_body` (texto; a API aceita 20.000 caracteres), `updated_at` e `updated_by_user_id` (FK `SET NULL`). Tudo anulável: vazio significa sem personalização.
* **`instance_settings`** (migração `0011`): linha única (`id = 1`, com `CHECK`), criada na primeira escolha. `public_registration_enabled` (booleano; nulo usa `ALLOW_PUBLIC_REGISTRATION`), `updated_at` e `updated_by_user_id` (FK `SET NULL`).
* **`projects`**: `id`, `owner_id` (FK `CASCADE`), `name` (180), `usage_type` (`RESIDENCIAL`, `COMERCIAL` ou `REFORMA`), `notes`, `technical_responsible` (180), `art_rrt_number` (80), `permit_number` (80), `address` (255), `created_at`, `updated_at`.
* **`rooms`**: `id`, `project_id` (FK `CASCADE`), `name` (140), `surface_type` (`AMBIENTE` ou `MURO`), `width_m`, `length_m`, `ceiling_height_m`, `openings_area_m2`, `masonry_config`, `plaster_config`, `tiling_config`, `painting_config` e `extras_config` (JSON; a última, da migração `0006`, é nula nos cômodos antigos), `created_at`, `updated_at`.
* **`project_elements`** (migração `0007`): elementos da obra fora dos cômodos: `id`, `project_id` (FK `CASCADE`, com índice), `element_type` (`CONCRETO` ou `TELHADO`), `name` (140), `config` (JSON validado pelo tipo), `created_at`, `updated_at`. Um tipo desconhecido é ignorado na leitura e mantido no banco e na duplicação, para o rollback de uma versão futura.
* **`project_revisions`** (migração `0008`): `id`, `project_id` (FK `CASCADE`, com índice), `revision_number` (único por obra), `note` (120), `global_loss_pct`, `inputs_snapshot` e `materials_snapshot` (JSON) e `created_at`. `Project` não tem relação com ela no ORM: a exclusão depende do `ON DELETE CASCADE`.
* Migrations com Alembic: `alembic upgrade head`, executado pelo `setup.sh` e nas atualizações. O backend não altera o banco ao iniciar. A `0006` deve ser aplicada **antes** de subir o código que a usa: sem a coluna, toda leitura de `rooms` responde 500, embora login e `/api/health` continuem normais. O código anterior funciona com ela, e o rollback não exige `downgrade`, que apagaria os vãos e acabamentos salvos. A `0007` segue a mesma ordem: sem `project_elements`, o código a partir de `0ab0ac1` responde 500 em tudo que lê obras, e criar uma obra responde 500 depois de já tê-la gravado; o código de `9df4ee1` funciona com a tabela, com resultados idênticos. A `0008` também vai antes do código, mas sem ela só as rotas de revisões falham. O backup passa de 12 para 13 tabelas. A `0009` e a `0010` seguem a mesma ordem; o efeito de cada uma está na seção 6. Com a `0010`, o banco e o backup têm 14 tabelas; com a `0011`, 15. Nas mais antigas, a falta afeta só um recurso: sem a `0003`, a aba Auditoria; sem a `0004`, a aba Compras; sem a `0005`, a seção "Identidade no PDF", e os PDFs saem sem marca. Desfazer a `0007` apagaria os elementos cadastrados.

## 5. Rotas da API (prefixo `/api`)

Atrás do Hub, os endereços externos recebem também o prefixo `/materiais`.

| Método e Rota | Proteção | Função |
| --- | --- | --- |
| `GET /health` · `GET /api/health` | Pública | Estado do backend, do banco e do Redis |
| `GET /api/auth/config` | Pública | Booleanos `allow_public_registration` (valor em vigor: painel ou `.env`) e `public_calculator_enabled` e os metadados legais em vigor (`legal_operator_name`, `legal_contact_email`, `legal_contact_url`, `legal_document`, `legal_version`). Não traz os textos. Se a leitura do banco falhar, responde com os valores de `LEGAL_*` e com o cadastro desligado |
| `GET /api/legal` | Pública | Os mesmos metadados, `terms_body` e `privacy_body` (`null` = texto padrão), `has_custom_terms` e `has_custom_privacy` |
| `POST /api/public/calculate` | Pública + flag | Calculadora rápida: um cômodo, com os limites de `RoomCreate`, sem sessão e sem banco. `404` desativada, `413` acima de 64 KB, `415` fora de `application/json`, `422` dados inválidos ou campo desconhecido, `429` com `Retry-After`, `503` sem o Redis |
| `POST /api/auth/register` | Pública + flag | Cria conta comum e inicia a sessão. `403` desativado, `409` e-mail já usado, `422` dados inválidos |
| `POST /api/auth/login` · `POST /api/auth/verify-2fa` | Pública | Autenticação. Com 2FA ativo, o login devolve `requires_2fa` e `temp_token` (5 min) em vez da sessão |
| `POST /api/auth/forgot-password` · `POST /api/auth/reset-password` | Pública | Pedido de link (resposta genérica) e troca de senha com token de uso único, válido por 60 min |
| `GET /api/auth/me` · `POST /api/auth/logout` · `POST /api/auth/change-password` | Auth | Perfil atual, encerramento da sessão e troca de senha com validação da atual, que renova a sessão em uso e encerra as demais |
| `POST /api/auth/2fa/setup` · `/enable` · `/disable` | Auth | Ativação e desativação do 2FA pelo usuário |
| `GET/POST /api/users` · `PATCH/DELETE /api/users/{id}` · `POST /api/users/{id}/reset-password` | Admin | Gestão de contas. A exclusão remove também as obras |
| `POST /api/users/{id}/2fa/disable` | Admin | Remove o 2FA de outro usuário e encerra as sessões dele. `400` para a própria conta, `404` inexistente, `409` sem 2FA ativo |
| `GET/PUT /api/settings/legal` | Admin | Textos legais: valores salvos, valores do ambiente, valores em vigor, data da alteração e modelo open source. O `PUT` substitui todos os campos (ausente ou vazio limpa) e recusa campo desconhecido. Gera `legal_settings_updated`, só com os nomes dos campos alterados e a versão em vigor |
| `GET/PUT /api/settings/registration` | Admin | Cadastro público: `effective`, `saved` (`true`, `false` ou `null`), `server_default` e `updated_at`. O `PUT` exige `public_registration_enabled`, booleano ou `null` (volta ao `.env`). Gera `instance_settings_updated` só quando a escolha muda |
| `GET/PUT /api/settings/smtp` · `POST /api/settings/smtp/test` | Admin | Configuração de SMTP e e-mail de teste; a senha nunca é retornada |
| `GET /api/admin/audit-logs` | Admin | Auditoria, do mais recente ao mais antigo. Aceita `page`, `page_size` (até 100), `days` (padrão 7, até 90), `event_type`, `status` e `q` (usuário, IP ou recurso) |
| `GET /api/templates` · `POST /api/templates/{slug}/clone` | Auth | Lista as obras-modelo e cria uma obra a partir delas |
| `GET /api/templates/rooms` | Auth | Lista os modelos de cômodo, prontos para preencher o formulário |
| `GET/POST /api/projects` | Auth | Obras do próprio usuário, inclusive para o administrador |
| `GET/PUT/DELETE /api/projects/{id}` | Dono ou admin | Gestão da obra. `403` para obra de outro usuário |
| `GET/POST /api/projects/{id}/rooms` · `PUT/DELETE /api/projects/{id}/rooms/{room_id}` | Dono ou admin | Gestão de cômodos, com o cálculo na resposta |
| `GET/POST /api/projects/{id}/elements` · `PUT/DELETE /api/projects/{id}/elements/{element_id}` | Dono ou admin | Gestão dos elementos fora dos cômodos, com o cálculo na resposta. O tipo não muda na edição (`409`), e a configuração é validada pelo tipo salvo (`422`) |
| `POST /api/projects/{id}/duplicate` | Dono ou admin | Copia a obra, os cômodos e os elementos para quem pediu, sem ART/RRT e alvará |
| `GET /api/projects/{id}/shopping-list` | Dono ou admin | Lista consolidada; aceita `loss_override_pct` (0 a 50) e `stage` (um código de `ConstructionStage`, como `ALVENARIA` ou `FORRO_DRYWALL`; outro valor responde `422`) |
| `POST /api/projects/{id}/compare` | Dono ou admin | Compara dois cenários: `a` e `b` são cômodos completos, com os limites de `RoomCreate`, e `loss_override_pct` é opcional. Só calcula: não grava nem gera evento de auditoria. Campo desconhecido no corpo responde `422` |
| `GET/POST /api/projects/{id}/revisions` | Dono ou admin | Lista leve, com `limit`, e salvamento, com `note` e `global_loss_pct` opcionais. `409` no limite, em salvamentos simultâneos ou em obra vazia |
| `GET/DELETE .../revisions/{revision_id}` · `GET .../revisions/{revision_id}/compare?against=` | Dono ou admin | Detalhe, exclusão e comparação com outra revisão ou com `current`. Revisão de outra obra: `404` |
| `POST .../revisions/{revision_id}/restore` | Dono ou admin | Restaura cômodos e elementos, sem corpo. Responde a revisão, a cópia de segurança (`safety_revision`, `null` em obra vazia), as contagens e o que não mudou. `409` no limite de 25 ou em conflito; `422` se a revisão não for aceita pelos schemas atuais |
| `GET/PUT /api/account/branding` · `GET/PUT/DELETE /api/account/branding/logo` | Conta conectada | Identidade no PDF da própria conta. A logo vai como bytes crus no corpo, em `image/png` ou `image/jpeg`; `413` acima de 1 MB (1.000.000 de bytes), `415` para outro tipo e `422` para conteúdo inválido |
| `GET /api/projects/{id}/purchases` · `POST .../purchases/start` · `POST .../purchases/refresh` | Dono ou admin | Resumo Orçado × Comprado, início das compras e atualização do orçado. `409` ao iniciar duas vezes ou alterar antes de iniciar |
| `PATCH .../purchases/items/{item_key}` · `POST .../purchases/entries` · `PUT/DELETE .../purchases/entries/{id}` | Dono ou admin | Preço previsto e conclusão manual; compras parciais (`buy_remaining` compra o que falta). Toda alteração devolve o resumo |
| `GET /api/projects/{id}/export/csv` · `GET /api/projects/{id}/export/pdf` | Dono ou admin | Exportação da lista; aceita `loss_override_pct` e `stage`, que também vai para `details` na auditoria |

A sessão é um JWT (`HS256`) enviado no cookie `calcmateriais_session` ou em `Authorization: Bearer`. A documentação interativa, em `/api/docs`, só abre com `ENABLE_API_DOCS=true`.

## 6. Funcionalidades Concluídas e Validadas

* **Motor de cálculo**: `calculator.py` reúne funções puras, sem acesso ao banco. Calcula geometria com desconto de vãos, blocos e argamassa, chapisco, reboco e contrapiso, caixas, argamassa colante e rejunte, selador, massa e tinta. Perda padrão de 10% (15% na paginação diagonal e 5% na pintura).
* **Arredondamento de embalagens**: `_ceil_clean()` arredonda para cima depois de eliminar o ruído de ponto flutuante (IEEE-754), que somaria uma unidade indevida. É usado em sacos, caixas, barricas, rejunte e galões, e na areia, para cima em 2 casas (`_ceil_2dp()`). Vão para o valor mais próximo as áreas das superfícies (2 casas, antes do cálculo) e os litros exibidos de tinta e selador (1 casa; as embalagens usam o volume exato).
* **Precisão**: os resultados por cômodo guardam o valor sem arredondar, e a API os mostra com 2 a 4 casas (tipos `Rounded2` a `Rounded4` em `calculation.py`). Só o total da obra é arredondado.
* **Piso e parede**: linhas separadas na lista. `box_area_m2` é a caixa do piso; `wall_box_area_m2`, quando ausente, herda esse valor, e `floor_reserve_boxes`/`wall_reserve_boxes` valem 0, o que mantém os cômodos antigos. A reserva é somada em caixas inteiras depois do arredondamento e aparece à parte na memória (`reserve`).
* **Contrapiso**: camada de `plaster_config`, com `leveling_mm` (0 a 100 mm, somado à espessura) e `loss_pct` próprio (0 a 50%). Os padrões, 0 e `null` (perda do módulo), mantêm os números dos cômodos antigos. Cimento e areia são somados aos do reboco. Na memória, `parts` separa o contrapiso das paredes, e `water_liters`/`water_note` estimam a água (0,5 L por kg de cimento e cal), que não vai para a lista, o CSV, o PDF nem o WhatsApp.
* **Lista de vãos** (`extras_config.openings`): até 30 linhas de porta ou janela. Com `openings_source` igual a `LISTA` e ao menos uma linha, a área somada substitui `openings_area_m2`; com `MANUAL` ou lista vazia, vale o valor manual, que nunca é apagado nem somado. A regra está em `effective_openings_area()`, e `geometry.openings_area_m2` traz a área em uso.
* **Posição dos vãos** (`wall` e `offset_m`, opcionais em cada linha): só para a prévia 2D, sem uso em nenhum cálculo ou exportação. `wall` é `SUPERIOR` ou `INFERIOR` (na largura), `ESQUERDA` ou `DIREITA` (no comprimento) ou `FRONTAL` (só em muro); `offset_m` conta a partir do canto esquerdo ou de cima e exige parede e quantidade 1. `check_opening_positions()`, em `schemas/room.py`, responde 422 se o vão não couber na parede, inclusive quando o `PUT` muda só a medida do cômodo. A leitura não valida, para um dado antigo nunca impedir a obra de abrir. O espelho no frontend é `positionProblem()`, em `lib/floorPlan.ts`.
* **Tipo e abertura das portas** (`door_type`, `door_side` e `door_swing`, opcionais e só em portas; 422 em janelas): também só para a prévia 2D. `door_type` é `ABRIR`, `ABRIR_DUPLA` ou `CORRER`; `door_side` é a ponta da parede (`INICIO`, esquerda ou de cima; `FIM`, direita ou de baixo) onde ficam as dobradiças ou para onde a folha corre; `door_swing` é `DENTRO` ou `FORA`. Nulos mantêm o desenho antigo: abre para dentro, com 2 folhas acima de 1,20 m. `doorStyle()` decide o desenho, e `doorChoices()`, o que a tela oferece. A porta de correr acima de 1,20 m tem sempre 2 folhas dentro do vão. No muro, só o tipo vale.
* **Rodapés, soleiras e peitoris** (`finishes.py`): o rodapé é o perímetro menos as portas da lista ou, sem elas, menos `doors_width_m`; muro não tem rodapé. As barras são `_ceil_clean()` do total da obra em metros, já com perda, dividido pelo comprimento da barra. Soleiras usam as portas da lista ou, sem elas, a quantidade manual; peitoris usam só as janelas. Altura, comprimento da barra e medidas da peça entram no `item_key`. A perda global vale para rodapés e para o que é comprado por metro, mas **não para soleiras e peitoris por peça** (`unit` `UN`), que usam sempre a `loss_pct` própria; `lib/loss.ts` segue a mesma regra.
* **Impermeabilização** (`waterproofing.py`, em `extras_config.waterproofing`, nulo com o módulo desligado): um sistema por cômodo, e cada um guarda os próprios números. A área é piso + subida nas paredes (perímetro sem as portas, pela mesma `doors_to_skip()` do rodapé) + área extra; muro não calcula. Na manta, `overlap_pct` é separado de `loss_pct`: a perda global troca só a segunda. O primer usa a mesma área, sem a sobreposição, e a regra de latas e galões da tinta, com `package_quantity`.
* **Tela de reforço**: campos `reinforcement_*` de `WaterproofingConfig`, desligada por padrão. Área = perímetro sem as portas × `reinforcement_width_m` + `reinforcement_extra_m2`, mais `reinforcement_loss_pct`, que a perda global substitui. Não depende do sistema nem da subida nas paredes. O rolo entra no `item_key` (`impermeabilizacao:reinforcement-mesh:50.0`). Os campos são planos de propósito: um grupo aninhado faria `f54f37c` responder 500 ao comparar revisões salvas com ele.
* **Proteção mecânica**: só sobre o piso, com cimento e areia próprios na etapa de Impermeabilização, separados do contrapiso. A tela avisa quando os dois estão ligados. A nota do cimento cita só as etapas que o usam, a partir de `cement_key` em `stages.py`.
* **Forro de drywall** (`drywall.py`, em `extras_config.drywall_ceiling`, nulo com o módulo desligado): usa a área do teto e o perímetro inteiro, sem descontar vãos; muro não calcula. Uma só `loss_pct` (padrão de 10%) vale para todos os itens, e a perda global a substitui. `finishing` liga fita e massa. Tipo e tamanho da chapa, perfil do contorno, comprimento das barras, rolo e balde entram no `item_key`; coeficientes e perda, não. Tirantes e parafusos são comprados por unidade. Os acessórios têm uma chave cada (`joiners_enabled`, `metal_screws_enabled`, `anchors_enabled`, `insulation_enabled`), falsa por padrão.
* **Parede de drywall** (`calculate_drywall_wall`, em `extras_config.drywall_wall`, nulo com o módulo desligado): `source` escolhe entre `SUPERFICIE` (perímetro e área líquida do cômodo ou do muro) e `MANUAL` (extensão, altura e vãos próprios). Montantes por parede: `ceil(lado ÷ espaçamento) + 1`. Parafusos seguem os metros de montante, por isso variam com o espaçamento; os padrões ficam a menos de 6% das tabelas Knauf W111 para 60 e 40 cm, conferido por teste. Os montantes são somados em metros, sem plano de corte. `profile_mm` só identifica o produto, e entra no `item_key`.
* **Forro e parede no mesmo cômodo**: o produto igual tem a mesma chave de propósito, para somar e arredondar uma vez só. A memória separa as parcelas, com "(parede)" no nome do cômodo. Fita de papel é a mesma do forro; a telada tem chave própria.
* **Drywall e alvenaria**: um módulo não altera o outro. O formulário avisa quando `SUPERFICIE` cobre as mesmas paredes que alvenaria, chapisco ou reboco (`wetWallModules`, em `lib/drywall.ts`) e oferece desligá-los.
* **Campos planos no drywall**: não aninhar grupos em `drywall_ceiling` nem em `drywall_wall`. A versão `d8c1144` falha ao comparar uma revisão com um grupo que não conhece.
* **Concreto básico** (`concrete.py`, em `project_elements.config`): sapata, pilar, viga, laje (área ou comprimento × largura) ou volume direto, vezes `quantity` inteira, até 10.000 m³ por elemento. `OBRA` gera cimento, areia e brita pelo `mix` (o `CUSTOM` usa `cement_kg_m3`, `sand_m3_m3` e `gravel_m3_m3`); `USINADO` gera só m³, em passos de 0,5 no total da obra. Uma `loss_pct` (padrão de 5%), que a perda global substitui. A água (0,6 L por kg de cimento) fica só na memória. As chaves `concreto:concrete-cement`, `concrete-sand`, `concrete-gravel` e `ready-mix` não dependem de medida, traço nem perda.
* **Inchamento da areia e identificação da peça**: `sand_bulking_pct` (0 a 40, padrão 0) multiplica só a areia do concreto `OBRA`, com o fator à mostra na fórmula e uma explicação em `sand_note`. `purpose` (`VERGA` em viga ou volume, `CALCADA` em laje ou volume; 422 nos demais) só acrescenta um texto ao nome do elemento. Não criar um `shape` para isso: um valor desconhecido impediria a versão anterior de abrir a obra.
* **Aviso estrutural**: `STRUCTURAL_NOTE` vai em `structural_note` na lista inteira ou filtrada por `CONCRETO`, e daí para a tela, o WhatsApp, o PDF e o CSV, em uma linha após a tabela. `frontend/src/lib/concrete.ts` repete o texto no formulário.
* **Telhado** (`schemas/roof.py` e `services/roof.py`, com `element_type` `TELHADO`): um `system` por elemento (obrigatório; define os padrões de inclinação, perda e espaçamento das terças). A área é a projeção com beiral nos 4 lados × `sqrt(1 + (slope_pct / 100)²)`, ou `area_m2` já inclinada, até 20.000 m². `ridge_length_m` nulo usa a cumeeira sugerida; `wood_loss_pct` e `trim_loss_pct` nulos usam `loss_pct`, e a perda global substitui as três. As chapas são contadas pela área útil, sem a sobreposição, e somadas em chapas.
* **Materiais do telhado**: `roof_demands()` gera as demandas e `roof_product()` diz como cada chave é comprada (unidade, barra ou medida); a lista e o cartão usam os dois. O `item_key` leva sistema, tamanho da chapa, modelo e largura útil da metálica, peça e comprimento da barra; coeficientes e perda, não. `ROOF_NOTE` segue o mesmo caminho do aviso estrutural, em `roof_note`.
* **Tipo novo de elemento**: um código em `ElementType`, a configuração e o par de esquemas em `schemas/element.py`, o cálculo em `services/elements.py`, um formulário em `element-form/`, uma seção em `ElementsPanel.tsx` e a etapa. Não precisa de migração.
* **Rollback e etapas novas**: `purchase_items.stage` é validado contra `ConstructionStage`. Uma versão que não conhece a etapa gravada responde 500 em `GET /purchases` daquela obra; o restante funciona. Isso vale para `RODAPES_SOLEIRAS` antes de `b026cc0`, para `IMPERMEABILIZACAO` antes de `45062ef`, para `FORRO_DRYWALL` antes de `9df4ee1`, para `CONCRETO` antes de `0ab0ac1` e para `TELHADO` antes de `b0bd9db`. Com telhado salvo, `0ab0ac1` o ignora (404 ao editar ou excluir), mantém a linha, inclusive ao duplicar, e a remove com a obra. O procedimento está na seção 8, em "Cuidados ao voltar de versão".
* **Rollback e tipo das portas**: `d10a41c` ignora os três campos ao ler e os **descarta se o cômodo for editado e salvo nela**. Nenhum cálculo muda.
* **Rollback e posição dos vãos**: `cd990b2` ignora `wall` e `offset_m` ao ler e os mantém no banco, mas **os descarta se o cômodo for editado e salvo enquanto a produção estiver revertida**, porque o formulário reenvia `extras_config` inteiro. Nenhum cálculo muda.
* **Comparativo de cenários** (`services/comparison.py`): `calculate_room_list()` monta `Project` e `Room` em memória, fora da sessão do banco, e chama `build_shopping_list()`, sem repetir fórmulas; serve também à calculadora sem login. `compare_lists()` alinha duas listas quaisquer por `item_key` e, no que sobra, pela única variante do mesmo material em cada lado (bloco, chapa, caixa de piso). A diferença só é calculada com a mesma unidade. `same_product` diz se um preço vale para os dois lados: é falso quando muda o rendimento ou o consumo, que não entra no `item_key`.
* **Comparativo, auditoria e limites**: o `POST .../compare` exige sessão, dono da obra e `Origin` válida, mas não grava em `audit_events`, como as outras leituras; só as tentativas bloqueadas por origem são registradas. Não recebe `room_id`: nenhum cômodo é lido do banco. A tela envia uma requisição por clique em "Comparar", e nenhuma ao digitar.
* **Rollback do comparativo**: sem migração e sem dado salvo, voltar para `7f233ff` não exige alterar dados nem limpar etapas.
* **Revisões** (`services/revisions.py`): `inputs_snapshot` guarda cômodos e elementos com todas as configurações preenchidas e as medidas já descritas; `materials_snapshot`, a `MaterialList` sem memória de cálculo. Nenhum dos dois é recalculado depois, e um campo que não existia na época é ignorado na comparação. Em uma obra de validação, uma revisão tem cerca de 31 KB em JSON e 5 KB em disco, comprimida pelo PostgreSQL. Não entram endereço, responsável, ART/RRT, observações da obra, dono nem marca.
* **Comparação de revisões**: `GET .../compare?against=` usa `compare_lists()`, o mesmo do comparativo de cenários. O estado atual é calculado com a perda global da revisão A, para não criar diferença artificial. Cômodos e elementos são alinhados pelo `id`: excluir e recriar um cômodo aparece como removido e adicionado. Um campo de configuração novo precisa de rótulo em `_FIELDS`, conferido por teste.
* **Número e limite das revisões**: `max + 1` e 25 por obra (`MAX_REVISIONS_PER_PROJECT`). Só o número da revisão mais recente volta a ser usado, se ela for excluída. Salvar, restaurar e excluir a obra passam por `lock_project()`, que trava primeiro a obra e depois cômodos e elementos (`SELECT ... FOR UPDATE`), sempre nessa ordem, para não haver deadlock. A constraint única continua como segunda barreira, com `409`. Criar e excluir gravam `revision_created` e `revision_deleted`, sem a observação.
* **Restauração** (`restore_revision`): valida o snapshot inteiro antes de gravar (campos ausentes recebem o padrão atual) e faz tudo em uma transação, com a cópia de segurança. Atualiza pelo `id`, remove o que sobra e recria com o **`id` original** o que foi excluído, para `Rev. X × Atual` não mostrar removido e adicionado; só usa um `id` novo se o original já existir em outra obra. `created_at` é regravado em milissegundos crescentes, todos no passado, para manter a ordem da revisão. Elementos de tipo desconhecido não são tocados.
* **O que a restauração não altera**: compras, nome, tipo, endereço, observações, responsável técnico e ART/RRT. A `global_loss_pct` pertence só à revisão e também não volta; a cópia de segurança a grava como `null`.
* **Auditoria da restauração**: um único `revision_restored`, com o número da revisão, o da cópia de segurança e as contagens. A cópia automática não gera `revision_created`.
* **Rollback do Lote 19**: testado com o código de `d8c1144` sobre o mesmo PostgreSQL. Obra, lista, compras, CSV, PDF, revisões, comparações e auditoria abrem. `drywall_wall` e os acessórios são ignorados na leitura e ficam no banco, mas **são descartados se o cômodo for salvo pela tela ou uma revisão for restaurada na versão antiga**. As revisões guardam os campos, e restaurá-las na versão nova os recupera. `diverged` fica verdadeiro; não atualizar o orçado durante a reversão, que tiraria esses itens.
* **Rollback do Lote 21**: testado com o código de `208bca7` sobre o mesmo PostgreSQL. Obra, lista, compras, CSV, PDF, revisões e auditoria abrem, sem perda; a rota de restauração responde `404`, e o evento aparece pelo código, sem rótulo.
* **Rollback das revisões**: `600b9c5` funciona com a `0008` aplicada e revisões salvas, com resultados idênticos, e as exclui junto com a obra. Não executar `downgrade`, que apagaria as revisões, nem `alembic` pela imagem antiga, que não conhece a `0008`.
* **Rollback do Lote 18**: testado com o código de `f54f37c` sobre dados gravados pela versão nova. Obra, lista, PDF, CSV, compras e revisões abrem. `reinforcement_*`, `sand_bulking_pct` e `purpose` são ignorados na leitura e ficam no banco, mas **são descartados se o cômodo ou o elemento for editado e salvo na versão antiga**. Com eles no orçado, `diverged` fica verdadeiro; não atualizar o orçado durante a reversão.
* **Módulo novo por cômodo**: vira um campo opcional de `ExtrasConfig` (`calculation.py`), sem migração. Com o campo ausente, os resultados devem ser os mesmos de antes.
* **Rejunte e cimento**: `format_grout_packs()` divide o rejunte em sacos de 5 kg e 1 kg. O cimento é arredondado por etapa, e `cement_note` informa o total da obra na tela, no WhatsApp e no PDF; o CSV não traz a nota.
* **Embalagens de tinta e selador**: latas de 18 L e galões de 3,6 L para o restante; 4 galões ou mais viram mais uma lata. O texto, com plural correto e sem termos zerados, vem de `format_paint_containers()` e é o mesmo na API (`paint_packaging`), na tela, no PDF e no CSV.
* **Lista de compras**: `aggregator.py` soma as quantidades da obra antes de converter em embalagens, com perda global opcional. Blocos seguem a mesma regra: `blocks_exact` é somado e só o total da obra é arredondado; `blocks_count` vale para o cômodo isolado. O total da lista pode ser menor que a soma das embalagens exibidas em cada cômodo.
* **Memória de cálculo**: `memory.py` gera uma parcela por cômodo ou elemento (área, consumo, perda, subtotal e fórmula), e a lista soma essas parcelas. Cada `ShoppingListItem` leva `stage` e `calculation`, opcionais, com o total antes de arredondar e o critério usado. Novos módulos devem usar a mesma estrutura: `make_term()` aceita base em m², m, un ou m³, e `make_parcel()` aceita origem sem cômodo (`room_id` nulo).
* **Filtro por etapa**: `build_shopping_list(..., stage=)` filtra categorias, itens e textos sem mudar as quantidades; sem `stage`, a lista vem completa. `stages` descreve sempre todas as etapas da obra, com o texto de WhatsApp de cada uma, e por isso a tela troca de etapa sem nova requisição. A nota do cimento só vale para a obra inteira; nas etapas com cimento, `cement_hint` avisa na tela que a outra também usa.
* **Etapa nova**: exige um código em `ConstructionStage`, uma entrada em `STAGES` (`stages.py`), na posição construtiva, e outra em `frontend/src/lib/stages.ts`. Ela só aparece nas obras com itens nela.
* **Campo novo no cômodo**: entra na coluna do modelo e nos esquemas de `schemas/room.py`; criação, duplicação, obras-modelo, cálculo e resposta da API usam `ROOM_FIELDS` (`services/rooms.py`), e `test_rooms.py` acusa o que faltar.
* **Lista no celular**: abaixo de `md`, `ShoppingListCard` substitui a linha da tabela, sem rolagem lateral.
* **Resumo para WhatsApp**: `whatsapp.py` monta o texto, enviado em `whatsapp_text` junto da lista (`null` sem itens). Entre parênteses, `consumo:` é o volume calculado (tinta, selador e primer, que têm `package_quantity`) e `total:` é a soma das embalagens (rejunte). O botão só copia o que já recebeu, com alternativa para navegadores que bloqueiam `navigator.clipboard`.
* **Relatório em PDF**: cabeçalho técnico (responsável, ART/RRT, alvará e endereço), cômodos, uma tabela por etapa na ordem construtiva, observações e aviso normativo no rodapé. Data de emissão no horário de Brasília.
* **Identidade no PDF** (`services/branding.py`): o cabeçalho usa a marca do dono da obra, mesmo quando um administrador baixa o relatório. `process_logo()` identifica PNG ou JPEG pelo conteúdo, confere as dimensões antes de decodificar (16 megapixels, 8.000 px por lado) e regrava só os pixels. Logo ilegível ou tabela ausente gera um aviso no log, e o PDF sai sem ela.
* **Exportação em CSV**: separador `;`, UTF-8 com BOM e quantidades com vírgula decimal e sem ponto de milhar, para o Excel em português importar como número. São sempre 6 colunas; etapa sem itens gera só o cabeçalho da tabela.
* **Chave do material (`item_key`)**: vem dos identificadores do cálculo, como `pisos-azulejos:tiles:floor:reto:2.0`, e não do texto exibido. Bloco, superfície, paginação e tamanho da caixa distinguem materiais; quantidade, perda e reserva, não. Mudar o formato desliga as compras já lançadas.
* **Modo loja** (`purchases.py`): o orçado é uma cópia da lista, com a perda salva em cada cômodo (a tela avisa quando há ajuste global diferente), e não acompanha os cômodos. Tinta e selador usam `package_quantity`, o volume das embalagens fechadas. `diverged` e `changes` mostram a diferença, e `/refresh` atualiza sem apagar compras. Material que saiu do cálculo fica com orçado 0 enquanto tiver compras. O desvio de valor compara o gasto com o preço previsto do que já foi comprado e, com o item concluído, com o total previsto; compra sem valor deixa o desvio do item indefinido. Os decimais saem como texto na API. A cópia de uma obra começa sem compras.
* **Formatação PT-BR**: `formatting.py` formata inteiros, decimais, quantidades e datas em Python puro, com fallback de fuso quando `tzdata` não está instalado.
* **Obras-modelo**: Reforma de Banheiro (`reforma-banheiro`), Pintura de Apartamento 2 Quartos (`pintura-apartamento-2-quartos`) e Construção de Muro 20m (`construcao-muro-20m`).
* **Modelos de cômodo**: catálogo estático em `templates.py`, usado em "Usar modelo" no formulário de novo cômodo. Só preenche os campos; nada é salvo até a confirmação. Um modelo não deve definir valor que o formulário não mostre.
* **Duplicar obra**: a cópia recebe o sufixo ` (Cópia)`, com o nome cortado para caber em 180 caracteres, e mantém a ordem e as configurações dos cômodos e dos elementos. ART/RRT e alvará ficam em branco.
* **Autenticação**: senhas com bcrypt, sessão em cookie `HttpOnly`, `Secure` e `SameSite=Lax`, e logout que invalida o token no Redis. Trocar ou redefinir a senha incrementa `token_version` e invalida os tokens anteriores.
* **Limites de tentativas** (`rate_limit.py`, tabela no `README.md`): contados no Redis, com IPv6 agrupado por `/64`. O limite de login por conta não vale para redes em que ela concluiu um login nos últimos 30 dias (`remember_network()`, chamado só depois do 2FA). Sem o Redis, as rotas que dependem dos limites respondem `503`; as sessões abertas continuam.
* **Cadastro público (`/cadastro`)**: controlado pelo painel ou, sem escolha nele, por `ALLOW_PUBLIC_REGISTRATION`, desligado por padrão. Ignora qualquer `role` enviado e usa as mesmas regras do painel (`accounts.py` e `fields.py`). O e-mail não é confirmado.
* **Interruptor do cadastro** (`services/instance.py`, cartão `PublicRegistrationCard`): o banco é lido a cada pedido, e desligar vale na hora. Toda ação que abre o cadastro passa pela confirmação, inclusive voltar a um padrão ligado no servidor; desligar é direto. Sem limite próprio nas rotas do painel; o cadastro mantém 10 pedidos por hora por IP (`REGISTER_IP`), além do limite do proxy.
* **Ordem e rollback do Lote 27**: backup, `0011`, backend, frontend. Sem a `0011`, o login funciona, `/auth/config` mostra o cadastro desligado e `/auth/register` responde `500`. `f4c94f5` funciona com a `0011` aplicada, mas **ignora a escolha do painel e usa só o `.env`**: conferir `ALLOW_PUBLIC_REGISTRATION` antes de voltar. Não executar `downgrade`.
* **Aceite dos termos**: `RegisterRequest` só aceita `accepted_terms` igual a `true`; ausente ou diferente, responde `422` com texto em português. A versão gravada vem do servidor, nunca do navegador, e segue também para o evento `user_registered`. O sistema não pede novo aceite quando a versão muda.
* **Textos legais** (`/privacidade` e `/termos`): descrevem o comportamento real. Mudou um cookie, um prazo de retenção ou um dado guardado, mude o texto e `LEGAL_VERSION` (`config.py`) no mesmo commit. O responsável vem de `LEGAL_*`, em `/api/auth/config`, e é público. O Compose não repassa essas variáveis: ver o `README.md`.
* **Cookies**: um só, `calcmateriais_session` (`HttpOnly`, `SameSite=Lax`, `Secure`, 8 horas, restrito ao prefixo). Não há cookie de CSRF, porque a proteção é por `Origin`, nem `localStorage` ou recurso de outro site.
* **Textos legais pelo painel** (`services/legal.py`): cada metadado vem de `legal_settings` ou, se vazio, de `LEGAL_*`; `contact_url` só existe no painel. O texto é puro e vira JSX em `LegalTextRenderer`: nunca usar `dangerouslySetInnerHTML`. `TechnicalFacts` (tabela de cookies, sem rastreadores, `/calcular` sem gravação) fica sempre abaixo do texto personalizado. O modelo open source existe só em `legal_preset.py` e chega ao painel pela API. Mudou um dado guardado ou um prazo, revise também o modelo.
* **Ordem e rollback do Lote 26**: backup, `0010`, backend, frontend. Sem a `0010`, o login funciona, mas `/api/legal` e o cadastro público respondem `500`. `c349e06` funciona com a `0010` aplicada e ignora a tabela; não executar `downgrade`, que apagaria os textos.
* **Rollback do Lote 24**: `b9bad54` funciona com a `0009` aplicada, inclusive cadastro e troca de senha, e preserva os aceites. Não executar `downgrade`, que os apagaria. O contrário não vale: o código novo sem a `0009` responde `500` no login.
* **Portas e janelas no PDF** (`openings.py`): rótulos e valores padrão repetem `DOOR_TYPE_LABELS` e `doorStyle()`, de `floorPlan.ts`; mudou um, mude o outro. Porta sem nenhum campo de abertura sai como "abertura não informada". O total soma os valores já arredondados da seção 1; quando o cômodo usa a área digitada, uma linha própria mostra a diferença para a lista. O resumo não separa por lado, porque "esquerda" e "direita" são da planta, e não da porta.
* **Calculadora rápida (`/calcular`)** (`api/routes/public.py`, `services/public.py`): controlada por `PUBLIC_CALCULATOR_ENABLED`, desligada por padrão. Responde `404` desligada, como a documentação da API, e não `403`, como o cadastro. `calculate_public_room()` reaproveita `calculate_room_list()` e devolve só o que a tela usa, sem `item_key`. As dependências correm nesta ordem: flag, limite, leitura do corpo.
* **Sem banco na calculadora**: a rota não usa `get_db` nem `audit()`; `consume()` (`rate_limit.py`) conta e recusa num só passo no Redis e só escreve no log, uma vez por janela. A exceção é a requisição de outra origem, barrada antes da rota pelo middleware, que registra `cross_site_blocked` como em qualquer escrita.
* **Ligar a calculadora**: os arquivos versionados do Compose listam as variáveis uma a uma e não repassam `PUBLIC_CALCULATOR_ENABLED`; só o `.env` não basta. O procedimento está no `README.md`.
* **Calculadora ligada em produção desde 2026-12-27**, em três peças fora do repositório. O padrão do código continua `false`, e o do override também:
  * **Projeto do proxy reverso**: zona `cm_public_calc:10m`, de `20r/m` por `$client_net` (IPv6 agrupado em `/64`), e `location = /materiais/api/public/calculate`, antes de `/materiais/api/`, com `burst=10 nodelay`, `limit_req_status 429`, `client_max_body_size 64k` e `proxy_read_timeout 15s`. Sem `add_header` próprio, para herdar os cabeçalhos de segurança do `server`.
  * **`docker-compose.override.yml`**: `PUBLIC_CALCULATOR_ENABLED: ${PUBLIC_CALCULATOR_ENABLED:-false}` no `backend`.
  * **`.env`**: `PUBLIC_CALCULATOR_ENABLED=true`. Basta recriar o `backend`: o frontend lê a flag em `/api/auth/config`, e o único `NEXT_PUBLIC_*` é o `BASE_PATH`. Sem migração.
* **Dois limites na calculadora**: o do proxy soma-se aos 60 por 10 minutos do backend, no Redis. O `429` do Nginx é uma página HTML, sem `Retry-After`; o do backend é JSON, com `Retry-After`. O `413` também vem do Nginx, em HTML.
* **Validação da ativação**: em IPv4 e IPv6, a partir da própria VM. `auth/config` com `true`; `MURO` de 10 × 2,70 m com 7 itens em `FORRO_DRYWALL`; `413` com 70 KB; `415`, `422` e `403`; 21 de 21 rotas protegidas em `401`; as 3 da documentação em `404`; CalcElétrica em `200`. Rajada de 13, só em IPv4: 11 × `200` e 2 × `429`. O acesso a `/materiais/calcular` de fora da VM também foi confirmado. Cerca de 4 s de indisponibilidade da API. No banco, só os 2 bloqueios `403` dos testes, na auditoria.
* **Desfazer a ativação**: um script próprio, fora do repositório, restaura as cópias anteriores do arquivo do proxy, do override e do `.env` e recria o `backend`. Ainda não foi executado. **Ele devolve os três arquivos inteiros: antes de usar, compare-os com as cópias, para não perder edições posteriores.** Para só desligar, use `PUBLIC_CALCULATOR_ENABLED=false` no `.env` e `docker compose up -d --no-deps --no-build backend`.
* **Formulário do cômodo**: `room-form/payload.ts` monta o envio e valida os vãos, para o `RoomFormModal` e para a calculadora. O `AuthProvider` não consulta a sessão em `/calcular`, `/privacidade` e `/termos`, o que daria um `401` no console.
* **Rollback do Lote 20**: desligar a flag ou voltar para `8f6af53`, que ignora a variável. Sem migração e sem dado salvo, só a página e a rota deixam de existir. Testado com o código de `8f6af53` sobre uma cópia do banco: resultados idênticos.
* **Recuperação de senha**: link de uso único enviado por SMTP, montado com `PUBLIC_APP_URL` e `BASE_PATH`. O SMTP do painel tem prioridade sobre o `.env`.
* **2FA**: TOTP opcional, ativado pelo usuário em Minha conta com QR Code. Não há códigos de recuperação: só `totp_secret` e `totp_enabled`.
* **Remoção de 2FA pelo administrador** (`admin_disable_2fa`, em `users.py`): um único `UPDATE`, condicionado a `totp_enabled`, apaga o segredo e incrementa `token_version`. Isso encerra as sessões da conta e invalida o `temp_token` de um login à espera do código. Não pede a senha do administrador, como as demais ações de `users.py`. Grava `2fa_disabled_by_admin`, sem detalhes e com o e-mail mascarado. O fluxo do próprio usuário não mudou: exige senha e código e mantém as sessões.
* **Rollback do Lote 22A**: testado com as imagens de `812c0a1` sobre um banco com o evento novo. Usuários, Auditoria, obras, lista, compras, CSV e PDF abrem; a rota nova responde `404`, e o evento aparece pelo código, sem rótulo.
* **Backup e restauração** (`scripts/backup-local.sh` e `restore-local.sh`): genéricos, por `docker compose exec`, com arquivos `calcmateriais_*.dump`. Não são os usados pelo agendamento desta VM, que tem script e nomes próprios fora do repositório. A leitura completa do dump (`pg_restore -f /dev/null`) é necessária: o índice sozinho não acusa um arquivo cortado nos dados. A restauração usa `--single-transaction` e recusa conexões abertas; a cópia prévia roda sem retenção, para não apagar o próprio arquivo de origem. **O `SECRET_KEY` do `.env` precisa ser guardado à parte** para abrir os segredos de 2FA e SMTP em outra VM.
* **Painel do administrador (`/configuracoes`)**: abas Usuários, SMTP / E-mail, Termos e Privacidade e Auditoria. O item de menu só aparece para administradores, a página não chama a API para os demais e o backend valida todas as rotas. O administrador não desativa, rebaixa nem exclui a própria conta.
* **Auditoria** (`audit.py` e `audit_store.py`): `audit()` escreve no log e põe o evento numa fila em memória; uma thread grava na tabela com sessão própria, então uma falha do banco não afeta a requisição. Eventos provocáveis de fora têm teto de 20 por hora por origem (IPv4, `/64` ou conta) e 1.000 por dia no total; o excesso vira resumos em 1, 10, 100 etc. eventos descartados. A contagem usa o Redis, com memória como alternativa. A limpeza roda ao iniciar e a cada 6 horas. Um evento novo precisa de regra em `EVENT_RULES`, se for frequente, e de rótulo em `AuditLogPanel.tsx`.
* **Operação com prefixo**: rotas, redirecionamentos, favicon e API verificados em `/materiais` atrás de proxy externo, sem loop de barra final.
* **Instalação sem Docker**: roteiro do `README.md` executado do início ao fim com PostgreSQL, Redis e Caddy, incluindo backup e restauração com `pg_dump` e `pg_restore`.
* **Suíte de testes**: **1049 testes Pytest passando** em Python 3.12, cobrindo cálculo, arredondamento, lista de compras, exportação, formatação, autenticação, sessões, cadastro e isolamento de obras entre usuários. O `next build` inclui lint e verificação de tipos.
* **Testes de interface** (`scripts/check-e2e.sh`): monta as imagens finais com a tag `:e2e`, sem tocar nas `latest`, e sobe PostgreSQL, Redis, dois backends (calculadora desligada e ligada), frontend e Nginx. Todos dividem a rede de um contêiner criado com `--network none`: só existe o endereço local, sem portas publicadas nem caminho até a produção. O script confere isso antes de gravar dados. Os segredos são gerados a cada execução, e o `trap` remove os contêineres mesmo em erro. Os arquivos `*-painel.spec.ts` mudam configurações de todo o site: rodam por último, uma tela por vez, nos projetos `painel-*`. Não usar `--no-deps` com mais de um deles, porque uma tela interferiria na outra.
* **Tabelas dos testes de interface**: criadas pelos modelos (`create_all`), e não pelo Alembic. A suíte não testa migrações.
* **Vigia do console** (`e2e/support/test.ts`): reprova o teste por erro no console, exceção ou diálogo nativo. O navegador registra toda resposta de erro, então cada cenário libera, por rota e status, só as que provoca. Capturas, traces e logs ficam em `e2e/test-results/`, só em falha.
* **Publicação de imagens**: `.github/workflows/docker-publish.yml` publica `ghcr.io/michaelwmarin/calc-materiais-backend` e `-frontend` (`amd64` e `arm64`) em push na `main` (`latest`), tags `v*` (versão semântica) e execução manual, sempre com `sha-<commit>`. Jobs: `checks`, `build` (componente × arquitetura, em `ubuntu-latest` e `ubuntu-24.04-arm`, com envio só por digest) e `merge` (confere as duas arquiteturas e cria as tags com `imagetools create`). Os digests passam entre os jobs em artefatos `digests-<componente>-<arquitetura>`. No GHCR, as imagens sem tag fazem parte do manifesto e não devem ser apagadas. **O workflow está na `main` (`b5e90a1`), mas os jobs `arm64` e `multi-arch` ainda aguardam a confirmação de uma execução verde no GitHub Actions.**

## 7. Comandos Úteis

```bash
# Build e subida após alterações em código (standalone)
docker compose up -d --build backend frontend
docker compose restart nginx

# Build e subida após alterações em código (atrás do Hub)
docker compose up -d --build backend frontend

# Aplicar mudanças do .env no backend
docker compose up -d backend

# Aplicar migrations
docker compose exec backend alembic upgrade head

# Verificações do backend e do frontend; --fast não monta as imagens finais
./scripts/check.sh

# Testes de interface, à parte: todos, ou só um arquivo e uma largura
./scripts/check-e2e.sh
./scripts/check-e2e.sh tests/admin.spec.ts --project=desktop

# Conferir a configuração do Nginx (standalone)
docker compose exec nginx nginx -t

# Backup do banco, com validação e retenção; restauração (sem --confirm, só confere)
./scripts/backup-local.sh
./scripts/restore-local.sh <arquivo.dump> --confirm <banco>   # com o backend parado

# Atender um usuário sem acesso, pelo terminal
./scripts/reset_password.sh --email <email>                      # gera nova senha
./scripts/reset_password.sh --email <email> --password <senha>   # define a senha
```

## 8. Estado, Histórico e Pendências

Os 18 itens planejados, das Fases 1 a 5, estão concluídos e em produção. Esta seção reúne o estado atual, o histórico, as pendências e o backlog.

### Estado em produção

- **Versão:** `21fea7c` (Lote 27), desde 2026-12-27.
- **Banco:** `0011_instance_settings`, com 15 tabelas. A migração não alterou `users` nem `legal_settings`, e `instance_settings` começou vazia. O backup feito antes dela tem 14 tabelas; os seguintes terão 15.
- **Cadastro público:** controlado pelo painel, em Configurações → Usuários. Sem escolha salva, vale `ALLOW_PUBLIC_REGISTRATION`, em `false` no `.env`. O valor em vigor aparece no painel e em `/api/auth/config`: conferir ali, e não neste documento.
- **Calculadora rápida:** ligada desde 2026-12-27, com limite próprio no proxy. O padrão do código continua desligado.
- **`docker-compose.override.yml`** (só no servidor, não versionado):
  - `nginx` com `profiles: ["standalone"]`;
  - `backend` com `PUBLIC_CALCULATOR_ENABLED` (`true` no `.env`), as quatro `LEGAL_*` (`OPERATOR_NAME`, `CONTACT_EMAIL`, `DOCUMENT` e `VERSION`) e `logging:` no driver `journald`;
  - `frontend` com `logging:` em `json-file`, `max-size: "10m"` e `max-file: "5"`.
- **Logs:** o `systemd-journald` usa `MaxRetentionSec=14day`, `MaxFileSec=1day` e `SystemMaxUse=500M`. Além do `backend`, o `proxy-nginx-1` também usa o driver `journald`. O `json-file` limita só o espaço, e não o prazo.
- **Imagens de retorno**, com um script para cada, fora do repositório: `:pre-lote16` (`7f233ff`), `:pre-lote17` (`600b9c5`), `:pre-lote18` (`f54f37c`), `:pre-lote21` (`208bca7`), `:pre-lote19` (`d8c1144`), `:pre-lote20` (`8f6af53`), `:pre-lote22a` (`812c0a1`), `:pre-lote23` (`d10a41c`), `:pre-lote24-25` (`b9bad54`), `:pre-lote26` (`c349e06`) e `:pre-lote27` (`f4c94f5`).

### Deploy do Lote 27 (2026-12-27)

- **Troca:** backup, `0011` com a versão anterior ainda no ar e, por último, `backend` e `frontend`. Build em 9 s, com cache. A API ficou indisponível por até 7 s, com 1 sonda em `502` e 2 respostas `502` nos logs, todas na virada. Os dois serviços ficaram `healthy` em 11 s.
- **Rotas, em IPv4 e IPv6, pelo proxy:**

| Verificação | Resultado |
| --- | --- |
| Páginas e rotas do CalcMateriais | 11/11 `200` |
| Hub e CalcElétrica | 3/3 `200` |
| `/api/auth/config`, no momento do deploy | Cadastro público `false`, calculadora `true` |
| Cálculo público de `MURO` | `200`, 7 itens em `FORRO_DRYWALL` |
| Rotas protegidas sem sessão, com `GET` e `PUT /settings/registration` | 25/25 `401` |
| Escritas de outra origem, com `PUT /settings/registration` | 27/27 `403` |
| Documentação da API | 3/3 `404` |
| JS e CSS de 7 páginas | Todos `200`, sem recursos externos |

- **Obra de validação, só leitura:** CSV e PDF inalterados. O CSV tem 6 colunas, e o PDF mantém as seções 2, 2.1 e 2.2.
- **Logs desde o início do deploy:** nenhuma exceção, erro de SQL, `500` ou `FastAPIDeprecationWarning`. Houve 21 respostas `429` antes da virada, por recarregamentos rápidos em `/configuracoes`, fora das sondas. `LogConfig` mantido no `backend` (`journald`) e no `frontend` (`json-file`, `10m` × `5`).
- **Espaço:** disco em 19 GB de 199 GB (10%) e `journald` em 44,7 MB.
- **Retorno:** para `f4c94f5`, pelas tags `:pre-lote27` e por um script próprio, fora do repositório, ainda não executado. **Não desfazer a `0011_instance_settings`** e conferir `ALLOW_PUBLIC_REGISTRATION` no `.env` antes de voltar: essa versão ignora a escolha do painel.

### Deploy do Lote 26 (2026-12-27)

- **Troca:** build em 11 s e até 6 s de indisponibilidade, com 6 respostas `502`, todas nesse intervalo.
- **Rotas, em IPv4 e IPv6, pelo proxy:**

| Verificação | Resultado |
| --- | --- |
| Páginas e rotas do CalcMateriais | 11/11 `200` |
| Hub e CalcElétrica | 3/3 `200` |
| Cálculo público | `200`, 7 itens em `FORRO_DRYWALL` |
| Rotas protegidas sem sessão, com `GET` e `PUT /settings/legal` | 23/23 `401` |
| Escritas de outra origem, com `PUT /settings/legal` | 26/26 `403` |
| Documentação da API | 3/3 `404` |
| JS e CSS de 7 páginas | Todos `200`, sem recursos externos |

- **Textos legais:** `/api/auth/config` e `/api/legal` respondem `legal_version: "2026-12-27"` e trazem `legal_contact_url`. Nenhum texto personalizado.
- **Obra de validação, só leitura:** CSV e PDF inalterados. O CSV tem 6 colunas, o PDF mantém as seções 2, 2.1 e 2.2, e o total de vãos bate com a seção 1.
- **Logs desde o início do deploy:** nenhum `500`, `429`, exceção, erro de SQL ou `FastAPIDeprecationWarning`. `LogConfig` confirmado no `backend` (`journald`) e no `frontend` (`json-file`, `10m` × `5`).
- **Espaço:** disco em 19 GB (10%), cache de build em 4,3 GB e `journald` em 44,7 MB. A limpeza de 2026-12-27 (`docker builder prune -f`) liberou cerca de 8,7 GB; o que resta são camadas compartilhadas com as imagens, que foram todas preservadas.
- **Retorno:** para `c349e06`, pelas tags `:pre-lote26` e por um script próprio, fora do repositório, ainda não executado. **Não desfazer a `0010_legal_settings`** e comparar o override atual com a cópia antes de restaurá-lo, para não perder edições posteriores.

### Histórico dos lotes

| Lote | Conteúdo | Commit | Migração | Retorno |
| --- | --- | --- | --- | --- |
| 14 | Falha ao salvar o cômodo, vãos nos modelos prontos e `BasePathMiddleware` | `cd990b2` | Não | — |
| 15 | Prévia 2D em SVG (item 15) | `7f233ff` | Não | `cd990b2` |
| 16 | Comparativo de cenários (item 16) | `600b9c5` | Não | `7f233ff` |
| 17 | Histórico de revisões (item 17) | `f54f37c` | `0008` | `600b9c5` |
| 18 | Perda global, `consumo:` no WhatsApp, tela de reforço, inchamento da areia e identificação da peça | `208bca7` | Não | `f54f37c` |
| 21 | Restauração de uma revisão | `d8c1144` | Não | `208bca7` |
| 19 | Paredes de drywall e acessórios do forro | `8f6af53` | Não | `d8c1144` |
| 20 | Calculadora rápida sem login (item 18) | `812c0a1` | Não | `8f6af53`, ou desligar a flag |
| 22A | Remoção de 2FA pelo painel e scripts de backup | `d10a41c` | Não | `812c0a1` |
| 22B | Testes de interface com Playwright | `e446709` | Não | Não muda a aplicação |
| 22C | Imagens do GHCR para `amd64` e `arm64` | `b5e90a1` | Não | Não muda a aplicação |
| 23 | Tipo e direção das portas na prévia 2D e correção da letra "m" | `b9bad54` | Não | `d10a41c` |
| 24 | Privacidade, termos, rodapé e aceite no cadastro | `cc62121` | `0009` | `b9bad54` |
| 25 | Portas e janelas no PDF; publicado junto com o 24 | `c349e06` | Não | `b9bad54` |
| 26 | Termos, privacidade e contato pelo painel | `f4c94f5` | `0010` | `c349e06` |
| 27 | Interruptor do cadastro público no painel | `21fea7c` | `0011` | `f4c94f5` |

Os lotes estão na ordem de execução. Os 22B e 22C estão na `main` e não exigem deploy; **o 22C aguarda a confirmação dos jobs `arm64` e `multi-arch` verdes no GitHub Actions**.

| Testes | 22A e 22B | 23 | 24 | 25 | 26 | 27 |
| --- | --- | --- | --- | --- | --- | --- |
| Backend (`pytest`) | 945 | 951 | 966 | 980 | 1032 | 1049 |
| Interface (Playwright) | 24, no 22B | 27 | 39 | 39 | 48 | 54 |

**Itens anteriores ao Lote 14:**

| Item | Commit |
| --- | --- |
| 1 e 2. Resumo para WhatsApp e memória de cálculo | `0e03fa1` |
| 3. Modelos de cômodo e duplicação de obra | `51e5ed9` |
| 4. Log de auditoria (`0003`) | `6fd1e45` |
| 5. Otimização de embalagens | `954c850` |
| 6. Lista de compras por etapa | `cc01929` |
| 7. Modo loja (`0004`) | `10665a8` |
| 8. Identidade no PDF (`0005`) | `9ce86b0` |
| 9. Rodapés, soleiras e peitoris (`0006`) | `b026cc0` |
| 10. Contrapiso e regularização | `cfe8cd0` |
| 11. Impermeabilização | `45062ef` |
| 12. Forro de drywall; paredes e acessórios no Lote 19 | `9df4ee1` |
| 13. Telhado e cobertura | `b0bd9db` |
| 14. Concreto básico (`0007`) | `0ab0ac1` |

### Cuidados ao voltar de versão

- **Nunca desfazer a `0008`, a `0009`, a `0010` nem a `0011`:** o `downgrade` apagaria as revisões, os aceites, os textos legais ou a escolha do cadastro público. As versões anteriores funcionam com elas aplicadas.
- **Etapas novas no orçado do modo loja:** uma versão que não conhece a etapa gravada responde `500` em Compras daquela obra. Para evitar, ainda na versão nova, excluir as compras dessas etapas, desligar o módulo nos cômodos (no concreto e no telhado, anotar e excluir os elementos) e clicar em "Atualizar orçado". As etapas em uso aparecem com:

  ```bash
  docker compose exec postgres sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "select stage, count(*) from purchase_items group by stage"'
  ```

- **Campos descartados na versão antiga:** os dos Lotes 18 (`reinforcement_*`, `sand_bulking_pct` e `purpose`), 19 (`drywall_wall` e acessórios do forro) e 23 (`door_type`, `door_side` e `door_swing`), além da posição dos vãos (Lote 15), são ignorados na leitura e **se perdem se o cômodo ou o elemento for editado e salvo durante a reversão**. Sem edição, voltam com a versão nova.
- **Orçado durante a reversão dos Lotes 18 e 19:** não clicar em "Atualizar orçado", que tiraria do orçado os itens que a versão antiga não conhece.
- **Cadastro público na reversão do Lote 27:** a versão antiga usa só `ALLOW_PUBLIC_REGISTRATION`. Um cadastro desligado pelo painel reabre se o `.env` estiver com `true`.
- **Cadastros durante a reversão do Lote 24:** ficam sem o registro do aceite.

Os testes de cada retorno estão na seção 6.

### Pendências ativas

- [ ] **Antes de ligar o cadastro público:** preencher o e-mail ou o link de contato (ou ambos) na aba "Termos e Privacidade", porque o texto publicado já cita o "contato indicado nesta página", e garantir que contas administradoras usem 2FA.
- [ ] **Falha conhecida na checagem de sessão, fora do Lote 27:** o frontend (`refreshUser()`, no `AuthProvider`) trata qualquer erro, inclusive `429` e `502`, como sessão encerrada e leva ao `/login`. Só o `401` deveria ter esse efeito.
- [ ] **Prazo dos registros técnicos em `/privacidade`:** por volta de 2027-01-03, confirmar o primeiro descarte por idade do `journald`. Só então publicar "cerca de 15 dias", citando o teto de 500 MB, que pode encurtar o prazo, e deixando claro que a Auditoria (`audit_events`) é outro registro, guardado por 90 dias.
- [ ] **Rotação de logs:** faltam `calc-eletrica`, `postgres` e `redis`.
- [ ] **Imagens `linux/arm64` (Lote 22C, `b5e90a1`):** já na `main`. Falta confirmar os jobs `arm64` e `multi-arch` verdes no GitHub Actions.

Opcionais:

- [ ] Aplicar ao `calc-eletrica` o [padrão de privacidade](docs/PADRAO_PRIVACIDADE.md), com o editor do administrador, e a mesma divisão de `logging:` (`backend` em `journald` e `frontend` em `json-file`).
- [ ] Rodar uma vez o workflow manual `e2e.yml` no GitHub Actions.
- [ ] Confirmar na tela a letra "m" em negrito na prévia 2D (Lote 23), se ainda não foi conferida.

### Backlog futuro, sem data

- **Drywall:** fixação das guias e do perfil de contorno, banda acústica, cantoneiras e reforços para portas e cargas.
- **Concreto:** dimensionamento de aço e armadura.
- **Telhado:** cálculo estrutural de tesouras, flecha e vento.
- **Publicação:** imagens prontas compatíveis com prefixo de URL.

### Fora de escopo, no momento

- link público de compartilhamento somente leitura;
- cópia de backup fora do servidor (off-site);
- validação com um provedor SMTP real;
- confirmação do e-mail no cadastro público;
- emissão automática de certificados TLS (Let's Encrypt).

### Notas permanentes

- **`BASE_PATH` no backend:** no Lote 14, o `BasePathMiddleware`, em `main.py`, substituiu o `root_path` do `FastAPI(...)`, que emitia aviso de depreciação. Não trocar pelo `--root-path` do Uvicorn: ele acrescenta o prefixo ao caminho, e `/materiais/api/...` passa a responder 404 quando o proxy o mantém. O `test_base_path.py` cobre os dois casos.
- **Revisão técnica:** manter a revisão por profissional habilitado. Testes não garantem a adequação dos quantitativos a uma obra real. A prévia 2D é esquemática, sem escala, e não substitui o projeto arquitetônico.

## 9. Convenções para Próximas Alterações

- Interface: seguir o `DESIGN.md`. Terracota `#C2410C` para ações principais e verde-azulado `#0F766E` para informações de apoio. Sem gradientes, roxo ou emojis. Ícones apenas de `@phosphor-icons/react`.
- Números em tabela: alinhados à direita, com `tabular-nums`. Medidas usam a fonte do sistema (classe `font-mono-metric`), e não uma monoespaçada do aparelho: em algumas, o "m" em negrito vira um bloco.
- Texto: "obra" em vez de "projeto", unidades com espaço ("18 L", "50 kg"), mensagens curtas.
- Cálculo: manter `calculator.py` sem acesso ao banco, usar `_ceil_clean()` em toda embalagem, nunca `math.ceil` direto, e testar os limites de cada regra nova.
- Módulo novo: casos de referência conferidos à mão no `pytest`, e `./scripts/check.sh` sem falhas. Mudança em tela passa também pelo `./scripts/check-e2e.sh`.
- Regras de embalagem ficam no backend; o frontend apenas exibe o texto recebido.
- Saída em PT-BR: usar `formatting.py`, sem `locale.setlocale`.
- Links e chamadas no frontend: usar `Link` ou `withBasePath()`, para respeitar o prefixo.
- Rotas administrativas usam `require_admin`; esconder o item do menu não substitui a verificação. Segredos nunca são retornados pela API.
- Variável de ambiente nova: atualizar `config.py`, `.env.example`, `setup.sh`, `docker-compose.yml` e `docker-compose.ghcr.yml`.
- Não commitar `.env`, chaves, certificados privados, credenciais, dumps com dados reais ou artefatos pessoais.
- Usar domínio de exemplo em documentação e arquivos versionados, e apenas obras-modelo nas capturas de tela.
- Não registrar no briefing dados pessoais, IPs privados, credenciais, domínios internos ou outros identificadores privados.
- Tratar pontos de segurança em aberto em canal privado, e não neste documento.
- Atualizar este briefing quando arquitetura, rotas, scripts ou estado de validação mudarem.
- Antes de novas alterações locais após edição no GitHub, usar `git pull --rebase origin main`.
- Antes de commit, revisar `git diff`, `git diff --check` e `git status`.
- Manter mudanças focadas e atualizar README e briefing juntos quando um requisito de operação mudar.
