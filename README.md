# CalcMateriais

![Licença MIT](https://img.shields.io/badge/licen%C3%A7a-MIT-C2410C)
![Python 3.12](https://img.shields.io/badge/backend-Python%203.12%20%7C%20FastAPI-0F766E)
![Next.js 15](https://img.shields.io/badge/frontend-Next.js%2015%20%7C%20TypeScript-0F172A)
![Docker](https://img.shields.io/badge/deploy-Docker%20Compose-2496ED)

Calculadora open source de materiais de construção — módulo da suíte **CalcObra**.

Cadastre obras e cômodos, configure perdas e gere uma **lista de compras consolidada** com exportação em **CSV** e **PDF**, pronta para rodar de forma independente (`/`) ou atrás de um proxy reverso em subpath (ex.: `/materiais`).

---

## Funcionalidades

| Área | O que entrega |
| --- | --- |
| **Alvenaria** | Blocos cerâmicos (`9×19×19`, `14×19×19`), blocos de concreto (`14×19×39`) e tijolo maciço, além de argamassa de assentamento (cimento 50 kg, areia em m³ e cal 20 kg quando aplicável). |
| **Revestimento de base** | Chapisco, reboco/emboço e contrapiso com espessura, faces e traços configuráveis. |
| **Pisos e azulejos** | Paginação reta (10%) ou diagonal (15%), caixas (`m²/caixa`), argamassa colante `AC-I` / `AC-II` / `AC-III` (20 kg) e rejunte (kg). |
| **Pintura** | Paredes e teto com desconto de vãos, demãos, selador/fundo, massa corrida/acrílica (25 kg) e tinta em latas de 18 L e galões de 3,6 L (otimização automática: 4 galões ou mais viram +1 lata). |
| **Obras-modelo** | 3 modelos prontos para clonar: *Reforma de Banheiro*, *Pintura de Apartamento 2 Quartos* e *Construção de Muro 20m*. |
| **Lista consolidada e exportação** | Soma todos os cômodos antes de arredondar embalagens, permite override global de perda (0 a 50%), gera CSV compatível com Excel PT-BR e PDF técnico (ReportLab) com dados de ART/RRT/alvará e referência às normas **ABNT NBR 15575** e **ABNT NBR 16280**. |
| **Acesso e administração** | Autenticação JWT com revogação via Redis, 2FA (TOTP), recuperação de senha por SMTP, perfis `admin` e `user` e autocadastro público opcional (`/cadastro`, desligado por padrão). |

> Os quantitativos são estimativas de planejamento baseadas em consumos de referência TCPO/SINAPI. Não substituem a especificação dos fabricantes nem a avaliação de um profissional habilitado.

---

## Stack

- **Backend:** Python 3.12, FastAPI, SQLAlchemy 2.0, Pydantic 2, Alembic, ReportLab, PyJWT, bcrypt, PyOTP
- **Frontend:** Next.js 15 (App Router), React 19, TypeScript, Tailwind CSS 4, `@phosphor-icons/react`
- **Dados e sessão:** PostgreSQL 16 e Redis 7 (AOF)
- **Proxy / TLS:** Nginx 1.27 Alpine (TLS 1.2/1.3, headers de segurança e rate limiting)
- **Distribuição:** Docker Compose local ou imagens pré-compiladas no GHCR

---

## Instalação rápida (modo standalone)

**Pré-requisitos:** Docker com plugin Compose e `openssl`.

```bash
chmod +x setup.sh scripts/reset_password.sh infra/nginx/entrypoint.sh
./setup.sh          # build local
# ou:
./setup.sh --pull   # usa imagens publicadas no GHCR
```

O `setup.sh` realiza automaticamente:

1. Geração do `.env` com segredos aleatórios (`chmod 600`).
2. Criação de certificado TLS autoassinado em `infra/nginx/certs`.
3. Subida de PostgreSQL, Redis, backend, frontend e Nginx.
4. Execução das migrations Alembic.
5. Criação do usuário inicial `admin@calcmateriais.com` com senha aleatória exibida uma única vez no terminal.

Acesse `https://localhost` (no primeiro acesso, o navegador alerta sobre o certificado autoassinado).

### Redefinir senha pelo terminal

```bash
./scripts/reset_password.sh
# ou especificando e-mail e senha:
./scripts/reset_password.sh --email admin@calcmateriais.com --password "NovaSenhaForte123!"
```

---

## Configuração (`.env`)

Todas as variáveis estão documentadas em [.env.example](./.env.example).

| Variável | Padrão | Descrição |
| --- | --- | --- |
| `ENVIRONMENT` | `production` | Ambiente de execução da API |
| `BASE_PATH` | *(vazio)* | Prefixo de URL para subpath (ex.: `/materiais`) |
| `NEXT_PUBLIC_BASE_PATH` | *(vazio)* | Mesmo valor de `BASE_PATH`, injetado no build do frontend |
| `PUBLIC_APP_URL` | `https://localhost` | URL base (sem `BASE_PATH`) usada em links de redefinição de senha |
| `HTTP_PORT` / `HTTPS_PORT` | `80` / `443` | Portas publicadas pelo Nginx no host |
| `POSTGRES_DB` / `POSTGRES_USER` | `calcmateriais` | Nome do banco e usuário do PostgreSQL |
| `POSTGRES_PASSWORD` | *(obrigatória)* | Senha do PostgreSQL |
| `REDIS_PASSWORD` | *(obrigatória)* | Senha do Redis |
| `SECRET_KEY` | *(obrigatória)* | Chave JWT (mínimo 32 caracteres aleatórios) |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `480` | Validade do token/cookie de sessão em minutos |
| `COOKIE_SECURE` | `true` | Marca o cookie de sessão como `Secure` (exige HTTPS) |
| `CORS_ORIGINS` | `https://localhost,http://localhost:3000` | Origens permitidas separadas por vírgula (sem subpath) |
| `ALLOW_PUBLIC_REGISTRATION` | `false` | Habilita o cadastro público em `/cadastro` |
| `SMTP_HOST` / `SMTP_PORT` | *(vazio)* / `587` | Servidor SMTP (também configurável pela interface admin) |
| `SMTP_USER` / `SMTP_PASSWORD` | *(vazio)* | Credenciais SMTP |
| `SMTP_FROM` / `SMTP_USE_TLS` | `noreply@calcmateriais.com` / `true` | Remetente e uso de TLS |

### Cadastro público

Por padrão, apenas administradores criam contas em **Configurações**. Para liberar o autocadastro em `/cadastro`:

```env
ALLOW_PUBLIC_REGISTRATION=true
```

Aplique sem reconstruir imagens:

```bash
docker compose up -d backend
docker compose restart nginx   # necessário apenas no modo standalone
```

Contas criadas pelo cadastro público recebem sempre o perfil `user` (qualquer `role` enviado no payload é ignorado). Como não há verificação automática de e-mail, avalie antes de expor uma instância pública com essa flag ativa.

---

## Execução sob subpath (Hub CalcObra)

Para servir o módulo em `/materiais` atrás do proxy reverso do Hub:

1. Configure o `.env` (**sem** adicionar `/materiais` em `PUBLIC_APP_URL` ou `CORS_ORIGINS`):
   ```env
   BASE_PATH=/materiais
   NEXT_PUBLIC_BASE_PATH=/materiais
   PUBLIC_APP_URL=[https://seu-dominio.com](https://seu-dominio.com)
   CORS_ORIGINS=[https://seu-dominio.com](https://seu-dominio.com)
   ```
2. Suba apenas `backend` e `frontend` (o `NEXT_PUBLIC_BASE_PATH` é gravado no build — as imagens prontas do GHCR atendem apenas `/`):
   ```bash
   docker compose stop nginx
   docker compose up -d --build backend frontend
   ```
3. Para evitar subir o Nginx local acidentalmente em atualizações futuras, crie um `docker-compose.override.yml` local (não versionado):
   ```yaml
   services:
     nginx:
       profiles: ["standalone"]
   ```

Os detalhes de roteamento, DNS interno e cabeçalhos para o proxy do Hub estão em [briefing.md](./briefing.md#integração-com-proxy-reverso-hub-calcobra).

---

## Atualizando após alterações

- **Standalone:**
  ```bash
  docker compose up -d --build backend frontend
  docker compose restart nginx
  ```
- **Atrás do Hub CalcObra:**
  ```bash
  docker compose up -d --build backend frontend
  ```
  *(Não execute `docker compose restart nginx` neste projeto quando as portas 80/443 pertencerem ao proxy do Hub.)*

---

## Testes e validação

### Backend (`pytest`)

Rodando na própria imagem Python 3.12 (SQLite em memória, sem tocar no PostgreSQL):

```bash
docker compose build backend
docker run --rm -v "$(pwd)/backend:/app:ro" calc-materiais-backend \
  python -m pytest -v -p no:cacheprovider
```

Ou localmente:

```bash
cd backend
pip install -r requirements.txt
pytest -v
```

### Frontend (`TypeScript`, `ESLint`, `Next.js`)

```bash
cd frontend
npm run typecheck
npm run lint
npm run build
```

---

## Documentação complementar

- [briefing.md](./briefing.md) — arquitetura, contratos da API, regras de cálculo, integração com o Hub e runbook operacional.
- [DESIGN.md](./DESIGN.md) — especificação visual e sistema de cores da interface.
- [calc-materiais-mvp.md](./calc-materiais-mvp.md) — especificação original do MVP v1.0.

## Licença

Distribuído sob a licença **MIT**. Consulte [LICENSE](./LICENSE).