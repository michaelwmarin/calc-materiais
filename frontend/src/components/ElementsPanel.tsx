"use client";

import { useState } from "react";
import { PencilSimple, Plus, Trash, WarningCircle } from "@phosphor-icons/react";
import { useConfirm } from "@/components/ConfirmProvider";
import { ElementFormModal } from "@/components/ElementFormModal";
import { api } from "@/lib/api";
import { CONCRETE_SHAPES, CONCRETE_SUPPLIES, STRUCTURAL_NOTE } from "@/lib/concrete";
import { formatNumber } from "@/lib/format";
import type { ConcreteConfig, ElementItem, ElementPayload } from "@/types/domain";

function describeMeasures(config: ConcreteConfig): string {
  const { shape, quantity, area_m2, thickness_mm, volume_m3 } = config;
  const [length, width, height] = [config.length_m, config.width_m, config.height_m].map((v) => formatNumber(v));
  const pieces = ` · ${formatNumber(quantity)} ${quantity === 1 ? "peça" : "peças"}`;
  if (shape === "VOLUME") return `${formatNumber(volume_m3)} m³${pieces}`;
  if (shape === "LAJE") {
    const base = area_m2 === null ? `${length} × ${width} m` : `${formatNumber(area_m2)} m²`;
    return `${base} × ${formatNumber(thickness_mm)} mm${pieces}`;
  }
  if (shape === "VIGA") return `${width} × ${height} × ${length} m${pieces}`;
  return `${length} × ${width} × ${height} m${pieces}`;
}

interface ConcreteCardProps {
  element: ElementItem;
  onEdit: () => void;
  onDelete: () => void;
}

function ConcreteCard({ element, onEdit, onDelete }: ConcreteCardProps) {
  const { config, calculation: result } = element;
  return (
    <li className="space-y-3 rounded-lg border border-[#E2E8F0] bg-white p-5">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <h3 className="break-words text-base font-bold text-[#0F172A]">{element.name}</h3>
          <p className="mt-0.5 text-xs text-[#64748B]">
            {CONCRETE_SHAPES[config.shape]} ·{" "}
            <span className="font-mono-metric">{describeMeasures(config)}</span>
          </p>
        </div>
        <div className="flex shrink-0 items-center gap-1.5">
          <button
            type="button"
            onClick={onEdit}
            aria-label={`Editar ${element.name}`}
            className="inline-flex items-center gap-1 rounded-md border border-[#CBD5E1] px-2.5 py-1 text-xs font-medium text-[#0F172A] hover:bg-[#F1F5F9] cursor-pointer"
          >
            <PencilSimple size={14} />
            Editar
          </button>
          <button
            type="button"
            onClick={onDelete}
            aria-label={`Excluir ${element.name}`}
            className="inline-flex items-center rounded-md border border-[#FECACA] p-1.5 text-[#B91C1C] hover:bg-[#FEF2F2] cursor-pointer"
          >
            <Trash size={14} />
          </button>
        </div>
      </div>
      <div className="space-y-1.5 rounded-md border border-[#E2E8F0] bg-[#F8FAFC] p-3.5 text-xs">
        <div className="font-bold text-[#0F172A]">
          {CONCRETE_SUPPLIES[config.supply]}
          {config.supply === "OBRA" &&
            ` (${config.mix === "CUSTOM" ? "consumos próprios" : `traço ${config.mix}`})`}{" "}
          · perda {formatNumber(result.loss_pct)}%
        </div>
        <div className="font-mono-metric text-[#334155]">
          Volume: <strong>{formatNumber(result.volume_m3, 3)} m³</strong> → com perda:{" "}
          <strong>{formatNumber(result.volume_with_loss_m3, 3)} m³</strong>
        </div>
        {config.supply === "OBRA" && (
          <div className="font-mono-metric text-[#334155]">
            <strong>
              {result.cement_bags_50kg} {result.cement_bags_50kg === 1 ? "saco" : "sacos"} cim. 50 kg
            </strong>{" "}
            · <strong>{formatNumber(result.sand_m3)} m³ areia</strong> ·{" "}
            <strong>{formatNumber(result.gravel_m3)} m³ brita</strong>
          </div>
        )}
      </div>
    </li>
  );
}

interface ElementsPanelProps {
  projectId: string;
  elements: ElementItem[];
  onChange: (update: (elements: ElementItem[]) => ElementItem[]) => void;
}

/** Elementos da obra fora dos cômodos. Cada tipo tem a sua seção: hoje, só o concreto. */
export function ElementsPanel({ projectId, elements, onChange }: ElementsPanelProps) {
  const askConfirmation = useConfirm();
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<ElementItem | null>(null);

  function openForm(element: ElementItem | null) {
    setEditing(element);
    setModalOpen(true);
  }

  async function handleSave(payload: ElementPayload) {
    if (editing) {
      const { name, config } = payload;
      const updated = await api.updateElement(projectId, editing.id, { name, config });
      onChange((prev) => prev.map((e) => (e.id === updated.id ? updated : e)));
    } else {
      const created = await api.createElement(projectId, payload);
      onChange((prev) => [...prev, created]);
    }
  }

  function handleDelete(element: ElementItem) {
    askConfirmation({
      title: "Excluir elemento",
      message: `Excluir "${element.name}" desta obra? Esta ação não pode ser desfeita.`,
      confirmLabel: "Excluir",
      busyLabel: "Excluindo...",
      destructive: true,
      onConfirm: async () => {
        await api.deleteElement(projectId, element.id);
        onChange((prev) => prev.filter((e) => e.id !== element.id));
      },
    });
  }

  const concrete = elements.filter((e) => e.element_type === "CONCRETO");
  const totalVolume = concrete.reduce((sum, e) => sum + e.calculation.volume_m3, 0);

  return (
    <section className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="min-w-0">
          <h2 className="text-lg font-bold text-[#0F172A]">Concreto</h2>
          <p className="text-sm text-[#475569]">
            {concrete.length > 0
              ? `Volume total, sem perda: ${formatNumber(totalVolume, 3)} m³`
              : "Sapatas, pilares, vigas, lajes e outros volumes da obra."}
          </p>
        </div>
        <button
          type="button"
          onClick={() => openForm(null)}
          className="inline-flex items-center gap-1.5 whitespace-nowrap rounded-md bg-[#C2410C] px-3.5 py-2 text-sm font-semibold text-white hover:bg-[#9A3412] cursor-pointer"
        >
          <Plus size={16} weight="bold" />
          Novo elemento
        </button>
      </div>

      <p className="flex items-start gap-2 rounded-md border border-[#FDE68A] bg-[#FFFBEB] p-3 text-xs text-[#92400E]">
        <WarningCircle size={18} className="shrink-0" />
        {STRUCTURAL_NOTE}
      </p>

      {concrete.length === 0 ? (
        <p className="rounded-lg border border-dashed border-[#CBD5E1] bg-white p-10 text-center text-sm text-[#475569]">
          Nenhum elemento de concreto nesta obra ainda.
        </p>
      ) : (
        <ul className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          {concrete.map((element) => (
            <ConcreteCard
              key={element.id}
              element={element}
              onEdit={() => openForm(element)}
              onDelete={() => handleDelete(element)}
            />
          ))}
        </ul>
      )}

      <ElementFormModal
        open={modalOpen}
        initialElement={editing}
        onClose={() => setModalOpen(false)}
        onSubmit={handleSave}
      />
    </section>
  );
}
