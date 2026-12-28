"use client";

import { useEffect, useRef, useState } from "react";
import { UserPlus } from "@phosphor-icons/react";
import { useConfirm } from "@/components/ConfirmProvider";
import { api, ApiError } from "@/lib/api";
import { formatDateTime } from "@/lib/format";
import { refreshPublicConfig } from "@/lib/publicConfig";
import type { RegistrationSettings } from "@/types/domain";

function describeError(err: unknown, fallback: string): string {
  if (!(err instanceof ApiError)) return `${fallback} Verifique a conexão e tente de novo.`;
  if (err.status === 429) return "Muitas requisições em pouco tempo. Aguarde um minuto e tente de novo.";
  if (err.status >= 500) return `${fallback} O servidor não respondeu como esperado. Tente de novo.`;
  return err.message;
}

const SAVE_ERROR = "Não foi possível alterar o cadastro.";

/** Liga e desliga o cadastro público (/cadastro), sem mexer no servidor. */
export function PublicRegistrationCard() {
  const confirm = useConfirm();
  const [settings, setSettings] = useState<RegistrationSettings | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);
  const [saving, setSaving] = useState(false);
  // O estado só muda na próxima renderização; a ref barra o segundo clique antes disso
  const savingRef = useRef(false);

  useEffect(() => {
    let active = true;
    setError(null);
    api
      .getRegistrationSettings()
      .then((loaded) => {
        if (active) setSettings(loaded);
      })
      .catch((err) => {
        if (active) setError(describeError(err, "Não foi possível consultar o cadastro público."));
      });
    return () => {
      active = false;
    };
  }, [attempt]);

  async function save(enabled: boolean | null) {
    const updated = await api.updateRegistrationSettings(enabled);
    setSettings(updated);
    refreshPublicConfig();
    setNotice(
      updated.effective
        ? "Cadastro ligado. O link “Criar conta” já aparece na tela de login."
        : "Cadastro desligado. As contas que já existem não mudam.",
    );
  }

  /** `opens`: a mudança abre o cadastro, e por isso passa pela confirmação. */
  function change(enabled: boolean | null, opens: boolean) {
    if (savingRef.current) return;
    setError(null);
    setNotice(null);
    if (opens) {
      confirm({
        title: "Ligar cadastro público",
        message: "Qualquer pessoa que abrir o site poderá criar uma conta comum e entrar na hora. Antes de ligar:",
        details: [
          "Revise os textos e o contato na aba Termos e Privacidade: o cadastro pede a concordância com eles.",
          "Ative o 2FA da sua conta de administrador, em Minha conta.",
        ],
        warning: "O sistema não confirma o e-mail: alguém pode se cadastrar com um endereço que não é seu.",
        confirmLabel: "Ligar cadastro",
        busyLabel: "Ligando...",
        onConfirm: async () => {
          try {
            await save(enabled);
          } catch (err) {
            throw new ApiError(describeError(err, SAVE_ERROR), err instanceof ApiError ? err.status : 0);
          }
        },
      });
      return;
    }
    savingRef.current = true;
    setSaving(true);
    save(enabled)
      .catch((err) => setError(describeError(err, SAVE_ERROR)))
      .finally(() => {
        savingRef.current = false;
        setSaving(false);
      });
  }

  const on = settings?.effective ?? false;

  return (
    <section
      aria-labelledby="registration-title"
      aria-busy={saving}
      className="space-y-3 rounded-lg border border-[#E2E8F0] bg-white p-4"
    >
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <UserPlus size={18} weight="bold" className="shrink-0 text-[#C2410C]" aria-hidden />
            <h2 id="registration-title" className="text-sm font-semibold text-[#0F172A]">
              Cadastro público
            </h2>
            {settings && (
              <span
                className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                  on ? "bg-[#F0FDF4] text-[#15803D]" : "bg-[#F1F5F9] text-[#475569]"
                }`}
              >
                {on ? "Ligado" : "Desligado"}
              </span>
            )}
          </div>
          <p className="mt-1 text-sm text-[#475569]">
            {!settings
              ? error
                ? "Situação desconhecida."
                : "Carregando..."
              : on
                ? "Qualquer pessoa pode criar uma conta pela tela de login."
                : "Só administradores criam contas."}
          </p>
          {settings && (
            <p className="mt-0.5 text-xs text-[#64748B]">
              {settings.saved === null
                ? "Vale o padrão do servidor (.env)."
                : `Definido neste painel${settings.updated_at ? ` em ${formatDateTime(settings.updated_at)}` : ""}.`}
            </p>
          )}
        </div>
        {settings ? (
          <div className="flex shrink-0 flex-wrap items-center gap-x-4 gap-y-2">
            {/* aria-disabled, e não disabled: um botão desativado perderia o foco para a página */}
            <button
              type="button"
              aria-disabled={saving}
              onClick={() => change(!on, !on)}
              className={`whitespace-nowrap rounded-md px-3.5 py-2 text-sm font-semibold aria-disabled:opacity-60 cursor-pointer ${
                on
                  ? "border border-[#CBD5E1] text-[#0F172A] hover:bg-[#F1F5F9]"
                  : "bg-[#C2410C] text-white hover:bg-[#9A3412]"
              }`}
            >
              {saving ? "Salvando..." : on ? "Desligar cadastro" : "Ligar cadastro"}
            </button>
            {settings.saved !== null && (
              <button
                type="button"
                aria-disabled={saving}
                onClick={() => change(null, settings.server_default && !on)}
                title={`No servidor, o cadastro está ${settings.server_default ? "ligado" : "desligado"}`}
                className="text-xs font-medium text-[#475569] underline underline-offset-2 hover:text-[#0F172A] aria-disabled:opacity-60 cursor-pointer"
              >
                Usar o padrão do servidor ({settings.server_default ? "ligado" : "desligado"})
              </button>
            )}
          </div>
        ) : (
          error && (
            <button
              type="button"
              onClick={() => setAttempt((n) => n + 1)}
              className="self-start whitespace-nowrap rounded-md border border-[#CBD5E1] px-3.5 py-2 text-sm font-semibold text-[#0F172A] hover:bg-[#F1F5F9] cursor-pointer"
            >
              Tentar de novo
            </button>
          )
        )}
      </div>
      {error && (
        <p role="alert" className="rounded-md border border-[#FECACA] bg-[#FEF2F2] px-3.5 py-2.5 text-sm text-[#B91C1C]">
          {error}
        </p>
      )}
      {notice && (
        <p role="status" className="rounded-md border border-[#BBF7D0] bg-[#F0FDF4] px-3.5 py-2.5 text-sm text-[#15803D]">
          {notice}
        </p>
      )}
    </section>
  );
}
