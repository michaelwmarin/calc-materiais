import type { Side } from "@/lib/pricing";
import type { PartChange } from "@/types/domain";

interface MeasureChangesProps {
  rooms: PartChange[];
  elements: PartChange[];
  labels: Record<Side, string>;
}

const STATUS: Record<PartChange["status"], { label: string; color: string }> = {
  added: { label: "Adicionado", color: "bg-[#F0FDFA] text-[#0F766E]" },
  removed: { label: "Removido", color: "bg-[#FEF2F2] text-[#B91C1C]" },
  changed: { label: "Alterado", color: "bg-[#FFF7ED] text-[#C2410C]" },
};

function Part({ part, labels }: { part: PartChange; labels: Record<Side, string> }) {
  const { label, color } = STATUS[part.status];
  return (
    <li data-part={part.status} className="space-y-2 px-4 py-3">
      <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
        <span className="min-w-0 break-words text-sm font-semibold text-[#0F172A]">{part.name}</span>
        <span className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${color}`}>{label}</span>
        <span className="text-xs text-[#475569]">
          {part.kind} · {part.measures}
        </span>
      </div>
      {part.changes.length > 0 && (
        <dl className="space-y-2">
          {part.changes.map(({ field, a, b }) => (
            <div key={field} className="sm:grid sm:grid-cols-3 sm:gap-3">
              <dt className="break-words text-xs font-medium text-[#475569]">{field}</dt>
              <dd className="grid min-w-0 grid-cols-2 gap-3 text-sm font-mono-metric sm:col-span-2">
                <span className="min-w-0 break-words text-[#475569]">
                  <span className="sr-only">{labels.a}: </span>
                  {a}
                </span>
                <span className="min-w-0 break-words font-semibold text-[#0F172A]">
                  <span className="sr-only">{labels.b}: </span>
                  {b}
                </span>
              </dd>
            </div>
          ))}
        </dl>
      )}
    </li>
  );
}

/** Cômodos e elementos que entraram, saíram ou mudaram. */
export function MeasureChanges({ rooms, elements, labels }: MeasureChangesProps) {
  const groups = [
    { title: "Cômodos", parts: rooms },
    { title: "Fora dos cômodos", parts: elements },
  ].filter(({ parts }) => parts.length > 0);
  if (groups.length === 0) {
    return <p className="text-sm text-[#475569]">Nenhuma medida ou configuração mudou.</p>;
  }
  return (
    <div className="space-y-4">
      {groups.map(({ title, parts }) => (
        <section key={title} className="rounded-lg border border-[#E2E8F0] bg-white">
          <h3 className="border-b border-[#E2E8F0] px-4 py-2.5 text-sm font-bold text-[#0F172A]">{title}</h3>
          {parts.some((part) => part.changes.length > 0) && (
            <div aria-hidden className="px-4 pt-2 text-[11px] font-semibold text-[#64748B] sm:grid sm:grid-cols-3 sm:gap-3">
              <span className="hidden sm:block">O que mudou</span>
              <div className="grid grid-cols-2 gap-3 sm:col-span-2">
                <span>{labels.a}</span>
                <span>{labels.b}</span>
              </div>
            </div>
          )}
          <ul className="divide-y divide-[#E2E8F0]">
            {parts.map((part) => (
              <Part key={part.id} part={part} labels={labels} />
            ))}
          </ul>
        </section>
      ))}
    </div>
  );
}
