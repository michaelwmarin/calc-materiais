"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
  type KeyboardEvent,
  type ReactNode,
} from "react";
import { usePathname } from "next/navigation";
import { WarningCircle } from "@phosphor-icons/react";
import { ApiError } from "@/lib/api";

export interface ConfirmRequest {
  title: string;
  message: string;
  /** Lista abaixo da mensagem. */
  details?: string[];
  /** Alerta destacado abaixo da mensagem. */
  warning?: string;
  confirmLabel: string;
  /** Rótulo do botão enquanto a ação está em andamento, como "Excluindo..." */
  busyLabel: string;
  /** Ação irreversível: botão vermelho e foco inicial em "Cancelar" */
  destructive?: boolean;
  /** Não dá para confirmar agora; o motivo vai em `warning`. */
  blocked?: boolean;
  /** O diálogo fecha quando a ação termina. Se ela falhar, continua aberto e mostra o erro. */
  onConfirm: () => Promise<void>;
}

type AskConfirmation = (request: ConfirmRequest) => void;

const ConfirmContext = createContext<AskConfirmation | null>(null);

export function ConfirmProvider({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const [request, setRequest] = useState<ConfirmRequest | null>(null);

  const ask = useCallback<AskConfirmation>((next) => setRequest((open) => open ?? next), []);

  // O botão "voltar" do navegador troca de página sem fechar o diálogo
  useEffect(() => setRequest(null), [pathname]);

  return (
    <ConfirmContext.Provider value={ask}>
      {children}
      {request && (
        <ConfirmDialog
          request={request}
          onClose={() => setRequest((open) => (open === request ? null : open))}
        />
      )}
    </ConfirmContext.Provider>
  );
}

export function useConfirm(): AskConfirmation {
  const ask = useContext(ConfirmContext);
  if (!ask) {
    throw new Error("useConfirm deve ser utilizado dentro de ConfirmProvider.");
  }
  return ask;
}

function ConfirmDialog({ request, onClose }: { request: ConfirmRequest; onClose: () => void }) {
  const { title, message, details, warning, confirmLabel, busyLabel, destructive = false, blocked = false } = request;
  const cancelRef = useRef<HTMLButtonElement>(null);
  const confirmRef = useRef<HTMLButtonElement>(null);
  // O estado só muda na próxima renderização; a ref barra o segundo clique antes disso
  const runningRef = useRef(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const origin = document.activeElement;
    (destructive ? cancelRef : confirmRef).current?.focus();
    return () => {
      // O botão de origem some junto com o item excluído
      const target =
        origin instanceof HTMLElement && origin.isConnected
          ? origin
          : document.querySelector<HTMLElement>("main");
      target?.focus({ preventScroll: true });
    };
  }, [destructive]);

  function cancel() {
    if (!runningRef.current) onClose();
  }

  async function run() {
    if (runningRef.current || blocked) return;
    runningRef.current = true;
    setBusy(true);
    setError(null);
    try {
      await request.onConfirm();
      onClose();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Não foi possível concluir. Tente novamente.");
    } finally {
      runningRef.current = false;
      setBusy(false);
    }
  }

  function handleKeyDown(event: KeyboardEvent) {
    if (event.key === "Escape") {
      cancel();
    } else if (event.key === "Tab") {
      // Só há dois controles: o foco alterna entre eles e não sai do diálogo
      event.preventDefault();
      const next = document.activeElement === cancelRef.current ? confirmRef : cancelRef;
      next.current?.focus();
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-[#0F172A]/50 p-4 outline-none"
      role="alertdialog"
      aria-modal="true"
      aria-labelledby="confirm-title"
      aria-describedby={warning ? "confirm-message confirm-warning" : "confirm-message"}
      aria-busy={busy}
      tabIndex={-1}
      onKeyDown={handleKeyDown}
      onClick={(e) => {
        if (e.target === e.currentTarget) cancel();
      }}
    >
      <div className="flex max-h-full w-full max-w-md flex-col rounded-lg border border-[#CBD5E1] bg-white shadow-xl">
        <div className="flex items-center gap-3 border-b border-[#E2E8F0] px-6 py-4">
          {destructive && (
            <WarningCircle size={22} weight="fill" className="shrink-0 text-[#B91C1C]" aria-hidden />
          )}
          <h2 id="confirm-title" className="text-lg font-semibold text-[#0F172A]">
            {title}
          </h2>
        </div>
        <div className="space-y-4 overflow-y-auto px-6 py-5">
          <p id="confirm-message" className="break-words text-sm leading-relaxed text-[#475569]">
            {message}
          </p>
          {details && (
            <ul className="list-disc space-y-1.5 pl-5 text-sm leading-relaxed text-[#475569]">
              {details.map((detail) => (
                <li key={detail}>{detail}</li>
              ))}
            </ul>
          )}
          {warning && (
            <p
              id="confirm-warning"
              className="break-words rounded-md border border-[#FDE68A] bg-[#FFFBEB] px-3.5 py-2.5 text-sm text-[#92400E]"
            >
              {warning}
            </p>
          )}
          {error && (
            <div
              role="alert"
              className="rounded-md border border-[#FECACA] bg-[#FEF2F2] px-3.5 py-2.5 text-sm text-[#B91C1C]"
            >
              {error}
            </div>
          )}
        </div>
        {/* aria-disabled, e não disabled: um botão desativado perderia o foco para a página */}
        <div className="flex justify-end gap-2 px-6 pb-5">
          <button
            ref={cancelRef}
            type="button"
            aria-disabled={busy}
            onClick={cancel}
            className="rounded-md border border-[#CBD5E1] px-4 py-2 text-sm font-medium text-[#475569] hover:bg-[#F1F5F9] aria-disabled:cursor-not-allowed aria-disabled:opacity-60 cursor-pointer"
          >
            Cancelar
          </button>
          <button
            ref={confirmRef}
            type="button"
            aria-disabled={busy || blocked}
            onClick={() => void run()}
            className={`rounded-md px-4 py-2 text-sm font-semibold text-white aria-disabled:cursor-not-allowed aria-disabled:opacity-60 cursor-pointer ${
              destructive ? "bg-[#B91C1C] hover:bg-[#991B1B]" : "bg-[#C2410C] hover:bg-[#9A3412]"
            }`}
          >
            {busy ? busyLabel : confirmLabel}
          </button>
        </div>
      </div>
    </div>
  );
}
