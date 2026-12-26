"use client";

import { useCallback, useEffect, useRef, useState, type FormEvent, type SetStateAction } from "react";
import { Modal } from "@/components/Modal";
import {
  cleanExtras,
  cleanReserves,
  DEFAULT_EXTRAS,
  DEFAULT_MASONRY,
  DEFAULT_PAINTING,
  DEFAULT_PLASTER,
  DEFAULT_TILING,
  fillExtras,
  fillMasonry,
  fillPainting,
  fillPlaster,
  fillTiling,
  type FormExtras,
} from "@/components/room-form/defaults";
import { DrywallCeilingFields } from "@/components/room-form/DrywallCeilingFields";
import { FinishesFields } from "@/components/room-form/FinishesFields";
import {
  DEFAULT_GEOMETRY,
  fillGeometry,
  GeometryFields,
  type RoomGeometry,
} from "@/components/room-form/GeometryFields";
import { MasonryFields } from "@/components/room-form/MasonryFields";
import { OpeningsFields } from "@/components/room-form/OpeningsFields";
import { PaintingFields } from "@/components/room-form/PaintingFields";
import { PlasterFields } from "@/components/room-form/PlasterFields";
import { TemplatePicker } from "@/components/room-form/TemplatePicker";
import { TilingFields } from "@/components/room-form/TilingFields";
import { WaterproofingFields } from "@/components/room-form/WaterproofingFields";
import { api, ApiError } from "@/lib/api";
import type {
  MasonryConfig,
  PaintingConfig,
  PlasterConfig,
  RoomItem,
  RoomPayload,
  RoomTemplate,
  TilingConfig,
} from "@/types/domain";

interface RoomFormModalProps {
  open: boolean;
  initialRoom?: RoomItem | null;
  onClose: () => void;
  /** Uma falha ao salvar fica no formulário, aberto e com o que foi digitado. */
  onSubmit: (payload: RoomPayload) => Promise<void>;
}

