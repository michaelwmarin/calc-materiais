import { useId, useState } from "react";
import { CaretDown, CaretUp, PencilSimple, Plus, Trash } from "@phosphor-icons/react";
import { ApiError } from "@/lib/api";
import { formatDay, formatMoney, formatQuantity } from "@/lib/format";
import { STAGE_LABELS } from "@/lib/stages";
import type { PurchaseEntry, PurchaseItem, PurchaseStatus } from "@/types/domain";

const STATUS: Record<PurchaseStatus, { label: string; badge: string; bar: string }> = {
  PENDENTE: { label: "Pendente", badge: "bg-[#F1F5F9] text-[#475569]", bar: "bg-[#94A3B8]" },
  PARCIAL: { label: "Parcial", badge: "bg-[#FFFBEB] text-[#92400E]", bar: "bg-[#D97706]" },
  COMPRADO: { label: "Comprado", badge: "bg-[#F0FDF4] text-[#15803D]", bar: "bg-[#15803D]" },
  EXCESSO: { label: "Excesso", badge: "bg-[#FEF2F2] text-[#B91C1C]", bar: "bg-[#B91C1C]" },
  CONFERIDO: { label: "Concluído", badge: "bg-[#F0FDFA] text-[#0F766E]", bar: "bg-[#0F766E]" },
};

const LINK_BUTTON =
  "inline-flex min-h-11 items-center gap-1 text-sm font-medium text-[#475569] hover:text-[#C2410C] cursor-pointer";

/** Desvio em reais: acima do previsto em vermelho, abaixo em verde. */
export function Deviation({ value }: { value: string | null }) {
  if (value === null) return <span className="text-[#64748B]">—</span>;
  const amount = Number(value);
  const color = amount > 0 ? "text-[#B91C1C]" : amount < 0 ? "text-[#15803D]" : "text-[#0F172A]";
  return (
    <span className={color}>
      {amount > 0 && "+"}
      {formatMoney(value)}
    </span>
  );
}

function Metric({ label, value, unit }: { label: string; value: string; unit?: string }) {
  return (
    <div className="min-w-0">
      <div className="text-xs text-[#64748B]">{label}</div>
      <div className="break-words font-mono-metric text-base font-bold text-[#0F172A]">{value}</div>
      {unit && <div className="text-xs text-[#64748B]">{unit}</div>}
    </div>
  );
}

interface PurchaseCardProps {
  item: PurchaseItem;
  showStage: boolean;
  onBuy: () => void;
  onBuyRemaining: () => void;
  onEditPrice: () => void;
  onToggleChecked: () => Promise<void>;
  onEditEntry: (entry: PurchaseEntry) => void;
  onDeleteEntry: (entry: PurchaseEntry) => void;
}

