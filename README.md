# CalcMateriais

Calculadora open source (licença MIT) de materiais de construção — módulo da suíte **CalcObra**.

## Recursos do MVP v1.0

- **4 módulos de cálculo isolados no backend (`app/services/calculator.py`)**:
  - **Alvenaria**: blocos cerâmicos (`9x19x19`, `14x19x19`), blocos de concreto (`14x19x39`) e tijolo maciço + argamassa de assentamento (sacos de cimento 50 kg, areia em m³ e cal quando aplicável).
  - **Revestimento de Base**: chapisco, reboco/emboço e contrapiso com espessura, faces e traços configuráveis.
  - **Pisos e Azulejos**: paginação reta (10%) ou diagonal (15%) configurável, cálculo de caixas (`m²/caixa`), argamassa colante `AC-I` / `AC-II` / `AC-III` (sacos 20 kg) e rejunte (kg).
  - **Pintura**: paredes e teto com desconto de vãos, demãos, selador/fundo, massa corrida/acrílica e tinta convertida em **latas de 18 L** e **galões de 3,6 L** (a partir de 4 galões, o cálculo troca por mais uma lata).
- **3 Obras-modelo prontas para clonar**:
  1. *Reforma de Banheiro*
  2. *Pintura de Apartamento 2 Quartos*
  3. *Construção de Muro 20m*
- **Lista de Compras consolidada e Relatórios**:
  - Soma todos os cômodos da obra por categoria com ajuste rápido de `%` de perda.
  - Embalagens calculadas sobre o total da obra, e não cômodo a cômodo, para evitar compra em excesso.
  - Exportação **CSV** (UTF-8 BOM, compatível com Excel PT-BR) e **PDF** (ReportLab) com cabeçalho técnico (Responsável Técnico, ART/RRT, Alvará, Endereço) e rodapé normativo (**ABNT NBR 15575** e **ABNT NBR 16280**).
  - Números em formato brasileiro (`1.302`, `5.833,4 kg`) e data de emissão no horário de São Paulo.
- **Segurança e Administração**:
  - Autenticação JWT com revogação de sessão em Redis, troca de senha, **2FA (TOTP)** opcional, painel de usuários e configuração **SMTP** para recuperação de senha.
  - **Cadastro público opcional** em `/cadastro`, desativado por padrão ([como ativar](#cadastro-público)).
  - Dois perfis: **administrador** (gerencia usuários e SMTP) e **usuário comum** (vê apenas as próprias obras e a própria conta).
- **Pronto para o Hub CalcObra**:
  - Suporte à variável `BASE_PATH` (padrão vazio `/` para standalone; ex.: `/materiais` atrás do Nginx do Hub) e endpoints `/health` no backend e frontend.

## Stack

- **Backend**: Python 3.12, FastAPI, SQLAlchemy 2.0, Alembic, PostgreSQL 16, Redis 7, ReportLab.
- **Frontend**: Next.js 15 (App Router), TypeScript, Tailwind CSS v4, `@phosphor-icons/react`.
- **Proxy**: Nginx 1.27 Alpine com HTTPS (TLS 1.2/1.3) e headers de segurança.

## Subindo localmente

Requisitos: Docker com o plugin Compose e `openssl`.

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

Acesse `https://localhost`. Como o certificado é autoassinado, o navegador mostra um aviso no primeiro acesso.

### Redefinir senha do administrador
```bash
./scripts/reset_password.sh
# ou especificando e-mail/senha:
./scripts/reset_password.sh --email admin@calcmateriais.com --password "NovaSenhaForte123!"
```

## Configuração (`.env`)

O arquivo [.env.example](./.env.example) lista todas as variáveis. As mais usadas:

| Variável | Padrão | Para que serve |
| --- | --- | --- |
| `HTTP_PORT` / `HTTPS_PORT` | `80` / `443` | Portas publicadas pelo Nginx |
| `PUBLIC_APP_URL` | `https://localhost` | Endereço usado nos links de recuperação de senha |
| `BASE_PATH` | vazio | Prefixo da aplicação atrás do Hub (ex.: `/materiais`) |
| `ALLOW_PUBLIC_REGISTRATION` | `false` | Libera o cadastro público em `/cadastro` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `480` | Duração da sessão, em minutos |
| `SMTP_*` | vazio | Servidor de e-mail; também pode ser configurado no painel |

### Cadastro público

Para permitir que qualquer pessoa crie a própria conta, defina no `.env`:
```env
ALLOW_PUBLIC_REGISTRATION=true
```
E recrie o backend, sem precisar reconstruir a imagem:
```bash
docker compose up -d backend
docker compose restart nginx
```
As contas criadas assim são sempre de usuário comum. O e-mail informado **não é confirmado**, então avalie o risco antes de ativar em uma instância aberta à internet. Com a opção desativada, só o administrador cria contas, em **Configurações**.

## Execução sob subpath do Hub CalcObra (`BASE_PATH`)

Defina no `.env`:
```env
BASE_PATH=/materiais
NEXT_PUBLIC_BASE_PATH=/materiais
PUBLIC_APP_URL=https://seu-dominio.com
```
E reconstrua a imagem do frontend (`docker compose up -d --build`). O prefixo é gravado no build, por isso as imagens prontas do GHCR funcionam apenas na raiz (`/`).

## Atualizando após mudanças no código

```bash
docker compose up -d --build backend frontend
docker compose restart nginx
```
Reinicie o Nginx sempre que os containers forem recriados: ele guarda o endereço interno deles ao iniciar. Se outro proxy atende as portas 80/443 (como o do Hub), reinicie esse proxy, e não o Nginx deste projeto: os dois disputariam as mesmas portas.

## Testes e Validação

### Backend (`pytest`)
Na imagem do backend (Python 3.12), sem instalar nada no host. Os testes usam SQLite em memória e não acessam o PostgreSQL:
```bash
docker compose build backend
docker run --rm -v "$(pwd)/backend:/app:ro" calc-materiais-backend python -m pytest -v -p no:cacheprovider
```
Ou em um ambiente Python 3.12 local:
```bash
cd backend
pip install -r requirements.txt
pytest -v
```

### Frontend (`TypeScript`, `ESLint`, `Next.js Build`)
```bash
cd frontend
npm run typecheck
npm run lint
npm run build
```

## Documentação

- [briefing.md](./briefing.md): arquitetura, regras de cálculo, rotas da API, comandos e pendências.
- [DESIGN.md](./DESIGN.md): especificação visual da interface.
- [calc-materiais-mvp.md](./calc-materiais-mvp.md): plano original do MVP v1.0.

## Licença

MIT — consulte [LICENSE](./LICENSE).