export function RoomFormModal({ open, initialRoom, onClose, onSubmit }: RoomFormModalProps) {
  const [geometry, setGeometry] = useState<RoomGeometry>(DEFAULT_GEOMETRY);
  const [masonry, setMasonry] = useState<MasonryConfig>(DEFAULT_MASONRY);
  const [plaster, setPlaster] = useState<PlasterConfig>(DEFAULT_PLASTER);
  const [tiling, setTiling] = useState<TilingConfig>(DEFAULT_TILING);
  const [painting, setPainting] = useState<PaintingConfig>(DEFAULT_PAINTING);
  const [extras, setExtras] = useState<FormExtras>(DEFAULT_EXTRAS);
  const [submitting, setSubmitting] = useState(false);
  // Vale na hora: o estado só muda no próximo render, e um clique duplo enviaria duas vezes
  const sending = useRef(false);
  const [error, setError] = useState<string | null>(null);
  const [templates, setTemplates] = useState<RoomTemplate[]>([]);
  const [template, setTemplate] = useState<RoomTemplate>();

  const fillForm = useCallback((room: RoomPayload) => {
    setGeometry(fillGeometry(room));
    setMasonry(fillMasonry(room.masonry_config));
    setPlaster(fillPlaster(room.plaster_config));
    setTiling(fillTiling(room.tiling_config));
    setPainting(fillPainting(room.painting_config));
    setExtras(fillExtras(room.extras_config));
  }, []);

  useEffect(() => {
    if (!open) return;
    setError(null);
    setTemplate(undefined);
    if (initialRoom) {
      fillForm(initialRoom);
    } else {
      setGeometry(DEFAULT_GEOMETRY);
      setMasonry(DEFAULT_MASONRY);
      setPlaster(DEFAULT_PLASTER);
      setTiling(DEFAULT_TILING);
      setPainting(DEFAULT_PAINTING);
      setExtras(DEFAULT_EXTRAS);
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

  function changeGeometry(changes: Partial<RoomGeometry>) {
    setGeometry((prev) => ({ ...prev, ...changes }));
  }

  function changeExtras(changes: Partial<FormExtras>) {
    setExtras((prev) => ({ ...prev, ...changes }));
  }

  /** Altera um só dos módulos guardados nos extras. */
  function extrasSetter<K extends "finishes" | "waterproofing" | "drywall_ceiling">(key: K) {
    return (action: SetStateAction<FormExtras[K]>) =>
      setExtras((prev) => ({ ...prev, [key]: typeof action === "function" ? action(prev[key]) : action }));
  }

  function handleTemplateChange(chosen: RoomTemplate | undefined) {
    setTemplate(chosen);
    if (!chosen) return;
    // Mantém o nome que a pessoa digitou; troca só o vazio ou o do modelo anterior
    const { name } = geometry;
    const typedName = name.trim() !== "" && name !== template?.room.name;
    fillForm(chosen.room);
    if (typedName) changeGeometry({ name });
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    const { name, surfaceType, widthM, lengthM, heightM, openingsM2 } = geometry;
    if (sending.current || !name.trim()) return;
    sending.current = true;
    setSubmitting(true);
    setError(null);
    try {
      await onSubmit({
        name: name.trim(),
        surface_type: surfaceType,
        width_m: surfaceType === "MURO" ? Number(widthM) || 0.14 : Number(widthM) || 0,
        length_m: Math.max(0.1, Number(lengthM) || 1),
        ceiling_height_m: Math.max(0.1, Number(heightM) || 2.7),
        openings_area_m2: Math.max(0, Number(openingsM2) || 0),
        masonry_config: masonry,
        plaster_config: plaster,
        tiling_config: cleanReserves(tiling),
        painting_config: painting,
        extras_config: cleanExtras(extras),
      });
      onClose();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Erro ao salvar cômodo. Tente de novo.");
    } finally {
      sending.current = false;
      setSubmitting(false);
    }
  }

  /** Fechar durante o envio esconderia uma falha, junto com o que foi digitado. */
  function handleClose() {
    if (!sending.current) onClose();
  }

  return (
    <Modal
      open={open}
      title={initialRoom ? `Editar ${initialRoom.name}` : "Novo cômodo ou superfície"}
      subtitle="Informe as dimensões e ative os módulos de cálculo desejados."
      onClose={handleClose}
      maxWidthClass="max-w-3xl"
    >
      <form onSubmit={handleSubmit} className="space-y-6">
        {!initialRoom && templates.length > 0 && (
          <TemplatePicker templates={templates} selected={template} onSelect={handleTemplateChange} />
        )}
        <GeometryFields
          geometry={geometry}
          onChange={changeGeometry}
          openingsFromList={extras.openings.length > 0 && extras.openings_source === "LISTA"}
        />
        <OpeningsFields extras={extras} manualArea={geometry.openingsM2} onChange={changeExtras} />
        <MasonryFields config={masonry} setConfig={setMasonry} />
        <PlasterFields config={plaster} setConfig={setPlaster} />
        <TilingFields config={tiling} setConfig={setTiling} />
        <PaintingFields config={painting} setConfig={setPainting} surfaceType={geometry.surfaceType} />
        <FinishesFields
          config={extras.finishes}
          setConfig={extrasSetter("finishes")}
          openings={extras.openings}
          surfaceType={geometry.surfaceType}
        />
        <WaterproofingFields
          config={extras.waterproofing}
          setConfig={extrasSetter("waterproofing")}
          openings={extras.openings}
          surfaceType={geometry.surfaceType}
          hasScreed={plaster.enabled && plaster.contrapiso.enabled}
        />
        <DrywallCeilingFields
          config={extras.drywall_ceiling}
          setConfig={extrasSetter("drywall_ceiling")}
          surfaceType={geometry.surfaceType}
        />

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
            onClick={handleClose}
            disabled={submitting}
            className="rounded-md border border-[#CBD5E1] px-4 py-2 text-sm font-medium text-[#475569] hover:bg-[#F1F5F9] disabled:opacity-60 cursor-pointer"
          >
            Cancelar
          </button>
          <button
            type="submit"
            disabled={submitting || !geometry.name.trim()}
            className="rounded-md bg-[#C2410C] px-4 py-2 text-sm font-semibold text-white hover:bg-[#9A3412] disabled:opacity-60 cursor-pointer"
          >
            {submitting ? "Calculando e salvando..." : initialRoom ? "Salvar cômodo" : "Adicionar cômodo"}
          </button>
        </div>
      </form>
    </Modal>
  );
}
