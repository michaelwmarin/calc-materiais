import { ClockCounterClockwise, Trash } from "@phosphor-icons/react";
import { formatDateTime, formatNumber } from "@/lib/format";
import type { Revision } from "@/types/domain";

interface RevisionListProps {
  revisions: Revision[];
  limit: number;
  onRestore: (revision: Revision) => void;
  onDelete: (revision: Revision) => void;
}

const count = (value: number, one: string, many: string) => `${value} ${value === 1 ? one : many}`;

export function RevisionList({ revisions, limit, onRestore, onDelete }: RevisionListProps) {
  return (
    <section aria-labelledby="revision-list" className="rounded-lg border border-[#E2E8F0] bg-white">
      <div className="flex items-center justify-between gap-3 border-b border-[#E2E8F0] px-4 py-2.5">
        <h2 id="revision-list" className="text-sm font-bold text-[#0F172A]">
          Revisões salvas
        </h2>
        <span data-revision-count="" className="text-xs font-mono-metric text-[#475569]">
          {revisions.length} / {limit}
        </span>
      </div>
      {revisions.length === 0 ? (
        <p className="px-4 py-8 text-center text-sm text-[#475569]">
          Esta obra ainda não tem revisões. Clique em &quot;Salvar revisão&quot; para guardar a primeira versão e, depois
          de mudar as medidas, compare as duas aqui.
        </p>
      ) : (
        <ul className="divide-y divide-[#E2E8F0]">
          {revisions.map((revision) => (
            <li key={revision.id} data-revision={revision.revision_number} className="flex items-start gap-3 px-4 py-3">
              <div className="min-w-0 flex-1 space-y-0.5">
                <div className="flex flex-wrap items-baseline gap-x-2">
                  <span className="text-sm font-semibold text-[#0F172A]">Rev. {revision.revision_number}</span>
                  <span className="text-xs text-[#475569]">{formatDateTime(revision.created_at)}</span>
                </div>
                {revision.note && <p className="break-words text-sm text-[#0F172A]">{revision.note}</p>}
                <p className="text-xs text-[#475569]">
                  {[
                    count(revision.room_count, "cômodo", "cômodos"),
                    count(revision.element_count, "elemento", "elementos"),
                    count(revision.item_count, "item", "itens"),
                    ...(revision.global_loss_pct === null
                      ? []
                      : [`perda global de ${formatNumber(revision.global_loss_pct)}%`]),
                  ].join(" · ")}
                </p>
              </div>
              <button
                type="button"
                onClick={() => onRestore(revision)}
                aria-label={`Restaurar a Rev. ${revision.revision_number}`}
                className="inline-flex shrink-0 items-center gap-1.5 rounded-md border border-[#CBD5E1] px-2.5 py-1.5 text-sm font-medium text-[#0F172A] hover:bg-[#F1F5F9] cursor-pointer"
              >
                <ClockCounterClockwise size={16} />
                Restaurar
              </button>
              <button
                type="button"
                onClick={() => onDelete(revision)}
                aria-label={`Excluir a Rev. ${revision.revision_number}`}
                title="Excluir"
                className="shrink-0 rounded-md border border-[#CBD5E1] p-2 text-[#B91C1C] hover:bg-[#FEF2F2] cursor-pointer"
              >
                <Trash size={16} />
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
