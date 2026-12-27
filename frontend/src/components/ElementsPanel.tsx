"use client";

import { useState, type ReactNode } from "react";
import { PencilSimple, Plus, Trash, WarningCircle } from "@phosphor-icons/react";
import { useConfirm } from "@/components/ConfirmProvider";
import { ElementFormModal } from "@/components/ElementFormModal";
import { api } from "@/lib/api";
import { CONCRETE_PURPOSES, CONCRETE_SHAPES, CONCRETE_SUPPLIES, STRUCTURAL_NOTE } from "@/lib/concrete";
import { formatNumber } from "@/lib/format";
import { METAL_MODELS, ROOF_NOTE, ROOF_SYSTEMS } from "@/lib/roof";
import type {
  ConcreteConfig,
  ConcreteElement,
  ElementItem,
  ElementPayload,
  ElementType,
  RoofConfig,
  RoofElement,
} from "@/types/domain";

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

function describeRoof(config: RoofConfig): string {
  if (config.base === "AREA") return "Área inclinada informada";
  const [length, width, eave] = [config.length_m, config.width_m, config.eave_m].map((v) => formatNumber(v));
  const waters = config.waters === 1 ? "1 água" : `${config.waters} águas`;
  return `${length} × ${width} m · beiral ${eave} m · ${waters} · ${formatNumber(config.slope_pct)}%`;
}

function ConcreteResultBox({ element: { config, calculation: result } }: { element: ConcreteElement }) {
  return (
    <>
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
          · <strong>{formatNumber(result.sand_m3)} m³ areia</strong>
          {config.sand_bulking_pct > 0 && ` (inchamento ${formatNumber(config.sand_bulking_pct)}%)`} ·{" "}
          <strong>{formatNumber(result.gravel_m3)} m³ brita</strong>
        </div>
      )}
    </>
  );
}

function RoofResultBox({ element: { config, calculation: result } }: { element: RoofElement }) {
  return (
    <>
      <div className="font-bold text-[#0F172A]">
        Área inclinada: {formatNumber(result.sloped_area_m2)} m² · perda {formatNumber(config.loss_pct)}%
      </div>
      {result.projected_area_m2 !== null && result.slope_factor !== null && (
        <div className="font-mono-metric text-[#334155]">
          Projeção com beiral: <strong>{formatNumber(result.projected_area_m2)} m²</strong> × fator{" "}
          <strong>{formatNumber(result.slope_factor, 4)}</strong>
        </div>
      )}
      <ul className="space-y-0.5 text-[#334155]">
        {result.materials.map(({ material, text }) => (
          <li key={material}>
            {material}: <strong className="font-mono-metric">{text}</strong>
          </li>
        ))}
      </ul>
    </>
  );
}

interface ElementCardProps {
  name: string;
  kind: string;
  measures: string;
  onEdit: () => void;
  onDelete: () => void;
  children: ReactNode;
}

function ElementCard({ name, kind, measures, onEdit, onDelete, children }: ElementCardProps) {
  return (
    <li className="space-y-3 rounded-lg border border-[#E2E8F0] bg-white p-5">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <h3 className="break-words text-base font-bold text-[#0F172A]">{name}</h3>
          <p className="mt-0.5 text-xs text-[#64748B]">
            {kind} · <span className="font-mono-metric">{measures}</span>
          </p>
        </div>
        <div className="flex shrink-0 items-center gap-1.5">
          <button
            type="button"
            onClick={onEdit}
            aria-label={`Editar ${name}`}
            className="inline-flex items-center gap-1 rounded-md border border-[#CBD5E1] px-2.5 py-1 text-xs font-medium text-[#0F172A] hover:bg-[#F1F5F9] cursor-pointer"
          >
            <PencilSimple size={14} />
            Editar
          </button>
          <button
            type="button"
            onClick={onDelete}
            aria-label={`Excluir ${name}`}
            className="inline-flex items-center rounded-md border border-[#FECACA] p-1.5 text-[#B91C1C] hover:bg-[#FEF2F2] cursor-pointer"
          >
            <Trash size={14} />
          </button>
        </div>
      </div>
      <div className="space-y-1.5 rounded-md border border-[#E2E8F0] bg-[#F8FAFC] p-3.5 text-xs">{children}</div>
    </li>
  );
}

interface ElementSectionProps {
  title: string;
  summary: string;
  note: string;
  addLabel: string;
  onAdd: () => void;
  empty: string;
  children: ReactNode[];
}