export function PurchaseCard({
  item,
  showStage,
  onBuy,
  onBuyRemaining,
  onEditPrice,
  onToggleChecked,
  onEditEntry,
  onDeleteEntry,
}: PurchaseCardProps) {
  const historyId = useId();
  const [historyOpen, setHistoryOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const status = STATUS[item.status];
  const budgeted = Number(item.budgeted);
  const progress = budgeted > 0 ? Math.min(100, (Number(item.purchased) / budgeted) * 100) : 100;
  const missing = Number(item.remaining) > 0;
  const over = Number(item.excess) > 0;

  async function toggleChecked() {
    setBusy(true);
    setError(null);
    try {
      await onToggleChecked();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Não foi possível salvar. Tente novamente.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <li
      data-item-key={item.item_key}
      className="min-w-0 space-y-3 rounded-lg border border-[#E2E8F0] bg-white p-4 text-sm text-[#475569]"
    >
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0 space-y-1">
          {showStage && (
            <span className="inline-block rounded-full bg-[#F1F5F9] px-2.5 py-0.5 text-xs font-semibold text-[#475569]">
              {STAGE_LABELS[item.stage]}
            </span>
          )}
          <h3 className="break-words text-base font-semibold text-[#0F172A]">{item.material}</h3>
        </div>
        <span
          className={`shrink-0 whitespace-nowrap rounded-full px-2.5 py-0.5 text-xs font-semibold ${status.badge}`}
        >
          {status.label}
        </span>
      </div>

      <div>
        <div className="break-words">{item.specification}</div>
        {item.packaging_note && (
          <div className="mt-0.5 text-xs font-semibold text-[#0F766E]">
            Compra sugerida: {item.packaging_note}
          </div>
        )}
        {item.unit === "L" && item.packaging_note && (
          <div className="mt-0.5 text-xs text-[#64748B]">
            O orçado é o volume dessas embalagens fechadas.
          </div>
        )}
        {!item.in_budget && (
          <div className="mt-0.5 text-xs font-semibold text-[#92400E]">
            Saiu do cálculo da obra; mantido por causa das compras.
          </div>
        )}
      </div>

      <div className="grid grid-cols-3 gap-3">
        <Metric label="Orçado" value={formatQuantity(item.budgeted)} unit={item.unit} />
        <Metric label="Comprado" value={formatQuantity(item.purchased)} unit={item.unit} />
        <Metric
          label={over ? "Excesso" : "Restante"}
          value={formatQuantity(over ? item.excess : item.remaining)}
          unit={item.unit}
        />
      </div>
      <div
        role="progressbar"
        aria-label={`Comprado de ${item.material}`}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={Math.round(progress)}
        className="h-2 overflow-hidden rounded-full bg-[#E2E8F0]"
      >
        <div className={`h-full rounded-full ${status.bar}`} style={{ width: `${progress}%` }} />
      </div>

      <dl className="space-y-1 border-t border-[#E2E8F0] pt-3">
        <div className="flex items-center justify-between gap-3">
          <dt>Preço previsto</dt>
          <dd className="min-w-0 text-right">
            <button
              type="button"
              onClick={onEditPrice}
              aria-label={`${item.planned_unit_price === null ? "Informar" : "Editar"} preço previsto: ${item.material}`}
              className="inline-flex min-h-9 items-center gap-1 font-semibold text-[#C2410C] hover:text-[#9A3412] cursor-pointer"
            >
              {item.planned_unit_price === null ? (
                "Informar"
              ) : (
                <>
                  {formatMoney(item.planned_unit_price, 4)} / un.
                  <PencilSimple size={14} />
                </>
              )}
            </button>
          </dd>
        </div>
        {item.planned_total !== null && (
          <div className="flex justify-between gap-3">
            <dt>Total previsto</dt>
            <dd className="font-semibold text-[#0F172A]">{formatMoney(item.planned_total)}</dd>
          </div>
        )}
        <div className="flex justify-between gap-3">
          <dt>Total gasto</dt>
          <dd className="font-semibold text-[#0F172A]">{formatMoney(item.spent)}</dd>
        </div>
        {item.planned_unit_price !== null && (
          <div className="flex justify-between gap-3">
            <dt>Desvio de valor</dt>
            <dd className="font-semibold">
              <Deviation value={item.value_deviation} />
            </dd>
          </div>
        )}
        {item.unpriced_count > 0 && (
          <div className="text-xs text-[#92400E]">
            {item.unpriced_count === 1 ? "1 compra sem valor" : `${item.unpriced_count} compras sem valor`}
            {item.planned_unit_price !== null && ": informe o valor pago para ver o desvio"}.
          </div>
        )}
      </dl>

      <div className="flex flex-wrap gap-2">
        <button
          type="button"
          onClick={onBuy}
          aria-label={`Lançar compra: ${item.material}`}
          className="inline-flex min-h-11 flex-1 items-center justify-center gap-1.5 whitespace-nowrap rounded-md bg-[#C2410C] px-3 text-sm font-semibold text-white hover:bg-[#9A3412] cursor-pointer"
        >
          <Plus size={16} weight="bold" />
          Lançar compra
        </button>
        {missing && !item.checked && (
          <button
            type="button"
            onClick={onBuyRemaining}
            aria-label={`Marcar comprado: ${item.material}`}
            className="inline-flex min-h-11 flex-1 items-center justify-center whitespace-nowrap rounded-md border border-[#CBD5E1] bg-white px-3 text-sm font-semibold text-[#0F172A] hover:bg-[#F1F5F9] cursor-pointer"
          >
            Marcar comprado
          </button>
        )}
      </div>

      <div className="-mb-2 flex flex-wrap items-center justify-between gap-x-4">
        {item.entries.length > 0 && (
          <button
            type="button"
            onClick={() => setHistoryOpen((open) => !open)}
            aria-expanded={historyOpen}
            aria-controls={historyOpen ? historyId : undefined}
            aria-label={`Histórico de compras: ${item.material}`}
            className={LINK_BUTTON}
          >
            {historyOpen ? <CaretUp size={14} /> : <CaretDown size={14} />}
            Histórico ({item.entries.length})
          </button>
        )}
        {(missing || item.checked) && (
          <button
            type="button"
            onClick={() => void toggleChecked()}
            disabled={busy}
            aria-label={`${item.checked ? "Reabrir" : "Concluir sem comprar o restante"}: ${item.material}`}
            className={`${LINK_BUTTON} disabled:opacity-60`}
          >
            {item.checked ? "Reabrir" : "Concluir assim mesmo"}
          </button>
        )}
      </div>
      {error && (
        <div role="alert" className="text-sm text-[#B91C1C]">
          {error}
        </div>
      )}

      {historyOpen && item.entries.length > 0 && (
        <ul id={historyId} className="divide-y divide-[#E2E8F0] rounded-md border border-[#E2E8F0] bg-[#F8FAFC]">
          {item.entries.map((entry) => (
            <li key={entry.id} className="flex items-start justify-between gap-2 p-3">
              <div className="min-w-0 space-y-0.5">
                <div className="font-semibold text-[#0F172A]">
                  {formatQuantity(entry.quantity)} {item.unit}
                  {" · "}
                  {entry.total_paid === null ? "sem valor" : formatMoney(entry.total_paid)}
                </div>
                <div className="break-words text-xs">
                  {formatDay(entry.purchased_on)}
                  {entry.unit_price !== null && ` · ${formatMoney(entry.unit_price, 4)} / un.`}
                  {entry.supplier && ` · ${entry.supplier}`}
                </div>
                {entry.note && <div className="break-words text-xs">{entry.note}</div>}
              </div>
              <div className="flex shrink-0">
                <button
                  type="button"
                  onClick={() => onEditEntry(entry)}
                  aria-label={`Editar compra de ${formatDay(entry.purchased_on)}`}
                  className="inline-flex h-11 w-10 items-center justify-center rounded-md hover:bg-[#E2E8F0] cursor-pointer"
                >
                  <PencilSimple size={18} />
                </button>
                <button
                  type="button"
                  onClick={() => onDeleteEntry(entry)}
                  aria-label={`Excluir compra de ${formatDay(entry.purchased_on)}`}
                  className="inline-flex h-11 w-10 items-center justify-center rounded-md text-[#B91C1C] hover:bg-[#FEF2F2] cursor-pointer"
                >
                  <Trash size={18} />
                </button>
              </div>
            </li>
          ))}
        </ul>
      )}
    </li>
  );
}
