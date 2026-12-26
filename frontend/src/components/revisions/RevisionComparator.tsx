import { useRef, useState, type FormEvent } from "react";
import { Scales } from "@phosphor-icons/react";
import { ComparisonResult } from "@/components/compare/ComparisonResult";
import { MeasureChanges } from "@/components/revisions/MeasureChanges";
import { api, ApiError } from "@/lib/api";
import { formatNumber } from "@/lib/format";
import type { Side } from "@/lib/pricing";
import type { Revision, RevisionComparison, RevisionInfo } from "@/types/domain";

const CURRENT = "current";

const nameOf = ({ revision_number }: RevisionInfo) =>
  revision_number === null ? "Estado atual" : `Rev. ${revision_number}`;

const lossOf = ({ global_loss_pct }: RevisionInfo) =>
  global_loss_pct === null ? "a perda de cada cômodo" : `perda global de ${formatNumber(global_loss_pct)}%`;

function LossNote({ a, b }: { a: RevisionInfo; b: RevisionInfo }) {
  if (a.global_loss_pct === b.global_loss_pct) {
    return a.global_loss_pct === null ? null : (
      <p className="text-xs text-[#475569]">Os dois lados usam {lossOf(a)}.</p>
    );
  }
  return (
    <p className="rounded-md border border-[#FDE68A] bg-[#FFFBEB] px-3 py-2 text-xs text-[#92400E]">
      As perdas são diferentes: {nameOf(a)} usa {lossOf(a)}, e {nameOf(b)}, {lossOf(b)}. Parte da diferença vem daí.
    </p>
  );
}

interface RevisionComparatorProps {
  projectId: string;
  /** Pelo menos uma, da mais nova para a mais antiga. */
  revisions: Revision[];
}

export function RevisionComparator({ projectId, revisions }: RevisionComparatorProps) {
  const [choice, setChoice] = useState({ a: "", b: CURRENT });
  const [result, setResult] = useState<RevisionComparison | null>(null);
  const [comparing, setComparing] = useState(false);
  const sending = useRef(false);
  const [error, setError] = useState<string | null>(null);

  // Uma revisão escolhida pode ter sido excluída depois
  const exists = (id: string) => revisions.some((revision) => revision.id === id);
  const a = exists(choice.a) ? choice.a : revisions[0].id;
  const b = exists(choice.b) && choice.b !== a ? choice.b : CURRENT;
  const outdated = result !== null && (result.a.id !== a || (result.b.id ?? CURRENT) !== b);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    if (sending.current) return;
    sending.current = true;
    setComparing(true);
    setError(null);
    try {
      setResult(await api.compareRevision(projectId, a, b));
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.status === 429
            ? "Muitas comparações em pouco tempo. Aguarde um minuto e tente de novo."
            : err.message
          : "Não foi possível comparar. Verifique a conexão e tente de novo.",
      );
    } finally {
      sending.current = false;
      setComparing(false);
    }
  }

  const describe = (revision: Revision) => `${nameOf(revision)}${revision.note ? `: ${revision.note}` : ""}`;
  const labels: Record<Side, string> | null = result && { a: `A: ${nameOf(result.a)}`, b: `B: ${nameOf(result.b)}` };
  const selectClass = "w-full min-w-0 rounded-md border border-[#CBD5E1] bg-white px-3 py-2 text-sm";

  return (
    <section aria-labelledby="revision-compare" className="space-y-4">
      <form onSubmit={handleSubmit} className="space-y-4 rounded-lg border border-[#E2E8F0] bg-white p-4 sm:p-5">
        <h2 id="revision-compare" className="text-base font-bold text-[#0F172A]">
          Comparar
        </h2>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <div className="min-w-0 space-y-1.5">
            <label htmlFor="revision-a" className="block text-sm font-semibold text-[#0F172A]">
              Base (A)
            </label>
            <select
              id="revision-a"
              value={a}
              onChange={(e) => setChoice({ a: e.target.value, b })}
              className={selectClass}
            >
              {revisions.map((revision) => (
                <option key={revision.id} value={revision.id}>
                  {describe(revision)}
                </option>
              ))}
            </select>
          </div>
          <div className="min-w-0 space-y-1.5">
            <label htmlFor="revision-b" className="block text-sm font-semibold text-[#0F172A]">
              Comparar com (B)
            </label>
            <select
              id="revision-b"
              value={b}
              onChange={(e) => setChoice({ a, b: e.target.value })}
              className={selectClass}
            >
              <option value={CURRENT}>Estado atual da obra</option>
              {revisions
                .filter((revision) => revision.id !== a)
                .map((revision) => (
                  <option key={revision.id} value={revision.id}>
                    {describe(revision)}
                  </option>
                ))}
            </select>
          </div>
        </div>
        {error && (
          <p role="alert" className="rounded-md border border-[#FECACA] bg-[#FEF2F2] px-4 py-3 text-sm text-[#B91C1C]">
            {error}
          </p>
        )}
        <button
          type="submit"
          disabled={comparing}
          className="inline-flex w-full items-center justify-center gap-2 rounded-md bg-[#C2410C] px-5 py-2 text-sm font-semibold text-white hover:bg-[#9A3412] disabled:opacity-60 cursor-pointer sm:w-auto"
        >
          <Scales size={18} />
          {comparing ? "Comparando..." : "Comparar"}
        </button>
      </form>

      {result && labels && (
        <div aria-label="Resultado da comparação" role="region" className="space-y-6">
          {outdated && (
            <p className="rounded-md border border-[#FDE68A] bg-[#FFFBEB] px-4 py-3 text-sm text-[#92400E]">
              Este resultado é de {nameOf(result.a)} × {nameOf(result.b)}. Clique em Comparar para atualizar.
            </p>
          )}
          <div className="space-y-3">
            <h2 className="text-base font-bold text-[#0F172A]">Mudanças nas medidas</h2>
            <MeasureChanges rooms={result.rooms} elements={result.elements} labels={labels} />
          </div>
          <div className="space-y-3">
            <h2 className="text-base font-bold text-[#0F172A]">Mudanças nos materiais</h2>
            <LossNote a={result.a} b={result.b} />
            <ComparisonResult
              result={result.materials}
              labels={labels}
              startWithChanges
              emptyText="Nenhum dos dois lados tem materiais calculados."
              equalText="Os materiais e as quantidades são os mesmos dos dois lados."
            />
          </div>
        </div>
      )}
    </section>
  );
}
