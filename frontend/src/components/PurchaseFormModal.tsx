"use client";

import { useState, type FormEvent, type ReactNode } from "react";
import { Modal } from "@/components/Modal";
import { ApiError } from "@/lib/api";
import { formatMoney, formatQuantity, parseDecimal } from "@/lib/format";
import type { PurchaseEntry, PurchaseEntryPayload, PurchaseItem } from "@/types/domain";

const FIELD =
  "w-full rounded-md border border-[#CBD5E1] bg-white px-3 py-2.5 text-base text-[#0F172A] aria-invalid:border-[#B91C1C] sm:text-sm";
const DECIMAL_HINT = "Use vírgula para os decimais, como 1,5 ou 1500.";

function today(): string {
  const now = new Date();
  const pad = (value: number) => String(value).padStart(2, "0");
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;
}

/** Texto decimal da API no campo, com vírgula e sem separador de milhar. */
function toField(value: string | null | undefined): string {
  return (value ?? "").replace(".", ",");
}

function decimalsOf(value: string): number {
  return value.split(".")[1]?.length ?? 0;
}

function Field({ id, label, children }: { id: string; label: string; children: ReactNode }) {
  return (
    <div className="space-y-1">
      <label htmlFor={id} className="block text-sm font-medium text-[#0F172A]">
        {label}
      </label>
      {children}
    </div>
  );
}

interface FormShellProps {
  title: string;
  subtitle: string;
  submitLabel: string;
  /** Devolve a mensagem do que está errado, ou null para enviar. */
  validate: () => string | null;
  onSubmit: () => Promise<void>;
  onClose: () => void;
  children: ReactNode;
}

/** Fecha só quando a API confirma; o erro aparece no próprio formulário, junto do botão. */
function FormShell({ title, subtitle, submitLabel, validate, onSubmit, onClose, children }: FormShellProps) {
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    if (saving) return;
    const invalid = validate();
    setError(invalid);
    if (invalid) return;
    setSaving(true);
    try {
      await onSubmit();
      onClose();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Não foi possível salvar. Tente novamente.");
      setSaving(false);
    }
  }

  return (
    <Modal open title={title} subtitle={subtitle} onClose={onClose} maxWidthClass="max-w-md">
      <form onSubmit={handleSubmit} noValidate className="space-y-4">
        {children}
        {error && (
          <div
            role="alert"
            className="rounded-md border border-[#FECACA] bg-[#FEF2F2] px-3.5 py-2.5 text-sm text-[#B91C1C]"
          >
            {error}
          </div>
        )}
        <div className="flex justify-end gap-2">
          <button
            type="button"
            onClick={onClose}
            className="min-h-11 rounded-md border border-[#CBD5E1] px-4 text-sm font-medium text-[#475569] hover:bg-[#F1F5F9] cursor-pointer"
          >
            Cancelar
          </button>
          <button
            type="submit"
            disabled={saving}
            className="min-h-11 rounded-md bg-[#C2410C] px-4 text-sm font-semibold text-white hover:bg-[#9A3412] disabled:opacity-60 cursor-pointer"
          >
            {saving ? "Salvando..." : submitLabel}
          </button>
        </div>
      </form>
    </Modal>
  );
}

interface PurchaseFormModalProps {
  item: PurchaseItem;
  /** Compra em edição. */
  entry?: PurchaseEntry;
  /** "Marcar comprado": começa com a quantidade que falta. */
  buyRemaining?: boolean;
  onSubmit: (payload: PurchaseEntryPayload) => Promise<void>;
  onClose: () => void;
}

