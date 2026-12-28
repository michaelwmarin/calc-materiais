# CalcMateriais

Aplicação web para estimar materiais de construção, do concreto e da alvenaria ao telhado, ao drywall e à pintura. A partir das medidas da obra, calcula os quantitativos com margem de perda, consolida a lista de compras por embalagem e gera relatórios em PDF e CSV. É um módulo da suíte CalcObra e funciona sozinho ou atrás do proxy do Hub.

> O CalcMateriais é uma ferramenta de apoio. As quantidades são estimativas de planejamento e dependem dos dados informados, das especificações dos fabricantes, das condições da obra e da revisão por profissional habilitado.

## Capturas de tela

![Minhas obras](docs/screenshots/obras.png)
![Cômodos e cálculos da obra](docs/screenshots/obra.png)
![Lista de compras consolidada](docs/screenshots/lista.png)

## Instalação

| Opção | Indicada para |
| --- | --- |
| [1. Docker com imagens prontas](#opção-1-docker-com-imagens-prontas-recomendado) (recomendado) | Usar o sistema sem compilar nada |
| [2. Docker com build local](#opção-2-docker-com-build-local) | Desenvolver, alterar o código ou usar um prefixo de URL |
| [3. Sem Docker](#opção-3-sem-docker) | Servidores onde não é possível usar Docker |

As opções com Docker requerem Linux com `openssl`, Docker Engine, Docker Compose v2 e as portas 80 e 443 livres. As imagens prontas atendem apenas na raiz do domínio. Para usar um prefixo como `/materiais`, use o build local.

Em todas elas, comece baixando o repositório:

```bash
git clone https://github.com/michaelwmarin/calc-materiais.git
cd calc-materiais
```

Para servir o sistema junto com outros módulos, no mesmo domínio, veja [Atrás do proxy do Hub](#atrás-do-proxy-do-hub).

### Opção 1: Docker com imagens prontas (recomendado)

```bash
./setup.sh --pull
```

O `setup.sh`:

1. cria o `.env` com segredos aleatórios fortes e permissão `600`;
2. gera um certificado TLS autoassinado em `infra/nginx/certs/`, válido por 365 dias;
3. baixa as imagens do GitHub Container Registry (GHCR) e sobe os 5 containers: Nginx, frontend, backend, PostgreSQL e Redis;
4. cria as tabelas do banco com as migrations do Alembic;
5. cria a conta administradora `admin@calcmateriais.com`, se ela ainda não existir, e mostra a senha no terminal.

Depois, siga os [primeiros passos](#primeiros-passos).

O script não grava a escolha das imagens prontas. Para que os demais comandos `docker compose` deste documento também as usem, adicione ao `.env`:

```dotenv
COMPOSE_FILE=docker-compose.ghcr.yml
```

Para atualizar o sistema:

```bash
git pull
docker compose pull && docker compose up -d
docker compose exec backend alembic upgrade head
docker compose restart nginx
```

O `git pull` atualiza os arquivos do Compose e do Nginx. O `alembic` aplica mudanças no banco, quando houver. O `restart` faz o Nginx encontrar os containers recriados.

> Se o download falhar com `denied` ou `unauthorized`, as imagens ainda não estão públicas. Entre com `docker login ghcr.io`, usando um token do GitHub com a permissão `read:packages`, ou use a opção 2.

**Arquiteturas:** as imagens do GHCR passam a ter um manifesto multi-arch, para `linux/amd64` e `linux/arm64`, e o Docker baixa a certa para o servidor. Isso vale a partir da primeira publicação com o workflow novo. Se o download em ARM falhar com `no matching manifest`, a versão ainda é só `amd64`: use a opção 2. A instalação de referência, em `/materiais`, continua com build local, porque o prefixo é gravado no build do frontend.

### Opção 2: Docker com build local

```bash
./setup.sh
```

O script faz a mesma preparação da opção 1, mas constrói as imagens a partir do código. Depois de alterar o código ou baixar uma nova versão, reconstrua:

```bash
docker compose up -d --build backend frontend
docker compose exec backend alembic upgrade head
docker compose restart nginx
```

Para trocar de opção, ajuste o `COMPOSE_FILE` no `.env`, se o tiver definido, e execute `./setup.sh --pull` ou `./setup.sh`. Os dados são mantidos.

### Opção 3: Sem Docker

Requisitos: Python 3.12, Node.js 22, PostgreSQL 16, Redis 7, `openssl` e um proxy reverso com HTTPS, como Caddy ou Nginx. Os comandos abaixo consideram Linux e PostgreSQL e Redis no mesmo servidor.

**1. Variáveis de ambiente.** Na raiz do repositório, crie `backend/.env` com segredos aleatórios, trocando o domínio de exemplo:

```bash
PG_PASS="$(openssl rand -hex 24)"
REDIS_PASS="$(openssl rand -hex 24)"
(umask 077; cat > backend/.env <<EOF
ENVIRONMENT=production
SECRET_KEY=$(openssl rand -hex 32)
DATABASE_URL=postgresql+psycopg2://calcmateriais:${PG_PASS}@127.0.0.1:5432/calcmateriais
REDIS_URL=redis://:${REDIS_PASS}@127.0.0.1:6379/0
PUBLIC_APP_URL=https://calc.exemplo.com.br
CORS_ORIGINS=https://calc.exemplo.com.br
COOKIE_SECURE=true
ALLOW_PUBLIC_REGISTRATION=false
EOF
)
```

| Variável | Uso |
| --- | --- |
| `SECRET_KEY` | Assina os tokens de sessão e protege os segredos salvos (SMTP e 2FA). Use no mínimo 32 caracteres aleatórios: em produção, o backend não inicia com uma chave curta ou de exemplo |
| `DATABASE_URL` | Conexão com o PostgreSQL |
| `REDIS_URL` | Conexão com o Redis |
| `PUBLIC_APP_URL` | Endereço público usado nos links de redefinição de senha |
| `COOKIE_SECURE` | Restringe o cookie de sessão a HTTPS. Mantenha `true` em produção |
| `ENABLE_API_DOCS` | Abre a documentação interativa em `/api/docs`. Mantenha `false` em produção |

As demais variáveis, como SMTP e duração da sessão, estão no [.env.example](.env.example) e são opcionais.

**2. PostgreSQL e Redis.** No mesmo terminal, crie o usuário e o banco:

```bash
sudo -u postgres psql \
  -c "CREATE ROLE calcmateriais LOGIN PASSWORD '${PG_PASS}'" \
  -c "CREATE DATABASE calcmateriais OWNER calcmateriais"
```

No arquivo de configuração do Redis, geralmente `/etc/redis/redis.conf`, defina `requirepass` com a senha que está em `REDIS_URL` e reinicie o serviço.

**3. Backend.** O `alembic` cria as tabelas, e o `seed-admin`, a [conta administradora](#conta-administradora-inicial):

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
python -m app.cli seed-admin
uvicorn app.main:app --host 127.0.0.1 --port 8000 --proxy-headers
```

Execute sempre a partir de `backend/`: é nessa pasta que a aplicação procura o `.env`.

**4. Frontend.** Em outro terminal, a partir da raiz do repositório:

```bash
cd frontend
npm ci
npm run build
cp -r .next/static .next/standalone/.next/static
HOSTNAME=127.0.0.1 PORT=3000 node .next/standalone/server.js
```

**5. Proxy reverso.** É necessário para usar o sistema: o navegador chama a API em `/api`, no mesmo endereço da interface, e o login exige HTTPS. Exemplo de `Caddyfile`, com certificado emitido automaticamente:

```caddyfile
calc.exemplo.com.br {
	request_body {
		max_size 1MB
	}
	handle /api/* {
		reverse_proxy 127.0.0.1:8000
	}
	handle {
		reverse_proxy 127.0.0.1:3000
	}
}
```

O prefixo `/api` faz parte das rotas do backend e não deve ser removido pelo proxy. O exemplo não inclui os cabeçalhos de segurança nem os limites por IP do proxy; os limites de tentativas de login, 2FA e recuperação de senha são aplicados pelo próprio backend. Para tê-los todos, recomendados em qualquer instalação aberta à internet, use Nginx com base na configuração gerada por [infra/nginx/entrypoint.sh](infra/nginx/entrypoint.sh), trocando `backend:8000` e `frontend:3000` por `127.0.0.1:8000` e `127.0.0.1:3000` e ajustando os caminhos dos certificados.

Em produção, execute o backend e o frontend como serviços, por exemplo com systemd, e com um usuário sem privilégios. O `scripts/reset_password.sh` depende do Docker. Sem ele, defina uma nova senha executando em `backend/`, com o ambiente virtual ativado:

```bash
python -m app.cli reset-password --email usuario@exemplo.com.br
```

### Primeiros passos

Com Docker, abra `https://localhost` ou `https://IP-DO-SERVIDOR`. O navegador mostra um aviso de segurança porque o certificado é autoassinado. Sem Docker, abra o domínio configurado no proxy. Em seguida:

1. entre com a [conta administradora inicial](#conta-administradora-inicial);
2. altere a senha em "Minha conta";
3. ative o [2FA](#verificação-em-duas-etapas-2fa), também em "Minha conta";
4. com Docker, [use um domínio próprio](#domínio-próprio-e-certificado) com certificado válido;
5. em "Obras", clone uma obra-modelo para conhecer os cálculos ou crie a sua.

#### Conta administradora inicial

Na primeira instalação, o `./setup.sh`, com ou sem `--pull`, cria a conta `admin@calcmateriais.com` com uma senha aleatória de 16 caracteres. O e-mail e a senha aparecem no terminal ao concluir.

- **A senha é exibida uma única vez.** O banco guarda apenas o hash. Se executar o script em uma automação, cuide para que a saída não fique gravada em logs.
- **Se perder a senha,** gere outra com `./scripts/reset_password.sh`.
- **Se a conta já existir,** nada é criado nem alterado. O script apenas informa que ela existe.

> `admin@calcmateriais.com` serve para entrar no sistema e não corresponde a uma caixa de e-mail sua. Antes de configurar o SMTP, crie uma conta com o seu e-mail, [torne-a administradora](#painel-do-administrador) e desative a conta inicial. Caso contrário, links de redefinição de senha dessa conta seriam enviados a um endereço que você não controla.

#### Executar o setup novamente

O `setup.sh` pode ser executado novamente: os segredos do `.env`, os certificados e as contas existentes são preservados. Não o use [atrás do proxy do Hub](#atrás-do-proxy-do-hub), porque ele sobe também o Nginx deste projeto.

> **Guarde uma cópia segura do `.env`.**
>
> - O PostgreSQL grava a senha ao criar o volume de dados. Se o `.env` for gerado de novo, a nova senha não abrirá o banco existente.
> - Trocar o `SECRET_KEY` invalida as sessões e os segredos salvos: os usuários precisam entrar de novo, e a senha SMTP e o 2FA precisam ser recadastrados.

## Funcionalidades

**Cálculo de materiais**

- **Alvenaria:** blocos cerâmicos, blocos de concreto ou tijolo maciço, com cimento, areia e cal da argamassa de assentamento.
- **Revestimento de base:** chapisco, reboco ou emboço e contrapiso, com espessura, traço e número de faces configuráveis. O contrapiso aceita ainda uma espessura de regularização e perda própria, e a memória de cálculo estima a água, que não entra na lista.
- **Pisos e azulejos:** caixas de piso e de parede em linhas separadas, cada uma com m² por caixa e reserva técnica, argamassa colante AC-I, AC-II ou AC-III e rejunte, com paginação reta ou diagonal.
- **Pintura:** selador, massa corrida ou acrílica e tinta em latas de 18 L e galões de 3,6 L, com desconto de vãos.
- **Portas e janelas:** lista opcional por cômodo, com medidas, quantidade e descrição. A área somada substitui o desconto de vãos informado à mão, sem somar os dois, e dá para voltar ao valor manual. Parede, distância do canto, tipo de porta (de abrir com 1 ou 2 folhas, ou de correr) e direção da abertura são opcionais e servem só para a prévia 2D.
- **Prévia 2D:** planta de cada ambiente ou vista frontal do muro, com medidas, portas, janelas e áreas, ao vivo no formulário e recolhida no cartão do cômodo. Sem a posição dos vãos, eles são distribuídos com o aviso "Posição ilustrativa". Não entra no PDF nem altera os cálculos. **É um desenho esquemático, sem escala, e não substitui o projeto arquitetônico.**
- **Rodapés, soleiras e peitoris:** rodapé pelo perímetro sem as portas, por metro ou em barras de comprimento fechado; soleira por porta e peitoril por janela, em peças ou metros.
- **Impermeabilização:** argamassa polimérica, manta asfáltica com primer ou membrana acrílica, no piso, na subida das paredes e em uma área extra, com tela de reforço e proteção mecânica opcionais. Os consumos são referências editáveis: confira a ficha técnica do fabricante.
- **Forro de drywall:** chapas ST, RU ou RF, tabica ou cantoneira, canaleta F530, tirante com regulador, parafuso GN25 e, opcionais, fita e massa para juntas. Os consumos são referências editáveis. União F530, parafuso metal-metal, bucha ou pino de fixação na laje e lã termoacústica são acessórios, desligados por padrão.
- **Paredes de drywall:** todas as paredes do cômodo, uma divisória inteira (tipo Muro) ou só um trecho informado, com 1 ou 2 chapas por face, montantes a cada 60 cm, 40 cm ou outro espaçamento e lã opcional. Desligadas por padrão. Se a alvenaria ou o reboco cobrirem as mesmas paredes, o formulário avisa, para não contar material em dobro. É uma estimativa de materiais: não substitui o projeto executivo, estrutural ou acústico.
- **Concreto básico, fora dos cômodos:** sapatas, blocos, pilares, vigas, lajes, radier e lastro pelas medidas, ou o volume direto. O concreto pode ser virado em obra, com traço editável e correção opcional do inchamento da areia, ou usinado. Vergas, contravergas, calçadas e pisos externos podem ser identificados pelo nome, sem mudar o cálculo. Não calcula aço, armadura nem formas. **É só uma estimativa de materiais e não substitui o projeto estrutural.**
- **Telhado e cobertura, fora dos cômodos:** área pela projeção com beiral, inclinação e 1, 2 ou 4 águas, ou área inclinada direta. Telha cerâmica, de fibrocimento ondulada ou metálica (simples ou termoacústica), com cumeeira, parafusos, ripas, caibros, terças, calhas e rufos opcionais. Os consumos são referências editáveis. **Não inclui tesouras, apoios, pilares, vigas nem cálculo de flecha e vento, e não substitui o projeto estrutural ou de carpintaria.**
- **Comparar cenários:** duas opções para o mesmo cômodo, lado a lado, com a diferença de cada material: bloco cerâmico × de concreto, tintas de rendimento diferente, piso reto × diagonal ou uma combinação livre. Os preços são opcionais e calculados só no navegador. Nada é salvo. Há atalhos para alvenaria × drywall e para montantes a cada 60 × 40 cm.
- **Revisões:** até 25 versões por obra, salvas por um botão, com observação opcional. Cada uma guarda as medidas e os materiais daquele momento e pode ser comparada com outra ou com o estado atual. "Restaurar" devolve à obra os cômodos e os elementos da revisão escolhida e, antes, salva a obra atual como uma nova revisão. Compras, endereço, observações e dados técnicos não mudam.
- **Obras-modelo:** reforma de banheiro, pintura de apartamento de 2 quartos e construção de muro de 20 m.
- **Modelos de cômodo:** banheiro, quarto, cozinha, sala e área de serviço, que preenchem o formulário para revisão, já com as portas e janelas.
- **Duplicar obra:** copia a obra, os cômodos e os elementos fora deles, deixando ART/RRT e alvará em branco. Compras e revisões não são copiadas.
- **Lista de compras:** soma todos os cômodos e elementos da obra, por etapa, com ajuste global da margem de perda. Pode mostrar só uma etapa e, no celular, aparece em cartões.
- **Memória de cálculo:** cada linha da lista mostra a fórmula, a perda e o subtotal de cada cômodo ou elemento.
- **Resumo para WhatsApp:** botão que copia a lista em texto curto, com as embalagens, da obra inteira ou só da etapa escolhida.
- **Relatórios:** PDF em seções por etapa, com responsável técnico, ART/RRT, alvará e endereço, e CSV de 6 colunas, pronto para o Excel em português. Os dois respeitam a etapa escolhida na tela.
- **Portas e janelas no PDF:** a seção "2. Portas e Janelas (Esquadrias)" traz o detalhamento por cômodo (2.1), com tipo, abertura, medidas e posição, e um quadro resumo para cotação (2.2). O CSV não muda.
- **Identidade no PDF:** em "Minha conta", cada usuário informa nome, contatos e logo do escritório, exibidos no cabeçalho dos PDFs das suas obras. A logo é PNG ou JPEG de até 1 MB, regravada sem metadados e guardada no PostgreSQL, junto do backup.
- **Modo loja (Orçado × Comprado):** ao iniciar as compras, a lista vira o orçado da obra. No celular, lance compras parciais com valor, data e loja, e acompanhe o que falta, o excesso, o total gasto e o desvio em relação ao preço previsto. Se o cálculo mudar, o orçado só é atualizado quando você pedir, e as compras são mantidas. Tinta e selador são orçados pelo volume das latas e galões sugeridos. O orçado usa a perda salva em cada cômodo ou elemento, e não o ajuste global da lista.

**Contas e administração**

- **Contas de usuário:** cada conta vê apenas as próprias obras.
- **Cadastro público opcional:** desligado por padrão. Quando ligado, a tela de login mostra o link "Criar conta".
- **Calculadora rápida opcional:** um cômodo, sem conta e sem salvar nada, em `/calcular`. Desligada por padrão. Quando ligada, a tela de login mostra o link.
- **Recuperação de senha:** link por e-mail, quando o SMTP está configurado.
- **2FA opcional:** por aplicativo autenticador (TOTP), ativado por cada usuário.
- **Privacidade e termos:** páginas públicas `/privacidade` e `/termos`, com links no rodapé e aceite no cadastro público.
- **Painel do administrador:** gestão de usuários, configuração de SMTP, textos de privacidade e termos e log de auditoria.

### Critérios de cálculo

| Parâmetro | Valor adotado |
| --- | --- |
| Referência de consumo | TCPO/SINAPI |
| Perda padrão | 10% em alvenaria, revestimento de base e paginação reta; 15% na diagonal; 5% em pintura; 10% em rodapé; nenhuma em soleiras e peitoris; 10% em impermeabilização, exceto na manta, que usa 10% de sobreposição; 10% em forro e em parede de drywall, em todos os itens; 5% em concreto; no telhado, 10% em telha cerâmica e 5% nas demais |
| Perda global | Substitui a de todos os módulos, com duas exceções: a sobreposição da manta e as soleiras e os peitoris comprados por peça, que ficam com a perda própria. Por metro, eles seguem o ajuste. Até 35% na tela e até 50% pela API |
| Embalagens | Cimento 50 kg, cal e argamassa colante 20 kg, massa 25 kg, rejunte 5 kg e 1 kg, tinta 18 L e 3,6 L |
| Reserva técnica | Caixas inteiras de piso e de parede, por cômodo, somadas depois da perda. Padrão: nenhuma |
| Rodapé | Perímetro menos a largura das portas, mais a perda. As barras saem do total em metros da obra, dividido pelo comprimento da barra (padrão: 2,40 m) |
| Soleiras e peitoris | Uma soleira por porta e um peitoril por janela, com 5 cm de sobra de cada lado. Porta entre dois cômodos: use a soleira em só um deles |
| Impermeabilização | Argamassa polimérica 3 kg/m² (caixa de 18 kg), membrana acrílica 1,3 kg/m² (balde de 18 kg), manta em rolo de 10 m² e primer 0,35 L/m² (18 L e 3,6 L). Subida de 0,30 m, sem as portas. Todos editáveis |
| Tela de reforço | Desligada por padrão. Perímetro sem as portas × largura da faixa (0,20 m), mais a área de ralos e cantos (padrão: 0), com 10% de perda, em rolos de 50 m². São referências editáveis: siga o fabricante do sistema |
| Proteção mecânica | Só sobre o piso: 30 mm, traço 1:3 e 10% de perda. Não ligue junto com o contrapiso se for a mesma camada |
| Forro de drywall | Área do teto e perímetro inteiro. Chapa de 1,20 × 1,80 m ou 1,20 × 2,40 m; contorno e F530 em barras de 3,00 m; por m²: 1,7 m de F530, 1,5 tirante com regulador, 14 parafusos GN25, 1,5 m de fita (rolo de 50 m) e 0,45 kg de massa (balde de 15 kg). Consumos, barras e embalagens editáveis. Acessórios, se ligados: 1 união por barra de F530, 2 parafusos metal-metal por m², 1 bucha ou pino por tirante e lã em rolo de 15 m² |
| Parede de drywall | Área líquida × 2 faces × chapas por face (1,20 × 2,40 m). Guias: 2 × a extensão. Montantes: um a cada 60 cm e mais um para fechar cada parede, em barras de 3,00 m. Por metro de montante e face, 7,5 parafusos GN25; com 2 chapas, GN35 na segunda e 1/3 dos GN25 na primeira. Por m²: 2 parafusos metal-metal; por m² de face, 1,5 m de fita e 0,45 kg de massa. Os vãos não descontam guias e montantes. Tudo editável. Referência: tabelas Knauf W111 e W112 e SINAPI |
| Concreto virado em obra | Consumos aproximados por m³, em cimento, areia e brita: `1:2:3` = 350 kg, 0,49 m³ e 0,74 m³; `1:2,5:3,5` = 295 kg, 0,52 m³ e 0,73 m³; `1:3:4` = 255 kg, 0,54 m³ e 0,72 m³; ou consumos próprios. Água estimada em 0,6 L por kg de cimento, só na memória de cálculo |
| Inchamento da areia | Só no concreto virado em obra: 0% (padrão) a 40%, aplicado apenas ao volume da areia. Com 0%, vale o traço-base, sem correção. Areia úmida ocupa mais volume, conforme a umidade e a granulometria; 20 a 30% é só uma referência |
| Concreto usinado | Volume com perda, arredondado para cima em passos de 0,5 m³ no total da obra. Não entra na nota do cimento. Confira o volume mínimo com a concreteira |
| Área do telhado | (comprimento + 2 beirais) × (largura + 2 beirais) × √(1 + (inclinação ÷ 100)²). Beiral de 0,50 m; inclinação de 30% na cerâmica, 12% no fibrocimento e 8% na metálica |
| Telhas | Cerâmica: 16 un/m² e 3 peças de cumeeira por metro. Fibrocimento: chapa de 1,10 × 2,44 m com sobreposição de 5 cm na lateral e 20 cm na ponta, e 4 parafusos por chapa. Metálica: por m² ou por metro, pela largura útil, e 4 parafusos por m². Todos editáveis |
| Cumeeira | Sugerida pelo lado maior em 2 águas e pela cumeeira mais os 4 espigões em 4 águas. Em 1 água ou com área direta, é informada à mão |
| Madeiramento, calhas e rufos | Metros = área inclinada ÷ espaçamento: ripas a 0,35 m, caibros a 0,50 m e terças a 1,80 m (1,60 m fora da cerâmica). Barras de 3,00 m para ripas, calhas e rufos e de 4,00 m para caibros e terças. Podem ter perda própria |
| Tinta e selador | Latas de 18 L e galões de 3,6 L para o restante; 4 galões viram mais uma lata |
| Arredondado para cima | Blocos, sacos, barricas, caixas, latas, galões, rejunte, barras, chapas, tirantes, telhas, parafusos, peças, rolos e baldes, em unidades inteiras, areia, brita, metros lineares e telha metálica por m², em 2 casas, e concreto usinado, de 0,5 em 0,5 m³. Vale para o total da obra, sem somar unidades por imprecisão numérica |
| Arredondado para o valor mais próximo | Áreas das superfícies, em 2 casas, antes do cálculo; litros de tinta e selador, em 1 casa, só na exibição: as latas e os galões usam o volume exato |

Como a lista soma a obra inteira antes de arredondar, ela pode indicar menos embalagens que a soma dos cômodos vistos um a um. O cimento é arredondado em cada etapa, e uma nota informa o total para comprar tudo de uma vez.

## Arquitetura

| Camada | Tecnologia |
| --- | --- |
| Proxy e TLS | Nginx 1.27 |
| Frontend | Next.js 15, React 19, TypeScript, Tailwind CSS 4 |
| Backend | Python 3.12, FastAPI, SQLAlchemy 2.0, Pydantic 2, Alembic |
| Banco de dados | PostgreSQL 16 |
| Sessões encerradas e limites | Redis 7 |
| PDF | ReportLab |

```text
calc-materiais/
├── setup.sh                  instalação em um comando
├── docker-compose.yml        os 5 serviços, com build local
├── docker-compose.ghcr.yml   os 5 serviços, com imagens prontas do GHCR
├── .env.example              modelo das variáveis de ambiente
├── backend/                  API, motor de cálculo, relatórios, migrations e testes
├── frontend/                 interface web
├── infra/nginx/              configuração do proxy e certificados
├── e2e/                      testes de interface (Playwright)
├── scripts/                  verificações, backup, restauração e redefinição de senha
└── docs/                     modelo de privacidade e capturas de tela
```

## Configuração

O `setup.sh` já deixa o `.env` pronto. Para configurar manualmente, copie o [.env.example](.env.example) e substitua todos os valores de exemplo.

| Variável | Padrão | Uso |
| --- | --- | --- |
| `BASE_PATH` | vazio | Prefixo de URL, como `/materiais`. Exige reconstruir o frontend |
| `PUBLIC_APP_URL` | `https://localhost` | Endereço público usado nos links de redefinição de senha, sem o prefixo |
| `HTTP_PORT` e `HTTPS_PORT` | `80` e `443` | Portas publicadas pelo Nginx |
| `ALLOW_PUBLIC_REGISTRATION` | `false` | Libera o cadastro em `/cadastro` |
| `PUBLIC_CALCULATOR_ENABLED` | `false` | Libera a [calculadora sem login](#calculadora-rápida-sem-login) em `/calcular` |
| `LEGAL_*` | vazio | Responsável e contato mostrados em [`/privacidade` e `/termos`](#privacidade-e-termos) |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `480` | Duração da sessão, em minutos |
| `CORS_ORIGINS` | `https://localhost` | Outros sites autorizados a chamar a API. Não aceita `*` |
| `ENABLE_API_DOCS` | `false` | Abre a documentação interativa da API |
| `SMTP_*` | vazio | Servidor de e-mail. O painel tem prioridade |

Depois de alterar o `.env`, execute `docker compose up -d backend`. O `BASE_PATH` é a exceção e está explicado em [Atrás do proxy do Hub](#atrás-do-proxy-do-hub).

### Modos de operação

| | Standalone | Atrás do proxy do Hub |
| --- | --- | --- |
| Endereço | Raiz do domínio, como `https://calc.exemplo.com.br` | Prefixo, como `https://calc.exemplo.com.br/materiais` |
| `BASE_PATH` | vazio | `/materiais` |
| Quem atende as portas 80 e 443 | Nginx deste projeto | Proxy externo |
| Nginx deste projeto | Em execução | Parado |
| Imagens | Prontas ou build local | Somente build local |
| Depois de recriar os containers | `docker compose restart nginx` | Nada a fazer |

No modo standalone, o [infra/nginx/entrypoint.sh](infra/nginx/entrypoint.sh) gera a configuração do Nginx ao iniciar. Ele também aceita um `BASE_PATH`, caso queira usar um prefixo sem outro proxy.

### Atrás do proxy do Hub

Use este modo para servir o CalcMateriais em `/materiais`, no mesmo domínio de outros módulos da suíte.

1. Ajuste o `.env`. O prefixo entra apenas nas duas primeiras variáveis:

   ```dotenv
   BASE_PATH=/materiais
   NEXT_PUBLIC_BASE_PATH=/materiais
   PUBLIC_APP_URL=https://calc.exemplo.com.br
   CORS_ORIGINS=https://calc.exemplo.com.br
   ```

2. Pare o Nginx deste projeto e reconstrua os serviços. O prefixo é gravado no build do frontend:

   ```bash
   docker compose stop nginx
   docker compose up -d --build backend frontend
   ```

3. Conecte o container do proxy externo à rede `calc-materiais_default` e adicione as rotas. Exemplo para Nginx:

   ```nginx
   # No bloco http
   limit_req_zone $binary_remote_addr zone=cm_auth_limit:10m rate=10r/m;

   # No bloco server com HTTPS
   resolver 127.0.0.11 valid=10s ipv6=off;   # DNS interno do Docker
   set $cm_backend  http://calc-materiais-backend-1:8000;
   set $cm_frontend http://calc-materiais-frontend-1:3000;

   proxy_http_version 1.1;
   proxy_set_header Host $http_host;
   proxy_set_header X-Real-IP $remote_addr;
   proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
   proxy_set_header X-Forwarded-Proto $scheme;

   location ~ ^/materiais(/api/auth/(?:login|register|verify-2fa|forgot-password|reset-password))$ {
       limit_req zone=cm_auth_limit burst=10 nodelay;
       limit_req_status 429;
       client_max_body_size 64k;
       rewrite ^/materiais(/api/.*)$ $1 break;
       proxy_pass $cm_backend;
   }
   location /materiais/api/ {
       client_max_body_size 1m;
       rewrite ^/materiais(/api/.*)$ $1 break;
       proxy_pass $cm_backend;
   }
   location = /materiais { proxy_pass $cm_frontend; }
   location /materiais/  { proxy_pass $cm_frontend; }
   ```

4. Confira o resultado em `https://calc.exemplo.com.br/materiais`.

Três cuidados evitam os problemas mais comuns:

- **DNS dinâmico:** com o `resolver` e o endereço em uma variável, o proxy encontra os containers recriados em até 10 segundos, sem reiniciar.
- **Barra final:** não redirecione `/materiais` para `/materiais/`. O Next.js faz o caminho inverso, e os dois redirecionamentos juntos formariam um loop.
- **Nginx local:** um `docker compose up -d` sem nomes de serviço, ou o `setup.sh`, tentaria subi-lo e disputar as portas 80 e 443. Para impedir, crie um `docker-compose.override.yml` só no servidor, sem versioná-lo:

  ```yaml
  services:
    nginx:
      profiles: ["standalone"]
  ```

### Domínio próprio e certificado

1. Crie um registro DNS do tipo A apontando o domínio para o IP público do servidor e libere as portas 80 e 443.
2. Defina o endereço no `.env`:

   ```dotenv
   PUBLIC_APP_URL=https://calc.exemplo.com.br
   CORS_ORIGINS=https://calc.exemplo.com.br
   ```

3. Substitua `infra/nginx/certs/server.crt` (certificado com a cadeia completa) e `infra/nginx/certs/server.key` (chave privada) pelos arquivos da sua autoridade certificadora.
4. Aplique as mudanças:

   ```bash
   docker compose up -d backend
   docker compose restart nginx
   ```

Repita os passos 3 e 4 a cada renovação. A emissão automática não faz parte do projeto.

### Painel do administrador

O painel fica em `/configuracoes`, no item "Configurações" do menu, que só aparece para administradores. O `setup.sh` cria a [primeira conta](#conta-administradora-inicial) desse tipo. As contas criadas pela tela de cadastro são comuns, e um administrador pode promovê-las na aba de usuários.

| Aba | O que permite |
| --- | --- |
| Usuários | Criar contas, trocar o perfil, ativar, desativar, definir nova senha, [remover o 2FA](#verificação-em-duas-etapas-2fa) e excluir |
| SMTP / E-mail | Configurar o servidor e o remetente, e enviar um e-mail de teste |
| Termos e Privacidade | Editar o responsável, os contatos, a versão e os textos de [`/termos` e `/privacidade`](#privacidade-e-termos) |
| Auditoria | Consultar logins, falhas, bloqueios, ações administrativas, alterações de obras e cômodos e exportações, com filtros e IP completo |

A exclusão é definitiva e apaga também as obras do usuário. Para apenas impedir o acesso, desative a conta. O administrador não pode desativar, rebaixar nem excluir a própria conta.

### Cadastro público

Por padrão, só o administrador cria contas. Para que qualquer pessoa possa criar a sua em `/cadastro`, adicione ao `.env` e execute `docker compose up -d backend`:

```dotenv
ALLOW_PUBLIC_REGISTRATION=true
```

No modo standalone, execute também `docker compose restart nginx`. Não é preciso reconstruir as imagens.

As contas criadas assim são sempre comuns e entram no sistema logo após o cadastro. O formulário exige a concordância com os [termos](#privacidade-e-termos), e a data e a versão aceitas ficam na conta e na Auditoria.

> O cadastro não confirma se o e-mail pertence a quem o informou. Considere isso antes de ativá-lo em uma instância aberta à internet.

### Calculadora rápida sem login

Em `/calcular`, um visitante calcula os materiais de **um cômodo** sem criar conta: lista por etapa, memória resumida e texto para WhatsApp. Nada é salvo, e o PostgreSQL não é consultado. Vem desligada: a página mostra um aviso, a rota da API responde `404`, e o link não aparece no login.

Para ligar, os arquivos do Compose ainda precisam repassar a variável ao backend. Crie ou complete o `docker-compose.override.yml` no servidor:

```yaml
services:
  backend:
    environment:
      PUBLIC_CALCULATOR_ENABLED: ${PUBLIC_CALCULATOR_ENABLED:-false}
```

Depois, adicione `PUBLIC_CALCULATOR_ENABLED=true` ao `.env` e execute `docker compose up -d backend`. Se o `.env` definir `COMPOSE_FILE`, inclua o arquivo nessa lista. Na instalação sem Docker, basta a linha em `backend/.env` e reiniciar o backend.

- **Limite:** 60 cálculos a cada 10 minutos por rede (IPv4 ou `/64` do IPv6), contados no Redis. Acima disso, a resposta é `429`, com o tempo de espera em `Retry-After`. Sem o Redis, a rota responde `503`.
- **Entrada:** só `application/json`, até 64 KB, com os mesmos limites de um cômodo salvo.
- **Para desligar:** volte a variável para `false` e execute `docker compose up -d backend`. As obras não são afetadas.

### Privacidade e termos

As páginas `/privacidade` e `/termos` são públicas e aparecem no rodapé das telas. Explicam os dados guardados, os prazos, os direitos do titular, os limites das estimativas e os cookies. O sistema usa um único cookie, o da sessão, e não carrega nada de outros sites; por isso, não há banner.

Informe quem responde pela sua instância. **Esses valores são públicos**, e o que ficar vazio não aparece.

**Pelo painel (recomendado).** Em "Configurações", na aba "Termos e Privacidade", o administrador edita o responsável, o e-mail, um link de contato, o documento, a versão e os dois textos. A mudança vale na hora, sem reiniciar nada:

- **"Carregar modelo open source"** preenche os campos com textos para um projeto sem fins comerciais. Revise-os e clique em "Salvar": antes disso, nada é publicado.
- **"Limpar personalização"** volta aos textos padrão e aos valores do servidor.
- **Formato:** uma linha em branco separa parágrafos, `## ` cria um subtítulo e `- ` cria um item de lista. HTML não é executado: aparece como texto.
- **Link de contato:** só endereços completos, com `http://` ou `https://`.
- **Versão:** atualize-a ao mudar um texto. Cada cadastro público registra a versão em vigor, com até 32 caracteres.
- A tabela de cookies e os dados técnicos do sistema continuam sempre abaixo do texto personalizado.

**Pela API.** `GET /api/legal` é pública e devolve os textos e os contatos em vigor. `GET` e `PUT /api/settings/legal`, usadas pelo painel, exigem um administrador.

**Pelo servidor.** As variáveis abaixo valem para cada campo que estiver vazio no painel:

| Variável | Uso |
| --- | --- |
| `LEGAL_OPERATOR_NAME` | Nome do responsável ou da empresa |
| `LEGAL_CONTACT_EMAIL` | E-mail para pedidos sobre dados pessoais. Sem ele, a página traz um texto neutro |
| `LEGAL_DOCUMENT` | Opcional, com o nome do documento, como `CNPJ ...` |
| `LEGAL_VERSION` | Versão dos textos, com até 32 caracteres. Vazia, usa a data dos textos do sistema (`2026-12-27`) |

Como o `docker-compose.yml` lista as variáveis uma a uma, só o `.env` não basta. Crie ou complete o `docker-compose.override.yml` no servidor:

```yaml
services:
  backend:
    environment:
      LEGAL_OPERATOR_NAME: ${LEGAL_OPERATOR_NAME:-}
      LEGAL_CONTACT_EMAIL: ${LEGAL_CONTACT_EMAIL:-}
      LEGAL_DOCUMENT: ${LEGAL_DOCUMENT:-}
      LEGAL_VERSION: ${LEGAL_VERSION:-}
```

Depois, preencha o `.env` e execute `docker compose up -d backend`. Não é preciso reconstruir o frontend.

> Os textos são um modelo e descrevem a configuração padrão. Reveja-os antes de abrir a instância ao público, sobretudo se mudar a duração da sessão ou a retenção dos backups. O roteiro para outros projetos está em [docs/PADRAO_PRIVACIDADE.md](docs/PADRAO_PRIVACIDADE.md).

### Recuperação de senha

O link "Esqueci minha senha" envia por e-mail um endereço de uso único, válido por 60 minutos. Configure o SMTP no painel ou pelas variáveis `SMTP_*` do [.env.example](.env.example). A conexão usa STARTTLS, normalmente na porta 587.

> Preencha `PUBLIC_APP_URL` sempre que usar SMTP. Com o valor padrão, o link enviado apontaria para `https://localhost`.

Sem SMTP, o administrador define a nova senha no painel ou pelo terminal do servidor:

```bash
./scripts/reset_password.sh --email usuario@exemplo.com.br
```

O comando gera uma senha forte, mostra-a no terminal e reativa a conta, se estiver desativada.

### Verificação em duas etapas (2FA)

É opcional, e cada usuário a ativa em "Minha conta", lendo o QR Code com Google Authenticator, Authy, Bitwarden ou similar. A partir daí, o login pede também o código de 6 dígitos.

Para desativá-la, o próprio usuário informa a senha e um código válido. Se ele perder o aplicativo, um administrador remove o 2FA da conta em "Configurações", na aba Usuários, com o botão "Remover 2FA". A partir daí:

- a conta entra só com a senha, até que o 2FA seja ativado de novo em "Minha conta";
- as sessões abertas da conta e os logins à espera do código são encerrados;
- a Auditoria registra "2FA removido pelo administrador".

Confirme antes que o pedido veio mesmo do titular da conta. Não há códigos de recuperação, e o administrador não remove o próprio 2FA por esse botão. Se ele perder o aplicativo e não houver outro administrador, remova o 2FA no servidor, trocando o e-mail:

```bash
docker compose exec postgres sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "UPDATE users SET totp_enabled = false, totp_secret = NULL WHERE email = '"'"'usuario@exemplo.com.br'"'"'"'
```

## Operação

```bash
docker compose ps                               # estado dos serviços
docker compose logs -f backend frontend nginx   # logs
curl -k https://localhost/health                # verificar a API (standalone)
curl https://calc.exemplo.com.br/materiais/api/health   # verificar a API (Hub)
```

Para aplicar uma nova versão, siga a atualização da sua opção de instalação: [imagens prontas](#opção-1-docker-com-imagens-prontas-recomendado) ou [build local](#opção-2-docker-com-build-local). Atrás do proxy do Hub, use o build local e não execute o `restart nginx`.

### Limite dos logs

Por padrão, o Docker guarda os logs de cada contêiner sem limite de tamanho. Para limitar o espaço, complete o `docker-compose.override.yml` no servidor:

```yaml
services:
  backend:
    logging:
      driver: json-file
      options:
        max-size: "10m"
        max-file: "5"
```

Repita o bloco nos outros serviços que quiser limitar e recrie-os com `docker compose up -d <serviço>`. **Os logs anteriores do contêiner são apagados na recriação.**

Esse limite é só de espaço. Para guardar os logs por um prazo definido, use `driver: journald`, sem `options`, e configure `MaxRetentionSec` e `SystemMaxUse` no `systemd-journald` do servidor. O `docker compose logs` funciona nos dois casos.

### Scripts

| Script | Função |
| --- | --- |
| `./setup.sh` | Instala e sobe o sistema, compilando as imagens |
| `./setup.sh --pull` | Instala e sobe o sistema com as imagens prontas |
| `./scripts/check.sh` | Executa as [verificações do projeto](#testes); com `--fast`, não monta as imagens finais |
| `./scripts/check-e2e.sh` | Executa os [testes de interface](#testes-de-interface) em um ambiente descartável |
| `./scripts/backup-local.sh` | Faz o [backup do banco](#backup-e-restauração), com validação e retenção |
| `./scripts/restore-local.sh <arquivo>` | Confere um backup; com `--confirm <banco>`, restaura |
| `./scripts/reset_password.sh` | Gera uma nova senha para a conta administradora inicial |
| `./scripts/reset_password.sh --email <email>` | Gera uma nova senha para outra conta |
| `./scripts/reset_password.sh --email <email> --password <senha>` | Define a senha informada |
| `./scripts/reset_password.sh --ghcr` | Faz o mesmo em uma instalação com imagens prontas |

### Backup e restauração

Todos os dados ficam no PostgreSQL. Os scripts abaixo usam o banco do Compose, com o serviço `postgres` em execução. Na instalação sem Docker, use `pg_dump -Fc` e `pg_restore` diretamente.

```bash
./scripts/backup-local.sh
```

O script gera o arquivo, lê o índice e todos os dados para conferir se está íntegro, mostra o número de tabelas e só então apaga os backups antigos da pasta. Se algo falhar, nenhum backup é apagado.

| Variável | Padrão | Uso |
| --- | --- | --- |
| `BACKUP_DIR` | `~/calcmateriais-backups` | Pasta dos arquivos `calcmateriais_*.dump` |
| `BACKUP_RETENTION_DAYS` | `14` | Dias de retenção; `0` guarda todos |
| `POSTGRES_SERVICE` | `postgres` | Serviço do banco no Compose |
| `COMPOSE_FILE` | o do Compose | Use `docker-compose.ghcr.yml` na instalação com imagens prontas |

Para um backup diário, agende o script no `cron`. A cópia fica na mesma máquina: leve-a também para outro lugar.

A restauração **substitui os dados atuais do banco**. Sem `--confirm`, o script apenas valida o arquivo e mostra o que seria feito:

```bash
./scripts/restore-local.sh ~/calcmateriais-backups/ARQUIVO.dump                            # só confere
docker compose stop backend
./scripts/restore-local.sh ~/calcmateriais-backups/ARQUIVO.dump --confirm NOME_DO_BANCO   # restaura
docker compose start backend
```

O nome do banco aparece na conferência. O script recusa a restauração se o nome não bater ou se houver conexões abertas, salva antes uma cópia do estado atual em `BACKUP_DIR` e faz tudo em uma transação: se falhar, o banco fica como estava. Se o backup for de uma versão anterior do sistema, execute depois `docker compose exec backend alembic upgrade head`. Se for de uma versão com menos tabelas que o banco atual, o PostgreSQL pode recusar a restauração; nesse caso, restaure em um banco vazio.

> **Guarde a `SECRET_KEY` à parte.** O backup não inclui o `.env`. Os segredos de 2FA e a senha SMTP salvos no banco só abrem com a mesma `SECRET_KEY`: ao restaurar em outra VM, copie-a para o novo `.env` antes de iniciar o backend. Sem ela, quem usa 2FA não consegue entrar até que ele seja [removido](#verificação-em-duas-etapas-2fa), e a senha SMTP precisa ser salva de novo.

As contas voltam ao estado do backup, inclusive senhas e 2FA alterados depois dele. Guarde os backups e o `.env` em local protegido e fora do repositório: eles contêm dados de contas e configurações.

## Segurança

- Backend e frontend rodam com usuários sem privilégios.
- Somente o Nginx publica portas. PostgreSQL e Redis ficam restritos à rede do Compose.
- Trocar ou redefinir a senha encerra as outras sessões da conta. A remoção do 2FA por um administrador encerra todas.
- Senhas com bcrypt, 2FA opcional e cookie de sessão `HttpOnly`, `Secure` e `SameSite=Lax`.
- O logout invalida o token no servidor.
- Tokens de redefinição de senha de uso único, dos quais o banco guarda apenas o hash.
- Limite de requisições por IP nas rotas de autenticação e na API, aplicado pelo proxy.
- [Limite de tentativas](#limites-de-tentativas) no backend, com ou sem proxy: login, código 2FA, confirmação de senha, cadastro e recuperação de senha.
- Cada código 2FA vale para um único login, e trocar a senha cancela os links de redefinição pendentes.
- Requisições de escrita vindas de outros sites são recusadas pela verificação de `Origin`.
- Eventos de segurança, como falhas de login, bloqueios e ações administrativas, registrados no log do backend sem e-mails nem senhas: `docker compose logs backend | grep calcmateriais.audit`. Não há alerta automático.
- Os mesmos eventos, e os de obras, cômodos, elementos, compras, revisões, identidade no PDF e exportações, ficam na tabela `audit_events` por **90 dias** e aparecem na aba Auditoria. A tabela não guarda senhas, códigos nem tokens. Em caso de muitas tentativas repetidas, ela guarda as primeiras e alguns resumos; o log do backend continua completo.
- A limpeza dos eventos antigos é automática. Para executá-la na hora: `docker compose exec backend python -m app.cli purge-audit`.
- Ao atualizar uma instalação existente, execute `docker compose exec backend alembic upgrade head`: a migração `0003` cria essa tabela. Até lá, o sistema funciona, mas a aba Auditoria não abre. A migração `0004` cria as tabelas do modo loja (`purchase_plans`, `purchase_items` e `purchase_entries`), sem alterar dados existentes; até lá, só a aba Compras não abre. A migração `0005` cria a tabela `user_branding`, com a identidade e a logo de cada usuário; até lá, os PDFs saem sem marca e só a seção "Identidade no PDF" não abre. A migração `0006` acrescenta a `rooms` a coluna `extras_config`, vazia nos cômodos existentes. **Ela deve ser aplicada antes de iniciar a versão nova do backend**: sem ela, as obras, os cômodos, as listas e as compras não abrem. A versão anterior funciona com a coluna já criada, portanto voltar de versão não exige desfazer a migração. A migração `0007` cria a tabela `project_elements`, sem alterar dados existentes, e segue a mesma ordem: **backup, migração e só então a versão nova do backend**. Sem a tabela, o login e a verificação de saúde continuam respondendo, mas nenhuma obra, lista ou relatório abre. A versão anterior funciona com a tabela já criada; desfazer a `0007` apagaria os elementos cadastrados. A migração `0008` cria a tabela `project_revisions`, sem alterar dados existentes. Siga a mesma ordem; sem a tabela, só a página Revisões não abre. Com ela, um backup completo passa de 12 para 13 tabelas. A migração `0009` acrescenta a `users` as colunas `terms_accepted_at` e `terms_version`, vazias nas contas existentes, que continuam entrando. **Ela deve ser aplicada antes de iniciar a versão nova do backend**: sem as colunas, ninguém consegue entrar. A versão anterior funciona com as colunas já criadas. Não desfaça a `0009` depois de receber cadastros, porque isso apagaria a data e a versão dos aceites. A migração `0010` cria a tabela `legal_settings`, com os textos legais editados no painel, sem alterar dados existentes. Siga a mesma ordem: sem a tabela, o login funciona, mas o cadastro público e as páginas `/termos` e `/privacidade` falham. A versão anterior funciona com a tabela já criada e mostra os textos padrão. Com ela, um backup completo passa de 13 para 14 tabelas. Desfazer a `0010` apagaria os textos personalizados, mas não os aceites.
- **Antes de voltar para uma versão anterior**, confira se há obra com compras iniciadas em uma etapa que ela não conhece: "Telhado e Cobertura", "Concreto e Estrutura", "Forro e Drywall", "Impermeabilização" ou "Rodapés, Soleiras e Peitoris". Nessas obras, a aba Compras daria erro; obras, listas e relatórios continuariam abrindo. Para evitar, ainda na versão nova, exclua as compras lançadas nessas etapas, desligue o módulo nos cômodos (ou, no concreto e no telhado, anote e exclua os elementos) e clique em "Atualizar orçado". Uma versão sem os elementos deixa de mostrar o concreto na lista e não o copia ao duplicar a obra, mas mantém os dados na tabela. A versão `0ab0ac1`, que tem o concreto e não o telhado, abre a obra sem mostrar os telhados e sem incluí-los na lista, mas os mantém e os copia ao duplicar; só a aba Compras falha, e apenas com telhado no orçado. Editar um cômodo na versão anterior também apaga as configurações que ela não conhece. É o caso da parede e da distância dos vãos, usadas na prévia 2D: a versão `cd990b2` as ignora ao abrir a obra, mas **as descarta se o cômodo for editado e salvo enquanto a produção estiver revertida**. Os cálculos não mudam. O comparativo de cenários não grava nada: voltar dele para a versão `7f233ff` não exige alterar dados nem limpar etapas. Voltar das revisões para a versão `600b9c5` também não: ela ignora a tabela `project_revisions`, mantém as revisões salvas e as exclui junto com a obra. Não desfaça a migração `0008`, porque isso apagaria todas as revisões. Voltar do Lote 19 (paredes de drywall e acessórios do forro) para a versão `d8c1144` não exige alterar dados nem o banco: obras, listas, compras, revisões, PDF, CSV e Auditoria abrem. A versão antiga ignora a parede e os acessórios, e a lista sai só com o forro básico. **Esses campos se perdem se o cômodo for editado e salvo na tela enquanto a produção estiver revertida**, ou se uma revisão for restaurada nela; sem edição, voltam com a versão nova. As revisões salvas antes guardam os campos: restaurar uma delas, já na versão nova, os recupera. A aba Compras avisa que o cálculo mudou: não clique em "Atualizar orçado" nesse período, porque os itens da parede e dos acessórios sairiam do orçado. Voltar do Lote 23 (tipo e direção das portas) para a versão `d10a41c` não exige alterar dados nem o banco: a prévia 2D ignora esses campos, que **se perdem se o cômodo for editado e salvo enquanto a produção estiver revertida**. Os cálculos não mudam. Voltar do Lote 22A (remoção de 2FA pelo painel) para a versão `812c0a1` não exige alterar dados nem o banco: só o botão deixa de existir, e a Auditoria mostra o evento pelo código `2fa_disabled_by_admin`. Voltar do Lote 21 (restauração de revisão) para a versão `208bca7` não exige alterar dados nem o banco e não perde nada: as obras restauradas, as revisões criadas automaticamente e as compras abrem normalmente. Só o botão "Restaurar" deixa de existir, e a aba Auditoria mostra as restaurações pelo código `revision_restored`. Voltar do Lote 18 para a versão `f54f37c` não exige alterar dados nem o banco: as obras, as compras e as revisões abrem, mas ela ignora a tela de reforço, o inchamento da areia e a identificação da peça de concreto. A lista sai sem a tela e com a areia do traço-base, e a aba Compras avisa que o cálculo mudou se o orçado os incluir: não clique em "Atualizar orçado" nesse período. **Esses campos se perdem se o cômodo ou o elemento for editado e salvo enquanto a produção estiver revertida**; sem edição, voltam com a versão nova. Soleiras e peitoris por peça voltam a seguir a perda global. A consulta abaixo lista as etapas em uso:

  ```bash
  docker compose exec postgres sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "select stage, count(*) from purchase_items group by stage"'
  ```

- Conexões SMTP com STARTTLS validam o certificado do servidor de e-mail.
- Rotas administrativas verificadas no backend, e obras acessíveis apenas ao dono e a administradores.

### Limites de tentativas

| Contagem | Limite |
| --- | --- |
| Login, por IP e conta | 5 senhas erradas em 15 minutos |
| Login, por IP | 30 senhas erradas em 15 minutos |
| Login, por conta, somando todos os IPs | 50 senhas erradas em 15 minutos |
| Código 2FA, por conta: entrar, ativar ou desativar | 5 códigos errados em 15 minutos |
| Confirmação da senha atual, por conta | 5 senhas erradas em 15 minutos |
| Cadastro, por IP | 10 pedidos em 1 hora |
| Recuperação de senha, por IP | 10 pedidos em 1 hora |
| Recuperação de senha, por conta | 3 e-mails em 1 hora |
| Calculadora sem login, por IP | 60 cálculos em 10 minutos |

Endereços IPv6 são agrupados por `/64`, a faixa que um único cliente costuma controlar. Insistir durante o bloqueio não o prolonga.

O limite de login por conta é zerado quando a senha é redefinida pelo link ou pelo painel e não se aplica às redes em que a conta entrou nos últimos 30 dias, já com o código 2FA, se estiver ativo. Assim, errar a senha de alguém de propósito não impede essa pessoa de entrar de onde costuma acessar.

Se o Redis estiver fora do ar, login, cadastro, 2FA, troca de senha, pedido de recuperação e a calculadora sem login respondem `503`, porque os limites não poderiam ser contados. Quem já entrou continua usando o sistema.

Nunca versione `.env`, chaves privadas, certificados ou backups. Se encontrar uma vulnerabilidade, não abra uma issue pública: avise o mantenedor em particular.

## Desenvolvimento

### Testes

Antes de enviar mudanças, execute todas as verificações: testes e lint (`ruff`) do backend e build, tipos e lint do frontend. Só é preciso ter o Docker:

```bash
./scripts/check.sh          # completo, com as imagens finais
./scripts/check.sh --fast   # sem as imagens finais
```

O GitHub Actions executa a versão completa em cada pull request para a `main` e antes de publicar as imagens no GHCR. Se algo falhar, nada é publicado.

O backend tem 1032 testes automatizados com `pytest`. Eles usam SQLite em memória e não acessam o PostgreSQL. Para executar só esses testes em Docker, a partir da raiz do repositório:

```bash
docker build --target test -t calc-materiais-backend-test backend
docker run --rm -v "$(pwd)/backend:/app:ro" calc-materiais-backend-test python -m pytest -v -p no:cacheprovider
```

Refaça a imagem sempre que `backend/requirements.txt` ou `backend/requirements-dev.txt` mudar.

Para executar os testes sem Docker, com Python 3.12:

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
pytest -v
```

### Testes de interface

Os principais fluxos também são testados em um navegador (Playwright com Chromium), em 390, 768 e 1280 px de largura: são 16 cenários em 3 larguras, 48 testes no total. Só é preciso ter o Docker e, na primeira vez, acesso à internet:

```bash
./scripts/check-e2e.sh                                          # todos
./scripts/check-e2e.sh tests/admin.spec.ts --project=desktop    # um arquivo, em uma largura
```

As larguras são `celular`, `tablet` e `desktop`. Os testes cobrem:

- login, largura das telas e botão "Sair";
- obra com drywall e concreto: cadastro, lista, memória de cálculo e texto do WhatsApp;
- portas de correr, de duas folhas e direção da abertura, do formulário à prévia 2D;
- comparativo de cenários, sem alterar a obra;
- revisões, restauração, Compras e exportação em CSV e PDF;
- remoção de 2FA pelo administrador e Auditoria;
- calculadora sem login, ligada e desligada;
- privacidade, termos, rodapé e aceite no cadastro, sem requisições a outros sites;
- edição dos textos legais no painel, com HTML mostrado como texto. Como esses textos são de todo o site, esse arquivo roda depois dos outros, uma tela por vez. Para executar só ele: `./scripts/check-e2e.sh tests/termos-painel.spec.ts --project=termos-desktop --no-deps`.

O script sobe banco, Redis, backend e frontend próprios, em uma rede sem saída e sem portas publicadas, e remove os contêineres ao terminar. Ele não lê o `.env` nem usa os contêineres da instalação. As imagens montadas (`calc-materiais-backend:e2e`, `calc-materiais-frontend:e2e` e `calc-materiais-e2e`) ficam guardadas para a próxima execução ser mais rápida. Se um teste falhar, as capturas de tela, os traces e os logs ficam em `e2e/test-results/`.

Esses testes não fazem parte do `./scripts/check.sh`, com ou sem `--fast`. No GitHub, rodam só pelo disparo manual do workflow "Testes de interface (E2E)".

### Frontend

Requer Node.js 22:

```bash
cd frontend
npm ci
npm run dev
```

A interface abre em `http://localhost:3000`. As chamadas à API usam o prefixo `/api` e dependem de um proxy para o backend, função que o Nginx cumpre no Compose.

Para executar só as verificações do frontend:

```bash
npm run typecheck
npm run lint
npm run build
```

### API

A API fica em `/api/`. A documentação interativa do FastAPI, em `/api/docs`, só abre com `ENABLE_API_DOCS=true`. Atrás do proxy do Hub, os endereços recebem o prefixo: `/materiais/api/` e `/materiais/api/docs`.

## Backlog futuro

Ideias sem data prevista:

- **Drywall:** fixação das guias e do perfil de contorno, banda acústica, cantoneiras e reforços para portas e cargas.
- **Concreto:** dimensionamento de aço e armadura.
- **Telhado:** cálculo estrutural de tesouras, flecha e vento.
- **Publicação:** imagens prontas compatíveis com prefixo de URL.

Fora de escopo, no momento: link público de compartilhamento, cópia de backup fora do servidor, validação com um provedor SMTP real, confirmação do e-mail no cadastro público e emissão automática de certificados TLS.

## Contribuição

- [briefing.md](briefing.md): documentação técnica detalhada.
- [DESIGN.md](DESIGN.md): especificação visual da interface.
- [calc-materiais-mvp.md](calc-materiais-mvp.md): plano original do MVP v1.0.

## Licença

Distribuído sob a licença MIT. Consulte o arquivo [LICENSE](LICENSE).
