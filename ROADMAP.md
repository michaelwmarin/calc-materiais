# Roadmap do CalcMateriais

Evolução planejada do produto, em 5 fases e 18 itens. **Os itens 1 a 17 estão concluídos e em produção**, o que fecha as Fases 1 a 4. O item 18, da Fase 5, também está em produção, com a calculadora ligada desde 2026-12-27. Em outras instalações, ela vem desligada. A ordem das fases é a ordem sugerida de execução.

| Fase | Tema | Itens |
| --- | --- | --- |
| [1](#fase-1--ganhos-rápidos-e-base) | Ganhos rápidos e base | 1 a 4 |
| [2](#fase-2--compras-e-entrega) | Compras e entrega | 5 a 8 |
| [3](#fase-3--novos-módulos-de-cálculo) | Novos módulos de cálculo | 9 a 14 |
| [4](#fase-4--visualização-e-versões) | Visualização e versões | 15 a 17 |
| [5](#fase-5--modo-aberto) | Modo aberto | 18 |

## Fase 1 — Ganhos rápidos e base

1. ✅ **Resumo copiável para WhatsApp.** *Concluído, em produção (`0e03fa1`).* Texto curto e limpo, com material, embalagem e quantidade.
2. ✅ **Memória de cálculo expansível.** *Concluído, em produção (`0e03fa1`).* Mostra a fórmula aplicada em cada linha da lista.
3. ✅ **Templates de cômodos e duplicação de obra.** *Concluído, em produção (`51e5ed9`).* Modelos prontos, como "Banheiro padrão", "Quarto 3×3" e "Cozinha", e cópia de uma obra existente.
4. ✅ **Log de auditoria no painel do administrador.** *Concluído, em produção (`6fd1e45`).* Exibe ações relevantes, como login, tentativas bloqueadas, redefinição de senha e alterações de obra, com o IP completo e retenção de 90 dias.

## Fase 2 — Compras e entrega

5. ✅ **Otimização de embalagens em todos os módulos.** *Concluído, em produção (`954c850`).* Estende a lógica usada na tinta:
   - piso e parede em linhas separadas, em caixas fechadas, com m² por caixa e reserva técnica próprios;
   - cimento em sacos de 50 kg, argamassa colante em sacos de 20 kg e rejunte em embalagens de 5 kg e 1 kg;
   - nota com o total de cimento da obra inteira, para quem compra todas as etapas de uma vez.
6. ✅ **Lista de compras por etapa.** *Concluído, em produção (`cc01929`).* Filtro na tela, no WhatsApp, no PDF e no CSV, com o PDF em seções e a lista em cartões no celular. Alvenaria → revestimento → impermeabilização → piso → pintura, e as demais etapas futuras. A impermeabilização chega com o item 11.
7. ✅ **Modo "loja de materiais" (Orçado × Comprado).** *Concluído, em produção (`10665a8`).* Tela enxuta para celular, com checklist, quantidade e preço pagos e o desvio em relação ao cálculo.
8. ✅ **Personalização do PDF (white-label).** *Concluído, em produção (`9ce86b0`).* Logo, nome e contatos do escritório ou profissional no cabeçalho. O perfil é por usuário, e o PDF usa o do dono da obra. O rodapé `CalcMateriais` e o aviso normativo são mantidos.

## Fase 3 — Novos módulos de cálculo

### 3A — Baseados em cômodos (`rooms`)

9. ✅ **Rodapés, soleiras e peitoris.** *Concluído, em produção (`b026cc0`).* Lista opcional de portas e janelas no cômodo, que pode substituir a área de vãos informada à mão. Rodapé pelo perímetro sem as portas, com perda, comprado por metro ou em barras calculadas pelo total da obra. Soleiras por porta e peitoris por janela, em peças ou metros.
10. ✅ **Contrapiso e regularização.** *Concluído, em produção (`cfe8cd0`).* A camada de contrapiso de "Revestimento de Base" ganhou espessura média de regularização e perda própria, opcionais. Cimento e areia continuam somados aos do reboco na lista; a memória de cálculo mostra a parcela do contrapiso à parte e a água estimada, que não é item de compra. Sem os campos novos, os números são os mesmos de antes.
11. ✅ **Impermeabilização de áreas molhadas.** *Concluído, em produção (`45062ef`).* Um sistema por cômodo: argamassa polimérica, manta asfáltica com primer ou membrana acrílica, com consumos e embalagens editáveis. Calcula o piso, a subida nas paredes sem as portas e uma área extra, além da proteção mecânica opcional. Usa a coluna `rooms.extras_config`, sem migração, e a etapa fica entre Revestimento de Base e Pisos e Azulejos. A tela de reforço, opcional, veio no Lote 18. **Rollback:** uma versão anterior não abre o modo loja das obras com itens desta etapa no orçado; o que fazer antes está no `README.md`.
12. ✅ **Forro e drywall.** *Concluído, em produção, sem migração: forro (`9df4ee1`) e, no Lote 19, paredes de drywall e acessórios do forro (`8f6af53`).*
    - **Feito (forro):** estrutura F530 pela área do teto e pelo perímetro. Chapas ST, RU ou RF em dois tamanhos, tabica ou cantoneira, canaleta F530, tirante com regulador, parafuso GN25 e, opcionais, fita e massa para juntas. Consumos, perda, barras e embalagens são editáveis, e tudo é arredondado no total da obra. Usa `rooms.extras_config`, e a etapa "Forro e Drywall" fica entre Pisos e Azulejos e Rodapés.
    - **Feito (Lote 19):** paredes de drywall, com guias e montantes, e os acessórios do forro: união F530, bucha ou pino de fixação na laje, parafuso metal-metal e lã termoacústica. Detalhes na Fase 4, em "No Lote 19".
    - **Evolução futura:** fixação das guias e do perfil de contorno, banda acústica, cantoneiras e reforços para portas e cargas.
    - **Rollback:** vale o mesmo cuidado do item 11, descrito no `README.md`.

**Preparação no banco (Lote 9):** a migração `0006` cria em `rooms` uma única coluna JSON genérica, `extras_config`, vazia nos cômodos existentes. Os itens 11 (impermeabilização) e 12 (forro de drywall) já a usam, sem nova migração.

**No Lote 8B**, como preparação para os próximos módulos e sem mudar o banco:

- **Base técnica:** etapas da obra em um registro único, campos do cômodo em uma lista única, unidades no singular e no plural (já com barra, rolo e balde) e memória de cálculo que aceita metro, unidade e volume, além de itens sem cômodo. O formulário de cômodo foi dividido em componentes.
- **Tinta e selador no modo loja:** o orçado é o volume das latas e galões sugeridos, para a compra exata não aparecer como excesso.
- **Perda global:** ao iniciar as compras ou atualizar o orçado, a tela avisa que o ajuste temporário da lista não é usado.

### 3B — Elementos fora de `rooms`

13. ✅ **Telhado e cobertura.** *Concluído, em produção (`b0bd9db`), sem migração.* Área real pela inclinação (%), com beiral e 1, 2 ou 4 águas, ou área inclinada direta. Telhas cerâmicas, de fibrocimento ou metálicas e termoacústicas, com cumeeira, parafusos, ripas, caibros, terças, calhas e rufos opcionais. Usa a tabela `project_elements`, e a etapa "Telhado e Cobertura" fica entre Alvenaria e Revestimento de Base. **Rollback:** vale o mesmo cuidado do item 11, descrito no `README.md`.
14. ✅ **Concreto básico.** *Concluído, em produção (`0ab0ac1`, `0007_project_elements`).* Sapatas, blocos, pilares, vigas (baldrame, vergas e contravergas), lajes, radier, lastro e calçadas, ou o volume direto, com quantidade de peças. O concreto é virado em obra (traços `1:2:3`, `1:2,5:3,5` e `1:3:4`, ou consumos próprios) ou usinado, em passos de 0,5 m³. Não calcula aço, armadura nem formas. A etapa "Concreto e Estrutura" fica antes de Alvenaria. **Rollback:** vale o mesmo cuidado do item 11, descrito no `README.md`.

**Preparação no banco (Lote 12):** a migração `0007` cria a tabela `project_elements`, com o tipo do elemento e uma configuração em JSON. Os itens 13 (telhado) e 14 (concreto) a usam, cada um com o seu tipo.

**Fechamento da Fase 3 — backlog futuro, sem data:**

- os complementos do drywall listados como evolução futura no item 12;
- dimensionamento de aço e armadura no concreto;
- cálculo estrutural de tesouras, flecha e vento no telhado.

> O módulo de concreto calcula apenas quantidades de material. **Ele não substitui o projeto estrutural**, e esse aviso aparece no formulário, na lista, no PDF, no CSV e no WhatsApp. O telhado segue a mesma regra, com aviso próprio.

## Fase 4 — Visualização e versões

15. **Prévia esquemática 2D (SVG) por ambiente.** Planta simples, paredes, área bruta, vãos descontados e paginação reta × diagonal. *(concluído, em produção: `7f233ff`)*
16. **Comparativo de cenários.** Lado a lado: por exemplo, bloco cerâmico × bloco de concreto, ou tinta econômica × premium. A parede de drywall entra na comparação a partir do Lote 19. *(concluído, em produção: `600b9c5`)*
17. **Histórico de revisões (snapshots).** Salva versões da obra por um botão e compara, por exemplo, a revisão 1 com a 2 ou com o estado atual. *(concluído, em produção: `f54f37c`, `0008_project_revisions`)* A restauração de uma revisão, do Lote 21, também está em produção (`d8c1144`).

**Ordem de execução:**

| Lote | Conteúdo | Migração | Situação |
| --- | --- | --- | --- |
| 14 | Ajustes antes da prévia 2D, sem item novo (abaixo) | Não | Em produção (`cd990b2`, `FastAPIDeprecationWarning` zerado) |
| 15 | Item 15: prévia 2D em SVG, na tela (abaixo) | Não | Em produção (`7f233ff`) |
| 16 | Item 16: comparativo de cenários, sem salvar (abaixo) | Não | Em produção (`600b9c5`) |
| 17 | Item 17: histórico de revisões (abaixo) | `0008` | Em produção (`f54f37c`, 13 tabelas no backup) |
| 18 | Ajustes nos cálculos existentes, sem item novo (abaixo) | Não | Em produção (`208bca7`, `0008_project_revisions`, 13 tabelas no backup) |
| 21 | Restauração de uma revisão, complemento do item 17 (abaixo) | Não | Em produção (`d8c1144`, `0008_project_revisions`, 13 tabelas no backup) |
| 19 | Paredes de drywall e acessórios do forro, complemento do item 12 (abaixo) | Não | Em produção (`8f6af53`, `0008_project_revisions`, 13 tabelas no backup) |
| 20 | Item 18: calculadora rápida sem login ([Fase 5](#fase-5--modo-aberto)) | Não | Em produção (`812c0a1`, `0008_project_revisions`, 13 tabelas no backup), ligada desde 2026-12-27. O padrão do código continua desligado |
| 22A | Remoção de 2FA pelo painel e scripts de backup, sem item novo ([Operação](#operação-e-suporte)) | Não | Em produção (`d10a41c`, `0008_project_revisions`, 13 tabelas no backup, 945 testes) |
| 22B | Testes automatizados de interface, sem item novo ([Operação](#operação-e-suporte)) | Não | Na `main` (`e446709`). Não muda a aplicação, então não exige deploy |
| 22C | Imagens do GHCR para `amd64` e `arm64`, sem item novo ([Operação](#operação-e-suporte)) | Não | Concluído localmente. O build `arm64` só será validado no GitHub Actions, depois do push |
| 23 | Tipo e direção das portas na prévia 2D, complemento do item 15 ([Operação](#operação-e-suporte)) | Não | Em produção (`b9bad54`, `0008_project_revisions`, 13 tabelas no backup, 951 testes) |
| 24 | Privacidade, termos, rodapé e aceite no cadastro, sem item novo ([Operação](#operação-e-suporte)) | `0009` | Em produção (`cc62121`, publicado com o Lote 25; `0009_terms_acceptance`, 13 tabelas no backup, 966 testes) |
| 25 | Portas e janelas no relatório em PDF, complemento do item 15 ([Operação](#operação-e-suporte)) | Não | Em produção (`c349e06`, `0009_terms_acceptance`, 13 tabelas no backup, 980 testes) |
| 26 | Termos, privacidade e contato editados pelo painel, sem item novo ([Operação](#operação-e-suporte)) | `0010` | Concluído localmente (1032 testes). Falta publicar, com a migração antes do backend. O backup passará a 14 tabelas |

**No Lote 14:**

- **Falha ao salvar um cômodo:** o formulário fechava e perdia o que foi digitado. Agora continua aberto, com todos os campos e a mensagem do erro, e não envia duas vezes com um clique duplo.
- **Portas e janelas nos modelos prontos:** os cômodos e as obras-modelo já trazem a lista de vãos, com a mesma área descontada de antes. Ficam sem lista o muro, que não tem vãos, e o corredor da pintura de apartamento, cuja área não fecha com medidas usuais de porta.
- **Prefixo de URL:** um middleware próprio substitui o `root_path` do FastAPI, que passou a emitir aviso de depreciação. As rotas respondem como antes, com o prefixo removido ou mantido pelo proxy. O `--root-path` do Uvicorn não serve: responde 404 quando o proxy mantém o prefixo.

**No Lote 15:**

- **Onde aparece:** no formulário do cômodo, atualizada enquanto se digita, e no cartão do cômodo, recolhida até ser aberta. É desenhada no navegador, sem consultar o servidor. Ambientes aparecem em planta; muros, em vista frontal.
- **Posição dos vãos:** parede e distância do canto são opcionais em cada porta ou janela. Sem elas, os vãos são distribuídos automaticamente, com o aviso "Posição ilustrativa". Um cômodo sem lista mostra só a área descontada, "sem posição", com atalho para cadastrar os vãos.
- **Sem efeito nos cálculos:** a posição não altera áreas, materiais, lista, PDF, CSV nem WhatsApp.
- **Limites:** a prévia não entra no PDF, e a paginação do piso é só uma textura, sem o tamanho real da peça.

> A prévia é um desenho esquemático, sem escala. **Ela não substitui o projeto arquitetônico.**

**No Lote 16:**

- **Onde fica:** em uma página própria, aberta por "Comparar cenários", no cabeçalho da obra, ou por "Comparar", no cartão do cômodo. As quatro abas da obra continuam iguais.
- **O que compara:** dois cenários de um mesmo cômodo, com medidas que podem ser ajustadas ali. Há atalhos para blocos, pintura e paginação do piso, e um modo personalizado com todos os módulos do cômodo. Os valores dos atalhos são referências editáveis.
- **Preços:** opcionais, digitados na hora e somados só no navegador. O total considera apenas os itens com preço nos dois cenários e informa quantos são.
- **Nada é salvo:** nem cenários nem preços vão para o banco, e o Modo loja não muda.
- **Preparação para os próximos itens:** o cálculo de um cômodo sem banco serve ao item 18, e a tabela lado a lado, ao item 17.
- **Limite na época:** sem paredes de drywall, que passam a entrar na comparação no Lote 19.

**No Lote 17:**

- **Onde fica:** em uma página própria, aberta por "Revisões", no cabeçalho da obra.
- **Quando salva:** só pelo botão "Salvar revisão", com observação opcional. São até 25 por obra; no limite, é preciso excluir uma antiga, e nada é apagado sozinho.
- **O que guarda:** as medidas e configurações dos cômodos e elementos e a lista de materiais já calculada. Uma mudança futura nas fórmulas não altera as revisões antigas. Preços, compras e dados pessoais não entram.
- **O que compara:** uma revisão com outra ou com o estado atual: cômodos e elementos adicionados, removidos ou alterados, e a diferença de cada material, na mesma tabela do comparativo de cenários.
- **Duplicar obra:** a cópia começa sem revisões. Excluir a obra exclui as dela.
- **Banco:** a migração `0008` só cria a tabela `project_revisions`, e o backup passa de 12 para 13 tabelas. A versão `600b9c5` funciona com a tabela já criada e a ignora. Não é preciso desfazer a migração para voltar de versão, e desfazê-la apagaria as revisões.

**No Lote 18** (sem migração: o banco continua em `0008_project_revisions`):

- **Perda global:** não muda mais soleiras e peitoris comprados por peça, que ficam com a perda própria. Antes, 1 soleira com 10% virava 2. Os comprados por metro e os rodapés continuam seguindo o ajuste global.
- **WhatsApp:** tinta, selador e primer mostram `consumo:`, porque o número é o volume calculado, e não a soma das latas. O rejunte continua com `total:`, que é a soma dos sacos.
- **Tela de reforço:** opcional e desligada por padrão, em poliéster ou véu, dentro da etapa Impermeabilização. É uma faixa no encontro do piso com as paredes, mais uma área para ralos e cantos, com largura, rolo e perda editáveis.
- **Inchamento da areia:** percentual opcional no concreto virado em obra, de 0 a 40%, que aumenta só a areia. Com 0%, o padrão, vale o traço-base, sem correção.
- **Identificação da peça:** "Verga ou contraverga" e "Calçada ou piso externo", opcionais, nos formatos que combinam. É só um texto: não cria formato nem muda o cálculo. O aviso de que não há aço nem armadura continua em todas as saídas.
- **Rollback para `f54f37c`:** as obras abrem, mas a tela, o inchamento e a identificação são ignorados, e **se perdem se o cômodo ou o elemento for editado e salvo na versão antiga**. Detalhes no `README.md`.

**No Lote 21** (sem migração: o banco continua em `0008_project_revisions`):

- **O que faz:** o botão "Restaurar", na página Revisões, devolve à obra os cômodos e os elementos fora dos cômodos salvos naquela revisão. O que foi criado depois dela sai da obra, e o que foi excluído volta.
- **Cópia de segurança:** a obra atual é salva antes, sozinha, como uma nova revisão com a observação "Antes de restaurar Rev. X". Para desfazer, basta restaurar essa revisão. Uma obra vazia não tem o que salvar.
- **O que não muda:** Compras (orçado, preços e lançamentos), nome, tipo, endereço, observações e responsável técnico. A perda global também não, porque não é salva na obra. Se o cálculo ficar diferente do orçado, a aba Compras avisa.
- **Limite:** com 25 revisões, é preciso excluir uma antiga antes de restaurar, a não ser que a obra esteja vazia.
- **Tudo ou nada:** se algo falhar, a obra continua como estava e nenhuma revisão é criada.
- **Rollback para `208bca7`:** não há perda de dados. As obras restauradas e as revisões automáticas abrem normalmente; só o botão "Restaurar" deixa de existir.

**No Lote 19** (em produção, `8f6af53`; sem migração: tudo fica em `rooms.extras_config`, e o banco continua em `0008_project_revisions`):

- **Paredes de drywall:** módulo "Parede de Drywall" do cômodo, desligado por padrão. Mede todas as paredes do ambiente, a divisória inteira (tipo Muro) ou só um trecho informado. Calcula chapas nas duas faces, guias, montantes, parafusos, fita, massa e, opcional, lã termoacústica.
- **Padrões, todos editáveis:** montante a cada 60 cm, 1 chapa ST de 1,20 × 2,40 m por face, perfil de 48 mm, barras de 3 m e perda de 10%. Aceita espaçamento de 20 a 60 cm, 2 chapas por face e chapas RU ou RF.
- **Sem material em dobro:** se alvenaria, chapisco ou reboco cobrirem as mesmas paredes, o formulário avisa e oferece desligá-los. Nada é desligado sozinho.
- **Acessórios do forro:** união F530, parafuso metal-metal, bucha ou pino na laje e lã, um a um e desligados por padrão. Forros já salvos não mudam nenhum número.
- **Lista:** a mesma etapa "Forro e Drywall", sem etapa nova. O produto igual no forro e na parede, como o parafuso GN25, é somado e arredondado uma vez só, e a memória separa as duas parcelas.
- **Comparativo:** dois atalhos novos, "Alvenaria × drywall" e "Drywall (60 × 40 cm)".
- **Revisões:** as anteriores ao lote voltam com os campos novos desligados.
- **Referências:** tabelas de consumo Knauf W111 e W112 e cadernos SINAPI de paredes e forros em drywall. São estimativas comerciais, sem caráter de projeto executivo, estrutural ou acústico.
- **Rollback para `d8c1144`:** as obras abrem, mas a parede e os acessórios são ignorados, e **se perdem se o cômodo for editado e salvo na versão antiga**. Detalhes no `README.md`.

**Fechamento da Fase 4:** com a restauração, não resta evolução planejada para o item 17. O backlog da Fase 3 (acima) continua pendente.

## Fase 5 — Modo aberto

18. **Calculadora rápida sem login.** Um cômodo sem cadastro, para visitantes testarem antes de instalar o sistema. *(concluído, em produção: `812c0a1`, ligada desde 2026-12-27)*

**No Lote 20** (sem migração: nada é gravado, e o banco continua em `0008_project_revisions`):

- **Onde fica:** na página `/calcular`, fora da área logada. Quando ligada, a tela de login mostra o link "Testar calculadora rápida (1 cômodo)".
- **Desligada por padrão:** `PUBLIC_CALCULATOR_ENABLED=false`. Desligada, a página mostra um aviso com o link para o login, e a API responde `404`. É assim que vem em qualquer instalação nova. O passo do Compose para ligar está no `README.md`.
- **Ligada em produção desde 2026-12-27**, em três lugares: limite próprio no proxy, em `/opt/proxy`; repasse da variável ao backend, no `docker-compose.override.yml`; e `PUBLIC_CALCULATOR_ENABLED=true` no `.env`. Só o backend foi recriado, com cerca de 4 s de indisponibilidade da API.
- **Validação:** feita em IPv4 e IPv6, a partir da própria VM: cálculo, recusas, limite do proxy e demais rotas. **Falta abrir `/materiais/calcular` de fora da VM**, por exemplo pelo celular, em dados móveis.
- **O que calcula:** os mesmos módulos de um cômodo de obra, com as mesmas fórmulas: alvenaria, revestimento, pisos, pintura, rodapés, impermeabilização com tela de reforço, forro e parede de drywall. Concreto, telhado, perda global, PDF, CSV e comparativo ficam para quem tem conta.
- **Nada é salvo:** a rota não consulta nem grava no PostgreSQL, nem na auditoria. Só o contador do limite vai para o Redis.
- **Limite:** 60 cálculos a cada 10 minutos por IPv4 ou por `/64` do IPv6. Acima disso, `429` com o tempo de espera; sem o Redis, `503`. Corpo de até 64 KB. Um limite próprio no proxy é recomendado antes de ligar em um endereço público; em produção, ele é de 20 por minuto, com folga de 10.
- **Rollback:** desligar a flag ou voltar para `8f6af53`. Nos dois casos só a calculadora deixa de existir; as obras não são afetadas. Em produção, um script à parte desfaz a ativação, com o cuidado descrito no `briefing.md`.

## Operação e suporte

**No Lote 22A** (em produção, `d10a41c`; sem migração: o banco continua em `0008_project_revisions`):

- **Remover 2FA pelo painel:** em "Configurações", na aba Usuários, o administrador remove o 2FA de quem perdeu o aplicativo, sem mexer no banco. O botão só aparece para outros usuários com 2FA ativo e pede confirmação.
- **Efeito na conta:** entra só com a senha até ativar o 2FA de novo. As sessões abertas e os logins à espera do código são encerrados. A ação fica na Auditoria.
- **Próprio 2FA:** continua exigindo senha e código, em "Minha conta".
- **Scripts de backup e restauração:** `scripts/backup-local.sh` valida o arquivo e tem retenção de 14 dias, ajustável. `scripts/restore-local.sh` só restaura com o nome do banco confirmado e salva antes o estado atual. São genéricos e não substituem o backup agendado desta VM.
- **`SECRET_KEY`:** não entra no backup. Precisa ser guardada à parte para abrir os segredos de 2FA e SMTP ao restaurar em outra VM.
- **Rollback para `812c0a1`:** nada se perde. Só o botão deixa de existir, e a Auditoria mostra o evento pelo código.

**No Lote 22B** (na `main`, `e446709`; só testes: sem migração e sem mudança na aplicação):

- **O que é:** uma suíte com Playwright e Chromium, em `e2e/`, que usa o sistema como uma pessoa usaria, em 390, 768 e 1280 px. Roda com `./scripts/check-e2e.sh` e só precisa do Docker.
- **O que cobre:** login, largura das telas e botão "Sair"; obra com drywall e concreto, da tela à lista e ao WhatsApp; comparativo; revisões, restauração e Compras; CSV e PDF; remoção de 2FA e Auditoria; calculadora sem login, ligada e desligada.
- **O que reprova um teste:** além do que cada cenário confere, qualquer erro no console, exceção ou diálogo nativo do navegador que ele não tenha provocado.
- **Isolamento:** banco, Redis, backend e frontend são descartáveis, numa rede sem saída e sem portas publicadas. O `.env` e os contêineres de produção não são usados.
- **Quando roda:** à parte. Não entra no `./scripts/check.sh`, com ou sem `--fast`, nem na publicação das imagens. No GitHub, só pelo disparo manual do workflow `e2e.yml`.

**No Lote 22C** (só o workflow de publicação: sem migração e sem mudança na aplicação ou nos Dockerfiles):

- **O que muda:** cada imagem do GHCR passa a atender `linux/amd64` e `linux/arm64` com as mesmas tags de antes.
- **Como publica:** depois das verificações, cada arquitetura é construída em um runner nativo e enviada sem tag. As tags só são criadas quando os quatro builds passam; se um falhar, nenhuma das duas imagens é atualizada.
- **Pendente:** o build `arm64` ainda não rodou. A confirmação vem da primeira execução no GitHub Actions. As dependências foram conferidas e têm versão pronta para ARM, sem compilação.
- **O que não muda:** as imagens prontas continuam atendendo só na raiz do domínio, e a VM de produção segue com build local em `/materiais`.

**No Lote 23** (em produção, `b9bad54`; sem migração: o banco continua em `0008_project_revisions`):

- **Tipo de porta:** de abrir com 1 folha, de abrir com 2 folhas ou de correr.
- **Direção:** lado das dobradiças, ou para onde a porta corre, e abertura para dentro ou para fora. No muro, visto de frente, só o tipo.
- **Sem efeito nos cálculos:** só muda a prévia 2D. As portas já cadastradas continuam desenhadas como antes.
- **Letra "m":** as medidas deixam de usar a fonte monoespaçada do aparelho, que em alguns mostrava o "m" em negrito como um bloco.
- **Rollback para `d10a41c`:** as obras abrem, mas o tipo e a direção são ignorados, e se perdem se o cômodo for editado e salvo na versão antiga.

**No Lote 24** (`cc62121`, em produção desde a publicação do `c349e06`, com a migração `0009_terms_acceptance`):

- **Páginas públicas:** `/privacidade` e `/termos`, com o que o sistema guarda, por quanto tempo, os direitos do titular, os limites das estimativas e a tabela de cookies.
- **Cookies:** há um só, o da sessão, e nada vem de outros sites. Por isso, não há banner.
- **Responsável pela instância:** nome, e-mail e documento vêm de `LEGAL_*`, sem reconstruir o frontend e sem dados pessoais no repositório. Em produção, o `docker-compose.override.yml` já repassa essas variáveis ao backend.
- **Rodapé:** links legais no login, no cadastro, na calculadora, nas duas páginas e dentro do sistema.
- **Aceite:** o cadastro público exige a concordância e grava a data e a versão. Contas antigas ou criadas pelo administrador não mudam.
- **Banco:** a `0009` acrescenta a `users` duas colunas anuláveis e deve ser aplicada **antes** do backend novo: sem elas, ninguém entra.
- **Rollback para `b9bad54`:** funciona com a `0009` aplicada, sem desfazê-la. Um cadastro feito nesse período fica sem o registro do aceite.
- **Modelo para o CalcElétrica:** checklist em [docs/PADRAO_PRIVACIDADE.md](docs/PADRAO_PRIVACIDADE.md).

**No Lote 25** (em produção, `c349e06`; sem migração própria e sem mudança nos cálculos ou no CSV):

- **Seção nova no PDF:** "2. Portas e Janelas (Esquadrias)". A lista de compras passa a ser a seção 3, e as observações, a 4.
- **2.1 Detalhamento por cômodo:** tipo, abertura, quantidade, dimensões, área e posição de cada vão, com as palavras do formulário. O total é a soma da coluna "Vãos (m²)" da seção 1; uma área digitada sem lista aparece em linha própria.
- **2.2 Quadro resumo para cotação:** soma as peças de mesmo tipo e medida, primeiro as portas. O lado e o sentido da abertura ficam só no detalhamento.
- **Só o PDF muda:** voltar de versão não exige alterar dados.

**No Lote 26** (concluído localmente, com a migração `0010_legal_settings`):

- **Aba "Termos e Privacidade" em Configurações:** o administrador edita responsável, e-mail, link de contato, documento, versão e os dois textos, sem mexer no servidor. Campo vazio volta ao valor de `LEGAL_*` ou ao texto padrão.
- **Modelo open source:** um botão preenche os campos com textos neutros, para projetos sem fins comerciais. Nada é publicado até clicar em "Salvar".
- **Texto seguro:** só parágrafos, subtítulos (`## `) e listas (`- `). HTML aparece como texto, e o link de contato só aceita `http` ou `https`.
- **Fatos que o painel não apaga:** a tabela de cookies, a ausência de rastreadores e a nota sobre a calculadora ficam sempre abaixo do texto personalizado.
- **Aceite:** o cadastro grava a versão em vigor, do painel ou do ambiente. A versão tem até 32 caracteres, o tamanho da coluna `users.terms_version`.
- **Banco:** a `0010` só cria a tabela `legal_settings`, e o backup passará de 13 para 14 tabelas. Deve ser aplicada **antes** do backend novo: sem ela, o login funciona, mas o cadastro público e as páginas legais falham.
- **Rollback para `c349e06`:** funciona com a `0010` aplicada, sem desfazê-la. Nesse período, valem os textos padrão e `LEGAL_*`.

**Pendências de operação** (na VM, sem mudança na aplicação):

- [ ] **Rotação de logs dos contêineres:** em andamento.
  - **Feito em 2026-12-27:** `systemd-journald` com `MaxRetentionSec=14day`, `MaxFileSec=1day` e `SystemMaxUse=500M`, e `proxy-nginx-1` no driver `journald`. O primeiro descarte por idade é esperado por volta de 2027-01-03.
  - **Falta:** `calc-materiais`, no deploy do Lote 26 (`backend` em `journald` e `frontend` em `json-file`, 5 arquivos de 10 MB), `calc-eletrica`, `postgres` e `redis`.
  - **Prazo em `/privacidade`:** só prometer um prazo fixo depois que o `backend` do `calc-materiais` também estiver no `journald`.
- [x] **Cache de build do Docker:** limpo em 2026-12-27. `docker builder prune -f` liberou cerca de 8,7 GB. O cache caiu de 12,99 GB para 4,33 GB, em camadas compartilhadas com as imagens, e o disco, de 27 GB (14%) para 19 GB (10%). As imagens fora de uso foram preservadas.

## Diretrizes técnicas

- **Saída padronizada primeiro.** Definir nas Fases 1 e 2, antes dos módulos da Fase 3, uma estrutura única para cada item calculado: etapa, quantidade líquida, perda, embalagem otimizada e memória de cálculo. PDF, CSV, WhatsApp, checklist e comparativo usam a mesma estrutura.
- **Fase 3 em duas partes.** Os módulos da 3A usam `rooms`. Os da 3B têm elementos próprios, para não encher a tabela de cômodos de campos opcionais.
- **Logo do PDF (item 8).** Se as imagens ficarem em volume ou disco, esse volume deve entrar no backup. Alternativa a avaliar: salvar no PostgreSQL uma imagem redimensionada, com limite de tamanho.
- **Calculadora sem login (item 18).** Endpoint *stateless*, sem acesso ao banco, com limite de requisições por `/64` no IPv6. Um módulo novo de cômodo passa a valer nela sem mudança.
- **Testes.** Cada módulo novo entra com testes no `pytest`, validando casos de referência conferidos manualmente, e precisa passar pelo `./scripts/check.sh`. Mudanças em telas também devem passar pelo `./scripts/check-e2e.sh`.

## Fora de escopo (no momento)

Removidos do planejamento:

- link público de compartilhamento somente leitura;
- cópia de backup fora do servidor (off-site);
- validação com um provedor SMTP real;
- confirmação do e-mail no cadastro público;
- emissão automática de certificados TLS (Let's Encrypt).
