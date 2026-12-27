"use client";

import { useCallback, useEffect, useState } from "react";
import { FileCsv, FilePdf, Info, SlidersHorizontal, WarningCircle } from "@phosphor-icons/react";
import { CopyWhatsAppButton } from "@/components/CopyWhatsAppButton";
import { ShoppingListCard, ShoppingListRow } from "@/components/ShoppingListRow";
import { StageFilter } from "@/components/StageFilter";
import { api, ApiError } from "@/lib/api";
import { formatNumber } from "@/lib/format";
import type { GlobalLoss } from "@/lib/loss";
import type { ConstructionStage, ShoppingListCategoryGroup, ShoppingListResponse } from "@/types/domain";

interface ShoppingListPanelProps {
  projectId: string;
  refreshKey: number;
  globalLoss: GlobalLoss;
  onGlobalLossChange: (value: GlobalLoss) => void;
}

function itemKey(group: ShoppingListCategoryGroup, index: number): string {
  return `${group.category}-${group.items[index].material}-${index}`;
}

export function ShoppingListPanel({
  projectId,
  refreshKey,
  globalLoss,
  onGlobalLossChange,
}: ShoppingListPanelProps) {
  const [data, setData] = useState<ShoppingListResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [expanded, setExpanded] = useState<ReadonlySet<string>>(new Set());
  const [showManualCopy, setShowManualCopy] = useState(false);
  const [stage, setStage] = useState<ConstructionStage | null>(null);

  const toggleMemory = (key: string) => {
    setExpanded((prev) => {
      const next = new Set(prev);
      if (!next.delete(key)) {
        next.add(key);
      }
      return next;
    });
  };

  const effectiveOverride = globalLoss.enabled ? globalLoss.pct : null;

  const fetchList = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.getShoppingList(projectId, effectiveOverride);
      setData(res);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Erro ao gerar lista de compras.");
    } finally {
      setLoading(false);
    }
  }, [projectId, effectiveOverride]);

  useEffect(() => {
    void fetchList();
  }, [fetchList, refreshKey]);

  // Uma etapa que saiu da obra (cômodo excluído, módulo desligado) volta para "Todas"
  const stages = data?.stages ?? [];
  const stageSummary = stages.find((s) => s.stage === stage) ?? null;
  const activeStage = stageSummary?.stage ?? null;
  const groups = (data?.categories ?? []).filter(
    (group) => !activeStage || group.items[0]?.stage === activeStage,
  );
  const cementText = stageSummary ? stageSummary.cement_hint : data?.cement_note;

  const notes = [
    !activeStage || activeStage === "CONCRETO" ? data?.structural_note : null,
    !activeStage || activeStage === "TELHADO" ? data?.roof_note : null,
  ].filter((note) => !!note);

  // Só copia a lista que está na tela: nada durante o recálculo ou depois de um erro
  const whatsappText = loading || error ? null : ((stageSummary ?? data)?.whatsapp_text ?? null);
  const csvUrl = api.getExportUrl(projectId, "csv", effectiveOverride, activeStage);
  const pdfUrl = api.getExportUrl(projectId, "pdf", effectiveOverride, activeStage);

  return (
    <div className="space-y-5">
      {/* Controls bar */}
      <div className="rounded-lg border border-[#E2E8F0] bg-white p-4 flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
        <div className="flex flex-wrap items-center gap-4">
          <div className="flex items-center gap-2 text-sm font-semibold text-[#0F172A]">
            <SlidersHorizontal size={18} className="text-[#C2410C]" />
            <span>Margem de perda:</span>
          </div>
          <label className="inline-flex items-center gap-2 text-sm text-[#334155] cursor-pointer">
            <input
              type="checkbox"
              checked={globalLoss.enabled}
              onChange={(e) => onGlobalLossChange({ ...globalLoss, enabled: e.target.checked })}
              className="h-4 w-4 accent-[#C2410C]"
            />
            Aplicar % global sobre toda a obra
          </label>
          {globalLoss.enabled && (
            <div className="flex items-center gap-3">
              <input
                type="range"
                min={0}
                max={35}
                step={1}
                value={globalLoss.pct}
                onChange={(e) => onGlobalLossChange({ ...globalLoss, pct: Number(e.target.value) })}
                className="w-32 accent-[#C2410C]"
                aria-label="Percentual de perda global"
              />
              <span className="rounded bg-[#FFF7ED] px-2.5 py-1 text-xs font-bold font-mono-metric text-[#C2410C]">
                {globalLoss.pct}%
              </span>
            </div>
          )}
          {globalLoss.enabled && (
            <p className="basis-full text-xs text-[#475569]">
              Não muda soleiras e peitoris comprados por peça, que ficam com a perda própria.
            </p>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <CopyWhatsAppButton text={whatsappText} onBlocked={() => setShowManualCopy(true)} />
          <a
            href={csvUrl}
            className="inline-flex items-center gap-1.5 rounded-md border border-[#CBD5E1] bg-white px-3.5 py-2 text-sm font-semibold text-[#0F172A] hover:bg-[#F1F5F9] whitespace-nowrap"
          >
            <FileCsv size={18} className="text-[#0F766E]" />
            Exportar CSV
          </a>
          <a
            href={pdfUrl}
            className="inline-flex items-center gap-1.5 rounded-md bg-[#C2410C] px-3.5 py-2 text-sm font-semibold text-white hover:bg-[#9A3412] whitespace-nowrap"
          >
            <FilePdf size={18} />
            Exportar PDF Técnico
          </a>
        </div>
      </div>

      {stages.length > 1 && <StageFilter stages={stages} value={activeStage} onChange={setStage} />}

      {showManualCopy && whatsappText && (
        <div className="rounded-md border border-[#CBD5E1] bg-white p-4 space-y-2">
          <div className="flex items-center justify-between gap-4 text-sm text-[#334155]">
            <label htmlFor="whatsapp-text">
              O navegador bloqueou a cópia. Selecione o texto e copie manualmente:
            </label>
            <button
              type="button"
              onClick={() => setShowManualCopy(false)}
              className="text-xs font-semibold text-[#64748B] hover:text-[#0F172A] cursor-pointer"
            >
              Fechar
            </button>
          </div>
          <textarea
            id="whatsapp-text"
            readOnly
            rows={8}
            value={whatsappText}
            onFocus={(e) => e.target.select()}
            className="w-full rounded-md border border-[#CBD5E1] p-3 text-base sm:text-sm text-[#0F172A]"
          />
        </div>
      )}

      {error && (
        <div className="rounded-md border border-[#FECACA] bg-[#FEF2F2] px-4 py-3 text-sm text-[#B91C1C]">
          {error}
        </div>
      )}

      {loading ? (
        <div className="rounded-lg border border-[#E2E8F0] bg-white p-6 space-y-3">
          <div className="h-5 w-48 rounded bg-[#E2E8F0] animate-pulse" />
          <div className="h-10 w-full rounded bg-[#F1F5F9] animate-pulse" />
          <div className="h-10 w-full rounded bg-[#F1F5F9] animate-pulse" />
        </div>
      ) : !data || data.items.length === 0 ? (
        <div className="rounded-lg border border-dashed border-[#CBD5E1] bg-white p-10 text-center text-sm text-[#475569]">
          Nenhum item calculado ainda. Adicione cômodos e habilite ao menos um módulo de cálculo
          (Alvenaria, Revestimento, Impermeabilização, Pisos/Azulejos, Forro ou Parede de Drywall,
          Rodapés ou Pintura), ou cadastre concreto ou telhado em Fora dos Cômodos.
        </div>
      ) : (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <div className="rounded-lg border border-[#E2E8F0] bg-white p-4">
              <div className="text-xs font-medium text-[#64748B]">Cômodos / Superfícies</div>
              <div className="mt-1 text-2xl font-bold font-mono-metric text-[#0F172A]">
                {data.room_count}
              </div>
            </div>
            <div className="rounded-lg border border-[#E2E8F0] bg-white p-4">
              <div className="text-xs font-medium text-[#64748B]">Área líquida de paredes</div>
              <div className="mt-1 text-2xl font-bold font-mono-metric text-[#0F172A]">
                {formatNumber(data.total_wall_area_m2)} m²
              </div>
            </div>
            <div className="rounded-lg border border-[#E2E8F0] bg-white p-4">
              <div className="text-xs font-medium text-[#64748B]">Área total de pisos</div>
              <div className="mt-1 text-2xl font-bold font-mono-metric text-[#0F172A]">
                {formatNumber(data.total_floor_area_m2)} m²
              </div>
            </div>
          </div>

          {notes.map((note) => (
            <p
              key={note}
              className="flex items-start gap-3 rounded-lg border border-[#FDE68A] bg-[#FFFBEB] p-4 text-sm text-[#92400E]"
            >
              <WarningCircle size={18} className="mt-0.5 shrink-0" />
              {note}
            </p>
          ))}

          <div className="space-y-4">
            {groups.map((group) => (
              <div
                key={group.category}
                className="overflow-hidden rounded-lg border border-[#E2E8F0] bg-white"
              >
                <div className="border-b border-[#E2E8F0] bg-[#F8FAFC] px-4 py-3 flex items-center justify-between">
                  <h3 className="text-sm font-bold text-[#0F172A]">{group.category}</h3>
                  <span className="text-xs font-medium text-[#64748B]">
                    {group.items.length} {group.items.length === 1 ? "item" : "itens"}
                  </span>
                </div>
                <ul className="space-y-3 bg-[#F8FAFC] p-3 md:hidden">
                  {group.items.map((item, idx) => {
                    const key = itemKey(group, idx);
                    return (
                      <ShoppingListCard
                        key={key}
                        item={item}
                        isOpen={expanded.has(key)}
                        onToggle={() => toggleMemory(key)}
                        stageLabel={activeStage ? undefined : group.category}
                      />
                    );
                  })}
                </ul>
                <table className="hidden w-full divide-y divide-[#E2E8F0] text-sm md:table">
                  <thead className="text-left text-xs font-semibold uppercase tracking-wider text-[#64748B]">
                    <tr>
                      <th className="px-4 py-2.5">Material</th>
                      <th className="px-4 py-2.5">Especificação / Embalagem</th>
                      <th className="px-4 py-2.5 text-right">Quantidade</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#E2E8F0]">
                    {group.items.map((item, idx) => {
                      const key = itemKey(group, idx);
                      return (
                        <ShoppingListRow
                          key={key}
                          item={item}
                          isOpen={expanded.has(key)}
                          onToggle={() => toggleMemory(key)}
                        />
                      );
                    })}
                  </tbody>
                </table>
              </div>
            ))}
          </div>

          {cementText && (
            <div className="rounded-lg border border-[#99F6E4] bg-[#F0FDFA] p-4 flex items-start gap-3 text-sm text-[#115E59]">
              <Info size={18} className="text-[#0F766E] shrink-0 mt-0.5" />
              <p>{cementText}</p>
            </div>
          )}

          <div className="rounded-lg border border-[#CBD5E1] bg-[#F8FAFC] p-4 flex items-start gap-3 text-xs text-[#475569]">
            <Info size={18} className="text-[#0F766E] shrink-0 mt-0.5" />
            <p>
              <strong>Referência normativa:</strong> Os quantitativos são estimativas de planejamento
              sujeitas às especificações dos fabricantes e às normas técnicas vigentes —{" "}
              <strong>ABNT NBR 15575</strong> (Desempenho de edificações habitacionais) e{" "}
              <strong>ABNT NBR 16280</strong> (Reformas em edificações).
            </p>
          </div>
        </>
      )}
    </div>
  );
}
