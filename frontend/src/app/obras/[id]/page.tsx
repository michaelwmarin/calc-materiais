"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import {
  ArrowLeft,
  Calculator,
  ClockCounterClockwise,
  Cube,
  PencilSimple,
  Plus,
  Scales,
  ShoppingCartSimple,
  Storefront,
  Trash,
} from "@phosphor-icons/react";
import { AppShell } from "@/components/AppShell";
import { useConfirm } from "@/components/ConfirmProvider";
import { DrywallCeilingSummary } from "@/components/DrywallCeilingSummary";
import { DrywallWallSummary } from "@/components/DrywallWallSummary";
import { ElementsPanel } from "@/components/ElementsPanel";
import { FinishesSummary } from "@/components/FinishesSummary";
import { ProjectFormModal } from "@/components/ProjectFormModal";
import { PurchasePanel } from "@/components/PurchasePanel";
import { RoomFormModal } from "@/components/RoomFormModal";
import { RoomPlanToggle } from "@/components/RoomPlan";
import { ShoppingListPanel } from "@/components/ShoppingListPanel";
import { WaterproofingSummary } from "@/components/WaterproofingSummary";
import { api, ApiError } from "@/lib/api";
import { formatNumber, USAGE_LABELS } from "@/lib/format";
import { differingGlobalLoss, type GlobalLoss } from "@/lib/loss";
import type { ElementItem, ProjectDetail, ProjectPayload, RoomItem, RoomPayload } from "@/types/domain";

interface TileBoxesProps {
  label: string;
  area: number;
  boxes: number;
  reserve: number;
  boxArea: number;
}

function TileBoxes({ label, area, boxes, reserve, boxArea }: TileBoxesProps) {
  return (
    <div className="font-mono-metric text-[#334155]">
      {label}: <strong>{formatNumber(area)} m²</strong> c/ perda →{" "}
      <strong>
        {boxes} {boxes === 1 ? "caixa" : "caixas"}
        {reserve > 0 && ` + ${reserve} de reserva`}
      </strong>{" "}
      ({formatNumber(boxArea)} m²/cx)
    </div>
  );
}

