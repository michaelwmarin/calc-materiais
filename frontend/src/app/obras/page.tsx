"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  ArrowRight,
  Buildings,
  CheckCircle,
  Copy,
  CopySimple,
  MapPin,
  Plus,
  Trash,
} from "@phosphor-icons/react";
import { AppShell } from "@/components/AppShell";
import { useConfirm } from "@/components/ConfirmProvider";
import { Modal } from "@/components/Modal";
import { ProjectFormModal } from "@/components/ProjectFormModal";
import { api, ApiError } from "@/lib/api";
import { formatDate, USAGE_LABELS } from "@/lib/format";
import type { ProjectPayload, ProjectSummary, ProjectTemplate } from "@/types/domain";

export default function ObrasPage() {
  const router = useRouter();
  const askConfirmation = useConfirm();
  const [projects, setProjects] = useState<ProjectSummary[]>([]);
  const [templates, setTemplates] = useState<ProjectTemplate[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [createOpen, setCreateOpen] = useState(false);
  const [templatesOpen, setTemplatesOpen] = useState(false);
  const [cloningSlug, setCloningSlug] = useState<string | null>(null);
  const [duplicatingId, setDuplicatingId] = useState<string | null>(null);
  const [duplicated, setDuplicated] = useState<ProjectSummary | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [projectList, templateList] = await Promise.all([
        api.listProjects(),
        api.listTemplates(),
      ]);
      setProjects(projectList);
      setTemplates(templateList);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Erro ao carregar obras.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  async function handleCreateProject(payload: ProjectPayload) {
    setError(null);
    try {
      const created = await api.createProject(payload);
      setProjects((prev) => [created, ...prev]);
      router.push(`/obras/${created.id}`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Erro ao criar obra.");
    }
  }

  async function handleCloneTemplate(slug: string) {
    setError(null);
    setCloningSlug(slug);
    let createdId: string | null = null;
    try {
      const created = await api.cloneTemplate(slug);
      createdId = created.id;
      setProjects((prev) => [created, ...prev]);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Erro ao clonar obra-modelo.");
    } finally {
      // Mandatory UI rule: close modal & reset loading state in finally before/after navigating
      setCloningSlug(null);
      setTemplatesOpen(false);
      if (createdId) {
        router.push(`/obras/${createdId}`);
      }
    }
  }

  async function handleDuplicateProject(project: ProjectSummary) {
    setError(null);
    setDuplicated(null);
    setDuplicatingId(project.id);
    try {
      const copy = await api.duplicateProject(project.id);
      setProjects((prev) => [copy, ...prev]);
      setDuplicated(copy);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Erro ao duplicar obra.");
    } finally {
      setDuplicatingId(null);
      // A cópia e o aviso ficam no topo, fora da tela para quem rolou a lista
      window.scrollTo({ top: 0, behavior: "smooth" });
    }
  }

  function handleDeleteProject(project: ProjectSummary) {
    setError(null);
    askConfirmation({
      title: "Excluir obra",
      message: `Excluir a obra "${project.name}" e todos os seus cômodos? Esta ação não pode ser desfeita.`,
      confirmLabel: "Excluir",
      busyLabel: "Excluindo...",
      destructive: true,
      onConfirm: async () => {
        await api.deleteProject(project.id);
        setProjects((prev) => prev.filter((p) => p.id !== project.id));
        setDuplicated((prev) => (prev?.id === project.id ? null : prev));
      },
    });
  }

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-[#0F172A]">Minhas Obras</h1>
            <p className="mt-1 text-sm text-[#475569]">
              Organize projetos, calcule materiais por cômodo e exporte listas de compras em CSV e PDF.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2.5">
            <button
              type="button"
              onClick={() => setTemplatesOpen(true)}
              className="inline-flex items-center gap-2 rounded-md border border-[#CBD5E1] bg-white px-4 py-2 text-sm font-semibold text-[#0F172A] hover:bg-[#F1F5F9] active:scale-[0.98] cursor-pointer whitespace-nowrap"
            >
              <CopySimple size={18} className="text-[#0F766E]" />
              Usar modelo
            </button>
            <button
              type="button"
              onClick={() => setCreateOpen(true)}
              className="inline-flex items-center gap-2 rounded-md bg-[#C2410C] px-4 py-2 text-sm font-semibold text-white hover:bg-[#9A3412] active:scale-[0.98] cursor-pointer whitespace-nowrap"
            >
              <Plus size={18} weight="bold" />
              Nova obra
            </button>
          </div>
        </div>

        {error && (
          <div className="rounded-md border border-[#FECACA] bg-[#FEF2F2] px-4 py-3 text-sm text-[#B91C1C]">
            {error}
          </div>
        )}

        <div role="status">
          {duplicated && (
            <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 rounded-md border border-[#99F6E4] bg-[#F0FDFA] px-4 py-3 text-sm text-[#115E59]">
              <span className="flex min-w-0 items-start gap-2">
                <CheckCircle size={18} weight="fill" className="mt-0.5 shrink-0 text-[#0F766E]" />
                <span className="min-w-0 break-words">
                  Obra duplicada: <strong>{duplicated.name}</strong>. ART/RRT e alvará ficaram em
                  branco.
                </span>
              </span>
              <Link
                href={`/obras/${duplicated.id}`}
                className="inline-flex items-center gap-1 font-semibold text-[#0F766E] hover:text-[#115E59] whitespace-nowrap"
              >
                Abrir cópia
                <ArrowRight size={14} weight="bold" />
              </Link>
            </div>
          )}
        </div>

        {loading ? (
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
            {[1, 2, 3].map((n) => (
              <div
                key={n}
                className="h-44 rounded-lg border border-[#E2E8F0] bg-white p-5 space-y-3 animate-pulse"
              >
                <div className="h-5 w-2/3 rounded bg-[#E2E8F0]" />
                <div className="h-4 w-1/3 rounded bg-[#F1F5F9]" />
                <div className="h-4 w-full rounded bg-[#F1F5F9]" />
              </div>
            ))}
          </div>
        ) : projects.length === 0 ? (
          <div className="rounded-lg border border-dashed border-[#CBD5E1] bg-white px-6 py-14 text-center space-y-4">
            <Buildings size={36} className="mx-auto text-[#94A3B8]" />
            <div className="space-y-1">
              <h2 className="text-base font-semibold text-[#0F172A]">
                Nenhuma obra cadastrada ainda
              </h2>
              <p className="mx-auto max-w-md text-sm text-[#475569]">
                Comece criando uma obra do zero ou clone uma das 3 obras-modelo prontas para testar
                os cálculos imediatamente.
              </p>
            </div>
            <div className="flex flex-wrap justify-center gap-3 pt-1">
              <button
                type="button"
                onClick={() => setTemplatesOpen(true)}
                className="inline-flex items-center gap-2 rounded-md border border-[#CBD5E1] bg-white px-4 py-2 text-sm font-semibold text-[#0F172A] hover:bg-[#F1F5F9] cursor-pointer"
              >
                <CopySimple size={18} className="text-[#0F766E]" />
                Usar modelo pronto
              </button>
              <button
                type="button"
                onClick={() => setCreateOpen(true)}
                className="inline-flex items-center gap-2 rounded-md bg-[#C2410C] px-4 py-2 text-sm font-semibold text-white hover:bg-[#9A3412] cursor-pointer"
              >
                <Plus size={18} weight="bold" />
                Criar primeira obra
              </button>
            </div>
          </div>
        ) : (
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
            {projects.map((project) => (
              <article
                key={project.id}
                className="flex min-w-0 flex-col justify-between rounded-lg border border-[#E2E8F0] bg-white p-5 hover:border-[#CBD5E1] transition-colors"
              >
                <div className="space-y-3">
                  <div className="flex items-start justify-between gap-2">
                    <span className="rounded-full bg-[#F0FDFA] px-2.5 py-0.5 text-xs font-semibold text-[#0F766E]">
                      {USAGE_LABELS[project.usage_type]}
                    </span>
                    <button
                      type="button"
                      onClick={() => handleDeleteProject(project)}
                      className="rounded p-1 text-[#94A3B8] hover:bg-[#FEF2F2] hover:text-[#B91C1C] cursor-pointer"
                      aria-label={`Excluir obra ${project.name}`}
                    >
                      <Trash size={16} />
                    </button>
                  </div>

                  <div>
                    <Link
                      href={`/obras/${project.id}`}
                      className="block break-words text-base font-bold text-[#0F172A] hover:text-[#C2410C] transition-colors"
                    >
                      {project.name}
                    </Link>
                    {project.address && (
                      <p className="mt-1 flex items-center gap-1 text-xs text-[#64748B]">
                        <MapPin size={13} />
                        <span className="truncate">{project.address}</span>
                      </p>
                    )}
                  </div>

                  {project.notes && (
                    <p className="line-clamp-2 text-xs text-[#475569]">{project.notes}</p>
                  )}
                </div>

                <div className="mt-5 pt-3.5 border-t border-[#E2E8F0] flex flex-wrap items-center justify-between gap-2">
                  <div className="text-xs text-[#64748B]">
                    <span className="font-semibold font-mono-metric text-[#0F172A]">
                      {project.room_count}
                    </span>{" "}
                    {project.room_count === 1 ? "cômodo" : "cômodos"} ·{" "}
                    {project.element_count > 0 &&
                      `${project.element_count} ${project.element_count === 1 ? "elemento" : "elementos"} · `}
                    {formatDate(project.updated_at)}
                  </div>
                  <div className="flex items-center gap-4">
                    <button
                      type="button"
                      disabled={duplicatingId !== null}
                      onClick={() => void handleDuplicateProject(project)}
                      aria-label={`Duplicar obra ${project.name}`}
                      className="inline-flex items-center gap-1 text-xs font-semibold text-[#475569] hover:text-[#0F172A] disabled:opacity-60 cursor-pointer whitespace-nowrap"
                    >
                      <Copy size={14} />
                      {duplicatingId === project.id ? "Duplicando..." : "Duplicar"}
                    </button>
                    <Link
                      href={`/obras/${project.id}`}
                      className="inline-flex items-center gap-1 text-xs font-semibold text-[#C2410C] hover:text-[#9A3412]"
                    >
                      Abrir
                      <ArrowRight size={14} weight="bold" />
                    </Link>
                  </div>
                </div>
              </article>
            ))}
          </div>
        )}
      </div>

      {/* New Project Modal */}
      <ProjectFormModal
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        onSubmit={handleCreateProject}
      />

      {/* Clone Template Modal */}
      <Modal
        open={templatesOpen}
        title="Usar obra-modelo"
        subtitle="Escolha um dos modelos prontos para clonar cômodos e parâmetros de cálculo."
        onClose={() => {
          if (!cloningSlug) setTemplatesOpen(false);
        }}
        maxWidthClass="max-w-2xl"
      >
        <div className="space-y-3">
          {templates.map((tpl) => {
            const isCloning = cloningSlug === tpl.slug;
            return (
              <div
                key={tpl.slug}
                className="rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-4 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between"
              >
                <div className="space-y-1.5">
                  <div className="flex flex-wrap items-center gap-2">
                    <h3 className="text-sm font-bold text-[#0F172A]">{tpl.name}</h3>
                    <span className="rounded-full bg-white border border-[#CBD5E1] px-2 py-0.5 text-[11px] font-medium text-[#475569]">
                      {USAGE_LABELS[tpl.usage_type]} · {tpl.rooms_count}{" "}
                      {tpl.rooms_count === 1 ? "superfície" : "cômodos"}
                    </span>
                  </div>
                  <p className="text-xs text-[#475569]">{tpl.description}</p>
                  <div className="flex flex-wrap gap-1.5 pt-0.5">
                    {tpl.modules.map((m) => (
                      <span
                        key={m}
                        className="rounded bg-[#FFF7ED] px-2 py-0.5 text-[11px] font-medium text-[#C2410C]"
                      >
                        {m}
                      </span>
                    ))}
                  </div>
                </div>

                <button
                  type="button"
                  disabled={Boolean(cloningSlug)}
                  onClick={() => void handleCloneTemplate(tpl.slug)}
                  className="shrink-0 rounded-md bg-[#C2410C] px-3.5 py-2 text-xs font-semibold text-white hover:bg-[#9A3412] disabled:opacity-60 cursor-pointer whitespace-nowrap"
                >
                  {isCloning ? "Clonando..." : "Clonar modelo"}
                </button>
              </div>
            );
          })}
        </div>
      </Modal>
    </AppShell>
  );
}
