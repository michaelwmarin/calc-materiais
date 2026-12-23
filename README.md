# CalcMateriais

Calculadora open source (licença MIT) de materiais de construção — módulo da suíte **CalcObra**.

## Recursos do MVP v1.0

- **4 módulos de cálculo isolados no backend (`app/services/calculator.py`)**:
  - **Alvenaria**: blocos cerâmicos (`9x19x19`, `14x19x19`), blocos de concreto (`14x19x39`) e tijolo maciço + argamassa de assentamento (sacos de cimento 50 kg, areia em m³ e cal quando aplicável).
  - **Revestimento de Base**: chapisco, reboco/emboço e contrapiso com espessura, faces e traços configuráveis.
  - **Pisos e Azulejos**: paginação reta (10%) ou diagonal (15%) configurável, cálculo de caixas (`m²/caixa`), argamassa colante `AC-I` / `AC-II` / `AC-III` (sacos 20 kg) e rejunte (kg).
  - **Pintura**: paredes e teto com desconto de vãos, demãos, selador/fundo, massa corrida/acrílica e tinta convertida em **latas de 18 L** e **galões de 3,6 L**.
- **3 Obras-modelo prontas para clonar**:
  1. *Reforma de Banheiro*
  2. *Pintura de Apartamento 2 Quartos*
  3. *Construção de Muro 20m*
- **Lista de Compras consolidada e Relatórios**:
  - Soma todos os cômodos da obra por categoria com ajuste rápido de `%` de perda.
  - Exportação **CSV** (UTF-8 BOM, compatível com Excel PT-BR) e **PDF** (ReportLab) com cabeçalho técnico (Responsável Técnico, ART/RRT, Alvará, Endereço) e rodapé normativo (**ABNT NBR 15575** e **ABNT NBR 16280**).
- **Segurança e Administração**:
  - Autenticação JWT com revogação de sessão em Redis, troca de senha, **2FA (TOTP)** opcional, painel de usuários e configuração **SMTP** para recuperação de senha.
- **Pronto para o Hub CalcObra**:
  - Suporte à variável `BASE_PATH` (padrão vazio `/` para standalone; ex.: `/materiais` atrás do Nginx do Hub) e endpoints `/health` no backend e frontend.

## Stack

- **Backend**: Python 3.12, FastAPI, SQLAlchemy 2.0, Alembic, PostgreSQL 16, Redis 7, ReportLab.
- **Frontend**: Next.js 15 (App Router), TypeScript, Tailwind CSS v4, `@phosphor-icons/react`.
- **Proxy**: Nginx 1.27 Alpine com HTTPS (TLS 1.2/1.3) e headers de segurança.

## Subindo localmente

### Build local
```bash
chmod +x setup.sh scripts/reset_password.sh infra/nginx/entrypoint.sh
./setup.sh
```

### Usando imagens pré-compiladas do GHCR
```bash
./setup.sh --pull
```

O script `setup.sh` gera `.env` com segredos aleatórios, cria um certificado TLS autoassinado, sobe os containers, executa as migrations Alembic e cria o usuário `admin@calcmateriais.com` com uma senha aleatória de 16 caracteres exibida uma única vez no terminal.

### Redefinir senha do administrador
```bash
./scripts/reset_password.sh
# ou especificando e-mail/senha:
./scripts/reset_password.sh --email admin@calcmateriais.com --password "NovaSenhaForte123!"
```

## Execução sob subpath do Hub CalcObra (`BASE_PATH`)

Defina no `.env`:
```env
BASE_PATH=/materiais
NEXT_PUBLIC_BASE_PATH=/materiais
PUBLIC_APP_URL=https://seu-dominio.com
```
E reconstrua a imagem do frontend (`docker compose up -d --build`).

## Testes e Validação

### Backend (`pytest`)
```bash
cd backend
pytest -v
```

### Frontend (`TypeScript`, `ESLint`, `Next.js Build`)
```bash
cd frontend
npm run typecheck
npm run lint
npm run build
```

## Licença

MIT — consulte [LICENSE](./LICENSE).
