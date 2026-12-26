import type { RoomTemplate } from "@/types/domain";

interface TemplatePickerProps {
  templates: RoomTemplate[];
  selected: RoomTemplate | undefined;
  onSelect: (template: RoomTemplate | undefined) => void;
}

export function TemplatePicker({ templates, selected, onSelect }: TemplatePickerProps) {
  return (
    <div className="rounded-md border border-[#E2E8F0] bg-[#F8FAFC] p-4 space-y-1.5">
      <label htmlFor="room-template" className="block text-sm font-medium text-[#0F172A]">
        Usar modelo
      </label>
      <select
        id="room-template"
        value={selected?.slug ?? ""}
        onChange={(e) => onSelect(templates.find((t) => t.slug === e.target.value))}
        aria-describedby="room-template-help"
        className="w-full rounded-md border border-[#CBD5E1] bg-white px-3 py-2 text-sm text-[#0F172A]"
      >
        <option value="">Escolha para preencher o formulário</option>
        {templates.map((t) => (
          <option key={t.slug} value={t.slug}>
            {t.name}
          </option>
        ))}
      </select>
      <p id="room-template-help" className="text-xs text-[#475569]">
        {selected
          ? `${selected.description} Revise as medidas e os materiais antes de salvar.`
          : "O modelo substitui as medidas e os módulos abaixo. Nada é salvo até você confirmar."}
      </p>
    </div>
  );
}
