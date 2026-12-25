"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Modal } from "@/components/Modal";
import { api } from "@/lib/api";
import type {
  AdhesiveType,
  BlockType,
  LayingPattern,
  MasonryConfig,
  MortarMix,
  PaintingConfig,
  PlasterConfig,
  PuttyType,
  RoomItem,
  RoomPayload,
  RoomTemplate,
  SurfaceType,
  TilingConfig,
} from "@/types/domain";

interface RoomFormModalProps {
  open: boolean;
  initialRoom?: RoomItem | null;
  onClose: () => void;
  onSubmit: (payload: RoomPayload) => Promise<void>;
}

const DEFAULT_MASONRY: MasonryConfig = {
  enabled: false,
  block_type: "CERAMICO_9x19x19",
  mortar_mix: "1:6",
  loss_pct: 10,
};

const DEFAULT_PLASTER: PlasterConfig = {
  enabled: false,
  chapisco: { enabled: true, thickness_mm: 5, mix: "1:3", faces: 1 },
  reboco: { enabled: true, thickness_mm: 20, mix: "1:6", faces: 1 },
  contrapiso: { enabled: false, thickness_mm: 40, mix: "1:4", faces: 1 },
  loss_pct: 10,
};

const DEFAULT_TILING: TilingConfig = {
  enabled: false,
  floor_enabled: true,
  wall_enabled: false,
  wall_tile_height_m: null,
  laying_pattern: "RETO",
  loss_pct: 10,
  box_area_m2: 2.0,
  wall_box_area_m2: 2.0,
  floor_reserve_boxes: 0,
  wall_reserve_boxes: 0,
  adhesive_type: "AC-II",
  adhesive_consumption_kg_m2: 5.0,
  grout_consumption_kg_m2: 0.5,
};

const DEFAULT_PAINTING: PaintingConfig = {
  enabled: true,
  include_walls: true,
  include_ceiling: true,
  wall_faces: 1,
  coats: 2,
  include_sealer: true,
  sealer_yield_m2_per_l: 10,
  putty_type: "MASSA_CORRIDA",
  putty_consumption_kg_m2: 1.0,
  paint_yield_m2_per_l: 10,
  loss_pct: 5,
};

const MAX_RESERVE_BOXES = 100;

function isValidReserve(value: number | undefined): value is number {
  return Number.isInteger(value) && value! >= 0 && value! <= MAX_RESERVE_BOXES;
}

interface TileBoxFieldsProps {
  id: string;
  legend: string;
  boxArea: number;
  reserve: number;
  onBoxArea: (value: number) => void;
  onReserve: (value: number) => void;
}

function TileBoxFields({ id, legend, boxArea, reserve, onBoxArea, onReserve }: TileBoxFieldsProps) {
  const invalid = !isValidReserve(reserve);
  return (
    <fieldset className="min-w-0 rounded-md border border-[#E2E8F0] bg-[#F8FAFC] px-3 pb-3 pt-1">
      <legend className="px-1 text-xs font-semibold text-[#0F172A]">{legend}</legend>
      <div className="grid grid-cols-2 gap-3">
        <div className="space-y-1">
          <label htmlFor={`${id}-box-area`} className="block text-xs font-medium text-[#475569]">
            m² por caixa
          </label>
          <input
            id={`${id}-box-area`}
            type="number"
            min={0.2}
            max={20}
            step="0.01"
            value={boxArea}
            onChange={(e) => onBoxArea(Number(e.target.value) || 2)}
            className="w-full rounded-md border border-[#CBD5E1] bg-white px-2.5 py-1.5 text-sm font-mono-metric"
          />
        </div>
        <div className="space-y-1">
          <label htmlFor={`${id}-reserve`} className="block text-xs font-medium text-[#475569]">
            Reserva (caixas)
          </label>
          <input
            id={`${id}-reserve`}
            type="number"
            min={0}
            max={MAX_RESERVE_BOXES}
            step={1}
            value={reserve}
            onChange={(e) => onReserve(Number(e.target.value))}
            aria-invalid={invalid}
            aria-describedby={`${id}-reserve-hint`}
            className="w-full rounded-md border border-[#CBD5E1] bg-white px-2.5 py-1.5 text-sm font-mono-metric aria-invalid:border-[#B91C1C]"
          />
        </div>
      </div>
      <p
        id={`${id}-reserve-hint`}
        className={`mt-1.5 text-[11px] ${invalid ? "font-medium text-[#B91C1C]" : "text-[#64748B]"}`}
      >
        {invalid
          ? `A reserva deve ser um número inteiro de 0 a ${MAX_RESERVE_BOXES}.`
          : "A reserva soma caixas inteiras deste cômodo, além da perda."}
      </p>
    </fieldset>
  );
}