export default function ObraDetalhePage() {
  const params = useParams<{ id: string }>();
  const projectId = params.id;
  const askConfirmation = useConfirm();

  const [project, setProject] = useState<ProjectDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<"rooms" | "elements" | "shopping" | "purchases">("rooms");
  const [shoppingRefreshKey, setShoppingRefreshKey] = useState(0);
  // Fica aqui, e não na aba da lista, para o modo loja avisar que não usa este ajuste
  const [globalLoss, setGlobalLoss] = useState<GlobalLoss>({ enabled: false, pct: 10 });

  const [editProjectOpen, setEditProjectOpen] = useState(false);
  const [roomModalOpen, setRoomModalOpen] = useState(false);
  const [editingRoom, setEditingRoom] = useState<RoomItem | null>(null);
  const [startAtOpenings, setStartAtOpenings] = useState(false);

  const loadProject = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.getProject(projectId);
      setProject(data);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Erro ao carregar obra.");
    } finally {
      setLoading(false);
    }
  }, [projectId]);

  useEffect(() => {
    void loadProject();
  }, [loadProject]);

  // Atalho de outras páginas. Lido depois de montar, para o HTML do servidor ser o mesmo
  useEffect(() => {
    if (new URLSearchParams(window.location.search).get("aba") === "compras") setActiveTab("purchases");
  }, []);

  async function handleUpdateProject(payload: ProjectPayload) {
    setError(null);
    try {
      const updated = await api.updateProject(projectId, payload);
      setProject(updated);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Erro ao atualizar obra.");
    }
  }

  /** A falha vai para o formulário do cômodo, que continua aberto. */
  async function handleSaveRoom(payload: RoomPayload) {
    setError(null);
    if (editingRoom) {
      const updated = await api.updateRoom(projectId, editingRoom.id, payload);
      setProject((prev) =>
        prev
          ? {
              ...prev,
              rooms: prev.rooms.map((r) => (r.id === updated.id ? updated : r)),
            }
          : prev,
      );
    } else {
      const created = await api.createRoom(projectId, payload);
      setProject((prev) =>
        prev
          ? {
              ...prev,
              room_count: prev.rooms.length + 1,
              rooms: [...prev.rooms, created],
            }
          : prev,
      );
    }
    setShoppingRefreshKey((k) => k + 1);
  }

  function handleDeleteRoom(room: RoomItem) {
    setError(null);
    askConfirmation({
      title: "Excluir cômodo",
      message: `Excluir "${room.name}" desta obra? Esta ação não pode ser desfeita.`,
      confirmLabel: "Excluir",
      busyLabel: "Excluindo...",
      destructive: true,
      onConfirm: async () => {
        await api.deleteRoom(projectId, room.id);
        setProject((prev) =>
          prev
            ? {
                ...prev,
                room_count: Math.max(0, prev.rooms.length - 1),
                rooms: prev.rooms.filter((r) => r.id !== room.id),
              }
            : prev,
        );
        setShoppingRefreshKey((k) => k + 1);
      },
    });
  }

  function handleElementsChange(update: (elements: ElementItem[]) => ElementItem[]) {
    setProject((prev) => {
      if (!prev) return prev;
      const elements = update(prev.elements);
      return { ...prev, elements, element_count: elements.length };
    });
    setShoppingRefreshKey((k) => k + 1);
  }

  const tabs = [
    { id: "rooms", label: `Cômodos e Cálculos (${project?.rooms.length ?? 0})`, icon: Calculator },
    { id: "elements", label: `Fora dos Cômodos (${project?.elements.length ?? 0})`, icon: Cube },
    { id: "shopping", label: "Lista de Compras e Relatórios", icon: ShoppingCartSimple },
    { id: "purchases", label: "Compras / Modo loja", icon: Storefront },
  ] as const;

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex items-center justify-between gap-3">
          <Link
            href="/obras"
            className="inline-flex items-center gap-1.5 text-sm font-medium text-[#475569] hover:text-[#0F172A]"
          >
            <ArrowLeft size={16} />
            Voltar para Obras
          </Link>
        </div>

        {error && (
          <div className="rounded-md border border-[#FECACA] bg-[#FEF2F2] px-4 py-3 text-sm text-[#B91C1C]">
            {error}
          </div>
        )}

        {loading || !project ? (
          <div className="rounded-lg border border-[#E2E8F0] bg-white p-6 space-y-3 animate-pulse">
            <div className="h-6 w-64 rounded bg-[#E2E8F0]" />
            <div className="h-4 w-96 rounded bg-[#F1F5F9]" />
          </div>
        ) : (
          <>
            {/* Technical Header Summary */}
            <section className="rounded-lg border border-[#E2E8F0] bg-white p-5 space-y-4">
              <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                <div className="min-w-0 space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <h1 className="min-w-0 break-words text-2xl font-bold tracking-tight text-[#0F172A]">
                      {project.name}
                    </h1>
                    <span className="rounded-full bg-[#F0FDFA] px-2.5 py-0.5 text-xs font-semibold text-[#0F766E]">
                      {USAGE_LABELS[project.usage_type]}
                    </span>
                  </div>
                  {project.notes && (
                    <p className="text-sm text-[#475569] max-w-3xl">{project.notes}</p>
                  )}
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    onClick={() => setEditProjectOpen(true)}
                    className="inline-flex items-center gap-1.5 rounded-md border border-[#CBD5E1] bg-white px-3 py-1.5 text-sm font-medium text-[#0F172A] hover:bg-[#F1F5F9] cursor-pointer whitespace-nowrap"
                  >
                    <PencilSimple size={16} />
                    Dados e Cabeçalho
                  </button>
                  {project.rooms.length > 0 && (
                    <Link
                      href={`/obras/${projectId}/comparar`}
                      className="inline-flex items-center gap-1.5 rounded-md border border-[#CBD5E1] bg-white px-3 py-1.5 text-sm font-medium text-[#0F172A] hover:bg-[#F1F5F9] whitespace-nowrap"
                    >
                      <Scales size={16} />
                      Comparar cenários
                    </Link>
                  )}
                  <Link
                    href={`/obras/${projectId}/revisoes`}
                    className="inline-flex items-center gap-1.5 rounded-md border border-[#CBD5E1] bg-white px-3 py-1.5 text-sm font-medium text-[#0F172A] hover:bg-[#F1F5F9] whitespace-nowrap"
                  >
                    <ClockCounterClockwise size={16} />
                    Revisões
                  </Link>
                  <button
                    type="button"
                    onClick={() => {
                      setEditingRoom(null);
                      setRoomModalOpen(true);
                    }}
                    className="inline-flex items-center gap-1.5 rounded-md bg-[#C2410C] px-3.5 py-1.5 text-sm font-semibold text-white hover:bg-[#9A3412] cursor-pointer whitespace-nowrap"
                  >
                    <Plus size={16} weight="bold" />
                    Novo cômodo
                  </button>
                </div>
              </div>

              {(project.technical_responsible ||
                project.art_rrt_number ||
                project.permit_number ||
                project.address) && (
                <div className="grid grid-cols-1 gap-3 border-t border-[#E2E8F0] pt-3 text-xs sm:grid-cols-2 lg:grid-cols-4">
                  {project.technical_responsible && (
                    <div>
                      <span className="block text-[#64748B]">Responsável Técnico</span>
                      <span className="font-semibold text-[#0F172A]">
                        {project.technical_responsible}
                      </span>
                    </div>
                  )}
                  {project.art_rrt_number && (
                    <div>
                      <span className="block text-[#64748B]">ART / RRT</span>
                      <span className="font-semibold font-mono-metric text-[#0F172A]">
                        {project.art_rrt_number}
                      </span>
                    </div>
                  )}
                  {project.permit_number && (
                    <div>
                      <span className="block text-[#64748B]">Alvará</span>
                      <span className="font-semibold font-mono-metric text-[#0F172A]">
                        {project.permit_number}
                      </span>
                    </div>
                  )}
                  {project.address && (
                    <div>
                      <span className="block text-[#64748B]">Endereço / Município</span>
                      <span className="font-semibold text-[#0F172A]">{project.address}</span>
                    </div>
                  )}
                </div>
              )}
            </section>

            {/* Tabs */}
            <div className="flex border-b border-[#E2E8F0] lg:gap-2">
              {tabs.map(({ id, label, icon: Icon }) => (
                <button
                  key={id}
                  type="button"
                  aria-pressed={activeTab === id}
                  onClick={() => setActiveTab(id)}
                  className={`inline-flex min-w-0 flex-1 flex-col items-center justify-center gap-1 border-b-2 px-1.5 py-2.5 text-xs font-semibold cursor-pointer sm:text-sm lg:flex-none lg:flex-row lg:gap-2 lg:px-4 ${
                    activeTab === id
                      ? "border-[#C2410C] text-[#C2410C]"
                      : "border-transparent text-[#475569] hover:text-[#0F172A]"
                  }`}
                >
                  <Icon size={18} className="shrink-0" />
                  {label}
                </button>
              ))}
            </div>

            {activeTab === "rooms" ? (
              project.rooms.length === 0 ? (
                <div className="rounded-lg border border-dashed border-[#CBD5E1] bg-white p-12 text-center space-y-3">
                  <p className="text-sm text-[#475569]">
                    Nenhum cômodo cadastrado nesta obra ainda.
                  </p>
                  <button
                    type="button"
                    onClick={() => {
                      setEditingRoom(null);
                      setRoomModalOpen(true);
                    }}
                    className="inline-flex items-center gap-1.5 rounded-md bg-[#C2410C] px-4 py-2 text-sm font-semibold text-white hover:bg-[#9A3412] cursor-pointer"
                  >
                    <Plus size={16} weight="bold" />
                    Adicionar primeiro cômodo
                  </button>
                </div>
              ) : (
                <div className="space-y-4">
                  {project.rooms.map((room) => {
                    const { geometry, ...modules } = room.calculation;
                    const { masonry, plaster, tiling, painting, finishes, waterproofing, drywall_ceiling, drywall_wall } =
                      modules;
                    const screed = plaster?.layers.find((l) => l.loss_pct !== plaster.loss_pct);
                    return (
                      <article
                        key={room.id}
                        className="rounded-lg border border-[#E2E8F0] bg-white p-5 space-y-4"
                      >
                        <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between border-b border-[#E2E8F0] pb-3">
                          <div>
                            <div className="flex items-center gap-2">
                              <h2 className="text-base font-bold text-[#0F172A]">{room.name}</h2>
                              <span className="rounded bg-[#F1F5F9] px-2 py-0.5 text-[11px] font-medium text-[#475569]">
                                {room.surface_type === "MURO" ? "Muro / Parede" : "Ambiente"}
                              </span>
                            </div>
                            <p className="mt-0.5 text-xs font-mono-metric text-[#64748B]">
                              {room.surface_type === "MURO"
                                ? `Extensão ${formatNumber(room.length_m)} m × Alt. ${formatNumber(room.ceiling_height_m)} m`
                                : `${formatNumber(room.width_m)} m × ${formatNumber(room.length_m)} m × PD ${formatNumber(room.ceiling_height_m)} m`}
                              {` · Vãos: ${formatNumber(geometry.openings_area_m2)} m² · Parede líq.: ${formatNumber(geometry.net_wall_area_m2)} m²`}
                              {geometry.floor_area_m2 > 0
                                ? ` · Piso/Teto: ${formatNumber(geometry.floor_area_m2)} m²`
                                : ""}
                            </p>
                          </div>
                          <div className="flex items-center gap-1.5">
                            <button
                              type="button"
                              onClick={() => {
                                setEditingRoom(room);
                                setRoomModalOpen(true);
                              }}
                              className="inline-flex items-center gap-1 rounded-md border border-[#CBD5E1] px-2.5 py-1 text-xs font-medium text-[#0F172A] hover:bg-[#F1F5F9] cursor-pointer"
                            >
                              <PencilSimple size={14} />
                              Editar
                            </button>
                            <Link
                              href={`/obras/${projectId}/comparar?comodo=${room.id}`}
                              className="inline-flex items-center gap-1 rounded-md border border-[#CBD5E1] px-2.5 py-1 text-xs font-medium text-[#0F172A] hover:bg-[#F1F5F9]"
                              aria-label={`Comparar cenários de ${room.name}`}
                            >
                              <Scales size={14} />
                              Comparar
                            </Link>
                            <button
                              type="button"
                              onClick={() => handleDeleteRoom(room)}
                              className="inline-flex items-center rounded-md border border-[#FECACA] p-1.5 text-[#B91C1C] hover:bg-[#FEF2F2] cursor-pointer"
                              aria-label={`Excluir ${room.name}`}
                            >
                              <Trash size={14} />
                            </button>
                          </div>
                        </div>

                        <RoomPlanToggle
                          room={room}
                          onAddOpenings={() => {
                            setEditingRoom(room);
                            setStartAtOpenings(true);
                            setRoomModalOpen(true);
                          }}
                        />

                        <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                          {masonry && (
                            <div className="rounded-md border border-[#E2E8F0] bg-[#F8FAFC] p-3.5 space-y-1.5 text-xs">
                              <div className="font-bold text-[#0F172A]">
                                Alvenaria ({masonry.block_label})
                              </div>
                              <div className="font-mono-metric text-[#334155]">
                                Blocos: <strong>{formatNumber(masonry.blocks_count)} un</strong> (perda{" "}
                                {formatNumber(masonry.loss_pct)}%)
                              </div>
                              <div className="font-mono-metric text-[#334155]">
                                Argamassa {masonry.mortar_mix}:{" "}
                                <strong>{masonry.cement_bags_50kg} sacos cim. 50 kg</strong> ·{" "}
                                <strong>{formatNumber(masonry.sand_m3)} m³ areia</strong>
                                {masonry.lime_bags_20kg > 0
                                  ? ` · ${masonry.lime_bags_20kg} sacos cal 20 kg`
                                  : ""}
                              </div>
                            </div>
                          )}

                          {plaster && plaster.layers.length > 0 && (
                            <div className="rounded-md border border-[#E2E8F0] bg-[#F8FAFC] p-3.5 space-y-1.5 text-xs">
                              <div className="font-bold text-[#0F172A]">
                                Revestimento de Base ({plaster.layers.map((l) => l.name).join(", ")})
                              </div>
                              <div className="font-mono-metric text-[#334155]">
                                Volume total:{" "}
                                <strong>{formatNumber(plaster.total_volume_m3, 3)} m³</strong> (perda{" "}
                                {formatNumber(plaster.loss_pct)}%
                                {screed && `; ${screed.name} ${formatNumber(screed.loss_pct)}%`})
                              </div>
                              <div className="font-mono-metric text-[#334155]">
                                Insumos:{" "}
                                <strong>{plaster.cement_bags_50kg} sacos cim. 50 kg</strong> ·{" "}
                                <strong>{formatNumber(plaster.sand_m3)} m³ areia</strong>
                                {plaster.lime_bags_20kg > 0
                                  ? ` · ${plaster.lime_bags_20kg} sacos cal 20 kg`
                                  : ""}
                              </div>
                            </div>
                          )}

                          {tiling && tiling.net_area_m2 > 0 && (
                            <div className="rounded-md border border-[#E2E8F0] bg-[#F8FAFC] p-3.5 space-y-1.5 text-xs">
                              <div className="font-bold text-[#0F172A]">
                                Pisos e Azulejos ({tiling.laying_pattern === "DIAGONAL" ? "Diagonal" : "Reto"}{" "}
                                · perda {formatNumber(tiling.loss_pct)}%)
                              </div>
                              {tiling.floor_boxes_count > 0 && (
                                <TileBoxes
                                  label="Piso"
                                  area={tiling.floor_area_with_loss_m2}
                                  boxes={tiling.floor_boxes_count}
                                  reserve={tiling.floor_reserve_boxes}
                                  boxArea={tiling.box_area_m2}
                                />
                              )}
                              {tiling.wall_boxes_count > 0 && (
                                <TileBoxes
                                  label="Paredes"
                                  area={tiling.wall_area_with_loss_m2}
                                  boxes={tiling.wall_boxes_count}
                                  reserve={tiling.wall_reserve_boxes}
                                  boxArea={tiling.wall_box_area_m2}
                                />
                              )}
                              <div className="font-mono-metric text-[#334155]">
                                Argamassa {tiling.adhesive_type}:{" "}
                                <strong>{tiling.adhesive_bags_20kg} sacos 20 kg</strong> · Rejunte:{" "}
                                <strong>{formatNumber(tiling.grout_kg)} kg</strong>
                              </div>
                            </div>
                          )}

                          {painting && painting.paintable_area_m2 > 0 && (
                            <div className="rounded-md border border-[#E2E8F0] bg-[#F8FAFC] p-3.5 space-y-1.5 text-xs">
                              <div className="font-bold text-[#0F172A]">
                                Pintura ({formatNumber(painting.paintable_area_m2)} m² · {painting.coats}{" "}
                                demãos)
                              </div>
                              <div className="font-mono-metric text-[#334155]">
                                Tinta: <strong>{formatNumber(painting.paint_liters, 1)} L</strong>
                                {painting.paint_packaging ? ` (${painting.paint_packaging})` : ""}
                              </div>
                              <div className="font-mono-metric text-[#334155]">
                                {painting.sealer_liters > 0
                                  ? `Selador: ${formatNumber(painting.sealer_liters, 1)} L`
                                  : "Sem selador"}
                                {painting.putty_kg > 0
                                  ? ` · Massa: ${formatNumber(painting.putty_kg, 1)} kg (${painting.putty_pails_25kg} barricas 25 kg)`
                                  : ""}
                              </div>
                            </div>
                          )}

                          {waterproofing && <WaterproofingSummary result={waterproofing} />}

                          {drywall_ceiling && <DrywallCeilingSummary result={drywall_ceiling} />}

                          {drywall_wall && <DrywallWallSummary result={drywall_wall} hasMasonry={!!masonry} />}

                          {finishes && <FinishesSummary finishes={finishes} />}

                          {Object.values(modules).every((result) => !result) && (
                            <p className="text-xs text-[#64748B]">
                              Nenhum módulo habilitado neste cômodo. Clique em Editar para ativar os
                              cálculos.
                            </p>
                          )}
                        </div>
                      </article>
                    );
                  })}
                </div>
              )
            ) : activeTab === "elements" ? (
              <ElementsPanel
                projectId={projectId}
                elements={project.elements}
                onChange={handleElementsChange}
              />
            ) : activeTab === "shopping" ? (
              <ShoppingListPanel
                projectId={projectId}
                refreshKey={shoppingRefreshKey}
                globalLoss={globalLoss}
                onGlobalLossChange={setGlobalLoss}
              />
            ) : (
              <PurchasePanel
                projectId={projectId}
                refreshKey={shoppingRefreshKey}
                ignoredLossPct={differingGlobalLoss(project, globalLoss)}
              />
            )}
          </>
        )}
      </div>

      <ProjectFormModal
        open={editProjectOpen}
        initialProject={project}
        onClose={() => setEditProjectOpen(false)}
        onSubmit={handleUpdateProject}
      />

      <RoomFormModal
        open={roomModalOpen}
        initialRoom={editingRoom}
        startAtOpenings={startAtOpenings}
        onClose={() => {
          setRoomModalOpen(false);
          setEditingRoom(null);
          setStartAtOpenings(false);
        }}
        onSubmit={handleSaveRoom}
      />
    </AppShell>
  );
}
