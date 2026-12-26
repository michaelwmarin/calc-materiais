"use client";

import { useRef, useState, type FormEvent } from "react";
import { Scales } from "@phosphor-icons/react";
import { ComparisonResult } from "@/components/compare/ComparisonResult";
import { ScenarioFields } from "@/components/compare/ScenarioFields";
import {
  buildScenarios,
  describeScenario,
  presetApplies,
  PRESETS,
  scenarioPayload,
  type Measures,
  type PresetId,
} from "@/components/compare/scenarios";
import { NumberField } from "@/components/room-form/NumberField";
import { api, ApiError } from "@/lib/api";
import type { Prices, Side } from "@/lib/pricing";
import type { ComparisonPayload, ComparisonResponse, RoomItem } from "@/types/domain";

interface ScenarioComparatorProps {
  projectId: string;
  rooms: RoomItem[];
  initialRoom: RoomItem;
}

interface Compared {
  response: ComparisonResponse;
  labels: Record<Side, string>;
  /** O que foi enviado: serve para avisar que os campos mudaram depois. */
  sent: string;
}

const SIDES = ["a", "b"] as const;

function measuresOf(room: RoomItem): Measures {
  return { widthM: room.width_m, lengthM: room.length_m, heightM: room.ceiling_height_m };
}

