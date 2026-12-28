"use client";

import { useEffect, useState, type FormEvent } from "react";
import Link from "next/link";
import { ArrowLeft, UserPlus, Wall } from "@phosphor-icons/react";
import { useAuth } from "@/components/AuthProvider";
import { LegalFooter } from "@/components/legal/LegalFooter";
import { api, ApiError } from "@/lib/api";
import { withBasePath } from "@/lib/basePath";
import { loadPublicConfig } from "@/lib/publicConfig";

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

const INPUT_CLASS =
  "w-full rounded-md border border-[#CBD5E1] bg-white px-3.5 py-2.5 text-sm text-[#0F172A] placeholder:text-[#94A3B8] focus:border-[#C2410C] focus:outline-none focus:ring-2 focus:ring-[#C2410C]/20";

const LEGAL_LINK_CLASS = "font-medium text-[#C2410C] underline underline-offset-2 hover:text-[#9A3412]";

type RegistrationStatus = "loading" | "open" | "closed";

function registerErrorMessage(err: unknown): string {
  if (!(err instanceof ApiError)) {
    return "Não foi possível criar a conta. Verifique sua conexão e tente novamente.";
  }
  // 422 details are a list of field errors, not a displayable message
  if (err.status === 422) {
    if (err.message.includes("Termos de Uso")) return err.message;
    return "Dados inválidos. Confira o nome, o e-mail e a senha (8 a 128 caracteres).";
  }
  // Nginx answers 503 when the rate limit is exceeded
  if (err.status === 429 || err.status === 503) {
    return "Muitas tentativas em sequência. Aguarde um minuto e tente novamente.";
  }
  return err.message;
}

