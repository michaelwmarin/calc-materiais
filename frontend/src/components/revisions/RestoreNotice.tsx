import { useEffect, useRef } from "react";
import Link from "next/link";
import type { RevisionRestore } from "@/types/domain";

const LINK_CLASS =
  "inline-flex items-center rounded-md border border-[#86EFAC] bg-white px-3 py-1.5 font-semibold text-[#15803D] hover:bg-[#DCFCE7]";

/** Resultado da última restauração, com atalhos para conferir a obra. */
export function RestoreNotice({ projectId, result }: { projectId: string; result: RevisionRestore }) {
  const ref = useRef<HTMLDivElement>(null);
  // O botão usado pode estar no fim de uma lista longa. Com chaves: em navegadores novos,
  // scrollIntoView devolve uma Promise, que o React trataria como função de limpeza
  useEffect(() => {
    ref.current?.scrollIntoView({ block: "center" });
  }, [result]);

  const { revision, safety_revision: safety, rooms, elements } = result;
  const sum = (key: keyof typeof rooms) => rooms[key] + elements[key];
  return (
    <div
      ref={ref}
      role="status"
      className="space-y-3 rounded-md border border-[#BBF7D0] bg-[#F0FDF4] px-4 py-3 text-sm text-[#166534]"
    >
      <p>
        <strong>Rev. {revision.revision_number} restaurada.</strong>{" "}
        {safety
          ? `O estado anterior foi salvo como Rev. ${safety.revision_number}.`
          : "A obra estava vazia, então não havia estado anterior para salvar."}
      </p>
      <p>
        Cômodos e elementos: {sum("updated")} atualizados, {sum("recreated")} recriados e {sum("removed")} removidos.
        Compras não mudou: se os totais forem outros, ela avisa que o cálculo mudou.
      </p>
      <div className="flex flex-wrap gap-2">
        <Link href={`/obras/${projectId}`} className={LINK_CLASS}>
          Ver a obra
        </Link>
        <Link href={`/obras/${projectId}?aba=compras`} className={LINK_CLASS}>
          Conferir Compras
        </Link>
      </div>
    </div>
  );
}