export function RoomFormModal({
  open,
  initialRoom,
  onClose,
  onSubmit,
}: RoomFormModalProps) {
  const [name, setName] = useState("");
  const [surfaceType, setSurfaceType] = useState<SurfaceType>("AMBIENTE");
  const [widthM, setWidthM] = useState("3.5");
  const [lengthM, setLengthM] = useState("4.0");
  const [heightM, setHeightM] = useState("2.7");
  const [openingsM2, setOpeningsM2] = useState("3.2");

  const [masonry, setMasonry] = useState<MasonryConfig>(DEFAULT_MASONRY);
  const [plaster, setPlaster] = useState<PlasterConfig>(DEFAULT_PLASTER);
  const [tiling, setTiling] = useState<TilingConfig>(DEFAULT_TILING);
  const [painting, setPainting] = useState<PaintingConfig>(DEFAULT_PAINTING);
  const [submitting, setSubmitting] = useState(false);
  const [templates, setTemplates] = useState<RoomTemplate[]>([]);
  const [templateSlug, setTemplateSlug] = useState("");

  const fillForm = useCallback((room: RoomPayload) => {
    setName(room.name);
    setSurfaceType(room.surface_type);
    setWidthM(String(room.width_m));
    setLengthM(String(room.length_m));
    setHeightM(String(room.ceiling_height_m));
    setOpeningsM2(String(room.openings_area_m2));
    setMasonry(room.masonry_config ? { ...DEFAULT_MASONRY, ...room.masonry_config } : DEFAULT_MASONRY);
    setPlaster(
      room.plaster_config
        ? {
            ...DEFAULT_PLASTER,
            ...room.plaster_config,
            chapisco: { ...DEFAULT_PLASTER.chapisco, ...room.plaster_config.chapisco },
            reboco: { ...DEFAULT_PLASTER.reboco, ...room.plaster_config.reboco },
            contrapiso: { ...DEFAULT_PLASTER.contrapiso, ...room.plaster_config.contrapiso },
          }
        : DEFAULT_PLASTER,
    );
    setTiling(
      room.tiling_config
        ? {
            ...DEFAULT_TILING,
            ...room.tiling_config,
            // Cômodos antigos usavam a mesma caixa no piso e na parede
            wall_box_area_m2: room.tiling_config.wall_box_area_m2 ?? room.tiling_config.box_area_m2,
          }
        : DEFAULT_TILING,
    );
    setPainting(room.painting_config ? { ...DEFAULT_PAINTING, ...room.painting_config } : { ...DEFAULT_PAINTING, enabled: false });
  }, []);

  useEffect(() => {
    if (!open) return;
    setTemplateSlug("");
    if (initialRoom) {
      fillForm(initialRoom);
    } else {
      setName("");
      setSurfaceType("AMBIENTE");
      setWidthM("3.5");
      setLengthM("4.0");
      setHeightM("2.7");
      setOpeningsM2("3.2");
      setMasonry(DEFAULT_MASONRY);
      setPlaster(DEFAULT_PLASTER);
      setTiling(DEFAULT_TILING);
      setPainting(DEFAULT_PAINTING);
    }
  }, [open, initialRoom, fillForm]);

  const choosingTemplate = open && !initialRoom;
  useEffect(() => {
    if (!choosingTemplate || templates.length > 0) return;
    let active = true;
    api
      .listRoomTemplates()
      .then((list) => {
        if (active) setTemplates(list);
      })
      .catch(() => {
        // Sem o catálogo, o seletor não aparece e o formulário segue funcionando
      });
    return () => {
      active = false;
    };
  }, [choosingTemplate, templates.length]);

  const template = templates.find((t) => t.slug === templateSlug);

  function handleTemplateChange(slug: string) {
    setTemplateSlug(slug);
    const chosen = templates.find((t) => t.slug === slug);
    if (!chosen) return;
    // Mantém o nome que a pessoa digitou; troca só o vazio ou o do modelo anterior
    const typedName = name.trim() !== "" && name !== template?.room.name;
    fillForm(chosen.room);
    if (typedName) setName(name);
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    if (!name.trim()) return;
    setSubmitting(true);
    try {
      await onSubmit({
        name: name.trim(),
        surface_type: surfaceType,
        width_m: surfaceType === "MURO" ? Number(widthM) || 0.14 : Number(widthM) || 0,
        length_m: Math.max(0.1, Number(lengthM) || 1),
        ceiling_height_m: Math.max(0.1, Number(heightM) || 2.7),
        openings_area_m2: Math.max(0, Number(openingsM2) || 0),
        masonry_config: masonry.enabled ? masonry : { ...masonry, enabled: false },
        plaster_config: plaster.enabled ? plaster : { ...plaster, enabled: false },
        tiling_config: {
          ...tiling,
          // Um valor inválido só chega aqui com o campo oculto, fora do alcance de quem edita
          floor_reserve_boxes: isValidReserve(tiling.floor_reserve_boxes) ? tiling.floor_reserve_boxes : 0,
          wall_reserve_boxes: isValidReserve(tiling.wall_reserve_boxes) ? tiling.wall_reserve_boxes : 0,
        },
        painting_config: painting.enabled ? painting : { ...painting, enabled: false },
      });
    } finally {
      setSubmitting(false);
      onClose();
    }
  }

  return (
    <Modal
      open={open}
      title={initialRoom ? `Editar ${initialRoom.name}` : "Novo cômodo ou superfície"}
      subtitle="Informe as dimensões e ative os módulos de cálculo desejados."
      onClose={onClose}
      maxWidthClass="max-w-3xl"
    >
      <form onSubmit={handleSubmit} className="space-y-6">
        {!initialRoom && templates.length > 0 && (
          <div className="rounded-md border border-[#E2E8F0] bg-[#F8FAFC] p-4 space-y-1.5">
            <label htmlFor="room-template" className="block text-sm font-medium text-[#0F172A]">
              Usar modelo
            </label>
            <select
              id="room-template"
              value={templateSlug}
              onChange={(e) => handleTemplateChange(e.target.value)}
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
              {template
                ? `${template.description} Revise as medidas e os materiais antes de salvar.`
                : "O modelo substitui as medidas e os módulos abaixo. Nada é salvo até você confirmar."}
            </p>
          </div>
        )}

        {/* Geometry */}
        <div className="space-y-4">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <div className="sm:col-span-2 space-y-1.5">
              <label htmlFor="room-name" className="block text-sm font-medium text-[#0F172A]">
                Nome do cômodo / superfície *
              </label>
              <input
                id="room-name"
                type="text"
                required
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="Ex.: Sala de Estar, Banheiro, Muro Frontal"
                className="w-full rounded-md border border-[#CBD5E1] px-3 py-2 text-sm text-[#0F172A]"
              />
            </div>
            <div className="space-y-1.5">
              <label htmlFor="room-surface" className="block text-sm font-medium text-[#0F172A]">
                Tipo de geometria
              </label>
              <select
                id="room-surface"
                value={surfaceType}
                onChange={(e) => setSurfaceType(e.target.value as SurfaceType)}
                className="w-full rounded-md border border-[#CBD5E1] bg-white px-3 py-2 text-sm text-[#0F172A]"
              >
                <option value="AMBIENTE">Ambiente (4 paredes + piso/teto)</option>
                <option value="MURO">Muro / Parede linear</option>
              </select>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
            {surfaceType === "AMBIENTE" && (
              <div className="space-y-1.5">
                <label htmlFor="room-width" className="block text-xs font-semibold text-[#334155]">
                  Largura (m)
                </label>
                <input
                  id="room-width"
                  type="number"
                  step="0.01"
                  min="0"
                  required
                  value={widthM}
                  onChange={(e) => setWidthM(e.target.value)}
                  className="w-full rounded-md border border-[#CBD5E1] px-3 py-2 text-sm font-mono-metric text-[#0F172A]"
                />
              </div>
            )}
            <div className="space-y-1.5">
              <label htmlFor="room-length" className="block text-xs font-semibold text-[#334155]">
                {surfaceType === "MURO" ? "Extensão (m)" : "Comprimento (m)"}
              </label>
              <input
                id="room-length"
                type="number"
                step="0.01"
                min="0.1"
                required
                value={lengthM}
                onChange={(e) => setLengthM(e.target.value)}
                className="w-full rounded-md border border-[#CBD5E1] px-3 py-2 text-sm font-mono-metric text-[#0F172A]"
              />
            </div>
            <div className="space-y-1.5">
              <label htmlFor="room-height" className="block text-xs font-semibold text-[#334155]">
                {surfaceType === "MURO" ? "Altura (m)" : "Pé-direito (m)"}
              </label>
              <input
                id="room-height"
                type="number"
                step="0.01"
                min="0.1"
                required
                value={heightM}
                onChange={(e) => setHeightM(e.target.value)}
                className="w-full rounded-md border border-[#CBD5E1] px-3 py-2 text-sm font-mono-metric text-[#0F172A]"
              />
            </div>
            <div className="space-y-1.5">
              <label htmlFor="room-openings" className="block text-xs font-semibold text-[#334155]">
                Desconto de vãos (m²)
              </label>
              <input
                id="room-openings"
                type="number"
                step="0.01"
                min="0"
                value={openingsM2}
                onChange={(e) => setOpeningsM2(e.target.value)}
                className="w-full rounded-md border border-[#CBD5E1] px-3 py-2 text-sm font-mono-metric text-[#0F172A]"
              />
            </div>
          </div>
        </div>

        {/* Module A: Alvenaria */}
        <section className="rounded-md border border-[#E2E8F0] p-4 space-y-3">
          <label className="flex items-center justify-between cursor-pointer">
            <span className="text-sm font-semibold text-[#0F172A]">A. Alvenaria (Blocos e Argamassa)</span>
            <input
              type="checkbox"
              checked={masonry.enabled}
              onChange={(e) => setMasonry((prev) => ({ ...prev, enabled: e.target.checked }))}
              className="h-4 w-4 accent-[#C2410C]"
            />
          </label>
          {masonry.enabled && (
            <div className="grid grid-cols-1 gap-3 pt-2 border-t border-[#E2E8F0] sm:grid-cols-3">
              <div className="space-y-1">
                <label className="block text-xs font-medium text-[#475569]">Tipo de bloco</label>
                <select
                  value={masonry.block_type}
                  onChange={(e) =>
                    setMasonry((p) => ({ ...p, block_type: e.target.value as BlockType }))
                  }
                  className="w-full rounded-md border border-[#CBD5E1] bg-white px-2.5 py-1.5 text-sm"
                >
                  <option value="CERAMICO_9x19x19">Cerâmico 9x19x19 cm</option>
                  <option value="CERAMICO_14x19x19">Cerâmico 14x19x19 cm</option>
                  <option value="CONCRETO_14x19x39">Bloco de concreto 14x19x39 cm</option>
                  <option value="TIJOLO_MACICO">Tijolo maciço 5x10x20 cm</option>
                </select>
              </div>
              <div className="space-y-1">
                <label className="block text-xs font-medium text-[#475569]">Traço argamassa</label>
                <select
                  value={masonry.mortar_mix}
                  onChange={(e) =>
                    setMasonry((p) => ({ ...p, mortar_mix: e.target.value as MortarMix }))
                  }
                  className="w-full rounded-md border border-[#CBD5E1] bg-white px-2.5 py-1.5 text-sm"
                >
                  <option value="1:6">1:6 (cimento:areia)</option>
                  <option value="1:2:8">1:2:8 (cimento:cal:areia)</option>
                  <option value="1:1:6">1:1:6 (cimento:cal:areia)</option>
                </select>
              </div>
              <div className="space-y-1">
                <label className="block text-xs font-medium text-[#475569]">Perda (%)</label>
                <input
                  type="number"
                  min={0}
                  max={50}
                  step="0.5"
                  value={masonry.loss_pct}
                  onChange={(e) =>
                    setMasonry((p) => ({ ...p, loss_pct: Number(e.target.value) || 0 }))
                  }
                  className="w-full rounded-md border border-[#CBD5E1] px-2.5 py-1.5 text-sm font-mono-metric"
                />
              </div>
            </div>
          )}
        </section>

        {/* Module B: Revestimento de Base */}
        <section className="rounded-md border border-[#E2E8F0] p-4 space-y-3">
          <label className="flex items-center justify-between cursor-pointer">
            <span className="text-sm font-semibold text-[#0F172A]">
              B. Revestimento de Base (Chapisco, Reboco e Contrapiso)
            </span>
            <input
              type="checkbox"
              checked={plaster.enabled}
              onChange={(e) => setPlaster((prev) => ({ ...prev, enabled: e.target.checked }))}
              className="h-4 w-4 accent-[#C2410C]"
            />
          </label>
          {plaster.enabled && (
            <div className="space-y-3 pt-2 border-t border-[#E2E8F0]">
              {(["chapisco", "reboco", "contrapiso"] as const).map((layerKey) => {
                const layer = plaster[layerKey];
                const label =
                  layerKey === "chapisco"
                    ? "Chapisco"
                    : layerKey === "reboco"
                      ? "Reboco / Emboço"
                      : "Contrapiso";
                return (
                  <div
                    key={layerKey}
                    className="grid grid-cols-2 gap-2 items-end sm:grid-cols-5 bg-[#F8FAFC] p-2.5 rounded"
                  >
                    <label className="inline-flex items-center gap-2 text-xs font-semibold text-[#0F172A] pb-1.5">
                      <input
                        type="checkbox"
                        checked={layer.enabled}
                        onChange={(e) =>
                          setPlaster((p) => ({
                            ...p,
                            [layerKey]: { ...p[layerKey], enabled: e.target.checked },
                          }))
                        }
                        className="h-4 w-4 accent-[#C2410C]"
                      />
                      {label}
                    </label>
                    <div className="space-y-1">
                      <label className="block text-[11px] text-[#475569]">Espessura (mm)</label>
                      <input
                        type="number"
                        min={1}
                        max={150}
                        value={layer.thickness_mm}
                        onChange={(e) =>
                          setPlaster((p) => ({
                            ...p,
                            [layerKey]: { ...p[layerKey], thickness_mm: Number(e.target.value) || 5 },
                          }))
                        }
                        className="w-full rounded border border-[#CBD5E1] bg-white px-2 py-1 text-xs font-mono-metric"
                      />
                    </div>
                    <div className="space-y-1">
                      <label className="block text-[11px] text-[#475569]">Traço</label>
                      <select
                        value={layer.mix}
                        onChange={(e) =>
                          setPlaster((p) => ({
                            ...p,
                            [layerKey]: { ...p[layerKey], mix: e.target.value as MortarMix },
                          }))
                        }
                        className="w-full rounded border border-[#CBD5E1] bg-white px-2 py-1 text-xs"
                      >
                        <option value="1:3">1:3</option>
                        <option value="1:4">1:4</option>
                        <option value="1:6">1:6</option>
                        <option value="1:2:8">1:2:8</option>
                      </select>
                    </div>
                    {layerKey !== "contrapiso" && (
                      <div className="space-y-1">
                        <label className="block text-[11px] text-[#475569]">Faces</label>
                        <select
                          value={layer.faces}
                          onChange={(e) =>
                            setPlaster((p) => ({
                              ...p,
                              [layerKey]: { ...p[layerKey], faces: Number(e.target.value) },
                            }))
                          }
                          className="w-full rounded border border-[#CBD5E1] bg-white px-2 py-1 text-xs"
                        >
                          <option value={1}>1 face</option>
                          <option value={2}>2 faces</option>
                        </select>
                      </div>
                    )}
                  </div>
                );
              })}
              <div className="w-36 space-y-1">
                <label className="block text-xs font-medium text-[#475569]">Perda geral (%)</label>
                <input
                  type="number"
                  min={0}
                  max={50}
                  value={plaster.loss_pct}
                  onChange={(e) =>
                    setPlaster((p) => ({ ...p, loss_pct: Number(e.target.value) || 0 }))
                  }
                  className="w-full rounded-md border border-[#CBD5E1] px-2.5 py-1.5 text-sm font-mono-metric"
                />
              </div>
            </div>
          )}
        </section>

        {/* Module C: Pisos e Azulejos */}
        <section className="rounded-md border border-[#E2E8F0] p-4 space-y-3">
          <label className="flex items-center justify-between cursor-pointer">
            <span className="text-sm font-semibold text-[#0F172A]">
              C. Pisos e Azulejos (Caixas, Argamassa Colante e Rejunte)
            </span>
            <input
              type="checkbox"
              checked={tiling.enabled}
              onChange={(e) => setTiling((prev) => ({ ...prev, enabled: e.target.checked }))}
              className="h-4 w-4 accent-[#C2410C]"
            />
          </label>
          {tiling.enabled && (
            <div className="space-y-3 pt-2 border-t border-[#E2E8F0]">
              <div className="flex flex-wrap gap-5">
                <label className="inline-flex items-center gap-2 text-xs font-medium text-[#0F172A]">
                  <input
                    type="checkbox"
                    checked={tiling.floor_enabled}
                    onChange={(e) => setTiling((p) => ({ ...p, floor_enabled: e.target.checked }))}
                    className="h-4 w-4 accent-[#C2410C]"
                  />
                  Aplicar no piso
                </label>
                <label className="inline-flex items-center gap-2 text-xs font-medium text-[#0F172A]">
                  <input
                    type="checkbox"
                    checked={tiling.wall_enabled}
                    onChange={(e) => setTiling((p) => ({ ...p, wall_enabled: e.target.checked }))}
                    className="h-4 w-4 accent-[#C2410C]"
                  />
                  Aplicar nas paredes (azulejo)
                </label>
              </div>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                {tiling.floor_enabled && (
                  <TileBoxFields
                    id="floor"
                    legend="Caixas do piso"
                    boxArea={tiling.box_area_m2}
                    reserve={tiling.floor_reserve_boxes ?? 0}
                    onBoxArea={(value) => setTiling((p) => ({ ...p, box_area_m2: value }))}
                    onReserve={(value) => setTiling((p) => ({ ...p, floor_reserve_boxes: value }))}
                  />
                )}
                {tiling.wall_enabled && (
                  <TileBoxFields
                    id="wall"
                    legend="Caixas da parede"
                    boxArea={tiling.wall_box_area_m2 ?? tiling.box_area_m2}
                    reserve={tiling.wall_reserve_boxes ?? 0}
                    onBoxArea={(value) => setTiling((p) => ({ ...p, wall_box_area_m2: value }))}
                    onReserve={(value) => setTiling((p) => ({ ...p, wall_reserve_boxes: value }))}
                  />
                )}
              </div>
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
                <div className="space-y-1">
                  <label className="block text-xs font-medium text-[#475569]">Paginação</label>
                  <select
                    value={tiling.laying_pattern}
                    onChange={(e) => {
                      const pattern = e.target.value as LayingPattern;
                      setTiling((p) => ({
                        ...p,
                        laying_pattern: pattern,
                        loss_pct: pattern === "DIAGONAL" ? 15 : 10,
                      }));
                    }}
                    className="w-full rounded-md border border-[#CBD5E1] bg-white px-2.5 py-1.5 text-sm"
                  >
                    <option value="RETO">Reto (padrão 10%)</option>
                    <option value="DIAGONAL">Diagonal (padrão 15%)</option>
                  </select>
                </div>
                <div className="space-y-1">
                  <label className="block text-xs font-medium text-[#475569]">Perda/quebra (%)</label>
                  <input
                    type="number"
                    min={0}
                    max={50}
                    step="0.5"
                    value={tiling.loss_pct ?? (tiling.laying_pattern === "DIAGONAL" ? 15 : 10)}
                    onChange={(e) =>
                      setTiling((p) => ({ ...p, loss_pct: Number(e.target.value) || 0 }))
                    }
                    className="w-full rounded-md border border-[#CBD5E1] px-2.5 py-1.5 text-sm font-mono-metric"
                  />
                </div>
                <div className="space-y-1">
                  <label className="block text-xs font-medium text-[#475569]">Argamassa colante</label>
                  <select
                    value={tiling.adhesive_type}
                    onChange={(e) =>
                      setTiling((p) => ({ ...p, adhesive_type: e.target.value as AdhesiveType }))
                    }
                    className="w-full rounded-md border border-[#CBD5E1] bg-white px-2.5 py-1.5 text-sm"
                  >
                    <option value="AC-I">AC-I (interno comum)</option>
                    <option value="AC-II">AC-II (áreas úmidas/externas)</option>
                    <option value="AC-III">AC-III (porcelanato / alta aderência)</option>
                  </select>
                </div>
                <div className="space-y-1">
                  <label className="block text-xs font-medium text-[#475569]">Consumo arg. (kg/m²)</label>
                  <input
                    type="number"
                    min={1}
                    max={20}
                    step="0.5"
                    value={tiling.adhesive_consumption_kg_m2}
                    onChange={(e) =>
                      setTiling((p) => ({
                        ...p,
                        adhesive_consumption_kg_m2: Number(e.target.value) || 5,
                      }))
                    }
                    className="w-full rounded-md border border-[#CBD5E1] px-2.5 py-1.5 text-sm font-mono-metric"
                  />
                </div>
                <div className="space-y-1">
                  <label className="block text-xs font-medium text-[#475569]">Rejunte (kg/m²)</label>
                  <input
                    type="number"
                    min={0.1}
                    max={5}
                    step="0.1"
                    value={tiling.grout_consumption_kg_m2}
                    onChange={(e) =>
                      setTiling((p) => ({
                        ...p,
                        grout_consumption_kg_m2: Number(e.target.value) || 0.5,
                      }))
                    }
                    className="w-full rounded-md border border-[#CBD5E1] px-2.5 py-1.5 text-sm font-mono-metric"
                  />
                </div>
              </div>
            </div>
          )}
        </section>

        {/* Module D: Pintura */}
        <section className="rounded-md border border-[#E2E8F0] p-4 space-y-3">
          <label className="flex items-center justify-between cursor-pointer">
            <span className="text-sm font-semibold text-[#0F172A]">
              D. Pintura (Selador, Massa e Tinta em Latas 18 L / Galões 3,6 L)
            </span>
            <input
              type="checkbox"
              checked={painting.enabled}
              onChange={(e) => setPainting((prev) => ({ ...prev, enabled: e.target.checked }))}
              className="h-4 w-4 accent-[#C2410C]"
            />
          </label>
          {painting.enabled && (
            <div className="space-y-3 pt-2 border-t border-[#E2E8F0]">
              <div className="flex flex-wrap gap-5">
                <label className="inline-flex items-center gap-2 text-xs font-medium text-[#0F172A]">
                  <input
                    type="checkbox"
                    checked={painting.include_walls}
                    onChange={(e) => setPainting((p) => ({ ...p, include_walls: e.target.checked }))}
                    className="h-4 w-4 accent-[#C2410C]"
                  />
                  Paredes
                </label>
                {surfaceType === "AMBIENTE" && (
                  <label className="inline-flex items-center gap-2 text-xs font-medium text-[#0F172A]">
                    <input
                      type="checkbox"
                      checked={painting.include_ceiling}
                      onChange={(e) =>
                        setPainting((p) => ({ ...p, include_ceiling: e.target.checked }))
                      }
                      className="h-4 w-4 accent-[#C2410C]"
                    />
                    Teto
                  </label>
                )}
                <label className="inline-flex items-center gap-2 text-xs font-medium text-[#0F172A]">
                  <input
                    type="checkbox"
                    checked={painting.include_sealer}
                    onChange={(e) => setPainting((p) => ({ ...p, include_sealer: e.target.checked }))}
                    className="h-4 w-4 accent-[#C2410C]"
                  />
                  Selador / Fundo
                </label>
              </div>

              <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
                <div className="space-y-1">
                  <label className="block text-xs font-medium text-[#475569]">Demãos de tinta</label>
                  <input
                    type="number"
                    min={1}
                    max={6}
                    value={painting.coats}
                    onChange={(e) =>
                      setPainting((p) => ({ ...p, coats: Number(e.target.value) || 2 }))
                    }
                    className="w-full rounded-md border border-[#CBD5E1] px-2.5 py-1.5 text-sm font-mono-metric"
                  />
                </div>
                <div className="space-y-1">
                  <label className="block text-xs font-medium text-[#475569]">Rendimento (m²/L)</label>
                  <input
                    type="number"
                    min={2}
                    max={30}
                    step="0.5"
                    value={painting.paint_yield_m2_per_l}
                    onChange={(e) =>
                      setPainting((p) => ({
                        ...p,
                        paint_yield_m2_per_l: Number(e.target.value) || 10,
                      }))
                    }
                    className="w-full rounded-md border border-[#CBD5E1] px-2.5 py-1.5 text-sm font-mono-metric"
                  />
                </div>
                <div className="space-y-1">
                  <label className="block text-xs font-medium text-[#475569]">Massa</label>
                  <select
                    value={painting.putty_type}
                    onChange={(e) =>
                      setPainting((p) => ({ ...p, putty_type: e.target.value as PuttyType }))
                    }
                    className="w-full rounded-md border border-[#CBD5E1] bg-white px-2.5 py-1.5 text-sm"
                  >
                    <option value="MASSA_CORRIDA">Massa corrida (interna)</option>
                    <option value="MASSA_ACRILICA">Massa acrílica (úmida/externa)</option>
                    <option value="NENHUMA">Sem massa</option>
                  </select>
                </div>
                {surfaceType === "MURO" && (
                  <div className="space-y-1">
                    <label className="block text-xs font-medium text-[#475569]">Faces pintadas</label>
                    <select
                      value={painting.wall_faces}
                      onChange={(e) =>
                        setPainting((p) => ({ ...p, wall_faces: Number(e.target.value) }))
                      }
                      className="w-full rounded-md border border-[#CBD5E1] bg-white px-2.5 py-1.5 text-sm"
                    >
                      <option value={1}>1 face</option>
                      <option value={2}>2 faces</option>
                    </select>
                  </div>
                )}
                <div className="space-y-1">
                  <label className="block text-xs font-medium text-[#475569]">Perda (%)</label>
                  <input
                    type="number"
                    min={0}
                    max={50}
                    step="0.5"
                    value={painting.loss_pct}
                    onChange={(e) =>
                      setPainting((p) => ({ ...p, loss_pct: Number(e.target.value) || 0 }))
                    }
                    className="w-full rounded-md border border-[#CBD5E1] px-2.5 py-1.5 text-sm font-mono-metric"
                  />
                </div>
              </div>
            </div>
          )}
        </section>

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
            disabled={submitting || !name.trim()}
            className="rounded-md bg-[#C2410C] px-4 py-2 text-sm font-semibold text-white hover:bg-[#9A3412] disabled:opacity-60 cursor-pointer"
          >
            {submitting ? "Calculando e salvando..." : initialRoom ? "Salvar cômodo" : "Adicionar cômodo"}
          </button>
        </div>
      </form>
    </Modal>
  );
}
