"use client";

import { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useParams, useSearchParams } from "next/navigation";
import { ArrowLeft } from "@phosphor-icons/react";
import { AppShell } from "@/components/AppShell";
import { ScenarioComparator } from "@/components/compare/ScenarioComparator";
import { api, ApiError } from "@/lib/api";
import type { ProjectDetail } from "@/types/domain";

function Comparison({ projectId }: { projectId: string }) {
  const roomId = useSearchParams().get("comodo");
  const [project, setProject] = useState<ProjectDetail | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    api
      .getProject(projectId)
      .then((data) => {
        if (active) setProject(data);
      })
      .catch((err) => {
        if (active) setError(err instanceof ApiError ? err.message : "Erro ao carregar obra.");
      });
    return () => {
      active = false;
    };
  }, [projectId]);

  if (error) {
    return (
      <div role="alert" className="rounded-md border border-[#FECACA] bg-[#FEF2F2] px-4 py-3 text-sm text-[#B91C1C]">
        {error}
      </div>
    );
  }
  if (!project) {
    return <div className="h-40 animate-pulse rounded-lg border border-[#E2E8F0] bg-white" />;
  }
  const initialRoom = project.rooms.find((room) => room.id === roomId) ?? project.rooms[0];
  return (
    <>
      <div className="space-y-1">
        <h1 className="text-2xl font-bold tracking-tight text-[#0F172A]">Comparar cenários</h1>
        <p className="break-words text-sm text-[#475569]">
          {project.name}. Materiais lado a lado, sem salvar nada na obra.
        </p>
      </div>
      {initialRoom ? (
        <ScenarioComparator projectId={projectId} rooms={project.rooms} initialRoom={initialRoom} />
      ) : (
        <p className="rounded-lg border border-dashed border-[#CBD5E1] bg-white p-8 text-center text-sm text-[#475569]">
          Cadastre um cômodo na obra para comparar cenários.
        </p>
      )}
    </>
  );
}

export default function CompararPage() {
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
        <Suspense>
          <Comparison projectId={id} />
        </Suspense>
      </div>
    </AppShell>
  );
}
