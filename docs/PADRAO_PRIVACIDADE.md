# Padrão de transparência e privacidade

Modelo do CalcMateriais (Lote 24) para repetir em outros sistemas da suíte, a começar pelo CalcElétrica. É um ponto de partida técnico: os textos devem ser revistos por quem responde pelo site e, em uso comercial, por um advogado.

## Checklist

1. **Inspecionar antes de escrever.** Listar os cookies reais (nome, validade, `HttpOnly`, `SameSite`, `Secure`), o uso de `localStorage`, os recursos de outros sites (fontes, CDN, analytics, pixels), as tabelas com dados pessoais, os logs e os prazos de retenção. O texto só afirma o que foi conferido.
2. **Configurar pelo ambiente.** `LEGAL_OPERATOR_NAME`, `LEGAL_CONTACT_EMAIL`, `LEGAL_DOCUMENT` e `LEGAL_VERSION`, vazias por padrão (menos a versão), expostas na rota pública de configuração. Nenhum dado pessoal no Git nem na imagem, e sem reconstruir o frontend para mudar.
3. **Publicar `/privacidade`.** Dados coletados, uso sem conta, finalidades, quem tem acesso, retenção, direitos do titular e contato. Campo vazio não aparece; sem e-mail, texto neutro.
4. **Publicar `/termos`.** Regras de uso, responsabilidade pela conta, aviso técnico do sistema e tabela dos cookies. Sem cookies além dos necessários, não há banner, e a página explica o motivo.
5. **Rodapé em todas as telas.** "Privacidade", "Termos e cookies", responsável e contato. Nas telas com formulário, os links abrem em outra aba. Conferir 390, 768 e 1280 px.
6. **Registrar o aceite no cadastro público.** Caixa desmarcada por padrão, `accepted_terms: true` exigido no servidor, data em UTC e versão em colunas anuláveis e na auditoria. Contas antigas e criadas pelo administrador não são bloqueadas.
7. **Testar e publicar na ordem.** Recusa sem aceite, gravação da versão, conta antiga entrando, migração de ida e volta, versão anterior sobre o banco novo e nenhuma requisição a outros sites. No deploy: backup, migração e só então o backend novo.

## Ao mudar os textos

- Atualize a versão padrão no código (`LEGAL_VERSION`, em `backend/app/core/config.py`) no mesmo commit. A variável de ambiente só é necessária para quem usa textos próprios.
- O sistema não pede um novo aceite a quem já tem conta. Se a mudança exigir isso, avise os usuários ou implemente o pedido antes de publicar.
- Cookie novo: inclua-o na tabela de `/termos`. Se não for estritamente necessário, implemente antes o banner de consentimento, com a recusa tão fácil quanto o aceite.

## Se o projeto passar a usar IA

Acrescente à política, antes de ligar o recurso:

- qual é o fornecedor e em que país os dados são tratados;
- quais dados são enviados e o que é removido antes do envio;
- se o fornecedor guarda os dados ou os usa para treinar modelos, e por quanto tempo;
- que as respostas podem conter erros e precisam de revisão por uma pessoa;
- como usar o sistema sem o recurso ou desligá-lo.
