"use client";

import { useState, type FormEvent } from "react";
import { Key, ShieldCheck, ShieldSlash, UserCircle } from "@phosphor-icons/react";
import { AppShell } from "@/components/AppShell";
import { BrandingSection } from "@/components/BrandingSection";
import { useAuth } from "@/components/AuthProvider";
import { api, ApiError } from "@/lib/api";
import type { TwoFactorSetupResponse } from "@/types/domain";

export default function ContaPage() {
  const { user, setUser } = useAuth();

  // Password form state
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [savingPwd, setSavingPwd] = useState(false);
  const [pwdMessage, setPwdMessage] = useState<string | null>(null);
  const [pwdError, setPwdError] = useState<string | null>(null);

  // 2FA state
  const [setupData, setSetupData] = useState<TwoFactorSetupResponse | null>(null);
  const [enableCode, setEnableCode] = useState("");
  const [disablePassword, setDisablePassword] = useState("");
  const [disableCode, setDisableCode] = useState("");
  const [working2fa, setWorking2fa] = useState(false);
  const [twofaMessage, setTwofaMessage] = useState<string | null>(null);
  const [twofaError, setTwofaError] = useState<string | null>(null);

  async function handleChangePassword(event: FormEvent) {
    event.preventDefault();
    setPwdError(null);
    setPwdMessage(null);
    if (newPassword.length < 8) {
      setPwdError("A nova senha deve ter no mínimo 8 caracteres.");
      return;
    }
    if (newPassword !== confirmPassword) {
      setPwdError("A confirmação de senha não confere.");
      return;
    }
    setSavingPwd(true);
    try {
      const res = await api.changePassword(currentPassword, newPassword);
      setPwdMessage(res.message);
      setCurrentPassword("");
      setNewPassword("");
      setConfirmPassword("");
    } catch (err) {
      setPwdError(err instanceof ApiError ? err.message : "Erro ao alterar senha.");
    } finally {
      setSavingPwd(false);
    }
  }

  async function handleStart2fa() {
    setTwofaError(null);
    setTwofaMessage(null);
    setWorking2fa(true);
    try {
      const data = await api.setup2fa();
      setSetupData(data);
    } catch (err) {
      setTwofaError(err instanceof ApiError ? err.message : "Erro ao iniciar 2FA.");
    } finally {
      setWorking2fa(false);
    }
  }

  async function handleEnable2fa(event: FormEvent) {
    event.preventDefault();
    setTwofaError(null);
    setTwofaMessage(null);
    setWorking2fa(true);
    try {
      const updated = await api.enable2fa(enableCode.trim());
      setUser(updated);
      setSetupData(null);
      setEnableCode("");
      setTwofaMessage("Autenticação em dois fatores ativada com sucesso.");
    } catch (err) {
      setTwofaError(err instanceof ApiError ? err.message : "Código 2FA inválido.");
    } finally {
      setWorking2fa(false);
    }
  }

  async function handleDisable2fa(event: FormEvent) {
    event.preventDefault();
    setTwofaError(null);
    setTwofaMessage(null);
    setWorking2fa(true);
    try {
      const updated = await api.disable2fa(disablePassword, disableCode.trim());
      setUser(updated);
      setDisablePassword("");
      setDisableCode("");
      setTwofaMessage("Autenticação em dois fatores desativada.");
    } catch (err) {
      setTwofaError(err instanceof ApiError ? err.message : "Não foi possível desativar o 2FA.");
    } finally {
      setWorking2fa(false);
    }
  }

  return (
    <AppShell>
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-[#0F172A]">Minha conta</h1>
          <p className="mt-1 text-sm text-[#475569]">
            Gerencie sua senha, a autenticação em dois fatores (TOTP) e a identidade dos seus PDFs.
          </p>
        </div>

        {user && (
          <div className="rounded-lg border border-[#E2E8F0] bg-white p-5 flex flex-wrap items-center justify-between gap-4">
            <div className="flex items-center gap-3.5">
              <span className="flex h-11 w-11 items-center justify-center rounded-full bg-[#F1F5F9] text-[#0F172A]">
                <UserCircle size={26} />
              </span>
              <div>
                <div className="text-base font-semibold text-[#0F172A]">{user.full_name}</div>
                <div className="text-sm text-[#475569]">{user.email}</div>
              </div>
            </div>
            <div className="flex items-center gap-2">
              <span className="rounded-full bg-[#F1F5F9] px-3 py-1 text-xs font-semibold text-[#0F172A]">
                {user.role === "admin" ? "Administrador" : "Usuário"}
              </span>
              <span
                className={`rounded-full px-3 py-1 text-xs font-semibold ${
                  user.totp_enabled
                    ? "bg-[#F0FDF4] text-[#15803D]"
                    : "bg-[#FFFBEB] text-[#B45309]"
                }`}
              >
                {user.totp_enabled ? "2FA Ativo" : "2FA Inativo"}
              </span>
            </div>
          </div>
        )}

        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          {/* Change Password */}
          <section className="rounded-lg border border-[#E2E8F0] bg-white p-6 space-y-4">
            <div className="flex items-center gap-2">
              <Key size={20} className="text-[#C2410C]" weight="bold" />
              <h2 className="text-lg font-semibold text-[#0F172A]">Alterar senha</h2>
            </div>

            {pwdError && (
              <div className="rounded-md border border-[#FECACA] bg-[#FEF2F2] px-3.5 py-2.5 text-sm text-[#B91C1C]">
                {pwdError}
              </div>
            )}
            {pwdMessage && (
              <div className="rounded-md border border-[#BBF7D0] bg-[#F0FDF4] px-3.5 py-2.5 text-sm text-[#15803D]">
                {pwdMessage}
              </div>
            )}

            <form onSubmit={handleChangePassword} className="space-y-4">
              <div className="space-y-1.5">
                <label htmlFor="cur-pwd" className="block text-sm font-medium text-[#0F172A]">
                  Senha atual
                </label>
                <input
                  id="cur-pwd"
                  type="password"
                  required
                  value={currentPassword}
                  onChange={(e) => setCurrentPassword(e.target.value)}
                  className="w-full rounded-md border border-[#CBD5E1] px-3 py-2 text-sm text-[#0F172A] focus:border-[#C2410C] focus:outline-none focus:ring-2 focus:ring-[#C2410C]/20"
                />
              </div>

              <div className="space-y-1.5">
                <label htmlFor="new-pwd" className="block text-sm font-medium text-[#0F172A]">
                  Nova senha (mínimo 8 caracteres)
                </label>
                <input
                  id="new-pwd"
                  type="password"
                  required
                  minLength={8}
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  className="w-full rounded-md border border-[#CBD5E1] px-3 py-2 text-sm text-[#0F172A] focus:border-[#C2410C] focus:outline-none focus:ring-2 focus:ring-[#C2410C]/20"
                />
              </div>

              <div className="space-y-1.5">
                <label htmlFor="conf-pwd" className="block text-sm font-medium text-[#0F172A]">
                  Confirmar nova senha
                </label>
                <input
                  id="conf-pwd"
                  type="password"
                  required
                  minLength={8}
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  className="w-full rounded-md border border-[#CBD5E1] px-3 py-2 text-sm text-[#0F172A] focus:border-[#C2410C] focus:outline-none focus:ring-2 focus:ring-[#C2410C]/20"
                />
              </div>

              <button
                type="submit"
                disabled={savingPwd}
                className="rounded-md bg-[#C2410C] px-4 py-2 text-sm font-semibold text-white hover:bg-[#9A3412] disabled:opacity-60 cursor-pointer"
              >
                {savingPwd ? "Atualizando..." : "Atualizar senha"}
              </button>
            </form>
          </section>

          {/* 2FA TOTP */}
          <section className="rounded-lg border border-[#E2E8F0] bg-white p-6 space-y-4">
            <div className="flex items-center gap-2">
              <ShieldCheck size={20} className="text-[#0F766E]" weight="bold" />
              <h2 className="text-lg font-semibold text-[#0F172A]">
                Autenticação em dois fatores (2FA)
              </h2>
            </div>

            {twofaError && (
              <div className="rounded-md border border-[#FECACA] bg-[#FEF2F2] px-3.5 py-2.5 text-sm text-[#B91C1C]">
                {twofaError}
              </div>
            )}
            {twofaMessage && (
              <div className="rounded-md border border-[#BBF7D0] bg-[#F0FDF4] px-3.5 py-2.5 text-sm text-[#15803D]">
                {twofaMessage}
              </div>
            )}

            {user && !user.totp_enabled ? (
              !setupData ? (
                <div className="space-y-4">
                  <p className="text-sm text-[#475569]">
                    Proteja sua conta com códigos temporários TOTP usando Google Authenticator,
                    Authy, Bitwarden ou 1Password.
                  </p>
                  <button
                    type="button"
                    onClick={() => void handleStart2fa()}
                    disabled={working2fa}
                    className="inline-flex items-center gap-2 rounded-md bg-[#0F766E] px-4 py-2 text-sm font-semibold text-white hover:opacity-90 disabled:opacity-60 cursor-pointer"
                  >
                    <ShieldCheck size={18} />
                    {working2fa ? "Gerando chave..." : "Configurar 2FA"}
                  </button>
                </div>
              ) : (
                <form onSubmit={handleEnable2fa} className="space-y-4">
                  <p className="text-sm text-[#475569]">
                    Escaneie o QR Code no aplicativo autenticador ou insira a chave secreta
                    manualmente:
                  </p>
                  <div className="mx-auto w-44 h-44 rounded-md border border-[#E2E8F0] bg-white p-2 flex items-center justify-center">
                    {/* eslint-disable-next-line @next/next/no-img-element */}
                    <img
                      src={`data:image/svg+xml;charset=utf-8,${encodeURIComponent(setupData.qr_svg)}`}
                      alt="QR Code para autenticação em dois fatores"
                      className="h-full w-full object-contain"
                    />
                  </div>
                  <div className="rounded-md bg-[#F1F5F9] px-3 py-2 text-center font-mono-metric text-xs text-[#0F172A] break-all">
                    {setupData.secret}
                  </div>
                  <div className="space-y-1.5">
                    <label htmlFor="enable-2fa-code" className="block text-sm font-medium text-[#0F172A]">
                      Código de 6 dígitos para confirmar
                    </label>
                    <input
                      id="enable-2fa-code"
                      type="text"
                      inputMode="numeric"
                      maxLength={6}
                      required
                      value={enableCode}
                      onChange={(e) => setEnableCode(e.target.value.replace(/\D/g, ""))}
                      placeholder="000000"
                      className="w-full rounded-md border border-[#CBD5E1] px-3 py-2 text-center font-mono-metric text-lg tracking-[0.25em] text-[#0F172A]"
                    />
                  </div>
                  <div className="flex items-center gap-2">
                    <button
                      type="submit"
                      disabled={working2fa || enableCode.length < 6}
                      className="rounded-md bg-[#0F766E] px-4 py-2 text-sm font-semibold text-white hover:opacity-90 disabled:opacity-60 cursor-pointer"
                    >
                      {working2fa ? "Ativando..." : "Ativar 2FA"}
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        setSetupData(null);
                        setEnableCode("");
                      }}
                      className="rounded-md border border-[#CBD5E1] px-4 py-2 text-sm font-medium text-[#475569] hover:bg-[#F1F5F9] cursor-pointer"
                    >
                      Cancelar
                    </button>
                  </div>
                </form>
              )
            ) : (
              <form onSubmit={handleDisable2fa} className="space-y-4">
                <p className="text-sm text-[#475569]">
                  O 2FA está ativo nesta conta. Para desativar, confirme sua senha atual e o código
                  atual do autenticador.
                </p>
                <div className="space-y-1.5">
                  <label htmlFor="dis-pwd" className="block text-sm font-medium text-[#0F172A]">
                    Senha atual
                  </label>
                  <input
                    id="dis-pwd"
                    type="password"
                    required
                    value={disablePassword}
                    onChange={(e) => setDisablePassword(e.target.value)}
                    className="w-full rounded-md border border-[#CBD5E1] px-3 py-2 text-sm text-[#0F172A]"
                  />
                </div>
                <div className="space-y-1.5">
                  <label htmlFor="dis-code" className="block text-sm font-medium text-[#0F172A]">
                    Código 2FA atual
                  </label>
                  <input
                    id="dis-code"
                    type="text"
                    inputMode="numeric"
                    maxLength={6}
                    required
                    value={disableCode}
                    onChange={(e) => setDisableCode(e.target.value.replace(/\D/g, ""))}
                    placeholder="000000"
                    className="w-full rounded-md border border-[#CBD5E1] px-3 py-2 font-mono-metric text-sm text-[#0F172A]"
                  />
                </div>
                <button
                  type="submit"
                  disabled={working2fa || !disablePassword || disableCode.length < 6}
                  className="inline-flex items-center gap-1.5 rounded-md border border-[#FECACA] bg-[#FEF2F2] px-4 py-2 text-sm font-semibold text-[#B91C1C] hover:bg-[#FEE2E2] disabled:opacity-60 cursor-pointer"
                >
                  <ShieldSlash size={18} />
                  {working2fa ? "Desativando..." : "Desativar 2FA"}
                </button>
              </form>
            )}
          </section>
        </div>

        <BrandingSection />
      </div>
    </AppShell>
  );
}
