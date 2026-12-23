"use client";

import { useState, type FormEvent } from "react";
import Link from "next/link";
import { ArrowLeft, EnvelopeSimple, Wall } from "@phosphor-icons/react";
import { api, ApiError } from "@/lib/api";

export default function RecuperarSenhaPage() {
  const [email, setEmail] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setFeedback(null);
    setSubmitting(true);
    try {
      const res = await api.forgotPassword(email.trim());
      setFeedback(res.message);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Erro ao solicitar recuperação.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="min-h-[100dvh] bg-[#F6F7F8] flex flex-col justify-center px-4 py-10">
      <div className="mx-auto w-full max-w-md">
        <div className="mb-6 flex items-center gap-3">
          <span className="flex h-10 w-10 items-center justify-center rounded-lg bg-[#C2410C] text-white">
            <Wall size={22} weight="bold" />
          </span>
          <div>
            <h1 className="text-xl font-bold text-[#0F172A]">CalcMateriais</h1>
            <p className="text-xs text-[#475569]">Recuperação de senha via SMTP</p>
          </div>
        </div>

        <div className="rounded-lg border border-[#CBD5E1] bg-white p-6 shadow-sm space-y-5">
          <div>
            <h2 className="text-lg font-semibold text-[#0F172A]">Recuperar senha</h2>
            <p className="mt-1 text-sm text-[#475569]">
              Informe seu e-mail cadastrado para receber um link de redefinição.
            </p>
          </div>

          {error && (
            <div className="rounded-md border border-[#FECACA] bg-[#FEF2F2] px-3.5 py-2.5 text-sm text-[#B91C1C]">
              {error}
            </div>
          )}
          {feedback && (
            <div className="rounded-md border border-[#BBF7D0] bg-[#F0FDF4] px-3.5 py-2.5 text-sm text-[#15803D]">
              {feedback}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="space-y-1.5">
              <label htmlFor="recover-email" className="block text-sm font-medium text-[#0F172A]">
                E-mail cadastrado
              </label>
              <input
                id="recover-email"
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="voce@empresa.com"
                className="w-full rounded-md border border-[#CBD5E1] bg-white px-3.5 py-2.5 text-sm text-[#0F172A] focus:border-[#C2410C] focus:outline-none focus:ring-2 focus:ring-[#C2410C]/20"
              />
            </div>

            <button
              type="submit"
              disabled={submitting || !email}
              className="w-full inline-flex items-center justify-center gap-2 rounded-md bg-[#C2410C] px-4 py-2.5 text-sm font-semibold text-white hover:bg-[#9A3412] disabled:opacity-60 cursor-pointer"
            >
              <EnvelopeSimple size={18} />
              {submitting ? "Enviando..." : "Enviar link de redefinição"}
            </button>
          </form>

          <Link
            href="/login"
            className="inline-flex items-center gap-1.5 text-sm font-medium text-[#475569] hover:text-[#0F172A]"
          >
            <ArrowLeft size={16} />
            Voltar ao login
          </Link>
        </div>
      </div>
    </div>
  );
}