function ElementSection({ title, summary, note, addLabel, onAdd, empty, children }: ElementSectionProps) {
  return (
    <section className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="min-w-0">
          <h2 className="text-lg font-bold text-[#0F172A]">{title}</h2>
          <p className="text-sm text-[#475569]">{summary}</p>
        </div>
        <button
          type="button"
          onClick={onAdd}
          className="inline-flex items-center gap-1.5 whitespace-nowrap rounded-md bg-[#C2410C] px-3.5 py-2 text-sm font-semibold text-white hover:bg-[#9A3412] cursor-pointer"
        >
          <Plus size={16} weight="bold" />
          {addLabel}
        </button>
      </div>
      <p className="flex items-start gap-2 rounded-md border border-[#FDE68A] bg-[#FFFBEB] p-3 text-xs text-[#92400E]">
        <WarningCircle size={18} className="shrink-0" />
        {note}
      </p>
      {children.length === 0 ? (
        <p className="rounded-lg border border-dashed border-[#CBD5E1] bg-white p-8 text-center text-sm text-[#475569]">
          {empty}
        </p>
      ) : (
        <ul className="grid grid-cols-1 gap-4 lg:grid-cols-2">{children}</ul>
      )}
    </section>
  );
}

interface ElementsPanelProps {
  projectId: string;
  elements: ElementItem[];
  onChange: (update: (elements: ElementItem[]) => ElementItem[]) => void;
}

/** Elementos da obra fora dos cômodos, com uma seção para cada tipo. */
export function ElementsPanel({ projectId, elements, onChange }: ElementsPanelProps) {
  const askConfirmation = useConfirm();
  const [modalOpen, setModalOpen] = useState(false);
  const [formType, setFormType] = useState<ElementType>("CONCRETO");
  const [editing, setEditing] = useState<ElementItem | null>(null);

  function openForm(type: ElementType, element: ElementItem | null) {
    setFormType(type);
    setEditing(element);
    setModalOpen(true);
  }

  async function handleSave(payload: ElementPayload) {
    if (editing) {
      const updated = await api.updateElement(projectId, editing.id, payload);
      onChange((prev) => prev.map((e) => (e.id === updated.id ? updated : e)));
    } else {
      const created = await api.createElement(projectId, payload);
      onChange((prev) => [...prev, created]);
    }
  }

  function handleDelete(element: ElementItem) {
    askConfirmation({
      title: element.element_type === "TELHADO" ? "Excluir telhado" : "Excluir elemento",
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

  const actions = (element: ElementItem) => ({
    name: element.name,
    onEdit: () => openForm(element.element_type, element),
    onDelete: () => handleDelete(element),
  });
  const concrete = elements.filter((e) => e.element_type === "CONCRETO");
  const roofs = elements.filter((e) => e.element_type === "TELHADO");
  const totalVolume = concrete.reduce((sum, e) => sum + e.calculation.volume_m3, 0);
  const totalArea = roofs.reduce((sum, e) => sum + e.calculation.sloped_area_m2, 0);

  return (
    <div className="space-y-8">
      <ElementSection
        title="Concreto"
        summary={
          concrete.length > 0
            ? `Volume total, sem perda: ${formatNumber(totalVolume, 3)} m³`
            : "Sapatas, pilares, vigas, lajes e outros volumes da obra."
        }
        note={STRUCTURAL_NOTE}
        addLabel="Concreto"
        onAdd={() => openForm("CONCRETO", null)}
        empty="Nenhum elemento de concreto nesta obra ainda."
      >
        {concrete.map((element) => (
          <ElementCard
            key={element.id}
            {...actions(element)}
            kind={
              element.config.purpose
                ? `${CONCRETE_PURPOSES[element.config.purpose]} · ${CONCRETE_SHAPES[element.config.shape]}`
                : CONCRETE_SHAPES[element.config.shape]
            }
            measures={describeMeasures(element.config)}
          >
            <ConcreteResultBox element={element} />
          </ElementCard>
        ))}
      </ElementSection>

      <ElementSection
        title="Telhado"
        summary={
          roofs.length > 0
            ? `Área inclinada total, sem perda: ${formatNumber(totalArea)} m²`
            : "Telhas, cumeeira, madeiramento, calhas e rufos."
        }
        note={ROOF_NOTE}
        addLabel="Telhado"
        onAdd={() => openForm("TELHADO", null)}
        empty="Nenhum telhado nesta obra ainda."
      >
        {roofs.map((element) => (
          <ElementCard
            key={element.id}
            {...actions(element)}
            kind={
              element.config.system === "METALICA"
                ? METAL_MODELS[element.config.metal_model]
                : ROOF_SYSTEMS[element.config.system]
            }
            measures={describeRoof(element.config)}
          >
            <RoofResultBox element={element} />
          </ElementCard>
        ))}
      </ElementSection>

      <ElementFormModal
        open={modalOpen}
        type={formType}
        initialElement={editing}
        onClose={() => setModalOpen(false)}
        onSubmit={handleSave}
      />
    </div>
  );
}
