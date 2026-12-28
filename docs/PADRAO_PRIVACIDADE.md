# Padrão de transparência e privacidade

Modelo do CalcMateriais (Lotes 24 e 26) para repetir em outros sistemas da suíte, a começar pelo CalcElétrica. É um ponto de partida técnico: os textos devem ser revistos por quem responde pelo site e, em uso comercial, por um advogado.

## Checklist

1. **Inspecionar antes de escrever.** Listar os cookies reais (nome, validade, `HttpOnly`, `SameSite`, `Secure`), o uso de `localStorage`, os recursos de outros sites (fontes, CDN, analytics, pixels), as tabelas com dados pessoais, os logs e os prazos de retenção. O texto só afirma o que foi conferido.
2. **Configurar pelo ambiente.** `LEGAL_OPERATOR_NAME`, `LEGAL_CONTACT_EMAIL`, `LEGAL_DOCUMENT` e `LEGAL_VERSION`, vazias por padrão (menos a versão), expostas na rota pública de configuração. Nenhum dado pessoal no Git nem na imagem, e sem reconstruir o frontend para mudar.
3. **Publicar `/privacidade`.** Dados coletados, uso sem conta, finalidades, quem tem acesso, retenção, direitos do titular e contato. Campo vazio não aparece; sem e-mail, texto neutro.
4. **Publicar `/termos`.** Regras de uso, responsabilidade pela conta, aviso técnico do sistema e tabela dos cookies. Sem cookies além dos necessários, não há banner, e a página explica o motivo.
5. **Rodapé em todas as telas.** "Privacidade", "Termos e cookies", responsável e contato. Nas telas com formulário, os links abrem em outra aba. Conferir 390, 768 e 1280 px.
6. **Registrar o aceite no cadastro público.** Caixa desmarcada por padrão, `accepted_terms: true` exigido no servidor, data em UTC e versão em colunas anuláveis e na auditoria. Contas antigas e criadas pelo administrador não são bloqueadas.
7. **Testar e publicar na ordem.** Recusa sem aceite, gravação da versão, conta antiga entrando, migração de ida e volta, versão anterior sobre o banco novo e nenhuma requisição a outros sites. No deploy: backup, migração e só então o backend novo.

## Editor no painel do administrador

Permite trocar os textos e o contato sem acesso ao servidor. Para repetir em outro sistema, troque só os fatos técnicos, o nome do cookie e o modelo.

### Banco

Tabela `legal_settings`, com uma única linha (`id = 1`, garantido por `CHECK`) criada no primeiro salvamento. Todas as outras colunas aceitam nulo, que significa "sem personalização":

| Coluna | Tipo | Regra na API |
| --- | --- | --- |
| `operator_name` | texto, 160 | Uma linha |
| `contact_email` | texto, 254 | Endereço simples, sem espaços nem `?` ou `&`, que alterariam o `mailto:` |
| `contact_url` | texto, 500 | Só `http://` ou `https://`, sem usuário e senha no endereço |
| `document` | texto, 40 | Uma linha |
| `version` | texto, 40 | Até o tamanho da coluna que guarda o aceite em `users` (aqui, 32). Um limite maior faria o cadastro falhar |
| `terms_body`, `privacy_body` | texto longo | Até 20.000 caracteres, com quebras de linha e tabulação |
| `updated_at`, `updated_by_user_id` | data em UTC e FK `SET NULL` | Preenchidas pelo servidor |

A migração só cria a tabela. Os aceites em `users` não mudam em nenhum dos sentidos.

**Valor em vigor, campo a campo:** o do banco, se não estiver vazio; senão, o de `LEGAL_*`. Sem texto no banco, a página mostra o texto padrão. O link de contato só existe no painel.

### Rotas

| Rota | Acesso | Comportamento |
| --- | --- | --- |
| `GET /api/auth/config` | Pública | Metadados em vigor, sem os textos, porque todas as telas a consultam. Se o banco falhar, usa `LEGAL_*` |
| `GET /api/legal` | Pública | Metadados, `terms_body`, `privacy_body` (`null` = padrão), `has_custom_terms` e `has_custom_privacy`, em uma só leitura |
| `GET /api/settings/legal` | Administrador | `saved`, `defaults`, `effective`, `updated_at` e `open_source_preset` |
| `PUT /api/settings/legal` | Administrador, mesma origem | Substitui todos os campos. Campo desconhecido, caractere de controle, tamanho ou formato inválido: `422`, com mensagem em português |

- O cadastro público grava a **versão em vigor**, lida no servidor.
- A auditoria registra `legal_settings_updated` com os nomes dos campos alterados e a versão. Nunca o conteúdo.

### Exibição sem HTML

O texto é guardado como foi digitado e convertido em elementos do React, sem `dangerouslySetInnerHTML` e sem biblioteca de Markdown. Linha em branco separa parágrafos, `## ` cria um subtítulo e `- ` cria um item de lista. O resto, inclusive `<script>`, aparece como texto. A tela confere de novo se o link começa com `http://` ou `https://` antes de criá-lo, com `rel="noopener noreferrer"`.

**Abaixo do texto personalizado ficam sempre** o responsável, a tabela real de cookies e os fatos técnicos, que são do código e não do painel. Enquanto o texto carrega, a página não mostra o padrão, que pode não ser o que vale; se o servidor não responder, mostra o padrão com um aviso.

### Tela

- Aviso de que os campos são públicos e de que HTML não é executado.
- O valor de `LEGAL_*` aparece como dica sob o campo vazio, sem ser copiado para ele.
- "Carregar modelo open source" preenche os campos e não salva. Pede confirmação se houver alterações não salvas.
- "Limpar personalização" pede confirmação e publica na hora.
- "Salvar" ignora o segundo clique e mantém os campos quando há erro.
- Aviso quando o texto muda e a versão não.

