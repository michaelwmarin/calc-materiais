"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { ArrowLeft } from "@phosphor-icons/react";
import { AppShell } from "@/components/AppShell";
import { useConfirm } from "@/components/ConfirmProvider";
import { RevisionComparator } from "@/components/revisions/RevisionComparator";
import { RevisionForm } from "@/components/revisions/RevisionForm";
import { RevisionList } from "@/components/revisions/RevisionList";
import { api, ApiError } from "@/lib/api";
import type { Revision } from "@/types/domain";

interface Loaded {
  projectName: string;
  limit: number;
  revisions: Revision[];
}

function Revisions({ projectId }: { projectId: string }) {
  const askConfirmation = useConfirm();
  const [data, setData] = useState<Loaded | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    Promise.all([api.getProject(projectId), api.getRevisions(projectId)])
      .then(([project, { limit, revisions }]) => {
        if (active) setData({ projectName: project.name, limit, revisions });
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
      <RevisionList revisions={data.revisions} limit={data.limit} onDelete={handleDelete} />
      {data.revisions.length > 0 && <RevisionComparator projectId={projectId} revisions={data.revisions} />}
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
