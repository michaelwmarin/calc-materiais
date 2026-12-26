import { useRef, useState, type FormEvent } from "react";
import { FloppyDisk } from "@phosphor-icons/react";
import { api, ApiError } from "@/lib/api";
import type { Revision } from "@/types/domain";

interface RevisionFormProps {
  projectId: string;
  limitReached: boolean;
  onSaved: (revision: Revision) => void;
}

export function RevisionForm({ projectId, limitReached, onSaved }: RevisionFormProps) {
  const [note, setNote] = useState("");
  const [saving, setSaving] = useState(false);
  // O estado só muda na próxima renderização; a ref barra o segundo clique antes disso
  const sending = useRef(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    if (sending.current) return;
    sending.current = true;
    setSaving(true);
    setError(null);
    try {
      onSaved(await api.createRevision(projectId, note));
      setNote("");
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Não foi possível salvar a revisão. Verifique a conexão e tente de novo.",
      );
    } finally {
      sending.current = false;
      setSaving(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-3 rounded-lg border border-[#E2E8F0] bg-white p-4 sm:p-5">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end">
        <div className="min-w-0 flex-1 space-y-1.5">
          <label htmlFor="revision-note" className="block text-sm font-semibold text-[#0F172A]">
            Observação (opcional)
          </label>
          <input
            id="revision-note"
            type="text"
            autoComplete="off"
            maxLength={120}
            placeholder="Ex.: medidas conferidas na obra"
            value={note}
            onChange={(e) => setNote(e.target.value)}
            className="w-full rounded-md border border-[#CBD5E1] bg-white px-3 py-2 text-sm"
          />
        </div>
        <button
          type="submit"
          disabled={saving || limitReached}
          className="inline-flex items-center justify-center gap-2 rounded-md bg-[#C2410C] px-5 py-2 text-sm font-semibold text-white hover:bg-[#9A3412] disabled:cursor-not-allowed disabled:opacity-60 cursor-pointer whitespace-nowrap"
        >
          <FloppyDisk size={18} />
          {saving ? "Salvando..." : "Salvar revisão"}
        </button>
      </div>
      <p className="text-xs text-[#475569]">
        Guarda as medidas e os materiais da obra como estão agora, com a perda de cada cômodo. A obra não é alterada, e
        os preços e as compras não entram.
      </p>
      {limitReached && (
        <p className="rounded-md border border-[#FDE68A] bg-[#FFFBEB] px-4 py-3 text-sm text-[#92400E]">
          Limite de revisões atingido. Exclua uma revisão antiga para salvar outra.
        </p>
      )}
      {error && (
        <p role="alert" className="rounded-md border border-[#FECACA] bg-[#FEF2F2] px-4 py-3 text-sm text-[#B91C1C]">
          {error}
        </p>
      )}
    </form>
  );
}