export default function CadastroPage() {
  const { setUser } = useAuth();
  const [registration, setRegistration] = useState<RegistrationStatus>("loading");
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [acceptedTerms, setAcceptedTerms] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    loadPublicConfig()
      .then((config) => {
        if (active) setRegistration(config.allow_public_registration ? "open" : "closed");
      })
      .catch(() => {
        // The backend still enforces the flag, so let the user try
        if (active) setRegistration("open");
      });
    return () => {
      active = false;
    };
  }, []);

  // Mandatory security rule: clear sensitive credentials when leaving/unmounting
  useEffect(() => {
    return () => {
      setPassword("");
      setConfirmPassword("");
    };
  }, []);

  function validate(): string | null {
    if (fullName.trim().length < 2) return "Informe seu nome completo.";
    if (!EMAIL_PATTERN.test(email.trim())) return "Informe um e-mail válido.";
    if (password.length < 8) return "A senha deve ter no mínimo 8 caracteres.";
    if (password !== confirmPassword) return "As senhas não conferem.";
    if (!acceptedTerms) return "Para criar a conta, marque que concorda com os Termos de Uso.";
    return null;
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    const validationError = validate();
    setError(validationError);
    if (validationError) return;

    setSubmitting(true);
    try {
      const res = await api.register({
        full_name: fullName.trim(),
        email: email.trim(),
        password,
        accepted_terms: acceptedTerms,
      });
      if (res.user) {
        setUser(res.user);
      }
      setPassword("");
      setConfirmPassword("");
      window.location.assign(withBasePath("/obras"));
    } catch (err) {
      if (err instanceof ApiError && err.status === 403) {
        setPassword("");
        setConfirmPassword("");
        setRegistration("closed");
        return;
      }
      setError(registerErrorMessage(err));
    } finally {
      setSubmitting(false);
    }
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
          {registration === "loading" && (
            <p className="text-sm text-[#475569]">Carregando formulário...</p>
          )}

          {registration === "closed" && (
            <div className="space-y-5">
              <div>
                <h2 className="text-lg font-semibold text-[#0F172A]">Cadastro desativado</h2>
                <p className="mt-1 text-sm text-[#475569]">
                  O cadastro público está desativado. Solicite acesso ao administrador.
                </p>
              </div>
              <Link
                href="/login"
                className="inline-flex items-center gap-1.5 text-sm font-medium text-[#475569] hover:text-[#0F172A]"
              >
                <ArrowLeft size={16} />
                Voltar ao login
              </Link>
            </div>
          )}

          {registration === "open" && (
            <form onSubmit={handleSubmit} className="space-y-5" noValidate>
              <div>
                <h2 className="text-lg font-semibold text-[#0F172A]">Criar conta</h2>
                <p className="mt-1 text-sm text-[#475569]">
                  Cadastre-se para criar obras, calcular materiais e gerar relatórios.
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
                <label htmlFor="full-name" className="block text-sm font-medium text-[#0F172A]">
                  Nome completo
                </label>
                <input
                  id="full-name"
                  name="full_name"
                  type="text"
                  autoComplete="name"
                  required
                  maxLength={160}
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  className={INPUT_CLASS}
                />
              </div>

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
                  placeholder="voce@empresa.com"
                  className={INPUT_CLASS}
                />
              </div>

              <div className="space-y-1.5">
                <label htmlFor="password" className="block text-sm font-medium text-[#0F172A]">
                  Senha
                </label>
                <input
                  id="password"
                  name="password"
                  type="password"
                  autoComplete="new-password"
                  required
                  maxLength={128}
                  aria-describedby="password-hint"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className={INPUT_CLASS}
                />
                <p id="password-hint" className="text-xs text-[#64748B]">
                  Mínimo de 8 caracteres.
                </p>
              </div>

              <div className="space-y-1.5">
                <label
                  htmlFor="confirm-password"
                  className="block text-sm font-medium text-[#0F172A]"
                >
                  Confirmar senha
                </label>
                <input
                  id="confirm-password"
                  name="confirm_password"
                  type="password"
                  autoComplete="new-password"
                  required
                  maxLength={128}
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  className={INPUT_CLASS}
                />
              </div>

              <div className="flex items-start gap-2.5">
                <input
                  id="accepted-terms"
                  name="accepted_terms"
                  type="checkbox"
                  required
                  checked={acceptedTerms}
                  onChange={(e) => setAcceptedTerms(e.target.checked)}
                  className="mt-0.5 h-4 w-4 shrink-0 accent-[#C2410C]"
                />
                <label htmlFor="accepted-terms" className="text-sm text-[#475569]">
                  Li e concordo com os{" "}
                  <Link href="/termos" target="_blank" rel="noopener" className={LEGAL_LINK_CLASS}>
                    Termos de Uso
                  </Link>{" "}
                  e estou ciente da{" "}
                  <Link href="/privacidade" target="_blank" rel="noopener" className={LEGAL_LINK_CLASS}>
                    Política de Privacidade
                  </Link>
                  .
                </label>
              </div>

              <button
                type="submit"
                disabled={submitting || !fullName || !email || !password || !confirmPassword || !acceptedTerms}
                className="w-full inline-flex items-center justify-center gap-2 rounded-md bg-[#C2410C] px-4 py-2.5 text-sm font-semibold text-white hover:bg-[#9A3412] active:scale-[0.98] disabled:opacity-60 transition cursor-pointer"
              >
                <UserPlus size={18} weight="bold" />
                {submitting ? "Criando conta..." : "Criar conta"}
              </button>

              <p className="text-center text-sm text-[#475569]">
                Já tenho conta?{" "}
                <Link href="/login" className="font-medium text-[#C2410C] hover:text-[#9A3412]">
                  Entrar
                </Link>
              </p>
            </form>
          )}
        </div>

        <p className="mt-6 text-center text-xs text-[#64748B]">
          CalcMateriais v1.0 • Licença MIT • Módulo open source da suíte CalcObra
        </p>
        <LegalFooter newTab className="mt-3 justify-center text-center" />
      </div>
    </div>
  );
}
