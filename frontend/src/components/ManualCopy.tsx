interface ManualCopyProps {
  text: string;
  onClose: () => void;
}

/** O texto para WhatsApp, quando o navegador não deixa copiar pelo botão. */
export function ManualCopy({ text, onClose }: ManualCopyProps) {
  return (
    <div className="rounded-md border border-[#CBD5E1] bg-white p-4 space-y-2">
      <div className="flex items-center justify-between gap-4 text-sm text-[#334155]">
        <label htmlFor="whatsapp-text">
          O navegador bloqueou a cópia. Selecione o texto e copie manualmente:
        </label>
        <button
          type="button"
          onClick={onClose}
          className="text-xs font-semibold text-[#64748B] hover:text-[#0F172A] cursor-pointer"
        >
          Fechar
        </button>
      </div>
      <textarea
        id="whatsapp-text"
        readOnly
        rows={8}
        value={text}
        onFocus={(e) => e.target.select()}
        className="w-full rounded-md border border-[#CBD5E1] p-3 text-base sm:text-sm text-[#0F172A]"
      />
    </div>
  );
}
