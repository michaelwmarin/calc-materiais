"use client";

import { useCallback, useEffect, useState } from "react";
import { Storefront, WarningCircle } from "@phosphor-icons/react";
import { useConfirm } from "@/components/ConfirmProvider";
import { Deviation, PurchaseCard } from "@/components/PurchaseCard";
import { PlannedPriceModal, PurchaseFormModal } from "@/components/PurchaseFormModal";
import { FilterChips, StageFilter } from "@/components/StageFilter";
import { api, ApiError } from "@/lib/api";
import { formatDate, formatDay, formatMoney, formatQuantity } from "@/lib/format";
import type {
  BudgetChange,
  ConstructionStage,
  PurchaseEntry,
  PurchaseItem,
  PurchaseSummary,
  PurchaseTotals,
} from "@/types/domain";

interface PurchasePanelProps {
  projectId: string;
  refreshKey: number;
  /** Ajuste global da lista que difere da perda salva nos cômodos; null quando não há. */
  ignoredLossPct: number | null;
}

type Situation = "pending" | "done";

type OpenForm =
  | { kind: "buy" | "remaining" | "price"; item: PurchaseItem }
  | { kind: "edit"; item: PurchaseItem; entry: PurchaseEntry };

function describeChange({ budgeted, current, unit }: BudgetChange): string {
  if (budgeted === null) return `entrou no cálculo: ${formatQuantity(current ?? "0")} ${unit}`;
  if (current === null) return `saiu do cálculo (orçado: ${formatQuantity(budgeted)} ${unit})`;
  return `${formatQuantity(budgeted)} → ${formatQuantity(current)} ${unit}`;
}

function SummaryBar({ totals }: { totals: PurchaseTotals }) {
  const { item_count: count, done_count: done } = totals;
  const progress = count > 0 ? (done / count) * 100 : 0;
  return (
    <section
      aria-label="Resumo das compras"
      className="sticky top-16 z-20 space-y-2 rounded-b-lg border border-t-0 border-[#E2E8F0] bg-white p-3 shadow-sm sm:p-4"
    >
      <div className="flex items-baseline justify-between gap-3 text-sm">
        <span className="font-semibold text-[#0F172A]">
          {done} de {count} {count === 1 ? "item concluído" : "itens concluídos"}
        </span>
        {totals.over_count > 0 && (
          <span className="text-xs font-semibold text-[#B91C1C]">{totals.over_count} com excesso</span>
        )}
      </div>
      <div
        role="progressbar"
        aria-label="Itens concluídos"
        aria-valuemin={0}
        aria-valuemax={count}
        aria-valuenow={done}
        className="h-2 overflow-hidden rounded-full bg-[#E2E8F0]"
      >
        <div className="h-full rounded-full bg-[#0F766E]" style={{ width: `${progress}%` }} />
      </div>
      <dl className="grid grid-cols-3 gap-2 text-xs sm:text-sm">
        <div className="min-w-0">
          <dt className="text-[#64748B]">Gasto</dt>
          <dd className="break-words font-bold text-[#0F172A]">{formatMoney(totals.spent)}</dd>
        </div>
        <div className="min-w-0">
          <dt className="text-[#64748B]">Previsto</dt>
          <dd className="break-words font-bold text-[#0F172A]">
            {totals.planned_total === null ? "—" : formatMoney(totals.planned_total)}
          </dd>
        </div>
        <div className="min-w-0">
          <dt className="text-[#64748B]">Desvio até agora</dt>
          <dd className="break-words font-bold">
            <Deviation value={totals.value_deviation} />
          </dd>
        </div>
      </dl>
    </section>
  );
}

