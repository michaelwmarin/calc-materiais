import { LegalSection } from "@/components/legal/LegalSection";

// Todos os cookies do sistema. Ao criar outro, inclua-o aqui e atualize LEGAL_VERSION em backend/app/core/config.py
const COOKIES = [
  {
    name: "calcmateriais_session",
    purpose: "Mantém você conectado depois do login. É criado só ao entrar ou se cadastrar.",
    duration: "8 horas na configuração padrão, ou até você sair",
  },
];

export function CookieTable() {
  return (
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
  );
}

/** Fatos do sistema, sempre abaixo de um texto personalizado: o painel não os altera nem os apaga. */
export function TechnicalFacts() {
  return (
    <LegalSection title="Cookies e dados técnicos do sistema">
      <p>O site usa apenas o cookie necessário para o login funcionar. Quem não entra em uma conta não recebe nenhum.</p>
      <CookieTable />
      <p>
        <strong>Não há rastreadores, anúncios nem recursos carregados de outros sites.</strong> Por isso não há aviso
        de cookies: o único usado é estritamente necessário.
      </p>
      <p>
        A calculadora rápida, em /calcular, <strong>não grava obras nem as medidas digitadas no banco de dados</strong>.
        O cálculo é feito no servidor, devolvido à tela e descartado.
      </p>
    </LegalSection>
  );
}
