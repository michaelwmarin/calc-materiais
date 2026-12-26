"use client";

import { useState, type FormEvent, type ReactNode } from "react";
import { WarningCircle } from "@phosphor-icons/react";
import { ApiError } from "@/lib/api";
import type { ElementItem, ElementPayload } from "@/types/domain";

export interface ElementFormProps<T extends ElementItem = ElementItem> {
  initialElement: T | null;
  onClose: () => void;
  /** Uma falha ao salvar fica no formulário, aberto e com o que foi digitado. */
  onSubmit: (payload: ElementPayload) => Promise<void>;
}

interface ElementFormShellProps extends Omit<ElementFormProps, "onSubmit"> {
  note: string;
  noun: string;
  placeholder: string;
  invalid: boolean;
  onSubmit: (name: string) => Promise<void>;
  children: ReactNode;
}

/** Aviso, nome, erro e botões, comuns a todos os tipos de elemento. */
export function ElementFormShell({
  initialElement,
  onClose,
  note,
  noun,
  placeholder,
  invalid,
  onSubmit,
  children,
}: ElementFormShellProps) {
  const [name, setName] = useState(initialElement?.name ?? "");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      await onSubmit(name.trim());
      onClose();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : `Erro ao salvar ${noun}. Tente de novo.`);
      setSubmitting(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      <p className="flex items-start gap-2 rounded-md border border-[#FDE68A] bg-[#FFFBEB] p-3 text-xs text-[#92400E]">
        <WarningCircle size={18} className="shrink-0" />
        {note}
      </p>
      <div className="space-y-1">
        <label htmlFor="element-name" className="block text-xs font-medium text-[#475569]">
          Nome
        </label>
        <input
          id="element-name"
          type="text"
          required
          maxLength={140}
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder={placeholder}
          className="w-full rounded-md border border-[#CBD5E1] bg-white px-3 py-2 text-sm"
        />
      </div>
      {children}
      {error && (
        <p
          role="alert"
          className="rounded-md border border-[#FECACA] bg-[#FEF2F2] px-4 py-3 text-sm text-[#B91C1C]"
        >
          {error}
        </p>
      )}
      <div className="flex justify-end gap-2 pt-2">
        <button
          type="button"
          onClick={onClose}
          className="rounded-md border border-[#CBD5E1] px-4 py-2 text-sm font-medium text-[#475569] hover:bg-[#F1F5F9] cursor-pointer"
        >
          Cancelar
        </button>
        <button
          type="submit"
          disabled={submitting || !name.trim() || invalid}
          className="rounded-md bg-[#C2410C] px-4 py-2 text-sm font-semibold text-white hover:bg-[#9A3412] disabled:opacity-60 cursor-pointer"
        >
          {submitting ? "Calculando e salvando..." : `${initialElement ? "Salvar" : "Adicionar"} ${noun}`}
        </button>
      </div>
    </form>
  );
}