export function PurchasePanel({ projectId, refreshKey, ignoredLossPct }: PurchasePanelProps) {
  const askConfirmation = useConfirm();
  const [data, setData] = useState<PurchaseSummary | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [starting, setStarting] = useState(false);
  const [stage, setStage] = useState<ConstructionStage | null>(null);
  const [situation, setSituation] = useState<Situation | null>(null);
  const [form, setForm] = useState<OpenForm | null>(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      setData(await api.getPurchases(projectId));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Erro ao carregar as compras.");
    }
  }, [projectId]);

  useEffect(() => {
    void load();
  }, [load, refreshKey]);

  const lossWarning =
    ignoredLossPct === null
      ? null
      : `A lista está com um ajuste temporário de ${ignoredLossPct}% de perda. Ele não vale aqui: o orçado usa a perda salva em cada cômodo. Para comprar com outra perda, edite os cômodos antes.`;

  const closeForm = useCallback(() => setForm(null), []);

  async function start() {
    setStarting(true);
    setError(null);
    try {
      setData(await api.startPurchases(projectId));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Não foi possível iniciar as compras.");
    } finally {
      setStarting(false);
    }
  }

  function confirmRefresh() {
    askConfirmation({
      title: "Atualizar orçado",
      warning: lossWarning ?? undefined,
      message:
        "O orçado passa a seguir o cálculo atual da obra. As compras lançadas são mantidas, com os preços previstos dos materiais que continuam. Materiais que saíram do cálculo e não têm compras somem da lista.",
      confirmLabel: "Atualizar orçado",
      busyLabel: "Atualizando...",
      onConfirm: async () => setData(await api.refreshBudget(projectId)),
    });
  }

  function confirmDelete(item: PurchaseItem, entry: PurchaseEntry) {
    askConfirmation({
      title: "Excluir compra",
      message: `Excluir a compra de ${formatQuantity(entry.quantity)} ${item.unit} de "${item.material}", feita em ${formatDay(entry.purchased_on)}? Esta ação não pode ser desfeita.`,
      confirmLabel: "Excluir",
      busyLabel: "Excluindo...",
      destructive: true,
      onConfirm: async () => setData(await api.deletePurchase(projectId, entry.id)),
    });
  }

  const alert = error && (
    <div
      role="alert"
      className="flex flex-wrap items-center justify-between gap-3 rounded-md border border-[#FECACA] bg-[#FEF2F2] px-4 py-3 text-sm text-[#B91C1C]"
    >
      {error}
      <button type="button" onClick={() => void load()} className="font-semibold underline cursor-pointer">
        Recarregar
      </button>
    </div>
  );

  if (!data) {
    return (
      alert || (
        <div className="space-y-3 rounded-lg border border-[#E2E8F0] bg-white p-6">
          <div className="h-5 w-48 animate-pulse rounded bg-[#E2E8F0]" />
          <div className="h-10 w-full animate-pulse rounded bg-[#F1F5F9]" />
        </div>
      )
    );
  }

  if (!data.started_at || !data.totals) {
    return (
      <div className="space-y-4">
        {alert}
        <div className="space-y-4 rounded-lg border border-dashed border-[#CBD5E1] bg-white p-6 text-center sm:p-10">
          <Storefront size={32} className="mx-auto text-[#C2410C]" />
          <p className="mx-auto max-w-lg text-sm text-[#475569]">
            Ao iniciar as compras, a lista de materiais atual vira o orçado da obra, com a perda de cada
            cômodo. Depois, lance o que comprou e compare quantidades e valores, mesmo que o cálculo mude.
          </p>
          {lossWarning && (
            <div
              role="note"
              className="mx-auto flex max-w-lg gap-2 rounded-md border border-[#FDE68A] bg-[#FFFBEB] p-3 text-left text-sm text-[#92400E]"
            >
              <WarningCircle size={18} className="mt-0.5 shrink-0" />
              <p className="min-w-0">{lossWarning}</p>
            </div>
          )}
          <button
            type="button"
            onClick={() => void start()}
            disabled={starting}
            className="min-h-11 rounded-md bg-[#C2410C] px-5 text-sm font-semibold text-white hover:bg-[#9A3412] disabled:opacity-60 cursor-pointer"
          >
            {starting ? "Iniciando..." : "Iniciar compras"}
          </button>
        </div>
      </div>
    );
  }

  const activeStage = data.stages.some((s) => s.stage === stage) ? stage : null;
  const inStage = data.items.filter((item) => !activeStage || item.stage === activeStage);
  const visible = inStage.filter((item) => situation === null || item.done === (situation === "done"));
  const doneInStage = inStage.filter((item) => item.done).length;
  const stageTotals = data.stages.find((s) => s.stage === activeStage);

  return (
    // -mt-6: o resumo encosta nas abas e continua visível ao rolar
    <div className="-mt-6 space-y-5">
      <SummaryBar totals={stageTotals ?? data.totals} />
      {alert}

      {data.diverged && (
        <div className="flex flex-col gap-3 rounded-lg border border-[#FDE68A] bg-[#FFFBEB] p-3 text-sm text-[#92400E] sm:flex-row sm:items-start sm:justify-between">
          <div className="flex min-w-0 gap-2">
            <WarningCircle size={18} className="mt-0.5 shrink-0" />
            <details className="min-w-0">
              <summary className="cursor-pointer">
                O cálculo atual mudou em{" "}
                {data.changes.length === 1 ? "1 material" : `${data.changes.length} materiais`} desde o
                orçado de {formatDate(data.budgeted_at ?? data.started_at)}.
              </summary>
              <ul className="mt-2 space-y-1 text-xs">
                {data.changes.map((change) => (
                  <li key={change.item_key} className="break-words">
                    <strong>{change.material}</strong>: {describeChange(change)}
                  </li>
                ))}
              </ul>
            </details>
          </div>
          <button
            type="button"
            onClick={confirmRefresh}
            className="min-h-10 shrink-0 rounded-md border border-[#D97706] bg-white px-3 text-sm font-semibold hover:bg-[#FEF3C7] cursor-pointer"
          >
            Atualizar orçado
          </button>
        </div>
      )}

      {data.stages.length > 1 && (
        <StageFilter stages={data.stages} value={activeStage} onChange={setStage} />
      )}
      <FilterChips<Situation>
        title="Situação:"
        groupLabel="Filtrar por situação da compra"
        options={[
          { value: null, label: "Todos", count: inStage.length },
          { value: "pending", label: "Pendentes", count: inStage.length - doneInStage },
          { value: "done", label: "Comprados", count: doneInStage },
        ]}
        value={situation}
        onChange={setSituation}
      />

      {visible.length === 0 ? (
        <div className="rounded-lg border border-dashed border-[#CBD5E1] bg-white p-8 text-center text-sm text-[#475569]">
          {situation === "pending" ? "Nada pendente por aqui." : "Nenhum material neste filtro."}
        </div>
      ) : (
        <ul className="grid grid-cols-1 items-start gap-3 md:grid-cols-2 xl:grid-cols-3">
          {visible.map((item) => (
            <PurchaseCard
              key={item.item_key}
              item={item}
              showStage={!activeStage}
              onBuy={() => setForm({ kind: "buy", item })}
              onBuyRemaining={() => setForm({ kind: "remaining", item })}
              onEditPrice={() => setForm({ kind: "price", item })}
              onToggleChecked={async () =>
                setData(await api.updatePurchaseItem(projectId, item.item_key, { checked: !item.checked }))
              }
              onEditEntry={(entry) => setForm({ kind: "edit", item, entry })}
              onDeleteEntry={(entry) => confirmDelete(item, entry)}
            />
          ))}
        </ul>
      )}

      {form?.kind === "price" && (
        <PlannedPriceModal
          item={form.item}
          onSubmit={async (price) =>
            setData(
              await api.updatePurchaseItem(projectId, form.item.item_key, { planned_unit_price: price }),
            )
          }
          onClose={closeForm}
        />
      )}
      {form && form.kind !== "price" && (
        <PurchaseFormModal
          item={form.item}
          entry={form.kind === "edit" ? form.entry : undefined}
          buyRemaining={form.kind === "remaining"}
          onSubmit={async (payload) =>
            setData(
              form.kind === "edit"
                ? await api.updatePurchase(projectId, form.entry.id, payload)
                : await api.createPurchase(projectId, form.item.item_key, payload),
            )
          }
          onClose={closeForm}
        />
      )}
    </div>
  );
}
