"use client";

import { Suspense, useState, type FormEvent } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { ArrowLeft, CheckCircle, Wall } from "@phosphor-icons/react";
import { api, ApiError } from "@/lib/api";

function ResetPasswordForm() {
  const searchParams = useSearchParams();
  const initialToken = searchParams.get("token") || "";
  const [token, setToken] = useState(initialToken);
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [success, setSuccess] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    if (newPassword.length < 8) {
      setError("A nova senha deve ter no mínimo 8 caracteres.");
      return;
    }
    if (newPassword !== confirmPassword) {
      setError("As senhas não conferem.");
      return;
    }
    setSubmitting(true);
    try {
      await api.resetPassword(token.trim(), newPassword);
      setSuccess(true);
      setNewPassword("");
      setConfirmPassword("");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Erro ao redefinir senha.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="rounded-lg border border-[#CBD5E1] bg-white p-6 shadow-sm space-y-5">
      <div>
        <h2 className="text-lg font-semibold text-[#0F172A]">Definir nova senha</h2>
        <p className="mt-1 text-sm text-[#475569]">
          Informe o token recebido por e-mail e crie uma senha forte (mínimo 8 caracteres).
        </p>
      </div>

      {error && (
        <div className="rounded-md border border-[#FECACA] bg-[#FEF2F2] px-3.5 py-2.5 text-sm text-[#B91C1C]">
          {error}
        </div>
      )}

      {success ? (
        <div className="space-y-4">
          <div className="flex items-start gap-2.5 rounded-md border border-[#BBF7D0] bg-[#F0FDF4] p-4 text-sm text-[#15803D]">
            <CheckCircle size={20} weight="bold" className="shrink-0 mt-0.5" />
            <span>Senha redefinida com sucesso. Você já pode entrar com a nova senha.</span>
          </div>
          <Link
            href="/login"
            className="w-full inline-flex items-center justify-center rounded-md bg-[#C2410C] px-4 py-2.5 text-sm font-semibold text-white hover:bg-[#9A3412]"
          >
            Ir para o login
          </Link>
        </div>
      ) : (
        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="space-y-1.5">
            <label htmlFor="reset-token" className="block text-sm font-medium text-[#0F172A]">
              Token de redefinição
            </label>
            <input
              id="reset-token"
              type="text"
              required
              value={token}
              onChange={(e) => setToken(e.target.value)}
              className="w-full rounded-md border border-[#CBD5E1] bg-white px-3.5 py-2 text-sm font-mono-metric text-[#0F172A] focus:border-[#C2410C] focus:outline-none focus:ring-2 focus:ring-[#C2410C]/20"
            />
          </div>

          <div className="space-y-1.5">
            <label htmlFor="new-password" className="block text-sm font-medium text-[#0F172A]">
              Nova senha
            </label>
            <input
              id="new-password"
              type="password"
              required
              minLength={8}
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              className="w-full rounded-md border border-[#CBD5E1] bg-white px-3.5 py-2 text-sm text-[#0F172A] focus:border-[#C2410C] focus:outline-none focus:ring-2 focus:ring-[#C2410C]/20"
            />
          </div>

          <div className="space-y-1.5">
            <label htmlFor="confirm-password" className="block text-sm font-medium text-[#0F172A]">
              Confirmar nova senha
            </label>
            <input
              id="confirm-password"
              type="password"
              required
              minLength={8}
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              className="w-full rounded-md border border-[#CBD5E1] bg-white px-3.5 py-2 text-sm text-[#0F172A] focus:border-[#C2410C] focus:outline-none focus:ring-2 focus:ring-[#C2410C]/20"
            />
          </div>

          <button
            type="submit"
            disabled={submitting || !token || !newPassword}
            className="w-full rounded-md bg-[#C2410C] px-4 py-2.5 text-sm font-semibold text-white hover:bg-[#9A3412] disabled:opacity-60 cursor-pointer"
          >
            {submitting ? "Salvando..." : "Redefinir senha"}
          </button>
        </form>
      )}

      <Link
        href="/login"
        className="inline-flex items-center gap-1.5 text-sm font-medium text-[#475569] hover:text-[#0F172A]"
      >
        <ArrowLeft size={16} />
        Voltar ao login
      </Link>
    </div>
  );
}

export default function RedefinirSenhaPage() {
  return (
    <div className="min-h-[100dvh] bg-[#F6F7F8] flex flex-col justify-center px-4 py-10">
      <div className="mx-auto w-full max-w-md">
        <div className="mb-6 flex items-center gap-3">
          <span className="flex h-10 w-10 items-center justify-center rounded-lg bg-[#C2410C] text-white">
            <Wall size={22} weight="bold" />
          </span>
          <div>
            <h1 className="text-xl font-bold text-[#0F172A]">CalcMateriais</h1>
            <p className="text-xs text-[#475569]">Redefinição de senha</p>
          </div>
        </div>
        <Suspense
          fallback={
            <div className="rounded-lg border border-[#CBD5E1] bg-white p-6 text-sm text-[#475569]">
              Carregando formulário...
            </div>
          }
        >
          <ResetPasswordForm />
        </Suspense>
      </div>
    </div>
  );
}