export function PurchaseFormModal({ item, entry, buyRemaining, onSubmit, onClose }: PurchaseFormModalProps) {
  const remaining = toField(item.remaining);
  const [quantity, setQuantity] = useState(entry ? toField(entry.quantity) : buyRemaining ? remaining : "");
  // Uma compra salva pelo total volta a mostrar o total
  const [byTotal, setByTotal] = useState(entry ? entry.unit_price === null && entry.total_paid !== null : false);
  const [price, setPrice] = useState(toField(entry?.unit_price ?? entry?.total_paid));
  const [day, setDay] = useState(entry?.purchased_on ?? today());
  const [supplier, setSupplier] = useState(entry?.supplier ?? "");
  const [note, setNote] = useState(entry?.note ?? "");

  const parsedQuantity = parseDecimal(quantity);
  const parsedPrice = price.trim() ? parseDecimal(price) : null;
  const quantityOk = parsedQuantity !== null && Number(parsedQuantity) > 0 && decimalsOf(parsedQuantity) <= 3;
  const priceOk =
    !price.trim() || (parsedPrice !== null && decimalsOf(parsedPrice) <= (byTotal ? 2 : 4));
  const total =
    !byTotal && quantityOk && parsedPrice !== null && priceOk
      ? String(Number(parsedQuantity) * Number(parsedPrice))
      : null;

  function validate(): string | null {
    if (!quantityOk) {
      return `Informe uma quantidade maior que zero, com até 3 casas. ${DECIMAL_HINT}`;
    }
    if (!priceOk) return `Preço inválido: use até ${byTotal ? 2 : 4} casas. ${DECIMAL_HINT}`;
    if (!day) return "Informe a data da compra.";
    return null;
  }

  function submit() {
    // Sem mexer na quantidade, quem calcula o restante é o servidor
    const wantsRemaining = buyRemaining && quantity === remaining;
    return onSubmit({
      ...(wantsRemaining ? { buy_remaining: true } : { quantity: parsedQuantity ?? "" }),
      unit_price: byTotal ? null : parsedPrice,
      total_paid: byTotal ? parsedPrice : null,
      purchased_on: day,
      supplier: supplier.trim() || null,
      note: note.trim() || null,
    });
  }

  return (
    <FormShell
      title={entry ? "Editar compra" : buyRemaining ? "Marcar comprado" : "Lançar compra"}
      subtitle={item.material}
      submitLabel={entry ? "Salvar compra" : "Lançar compra"}
      validate={validate}
      onSubmit={submit}
      onClose={onClose}
    >
      <Field id="purchase-quantity" label={`Quantidade (${item.unit})`}>
        <input
          id="purchase-quantity"
          inputMode="decimal"
          autoComplete="off"
          autoFocus={!buyRemaining}
          value={quantity}
          onChange={(e) => setQuantity(e.target.value)}
          aria-invalid={quantity.trim() !== "" && !quantityOk}
          className={FIELD}
        />
        <p className="text-xs text-[#64748B]">
          {Number(item.remaining) > 0
            ? `Faltam ${formatQuantity(item.remaining)} ${item.unit}.`
            : "O orçado já foi atendido."}
        </p>
      </Field>

      <fieldset className="space-y-2">
        <legend className="text-sm font-medium text-[#0F172A]">Valor pago (opcional)</legend>
        <div className="flex flex-wrap gap-x-5 gap-y-1">
          {[
            { label: "Preço unitário", value: false },
            { label: "Total pago", value: true },
          ].map((option) => (
            <label
              key={option.label}
              className="inline-flex min-h-9 items-center gap-2 text-sm text-[#334155] cursor-pointer"
            >
              <input
                type="radio"
                name="purchase-price-kind"
                checked={byTotal === option.value}
                onChange={() => setByTotal(option.value)}
                className="h-4 w-4 accent-[#C2410C]"
              />
              {option.label}
            </label>
          ))}
        </div>
        <input
          id="purchase-price"
          aria-label={byTotal ? "Total pago, em reais" : "Preço unitário, em reais"}
          inputMode="decimal"
          autoComplete="off"
          placeholder="R$ 0,00"
          value={price}
          onChange={(e) => setPrice(e.target.value)}
          aria-invalid={!priceOk}
          className={FIELD}
        />
        {total && <p className="text-xs text-[#64748B]">Total: {formatMoney(total)}</p>}
      </fieldset>

      <Field id="purchase-date" label="Data">
        <input
          id="purchase-date"
          type="date"
          value={day}
          onChange={(e) => setDay(e.target.value)}
          className={FIELD}
        />
      </Field>
      <Field id="purchase-supplier" label="Loja ou fornecedor (opcional)">
        <input
          id="purchase-supplier"
          maxLength={120}
          value={supplier}
          onChange={(e) => setSupplier(e.target.value)}
          className={FIELD}
        />
      </Field>
      <Field id="purchase-note" label="Observação (opcional)">
        <input
          id="purchase-note"
          maxLength={255}
          value={note}
          onChange={(e) => setNote(e.target.value)}
          className={FIELD}
        />
      </Field>
    </FormShell>
  );
}

interface PlannedPriceModalProps {
  item: PurchaseItem;
  onSubmit: (price: string | null) => Promise<void>;
  onClose: () => void;
}

export function PlannedPriceModal({ item, onSubmit, onClose }: PlannedPriceModalProps) {
  const [price, setPrice] = useState(toField(item.planned_unit_price));
  const parsed = price.trim() ? parseDecimal(price) : null;
  const valid = !price.trim() || (parsed !== null && decimalsOf(parsed) <= 4);
  return (
    <FormShell
      title="Preço previsto"
      subtitle={item.material}
      submitLabel="Salvar preço"
      validate={() => (valid ? null : `Preço inválido: use até 4 casas. ${DECIMAL_HINT}`)}
      onSubmit={() => onSubmit(parsed)}
      onClose={onClose}
    >
      <Field id="planned-price" label={`Preço por unidade de compra (${item.unit})`}>
        <input
          id="planned-price"
          inputMode="decimal"
          autoComplete="off"
          autoFocus
          placeholder="R$ 0,00"
          value={price}
          onChange={(e) => setPrice(e.target.value)}
          aria-invalid={!valid}
          className={FIELD}
        />
        <p className="text-xs text-[#64748B]">Deixe em branco para remover o preço previsto.</p>
      </Field>
    </FormShell>
  );
}