### Modelo open source

A cópia usada pelo sistema fica em `backend/app/services/legal_preset.py`. Ao levar para outro projeto, troque o nome e confira cada afirmação: dados guardados, prazos e licença precisam ser verdadeiros lá. Não inclua nomes, e-mails nem documentos reais no código.

**Nome do responsável:** `CalcMateriais (projeto open source — uso sem fins comerciais)`. **Documento:** vazio.

**Termos de Uso:**

```text
Este site oferece o CalcMateriais, um programa de código aberto para estimar materiais de construção. O uso é gratuito e sem fins comerciais. Ao criar uma conta, você concorda com estes termos.

## As quantidades são estimativas

Os resultados ajudam a planejar compras. Eles não substituem o projeto executivo nem a avaliação de um profissional habilitado, e não servem para dimensionar estruturas. Antes de comprar ou executar, confira as medidas, as especificações dos fabricantes e as condições da obra.

## Uso do sistema

- Use o sistema para fins lícitos e só com dados que você pode informar.
- Não tente acessar contas ou obras de outras pessoas, contornar limites nem prejudicar o serviço.
- As obras e os textos que você cadastra continuam sendo seus.

## Sua conta

- Informe dados verdadeiros e mantenha o e-mail atualizado.
- Não compartilhe a senha e, se possível, ative a verificação em duas etapas.
- Se suspeitar de acesso indevido, troque a senha e avise o responsável por este site.
- Contas que descumpram estes termos ou ponham o serviço em risco podem ser desativadas.

## Código aberto

O programa é distribuído sob a licença MIT, sem garantias, nos termos da própria licença. Ela trata do código: os dados e as contas deste site são de responsabilidade de quem o mantém, e não dos autores do programa.

## Disponibilidade e responsabilidade

O serviço é mantido de forma voluntária e pode mudar, passar por manutenção ou sair do ar. Guarde uma cópia em PDF ou CSV das listas importantes para você.

A decisão de comprar ou executar com base nas estimativas é de quem as usa. Nada nestes termos afasta direitos garantidos por lei.

## Mudanças

Quando estes termos mudarem, a versão indicada no início da página também muda. Quem se cadastra pelo site tem a data e a versão do aceite registradas.
```

**Política de Privacidade:**

```text
Este site usa o CalcMateriais, um programa de código aberto, sem fins comerciais. Esta política explica quais dados ficam guardados e para quê.

Quem responde pelos dados é o responsável por este site, e não os autores do programa.

## Dados guardados

- Conta: nome, e-mail, perfil de acesso e datas de criação e alteração. No cadastro pelo site, também a data e a versão dos termos aceitos.
- Senha: só o resultado de uma função irreversível. Ninguém consegue ler a senha, nem o administrador.
- Verificação em duas etapas, se você a ativar: a chave que confere os códigos, guardada com criptografia.
- Obras: cômodos, medidas, elementos, revisões, compras e observações que você salvar.
- Identidade no PDF, se você preencher: nome, contatos, registro profissional e logo.
- Segurança: registros de auditoria com data, endereço IP e ação, e contagens temporárias de tentativas de acesso.

## Para que são usados

- Prestar o serviço: abrir a conta, calcular, salvar as obras e gerar listas e relatórios.
- Proteger as contas e o sistema contra acessos indevidos, abusos e falhas.
- Enviar o link de redefinição de senha, quando você o pedir.

Os dados não são vendidos nem usados para publicidade.

## Quem tem acesso

Você vê apenas as suas obras. Os administradores deste site podem ver as contas, as obras e os registros de auditoria. Os dados podem passar pelas empresas que mantêm o site no ar, como a de hospedagem e a de envio de e-mails, e podem ser entregues por ordem de autoridade competente.

## Por quanto tempo

- Conta e obras: enquanto a conta existir. Ao excluí-la, as obras dela também são apagadas.
- Registros de auditoria: 90 dias, mesmo que a conta seja excluída antes.
- Cópias de segurança e registros técnicos do servidor: pelo prazo definido pelo responsável por este site. Um dado excluído pode continuar nas cópias até que sejam apagadas.

## Seus direitos

Nos termos da Lei Geral de Proteção de Dados (LGPD, Lei nº 13.709/2018), você pode pedir a confirmação do uso dos seus dados, acesso, correção, portabilidade e a exclusão da conta e dos dados. Faça o pedido ao responsável, pelo contato indicado nesta página. Você também pode recorrer à Autoridade Nacional de Proteção de Dados (ANPD).

## Mudanças

Quando este texto mudar, a versão indicada no início da página também muda.
```

## Ao mudar os textos

- Pelo painel, atualize também a versão. Os cadastros seguintes passam a registrá-la.

- No texto padrão, atualize a versão no código (`LEGAL_VERSION`, em `backend/app/core/config.py`) no mesmo commit. Se mudar um dado guardado ou um prazo, revise também o modelo open source.
- O sistema não pede um novo aceite a quem já tem conta. Se a mudança exigir isso, avise os usuários ou implemente o pedido antes de publicar.
- Cookie novo: inclua-o na tabela de `/termos`. Se não for estritamente necessário, implemente antes o banner de consentimento, com a recusa tão fácil quanto o aceite.

## Se o projeto passar a usar IA

Acrescente à política, antes de ligar o recurso:

- qual é o fornecedor e em que país os dados são tratados;
- quais dados são enviados e o que é removido antes do envio;
- se o fornecedor guarda os dados ou os usa para treinar modelos, e por quanto tempo;
- que as respostas podem conter erros e precisam de revisão por uma pessoa;
- como usar o sistema sem o recurso ou desligá-lo.
