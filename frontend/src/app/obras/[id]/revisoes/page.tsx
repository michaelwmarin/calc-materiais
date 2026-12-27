"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { ArrowLeft } from "@phosphor-icons/react";
import { AppShell } from "@/components/AppShell";
import { useConfirm } from "@/components/ConfirmProvider";
import { RestoreNotice } from "@/components/revisions/RestoreNotice";
import { RevisionComparator } from "@/components/revisions/RevisionComparator";
import { RevisionForm } from "@/components/revisions/RevisionForm";
import { RevisionList } from "@/components/revisions/RevisionList";
import { api, ApiError } from "@/lib/api";
import type { Revision, RevisionRestore } from "@/types/domain";

interface Loaded {
  projectName: string;
  limit: number;
  revisions: Revision[];
  /** Sem cômodos nem elementos: não há o que salvar antes de restaurar. */
  isEmpty: boolean;
}

function Revisions({ projectId }: { projectId: string }) {
  const askConfirmation = useConfirm();
  const [data, setData] = useState<Loaded | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [restored, setRestored] = useState<RevisionRestore | null>(null);
  const [restoreCount, setRestoreCount] = useState(0);

  useEffect(() => {
    let active = true;
    Promise.all([api.getProject(projectId), api.getRevisions(projectId)])
      .then(([project, { limit, revisions }]) => {
        if (!active) return;
        const isEmpty = project.rooms.length + project.elements.length === 0;
        setData({ projectName: project.name, limit, revisions, isEmpty });
      })
      .catch((err) => {
        if (active) setError(err instanceof ApiError ? err.message : "Erro ao carregar as revisões.");
      });
    return () => {
      active = false;
    };
  }, [projectId]);

  function change(update: (revisions: Revision[]) => Revision[]) {
    setData((prev) => prev && { ...prev, revisions: update(prev.revisions) });
  }

  function handleRestore(revision: Revision) {
    if (!data) return;
    const { limit, revisions, isEmpty } = data;
    const name = `Rev. ${revision.revision_number}`;
    const full = !isEmpty && revisions.length >= limit;
    askConfirmation({
      title: `Restaurar a ${name}`,
      message: isEmpty
        ? `A obra está vazia e recebe os cômodos e elementos da ${name}${revision.note ? ` ("${revision.note}")` : ""}.`
        : `Os cômodos e elementos atuais são substituídos pelos da ${name}${revision.note ? ` ("${revision.note}")` : ""}. O que foi criado depois dela sai da obra.`,
      details: [
        isEmpty
          ? "Não será salva uma revisão automática, porque não há nada na obra."
          : `O estado atual é salvo antes, em uma revisão automática (${revisions.length} / ${limit} em uso).`,
        "Compras não muda. Se os totais forem outros, ela avisa que o cálculo mudou.",
        "Endereço, observações e responsável técnico não mudam.",
      ],
      warning: full
        ? `Limite de revisões atingido (${revisions.length} / ${limit}). Exclua uma revisão antiga para abrir espaço para a automática.`
        : undefined,
      blocked: full,
      confirmLabel: "Confirmar restauração",
      busyLabel: "Restaurando...",
      destructive: true,
      onConfirm: async () => {
        let result: RevisionRestore;
        try {
          result = await api.restoreRevision(projectId, revision.id);
        } catch (err) {
          if (err instanceof ApiError) throw err;
          throw new ApiError(
            "Sem resposta do servidor. A restauração pode ter sido concluída: atualize a página antes de tentar de novo.",
            0,
          );
        }
        const { safety_revision: safety } = result;
        setData((prev) => prev && { ...prev, isEmpty: false, revisions: safety ? [safety, ...prev.revisions] : prev.revisions });
        setRestored(result);
        setRestoreCount((count) => count + 1);
      },
    });
  }

  function handleDelete(revision: Revision) {
    askConfirmation({
      title: "Excluir revisão",
      message: `Excluir a Rev. ${revision.revision_number}${revision.note ? ` ("${revision.note}")` : ""}? As medidas atuais da obra não mudam, mas esta ação não pode ser desfeita.`,
      confirmLabel: "Excluir",
      busyLabel: "Excluindo...",
      destructive: true,
      onConfirm: async () => {
        await api.deleteRevision(projectId, revision.id);
        change((revisions) => revisions.filter(({ id }) => id !== revision.id));
      },
    });
  }

  if (error) {
    return (
      <div role="alert" className="rounded-md border border-[#FECACA] bg-[#FEF2F2] px-4 py-3 text-sm text-[#B91C1C]">
        {error}
      </div>
    );
  }
  if (!data) {
    return <div className="h-40 animate-pulse rounded-lg border border-[#E2E8F0] bg-white" />;
  }
  return (
    <>
      <div className="space-y-1">
        <h1 className="text-2xl font-bold tracking-tight text-[#0F172A]">Revisões</h1>
        <p className="break-words text-sm text-[#475569]">
          {data.projectName}. Guarde versões da obra e veja o que mudou entre elas.
        </p>
      </div>
      <RevisionForm
        projectId={projectId}
        limitReached={data.revisions.length >= data.limit}
        onSaved={(revision) => change((revisions) => [revision, ...revisions])}
      />
      {restored && <RestoreNotice projectId={projectId} result={restored} />}
      <RevisionList
        revisions={data.revisions}
        limit={data.limit}
        onRestore={handleRestore}
        onDelete={handleDelete}
      />
      {data.revisions.length > 0 && (
        // Uma comparação com o estado atual feita antes de restaurar não vale mais
        <RevisionComparator
          key={restoreCount}
          projectId={projectId}
          revisions={data.revisions}
        />
      )}
    </>
  );
}

export default function RevisoesPage() {
  const { id } = useParams<{ id: string }>();
  return (
    <AppShell>
      <div className="space-y-6">
        <Link
          href={`/obras/${id}`}
          className="inline-flex items-center gap-1.5 text-sm font-medium text-[#475569] hover:text-[#0F172A]"
        >
          <ArrowLeft size={16} />
          Voltar para a obra
        </Link>
        <Revisions projectId={id} />
      </div>
    </AppShell>
  );
}
