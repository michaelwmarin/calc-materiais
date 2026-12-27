"use client";

import { useEffect, useMemo, useRef, useState, type FormEvent } from "react";
import { Calculator } from "@phosphor-icons/react";
import { ScenarioFields } from "@/components/compare/ScenarioFields";
import type { Scenario } from "@/components/compare/scenarios";
import { QuickResult } from "@/components/quick-calculator/QuickResult";
import {
  DEFAULT_EXTRAS,
  DEFAULT_MASONRY,
  DEFAULT_PAINTING,
  DEFAULT_PLASTER,
  DEFAULT_TILING,
} from "@/components/room-form/defaults";
import { DEFAULT_GEOMETRY, GeometryFields, type RoomGeometry } from "@/components/room-form/GeometryFields";
import { OpeningsFields } from "@/components/room-form/OpeningsFields";
import { buildRoomPayload, openingsProblem, planInputOf } from "@/components/room-form/payload";
import { RoomPlan } from "@/components/RoomPlan";
import { api, ApiError } from "@/lib/api";
import type { PublicCalculation } from "@/types/domain";

interface Calculated {
  response: PublicCalculation;
  /** O que foi enviado: serve para avisar que os campos mudaram depois. */
  sent: string;
}

function waitText(seconds: number | null): string {
  if (!seconds) return "Aguarde um minuto";
  if (seconds < 60) return `Aguarde ${seconds} ${seconds === 1 ? "segundo" : "segundos"}`;
  const minutes = Math.ceil(seconds / 60);
  return `Aguarde cerca de ${minutes} ${minutes === 1 ? "minuto" : "minutos"}`;
}

function describeError(err: unknown): string {
  if (!(err instanceof ApiError)) return "Não foi possível calcular. Verifique a conexão e tente de novo.";
  if (err.status === 429) {
    return `Muitos cálculos em pouco tempo. ${waitText(err.retryAfter)} e tente de novo. Seus dados continuam no formulário.`;
  }
  if (err.status === 404) return "A calculadora rápida foi desativada. Entre na sua conta para calcular.";
  if (err.status >= 500) {
    return "O servidor não conseguiu calcular agora. Tente de novo em instantes. Seus dados continuam no formulário.";
  }
  return err.message;
}

/** Os mesmos campos do cômodo de uma obra, com um só envio por clique e sem nada salvo. */
export function QuickCalculator({ allowRegistration }: { allowRegistration: boolean }) {
  const [geometry, setGeometry] = useState<RoomGeometry>({ ...DEFAULT_GEOMETRY, name: "Meu cômodo" });
  const [modules, setModules] = useState<Scenario>({
    masonry: DEFAULT_MASONRY,
    plaster: DEFAULT_PLASTER,
    tiling: DEFAULT_TILING,
    painting: DEFAULT_PAINTING,
    extras: DEFAULT_EXTRAS,
  });
  const [calculated, setCalculated] = useState<Calculated | null>(null);
  const [submitting, setSubmitting] = useState(false);
  // Vale na hora: o estado só muda no próximo render, e um clique duplo enviaria duas vezes
  const sending = useRef(false);
  const [error, setError] = useState<string | null>(null);
  const openingsSection = useRef<HTMLFieldSetElement>(null);
  const result = useRef<HTMLElement>(null);

  const { extras, tiling } = modules;
  const plan = useMemo(
    () => planInputOf(geometry, extras.openings, extras.openings_source, tiling),
    [geometry, extras.openings, extras.openings_source, tiling],
  );
  const payload = buildRoomPayload(geometry, modules);
  const outdated = calculated !== null && calculated.sent !== JSON.stringify(payload);

  const response = calculated?.response;
  useEffect(() => {
    if (!response) return;
    result.current?.focus({ preventScroll: true });
    result.current?.scrollIntoView({ block: "start" });
  }, [response]);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    if (sending.current) return;
    const problem = payload.name ? openingsProblem(plan) : "Dê um nome ao cômodo.";
    if (problem) {
      setError(problem);
      return;
    }
    sending.current = true;
    setSubmitting(true);
    setError(null);
    try {
      setCalculated({ response: await api.calculatePublicRoom(payload), sent: JSON.stringify(payload) });
    } catch (err) {
      setError(describeError(err));
    } finally {
      sending.current = false;
      setSubmitting(false);
    }
  }

  return (
    <>
      <form
        onSubmit={handleSubmit}
        className="space-y-6 rounded-lg border border-[#E2E8F0] bg-white p-4 sm:p-6"
      >
        <GeometryFields
          geometry={geometry}
          onChange={(changes) => setGeometry((prev) => ({ ...prev, ...changes }))}
          openingsFromList={extras.openings.length > 0 && extras.openings_source === "LISTA"}
        />
        <OpeningsFields
          extras={extras}
          manualArea={geometry.openingsM2}
          walls={plan}
          sectionRef={openingsSection}
          onChange={(changes) => setModules((prev) => ({ ...prev, extras: { ...prev.extras, ...changes } }))}
        />
        <section aria-label="Prévia 2D" className="space-y-3 rounded-md border border-[#E2E8F0] p-4">
          <div className="text-sm font-semibold text-[#0F172A]">Prévia 2D</div>
          <RoomPlan name={geometry.name.trim()} input={plan} />
        </section>
        <ScenarioFields
          preset="custom"
          scenario={modules}
          surfaceType={geometry.surfaceType}
          onChange={setModules}
        />

        {error && (
          <p
            role="alert"
            className="rounded-md border border-[#FECACA] bg-[#FEF2F2] px-4 py-3 text-sm text-[#B91C1C]"
          >
            {error}
          </p>
        )}
        <button
          type="submit"
          disabled={submitting}
          className="inline-flex w-full items-center justify-center gap-2 rounded-md bg-[#C2410C] px-5 py-2.5 text-sm font-semibold text-white hover:bg-[#9A3412] disabled:opacity-60 cursor-pointer sm:w-auto"
        >
          <Calculator size={18} />
          {submitting ? "Calculando..." : "Calcular materiais"}
        </button>
      </form>

      {response && (
        <section
          ref={result}
          tabIndex={-1}
          aria-label="Materiais do cômodo"
          className="scroll-mt-4 space-y-4 focus:outline-none"
        >
          {outdated && (
            <p className="rounded-md border border-[#FDE68A] bg-[#FFFBEB] px-4 py-3 text-sm text-[#92400E]">
              Os campos mudaram depois deste resultado. Clique em Calcular materiais para atualizar.
            </p>
          )}
          <QuickResult result={response} allowRegistration={allowRegistration} />
        </section>
      )}
    </>
  );
}
