import type { Metadata } from "next";
import { LegalContact, LegalPage, LegalSection } from "@/components/legal/LegalPage";

export const metadata: Metadata = {
  title: "Termos de Uso e Cookies | CalcMateriais",
  description: "Regras de uso do CalcMateriais, limites das estimativas e cookies utilizados.",
};

// Todos os cookies do sistema. Ao criar outro, inclua-o aqui e atualize LEGAL_VERSION em backend/app/core/config.py
const COOKIES = [
  {
    name: "calcmateriais_session",
    purpose: "Mantém você conectado depois do login. É criado só ao entrar ou se cadastrar.",
    duration: "8 horas na configuração padrão, ou até você sair",
  },
];

export default function TermosPage() {
  return (
    <LegalPage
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
        <table className="w-full border-collapse text-left">
          <caption className="sr-only">Cookies utilizados</caption>
          <thead className="hidden sm:table-header-group">
            <tr className="border-b border-[#CBD5E1] text-[#0F172A]">
              <th scope="col" className="py-2 pr-4 font-semibold">Nome</th>
              <th scope="col" className="py-2 pr-4 font-semibold">Finalidade</th>
              <th scope="col" className="py-2 font-semibold">Duração</th>
            </tr>
          </thead>
          <tbody>
            {COOKIES.map((cookie) => (
              <tr key={cookie.name} className="block border-y border-[#E2E8F0] py-2 align-top sm:table-row sm:border-t-0">
                <th scope="row" className="block font-semibold text-[#0F172A] [overflow-wrap:anywhere] sm:table-cell sm:whitespace-nowrap sm:py-2 sm:pr-4">
                  {cookie.name}
                </th>
                <td className="block sm:table-cell sm:py-2 sm:pr-4">{cookie.purpose}</td>
                <td className="block sm:table-cell sm:py-2">
                  <span className="font-semibold sm:hidden">Duração: </span>
                  {cookie.duration}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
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
