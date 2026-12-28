"use client";

import { useEffect, useState, type FormEvent } from "react";
import Link from "next/link";
import { ArrowLeft, Key, ShieldCheck, Wall } from "@phosphor-icons/react";
import { useAuth } from "@/components/AuthProvider";
import { LegalFooter } from "@/components/legal/LegalFooter";
import { api, ApiError } from "@/lib/api";
import { withBasePath } from "@/lib/basePath";
import { loadPublicConfig } from "@/lib/publicConfig";

export default function LoginPage() {
  const { setUser } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [totpCode, setTotpCode] = useState("");
  const [tempToken, setTempToken] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [allowRegistration, setAllowRegistration] = useState(false);
  const [calculatorEnabled, setCalculatorEnabled] = useState(false);

  useEffect(() => {
    let active = true;
    loadPublicConfig()
      .then((config) => {
        if (!active) return;
        setAllowRegistration(config.allow_public_registration);
        setCalculatorEnabled(config.public_calculator_enabled === true);
      })
      .catch(() => {
        // Keep the optional links hidden when the config is unavailable
      });
    return () => {
      active = false;
    };
  }, []);

  // Mandatory security rule: clear sensitive credentials when leaving/unmounting
  useEffect(() => {
    return () => {
      setPassword("");
      setTotpCode("");
      setTempToken(null);
    };
  }, []);

  async function handleLoginSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const res = await api.login(email.trim(), password);
      if (res.requires_2fa && res.temp_token) {
        setTempToken(res.temp_token);
        setPassword("");
        setTotpCode("");
        return;
      }
      if (res.user) {
        setUser(res.user);
      }
      setPassword("");
      setTotpCode("");
      window.location.assign(withBasePath("/obras"));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Não foi possível entrar.");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleVerify2fa(event: FormEvent) {
    event.preventDefault();
    if (!tempToken) return;
    setError(null);
    setSubmitting(true);
    try {
      const res = await api.verify2fa(tempToken, totpCode.trim());
      if (res.user) {
        setUser(res.user);
      }
      setPassword("");
      setTotpCode("");
      setTempToken(null);
      window.location.assign(withBasePath("/obras"));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Código 2FA inválido.");
    } finally {
      setSubmitting(false);
    }
  }

  function handleBackToCredentials() {
    setTempToken(null);
    setTotpCode("");
    setPassword("");
    setError(null);
  }

  return (
    <div className="min-h-[100dvh] bg-[#F6F7F8] flex flex-col justify-center px-4 py-10">
      <div className="mx-auto w-full max-w-md">
        <div className="mb-8 flex items-center gap-3">
          <span className="flex h-11 w-11 items-center justify-center rounded-lg bg-[#C2410C] text-white">
            <Wall size={24} weight="bold" />
          </span>
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-[#0F172A]">CalcMateriais</h1>
            <p className="text-sm text-[#475569]">Cálculo de materiais • Suíte CalcObra</p>
          </div>
        </div>

        <div className="rounded-lg border border-[#CBD5E1] bg-white p-6 sm:p-8 shadow-sm">
          {!tempToken ? (
            <form onSubmit={handleLoginSubmit} className="space-y-5" noValidate>
              <div>
                <h2 className="text-lg font-semibold text-[#0F172A]">Entrar na conta</h2>
                <p className="mt-1 text-sm text-[#475569]">
                  Acesse suas obras, cálculos de materiais e relatórios técnicos.
                </p>
              </div>

              {error && (
                <div
                  role="alert"
                  className="rounded-md border border-[#FECACA] bg-[#FEF2F2] px-3.5 py-2.5 text-sm text-[#B91C1C]"
                >
                  {error}
                </div>
              )}

              <div className="space-y-1.5">
                <label htmlFor="email" className="block text-sm font-medium text-[#0F172A]">
                  E-mail
                </label>
                <input
                  id="email"
                  name="email"
                  type="email"
                  autoComplete="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="admin@calcmateriais.com"
                  className="w-full rounded-md border border-[#CBD5E1] bg-white px-3.5 py-2.5 text-sm text-[#0F172A] placeholder:text-[#94A3B8] focus:border-[#C2410C] focus:outline-none focus:ring-2 focus:ring-[#C2410C]/20"
                />
              </div>

              <div className="space-y-1.5">
                <div className="flex items-center justify-between">
                  <label htmlFor="password" className="block text-sm font-medium text-[#0F172A]">
                    Senha
                  </label>
                  <Link
                    href="/recuperar-senha"
                    className="text-xs font-medium text-[#C2410C] hover:text-[#9A3412]"
                  >
                    Esqueci minha senha
                  </Link>
                </div>
                <input
                  id="password"
                  name="password"
                  type="password"
                  autoComplete="current-password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="w-full rounded-md border border-[#CBD5E1] bg-white px-3.5 py-2.5 text-sm text-[#0F172A] focus:border-[#C2410C] focus:outline-none focus:ring-2 focus:ring-[#C2410C]/20"
                />
              </div>

              <button
                type="submit"
                disabled={submitting || !email || !password}
                className="w-full inline-flex items-center justify-center gap-2 rounded-md bg-[#C2410C] px-4 py-2.5 text-sm font-semibold text-white hover:bg-[#9A3412] active:scale-[0.98] disabled:opacity-60 transition cursor-pointer"
              >
                <Key size={18} weight="bold" />
                {submitting ? "Entrando..." : "Entrar"}
              </button>

              {calculatorEnabled && (
                <p className="text-center text-sm">
                  <Link href="/calcular" className="font-medium text-[#0F766E] hover:text-[#115E59]">
                    Testar calculadora rápida (1 cômodo)
                  </Link>
                </p>
              )}

              {allowRegistration && (
                <p className="text-center text-sm text-[#475569]">
                  Não tem conta?{" "}
                  <Link
                    href="/cadastro"
                    className="font-medium text-[#C2410C] hover:text-[#9A3412]"
                  >
                    Criar conta
                  </Link>
                </p>
              )}
            </form>
          ) : (
            <form onSubmit={handleVerify2fa} className="space-y-5">
              <div className="flex items-center gap-2.5">
                <ShieldCheck size={24} className="text-[#0F766E]" weight="bold" />
                <div>
                  <h2 className="text-lg font-semibold text-[#0F172A]">Verificação em dois fatores</h2>
                  <p className="text-sm text-[#475569]">
                    Informe o código de 6 dígitos do seu aplicativo autenticador.
                  </p>
                </div>
              </div>

              {error && (
                <div
                  role="alert"
                  className="rounded-md border border-[#FECACA] bg-[#FEF2F2] px-3.5 py-2.5 text-sm text-[#B91C1C]"
                >
                  {error}
                </div>
              )}

              <div className="space-y-1.5">
                <label htmlFor="totp" className="block text-sm font-medium text-[#0F172A]">
                  Código 2FA (6 dígitos)
                </label>
                <input
                  id="totp"
                  name="totp"
                  type="text"
                  inputMode="numeric"
                  autoComplete="one-time-code"
                  maxLength={6}
                  required
                  value={totpCode}
                  onChange={(e) => setTotpCode(e.target.value.replace(/\D/g, ""))}
                  placeholder="000000"
                  className="w-full rounded-md border border-[#CBD5E1] bg-white px-3.5 py-2.5 text-center text-xl tracking-[0.35em] font-mono-metric text-[#0F172A] focus:border-[#C2410C] focus:outline-none focus:ring-2 focus:ring-[#C2410C]/20"
                />
              </div>

              <div className="flex flex-col gap-2">
                <button
                  type="submit"
                  disabled={submitting || totpCode.length < 6}
                  className="w-full rounded-md bg-[#C2410C] px-4 py-2.5 text-sm font-semibold text-white hover:bg-[#9A3412] active:scale-[0.98] disabled:opacity-60 transition cursor-pointer"
                >
                  {submitting ? "Verificando..." : "Confirmar código"}
                </button>
                <button
                  type="button"
                  onClick={handleBackToCredentials}
                  className="w-full inline-flex items-center justify-center gap-1.5 rounded-md border border-[#CBD5E1] bg-white px-4 py-2 text-sm font-medium text-[#475569] hover:bg-[#F1F5F9] cursor-pointer"
                >
                  <ArrowLeft size={16} />
                  Voltar ao login
                </button>
              </div>
            </form>
          )}
        </div>

        <p className="mt-6 text-center text-xs text-[#64748B]">
          CalcMateriais v1.0 • Licença MIT • Módulo open source da suíte CalcObra
        </p>
        <LegalFooter className="mt-3 justify-center text-center" />
      </div>
    </div>
  );
}