export function ScenarioComparator({ projectId, rooms, initialRoom }: ScenarioComparatorProps) {
  const [room, setRoom] = useState(initialRoom);
  const [measures, setMeasures] = useState(() => measuresOf(initialRoom));
  const [preset, setPreset] = useState<PresetId>("blocks");
  const [scenarios, setScenarios] = useState(() => buildScenarios("blocks", initialRoom));
  const [editing, setEditing] = useState<Side>("a");
  const [useLoss, setUseLoss] = useState(false);
  const [lossPct, setLossPct] = useState(10);
  const [prices, setPrices] = useState<Prices>({});
  const [compared, setCompared] = useState<Compared | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const sending = useRef(false);
  const [error, setError] = useState<string | null>(null);
  const form = useRef<HTMLFormElement>(null);

  const isWall = room.surface_type === "MURO";
  const payload: ComparisonPayload = {
    a: scenarioPayload(room, measures, scenarios.a),
    b: scenarioPayload(room, measures, scenarios.b),
    loss_override_pct: useLoss ? lossPct : null,
  };
  const outdated = compared !== null && compared.sent !== JSON.stringify(payload);

  function start(nextPreset: PresetId, nextRoom: RoomItem) {
    const applied = presetApplies(nextPreset, nextRoom.surface_type) ? nextPreset : "custom";
    setPreset(applied);
    setScenarios(buildScenarios(applied, nextRoom));
    setEditing("a");
    setError(null);
  }

  /** O cenário que sai da tela não teria como mostrar um campo inválido depois. */
  function edit(side: Side) {
    if (side !== editing && form.current?.reportValidity()) setEditing(side);
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    if (sending.current) return;
    sending.current = true;
    setSubmitting(true);
    setError(null);
    const label = (side: Side) => {
      const detail = describeScenario(preset, scenarios[side]);
      return `${side.toUpperCase()}${detail && `: ${detail}`}`;
    };
    try {
      const response = await api.compareScenarios(projectId, payload);
      setCompared({ response, labels: { a: label("a"), b: label("b") }, sent: JSON.stringify(payload) });
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.status === 429
            ? "Muitas comparações em pouco tempo. Aguarde um minuto e tente de novo."
            : err.message
          : "Não foi possível comparar. Verifique a conexão e tente de novo.",
      );
    } finally {
      sending.current = false;
      setSubmitting(false);
    }
  }

  return (
    <div className="space-y-6">
      <form ref={form} onSubmit={handleSubmit} className="space-y-5 rounded-lg border border-[#E2E8F0] bg-white p-4 sm:p-5">
        <section className="space-y-3">
          <div className="min-w-0 space-y-1.5">
            <label htmlFor="compare-room" className="block text-sm font-semibold text-[#0F172A]">
              Cômodo de partida
            </label>
            <select
              id="compare-room"
              value={room.id}
              onChange={(e) => {
                const next = rooms.find((r) => r.id === e.target.value) ?? room;
                setRoom(next);
                setMeasures(measuresOf(next));
                start(preset, next);
              }}
              className="w-full rounded-md border border-[#CBD5E1] bg-white px-3 py-2 text-sm sm:max-w-md"
            >
              {rooms.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.name}
                </option>
              ))}
            </select>
          </div>
          <div key={room.id} className="grid grid-cols-2 gap-3 sm:max-w-md sm:grid-cols-3">
            {!isWall && (
              <NumberField
                id="compare-width"
                label="Largura (m)"
                value={measures.widthM}
                min={0.01}
                max={500}
                onChange={(widthM) => setMeasures((prev) => ({ ...prev, widthM }))}
              />
            )}
            <NumberField
              id="compare-length"
              label={isWall ? "Extensão (m)" : "Comprimento (m)"}
              value={measures.lengthM}
              min={0.01}
              max={500}
              onChange={(lengthM) => setMeasures((prev) => ({ ...prev, lengthM }))}
            />
            <NumberField
              id="compare-height"
              label={isWall ? "Altura (m)" : "Pé-direito (m)"}
              value={measures.heightM}
              min={0.01}
              max={30}
              onChange={(heightM) => setMeasures((prev) => ({ ...prev, heightM }))}
            />
          </div>
          <p className="text-xs text-[#475569]">
            As medidas valem para os dois cenários, com os vãos já cadastrados. O cômodo da obra não é alterado.
          </p>
        </section>

        <fieldset className="min-w-0 space-y-2">
          <legend className="text-sm font-semibold text-[#0F172A]">O que comparar</legend>
          <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-4">
            {PRESETS.map(({ id, label }) => (
              <button
                key={id}
                type="button"
                aria-pressed={preset === id}
                disabled={!presetApplies(id, room.surface_type)}
                onClick={() => start(id, room)}
                className={`rounded-md border px-3 py-2 text-left text-sm font-medium cursor-pointer disabled:cursor-not-allowed disabled:opacity-50 ${
                  preset === id
                    ? "border-[#C2410C] bg-[#FFF7ED] text-[#C2410C]"
                    : "border-[#CBD5E1] text-[#0F172A] hover:bg-[#F1F5F9]"
                }`}
              >
                {label}
              </button>
            ))}
          </div>
          <p className="text-xs text-[#475569]">{PRESETS.find(({ id }) => id === preset)?.hint}</p>
        </fieldset>

        <section className="space-y-3">
          <div className="grid grid-cols-2 gap-2">
            {SIDES.map((side) => (
              <button
                key={side}
                type="button"
                aria-pressed={editing === side}
                onClick={() => edit(side)}
                className={`min-w-0 rounded-md border px-3 py-2 text-left cursor-pointer ${
                  editing === side ? "border-[#0F766E] bg-[#F0FDFA]" : "border-[#CBD5E1] hover:bg-[#F1F5F9]"
                }`}
              >
                <span className="block text-sm font-semibold text-[#0F172A]">Cenário {side.toUpperCase()}</span>
                <span className="block break-words text-xs text-[#475569]">
                  {describeScenario(preset, scenarios[side]) || (editing === side ? "Editando" : "Toque para editar")}
                </span>
              </button>
            ))}
          </div>
          <ScenarioFields
            key={`${room.id}-${preset}-${editing}`}
            preset={preset}
            scenario={scenarios[editing]}
            surfaceType={room.surface_type}
            onChange={(update) => setScenarios((prev) => ({ ...prev, [editing]: update(prev[editing]) }))}
          />
        </section>

        <div className="flex flex-wrap items-end gap-3">
          <label className="inline-flex items-center gap-2 py-1.5 text-sm text-[#0F172A] cursor-pointer">
            <input
              type="checkbox"
              checked={useLoss}
              onChange={(e) => setUseLoss(e.target.checked)}
              className="h-4 w-4 accent-[#C2410C]"
            />
            Usar a mesma perda em tudo
          </label>
          {useLoss && (
            <div className="w-28">
              <NumberField id="compare-loss" label="Perda (%)" value={lossPct} min={0} max={50} step="0.5" onChange={setLossPct} />
            </div>
          )}
        </div>

        {error && (
          <p role="alert" className="rounded-md border border-[#FECACA] bg-[#FEF2F2] px-4 py-3 text-sm text-[#B91C1C]">
            {error}
          </p>
        )}
        <button
          type="submit"
          disabled={submitting}
          className="inline-flex w-full items-center justify-center gap-2 rounded-md bg-[#C2410C] px-5 py-2 text-sm font-semibold text-white hover:bg-[#9A3412] disabled:opacity-60 cursor-pointer sm:w-auto"
        >
          <Scales size={18} />
          {submitting ? "Comparando..." : "Comparar"}
        </button>
      </form>

      {compared && (
        <section aria-label="Resultado da comparação" className="space-y-4">
          {outdated && (
            <p className="rounded-md border border-[#FDE68A] bg-[#FFFBEB] px-4 py-3 text-sm text-[#92400E]">
              Os cenários mudaram depois deste resultado. Clique em Comparar para atualizar.
            </p>
          )}
          <ComparisonResult
            result={compared.response}
            labels={compared.labels}
            prices={prices}
            onPricesChange={setPrices}
          />
        </section>
      )}
    </div>
  );
}
