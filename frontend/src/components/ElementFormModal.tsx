"use client";

import { useState, type FormEvent } from "react";
import { WarningCircle } from "@phosphor-icons/react";
import { ConcreteFields } from "@/components/element-form/ConcreteFields";
import { Modal } from "@/components/Modal";
import { cleanGroup } from "@/components/room-form/defaults";
import { ApiError } from "@/lib/api";
import {
  CONCRETE_LIMITS,
  concreteVolume,
  DEFAULT_CONCRETE,
  MAX_CONCRETE_M3,
  STRUCTURAL_NOTE,
} from "@/lib/concrete";
import type { ConcreteConfig, ElementItem, ElementPayload } from "@/types/domain";

interface ElementFormProps {
  initialElement: ElementItem | null;
  onClose: () => void;
  /** Uma falha ao salvar fica no formulário, aberto e com o que foi digitado. */
  onSubmit: (payload: ElementPayload) => Promise<void>;
}

/** Uma área inválida em campo oculto volta a "comprimento × largura"; os demais, ao padrão. */
function cleanConcrete(config: ConcreteConfig): ConcreteConfig {
  const { area_m2, ...rest } = config;
  const { min, max } = CONCRETE_LIMITS.area_m2;
  const area = area_m2 !== null && area_m2 >= min && area_m2 <= max ? area_m2 : null;
  return { ...cleanGroup(rest, DEFAULT_CONCRETE, CONCRETE_LIMITS), area_m2: area };
}

function ElementForm({ initialElement, onClose, onSubmit }: ElementFormProps) {
  const [name, setName] = useState(initialElement?.name ?? "");
  const [config, setConfig] = useState<ConcreteConfig>({ ...DEFAULT_CONCRETE, ...initialElement?.config });
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      await onSubmit({ element_type: "CONCRETO", name: name.trim(), config: cleanConcrete(config) });
      onClose();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Erro ao salvar elemento. Tente de novo.");
      setSubmitting(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      <p className="flex items-start gap-2 rounded-md border border-[#FDE68A] bg-[#FFFBEB] p-3 text-xs text-[#92400E]">
        <WarningCircle size={18} className="shrink-0" />
        {STRUCTURAL_NOTE}
      </p>
      <div className="space-y-1">
        <label htmlFor="element-name" className="block text-xs font-medium text-[#475569]">
          Nome do elemento
        </label>
        <input
          id="element-name"
          type="text"
          required
          maxLength={140}
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="Ex.: Viga baldrame, Sapatas, Laje da garagem"
          className="w-full rounded-md border border-[#CBD5E1] bg-white px-3 py-2 text-sm"
        />
      </div>
      <ConcreteFields config={config} setConfig={setConfig} />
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
          disabled={submitting || !name.trim() || concreteVolume(config) > MAX_CONCRETE_M3}
          className="rounded-md bg-[#C2410C] px-4 py-2 text-sm font-semibold text-white hover:bg-[#9A3412] disabled:opacity-60 cursor-pointer"
        >
          {submitting ? "Calculando e salvando..." : initialElement ? "Salvar elemento" : "Adicionar elemento"}
        </button>
      </div>
    </form>
  );
}

/** O formulário nasce de novo a cada abertura, já com os valores do elemento. */
export function ElementFormModal({ open, ...form }: ElementFormProps & { open: boolean }) {
  const { initialElement, onClose } = form;
  return (
    <Modal
      open={open}
      title={initialElement ? `Editar ${initialElement.name}` : "Novo elemento de concreto"}
      subtitle="Peças da obra que não pertencem a um cômodo."
      onClose={onClose}
      maxWidthClass="max-w-3xl"
    >
      <ElementForm {...form} />
    </Modal>
  );
}
