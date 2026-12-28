import type { Metadata } from "next";
import { CookieTable } from "@/components/legal/TechnicalFacts";
import { LegalContact, LegalPage, LegalSection } from "@/components/legal/LegalPage";

export const metadata: Metadata = {
  title: "Termos de Uso e Cookies | CalcMateriais",
  description: "Regras de uso do CalcMateriais, limites das estimativas e cookies utilizados.",
};

// Ao mudar este texto, atualize LEGAL_VERSION em backend/app/core/config.py
export default function TermosPage() {
  return (
    <LegalPage
      document="terms"
      title="Termos de Uso e Cookies"
      intro="As regras para usar o CalcMateriais, os limites das estimativas e os cookies que o site utiliza."
    >
      <section className="space-y-2 rounded-md border border-[#FDBA74] bg-[#FFF7ED] p-4 text-sm leading-relaxed text-[#9A3412]">
        <h2 className="font-semibold">As quantidades são estimativas</h2>
        <p>
          O CalcMateriais ajuda a planejar compras. Os resultados{" "}
          <strong>não substituem o projeto executivo nem a avaliação de um profissional habilitado</strong>, e não
          servem para dimensionar estruturas. Antes de comprar ou executar, confira as medidas, as especificações dos
          fabricantes e as condições da obra.
        </p>
      </section>

      <LegalSection title="Uso do sistema">
        <ul>
          <li>Use o sistema para fins lícitos e só com dados que você pode informar.</li>
          <li>Não tente acessar contas ou obras de outras pessoas, contornar limites nem prejudicar o serviço.</li>
          <li>
            As obras e os textos que você cadastra continuam sendo seus. Eles são usados apenas para o sistema
            funcionar, como explica a Política de Privacidade.
          </li>
        </ul>
      </LegalSection>

      <LegalSection title="Sua conta">
        <ul>
          <li>Informe dados verdadeiros e mantenha o e-mail atualizado.</li>
          <li>Você responde pelo uso da sua conta. Não compartilhe a senha e, se possível, ative a verificação em duas etapas.</li>
          <li>Se suspeitar de acesso indevido, troque a senha e avise o responsável por este site.</li>
          <li>O responsável pode desativar contas que descumpram estes termos ou ponham o serviço em risco.</li>
        </ul>
      </LegalSection>

      <LegalSection title="Disponibilidade e responsabilidade">
        <p>
          O serviço pode passar por manutenção, mudar ou ficar fora do ar. Guarde uma cópia em PDF ou CSV das listas
          importantes para você.
        </p>
        <p>
          A decisão de comprar ou executar com base nas estimativas é de quem as usa. Nada nestes termos afasta
          direitos garantidos por lei, como os do consumidor.
        </p>
      </LegalSection>

      <LegalSection title="Cookies">
        <p>O site usa apenas o cookie necessário para o login funcionar. Quem não entra em uma conta não recebe nenhum.</p>
        <CookieTable />
        <p>
          <strong>Por que não há aviso de cookies?</strong> Porque o site só usa cookies estritamente necessários, sem
          rastreamento nem marketing. Se cookies não essenciais passarem a ser usados, um aviso pedirá o seu
          consentimento antes.
        </p>
      </LegalSection>

      <LegalSection title="Mudanças e contato">
        <p>
          Quando estes termos mudarem, a versão indicada no início da página também muda. Quem se cadastra pelo site
          tem a data e a versão do aceite registradas.
        </p>
        <LegalContact />
      </LegalSection>
    </LegalPage>
  );
}
