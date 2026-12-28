import type { Metadata } from "next";
import { LegalContact, LegalPage, LegalSection } from "@/components/legal/LegalPage";

export const metadata: Metadata = {
  title: "Política de Privacidade | CalcMateriais",
  description: "Quais dados o CalcMateriais guarda, para quê, por quanto tempo e como pedir a exclusão.",
};

// Ao mudar este texto, atualize LEGAL_VERSION em backend/app/core/config.py
export default function PrivacidadePage() {
  return (
    <LegalPage
      document="privacy"
      title="Política de Privacidade"
      intro="Quais dados o CalcMateriais guarda, para que servem, por quanto tempo ficam guardados e como pedir acesso, correção ou exclusão."
    >
      <LegalSection title="Responsável e contato">
        <LegalContact />
        <p>
          O CalcMateriais é um programa de código aberto. Quem responde pelos dados é o responsável por este site, e
          não os autores do programa.
        </p>
      </LegalSection>

      <LegalSection title="Uso sem conta">
        <p>
          A calculadora rápida, em /calcular, <strong>não grava obras nem as medidas digitadas no banco de dados</strong>
          . O cálculo é feito no servidor, devolvido à tela e descartado.
        </p>
        <p>
          Para conter abusos, o servidor conta os cálculos de cada endereço de rede por até 10 minutos. Como em
          qualquer site, os acessos também aparecem nos registros técnicos do servidor, com IP, data, página e
          navegador. Um pedido de cálculo enviado por outro site é bloqueado, e o bloqueio fica registrado com o IP.
        </p>
      </LegalSection>

      <LegalSection title="Dados de quem tem conta">
        <ul>
          <li>
            <strong>Conta:</strong> nome, e-mail, perfil de acesso e datas de criação e alteração. No cadastro feito
            pelo próprio usuário, também a data e a versão dos termos aceitos.
          </li>
          <li>
            <strong>Senha:</strong> só o resultado de uma função irreversível (bcrypt). Ninguém consegue ler a senha,
            nem o administrador.
          </li>
          <li>
            <strong>Verificação em duas etapas:</strong> se você a ativar, a chave usada para conferir os códigos,
            guardada com criptografia.
          </li>
          <li>
            <strong>Obras:</strong> os cômodos, medidas, elementos, revisões, compras e observações que você salvar.
          </li>
          <li>
            <strong>Identidade no PDF:</strong> se você preencher, nome da empresa, telefone, e-mail, site, registro
            profissional e logo.
          </li>
          <li>
            <strong>Registros de auditoria:</strong> data, endereço IP completo e ação, como entrar, errar a senha,
            alterar uma obra ou exportar um relatório. Não incluem senhas nem códigos.
          </li>
          <li>
            <strong>Controle de tentativas:</strong> contagens temporárias por conta e por endereço IPv4 ou faixa /64
            do IPv6, para barrar tentativas de adivinhar senhas.
          </li>
        </ul>
      </LegalSection>

      <LegalSection title="Para que os dados são usados">
        <ul>
          <li>Prestar o serviço: abrir a conta, calcular, salvar as obras e gerar as listas e os relatórios.</li>
          <li>Proteger as contas e o sistema: identificar acessos indevidos, abusos e falhas.</li>
          <li>Enviar o link de redefinição de senha, quando você o pedir.</li>
          <li>Cumprir obrigações legais, quando houver.</li>
        </ul>
        <p>Os dados não são usados para publicidade nem para decisões automatizadas sobre você.</p>
      </LegalSection>

      <LegalSection title="Quem tem acesso">
        <p>
          Você vê apenas as suas obras. Os administradores deste site podem ver as contas, as obras e os registros de
          auditoria.
        </p>
        <p>
          <strong>
            Não há Google Analytics, Meta Pixel, anúncios nem compartilhamento de dados com terceiros para marketing.
          </strong>{" "}
          As páginas também não carregam fontes, imagens ou programas de outros sites.
        </p>
        <p>
          Os dados podem passar por empresas contratadas pelo responsável para manter o site no ar, como a de
          hospedagem e a que entrega os e-mails de redefinição de senha, e podem ser entregues por ordem de autoridade
          competente.
        </p>
      </LegalSection>

      <LegalSection title="Por quanto tempo ficam guardados">
        <ul>
          <li>
            <strong>Conta e obras:</strong> enquanto a conta existir. Ao excluí-la, as obras dela também são apagadas.
          </li>
          <li>
            <strong>Sessão:</strong> 8 horas na configuração padrão, ou até você sair.
          </li>
          <li>
            <strong>Link de redefinição de senha:</strong> vale por 60 minutos e uma única vez.
          </li>
          <li>
            <strong>Registros de auditoria:</strong> 90 dias, mesmo que a conta seja excluída antes.
          </li>
          <li>
            <strong>Controle de tentativas:</strong> até 1 hora. As redes de onde você entrou são lembradas por 30
            dias, para que os erros de outra pessoa não bloqueiem o seu acesso.
          </li>
          <li>
            <strong>Registros técnicos do servidor:</strong> pelo prazo definido pelo responsável por este site.
          </li>
          <li>
            <strong>Cópias de segurança:</strong> 14 dias na configuração padrão. Um dado excluído pode continuar
            nelas até que sejam apagadas.
          </li>
        </ul>
      </LegalSection>

      <LegalSection title="Seus direitos">
        <p>
          Nos termos da legislação aplicável, como a Lei Geral de Proteção de Dados (LGPD, Lei nº 13.709/2018), você
          pode pedir a confirmação do uso dos seus dados, acesso, correção, portabilidade e a exclusão da conta e dos
          dados.
        </p>
        <p>
          Faça o pedido ao responsável, pelo contato no início desta página. Ele pode pedir uma confirmação de
          identidade, e guardar o que a lei exigir. Se não ficar satisfeito com a resposta, você também pode recorrer à
          Autoridade Nacional de Proteção de Dados (ANPD).
        </p>
      </LegalSection>

      <LegalSection title="Mudanças nesta política">
        <p>
          Quando este texto mudar, a versão indicada no início da página também muda. A política vale junto com os
          Termos de Uso, que trazem a lista de cookies.
        </p>
      </LegalSection>
    </LegalPage>
  );
}
