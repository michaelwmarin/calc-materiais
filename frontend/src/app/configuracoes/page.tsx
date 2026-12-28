"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  EnvelopeSimple,
  Key,
  ListMagnifyingGlass,
  PaperPlaneTilt,
  Plus,
  Scales,
  ShieldSlash,
  Trash,
  UsersThree,
} from "@phosphor-icons/react";
import { AppShell } from "@/components/AppShell";
import { AuditLogPanel } from "@/components/AuditLogPanel";
import { useAuth } from "@/components/AuthProvider";
import { useConfirm } from "@/components/ConfirmProvider";
import { LegalSettingsSection } from "@/components/legal/LegalSettingsSection";
import { Modal } from "@/components/Modal";
import { PublicRegistrationCard } from "@/components/settings/PublicRegistrationCard";
import { api, ApiError } from "@/lib/api";
import { formatDate } from "@/lib/format";
import type { SmtpSettings, UserAdminItem, UserRole } from "@/types/domain";

function describeDisable2faError(err: ApiError): string {
  if (err.status === 429) return "Muitas requisições em pouco tempo. Aguarde um minuto e tente de novo.";
  if (err.status >= 500) return "O servidor não concluiu a remoção do 2FA. Tente de novo.";
  return err.message;
}

export default function ConfiguracoesPage() {
  const { user } = useAuth();
  const askConfirmation = useConfirm();
  const [activeTab, setActiveTab] = useState<"users" | "smtp" | "legal" | "audit">("users");
  // Depois de aberta, a seção continua montada: trocar de aba não apaga um texto ainda não salvo
  const [legalOpened, setLegalOpened] = useState(false);

  // Users state
  const [users, setUsers] = useState<UserAdminItem[]>([]);
  const [loadingUsers, setLoadingUsers] = useState(true);
  const [usersError, setUsersError] = useState<string | null>(null);
  const [usersSuccess, setUsersSuccess] = useState<string | null>(null);

  // Create user modal
  const [createOpen, setCreateOpen] = useState(false);
  const [newName, setNewName] = useState("");
  const [newEmail, setNewEmail] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [newRole, setNewRole] = useState<UserRole>("user");
  const [creating, setCreating] = useState(false);

  // Reset password modal
  const [resetTarget, setResetTarget] = useState<UserAdminItem | null>(null);
  const [resetPwd, setResetPwd] = useState("");
  const [resetting, setResetting] = useState(false);

  // SMTP state
  const [smtp, setSmtp] = useState<SmtpSettings | null>(null);
  const [smtpHost, setSmtpHost] = useState("");
  const [smtpPort, setSmtpPort] = useState("587");
  const [smtpUser, setSmtpUser] = useState("");
  const [smtpPassword, setSmtpPassword] = useState("");
  const [smtpFrom, setSmtpFrom] = useState("noreply@calcmateriais.com");
  const [smtpTls, setSmtpTls] = useState(true);
  const [savingSmtp, setSavingSmtp] = useState(false);
  const [testEmail, setTestEmail] = useState("");
  const [testingSmtp, setTestingSmtp] = useState(false);
  const [smtpFeedback, setSmtpFeedback] = useState<string | null>(null);
  const [smtpError, setSmtpError] = useState<string | null>(null);

  const loadAdminData = useCallback(async () => {
    if (!user || user.role !== "admin") return;
    setLoadingUsers(true);
    setUsersError(null);
    try {
      const [usersList, smtpCfg] = await Promise.all([api.listUsers(), api.getSmtp()]);
      setUsers(usersList);
      setSmtp(smtpCfg);
      setSmtpHost(smtpCfg.host);
      setSmtpPort(String(smtpCfg.port));
      setSmtpUser(smtpCfg.username);
      setSmtpFrom(smtpCfg.from_email);
      setSmtpTls(smtpCfg.use_tls);
      setTestEmail(user.email);
    } catch (err) {
      setUsersError(err instanceof ApiError ? err.message : "Erro ao carregar configurações.");
    } finally {
      setLoadingUsers(false);
    }
  }, [user]);

  useEffect(() => {
    void loadAdminData();
  }, [loadAdminData]);

  async function handleCreateUser(event: FormEvent) {
    event.preventDefault();
    setUsersError(null);
    setUsersSuccess(null);
    setCreating(true);
    try {
      const created = await api.createUser({
        full_name: newName.trim(),
        email: newEmail.trim(),
        password: newPassword,
        role: newRole,
        is_active: true,
      });
      setUsers((prev) => [...prev, created]);
      setUsersSuccess(`Usuário ${created.email} criado com sucesso.`);
      setNewName("");
      setNewEmail("");
      setNewPassword("");
      setNewRole("user");
    } catch (err) {
      setUsersError(err instanceof ApiError ? err.message : "Erro ao criar usuário.");
    } finally {
      setCreating(false);
      setCreateOpen(false);
    }
  }

  async function handleToggleActive(target: UserAdminItem) {
    setUsersError(null);
    setUsersSuccess(null);
    try {
      const updated = await api.updateUser(target.id, { is_active: !target.is_active });
      setUsers((prev) => prev.map((u) => (u.id === updated.id ? updated : u)));
    } catch (err) {
      setUsersError(err instanceof ApiError ? err.message : "Erro ao atualizar usuário.");
    }
  }

  async function handleToggleRole(target: UserAdminItem) {
    setUsersError(null);
    setUsersSuccess(null);
    const nextRole: UserRole = target.role === "admin" ? "user" : "admin";
    try {
      const updated = await api.updateUser(target.id, { role: nextRole });
      setUsers((prev) => prev.map((u) => (u.id === updated.id ? updated : u)));
    } catch (err) {
      setUsersError(err instanceof ApiError ? err.message : "Erro ao alterar perfil.");
    }
  }

  function handleDeleteUser(target: UserAdminItem) {
    setUsersError(null);
    setUsersSuccess(null);
    askConfirmation({
      title: "Excluir usuário",
      message: `Excluir permanentemente o usuário ${target.email}? As obras desta conta também serão apagadas. Esta ação não pode ser desfeita.`,
      confirmLabel: "Excluir",
      busyLabel: "Excluindo...",
      destructive: true,
      onConfirm: async () => {
        await api.deleteUser(target.id);
        setUsers((prev) => prev.filter((u) => u.id !== target.id));
        setUsersSuccess(`Usuário ${target.email} removido.`);
      },
    });
  }

  function handleDisable2fa(target: UserAdminItem) {
    setUsersError(null);
    setUsersSuccess(null);
    askConfirmation({
      title: "Remover 2FA",
      message: `${target.full_name} (${target.email}) passará a entrar só com a senha.`,
      details: [
        "As sessões abertas desta conta serão encerradas.",
        "Para voltar a usar o 2FA, a própria pessoa precisa ativá-lo de novo em Minha conta.",
      ],
      warning: "Antes de remover, confirme que o pedido veio mesmo do titular da conta.",
      confirmLabel: "Remover 2FA",
      busyLabel: "Removendo...",
      destructive: true,
      onConfirm: async () => {
        try {
          const updated = await api.adminDisable2fa(target.id);
          setUsers((prev) => prev.map((u) => (u.id === updated.id ? updated : u)));
          setUsersSuccess(`2FA de ${updated.email} removido. O próximo login pede só a senha.`);
        } catch (err) {
          if (!(err instanceof ApiError)) throw err;
          // A lista estava desatualizada: outra pessoa removeu o 2FA ou a conta
          if (err.status === 404 || err.status === 409) void api.listUsers().then(setUsers, () => undefined);
          throw new ApiError(describeDisable2faError(err), err.status, err.retryAfter);
        }
      },
    });
  }

  async function handleResetUserPassword(event: FormEvent) {
    event.preventDefault();
    if (!resetTarget) return;
    setUsersError(null);
    setUsersSuccess(null);
    setResetting(true);
    try {
      await api.adminResetUserPassword(resetTarget.id, resetPwd);
      setUsersSuccess(`Senha de ${resetTarget.email} redefinida com sucesso.`);
      setResetPwd("");
    } catch (err) {
      setUsersError(err instanceof ApiError ? err.message : "Erro ao redefinir senha.");
    } finally {
      setResetting(false);
      setResetTarget(null);
    }
  }

  async function handleSaveSmtp(event: FormEvent) {
    event.preventDefault();
    setSmtpError(null);
    setSmtpFeedback(null);
    setSavingSmtp(true);
    try {
      const updated = await api.updateSmtp({
        host: smtpHost.trim(),
        port: Number(smtpPort) || 587,
        username: smtpUser.trim(),
        password: smtpPassword || undefined,
        from_email: smtpFrom.trim(),
        use_tls: smtpTls,
      });
      setSmtp(updated);
      setSmtpPassword("");
      setSmtpFeedback("Configurações de SMTP salvas com sucesso.");
    } catch (err) {
      setSmtpError(err instanceof ApiError ? err.message : "Erro ao salvar SMTP.");
    } finally {
      setSavingSmtp(false);
    }
  }

  async function handleTestSmtp(event: FormEvent) {
    event.preventDefault();
    setSmtpError(null);
    setSmtpFeedback(null);
    setTestingSmtp(true);
    try {
      const res = await api.testSmtp(testEmail.trim());
      setSmtpFeedback(res.message);
    } catch (err) {
      setSmtpError(err instanceof ApiError ? err.message : "Erro no teste de envio SMTP.");
    } finally {
      setTestingSmtp(false);
    }
  }

  return (
    <AppShell requireAdmin>
      <div className="space-y-6">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-[#0F172A]">Configurações</h1>
            <p className="mt-1 text-sm text-[#475569]">
              Usuários da instância, servidor SMTP para recuperação de senha, textos legais e auditoria.
            </p>
          </div>
          {activeTab === "users" && (
            <button
              type="button"
              onClick={() => setCreateOpen(true)}
              className="inline-flex items-center gap-2 rounded-md bg-[#C2410C] px-4 py-2 text-sm font-semibold text-white hover:bg-[#9A3412] active:scale-[0.98] cursor-pointer whitespace-nowrap"
            >
              <Plus size={18} weight="bold" />
              Novo usuário
            </button>
          )}
        </div>

        <div className="flex overflow-x-auto border-b border-[#E2E8F0] sm:gap-2">
          <button
            type="button"
            onClick={() => setActiveTab("users")}
            className={`inline-flex items-center gap-2 whitespace-nowrap border-b-2 px-3 sm:px-4 py-2.5 text-sm font-semibold transition cursor-pointer ${
              activeTab === "users"
                ? "border-[#C2410C] text-[#C2410C]"
                : "border-transparent text-[#475569] hover:text-[#0F172A]"
            }`}
          >
            <UsersThree size={18} />
            Usuários ({users.length})
          </button>
          <button
            type="button"
            onClick={() => setActiveTab("smtp")}
            className={`inline-flex items-center gap-2 whitespace-nowrap border-b-2 px-3 sm:px-4 py-2.5 text-sm font-semibold transition cursor-pointer ${
              activeTab === "smtp"
                ? "border-[#C2410C] text-[#C2410C]"
                : "border-transparent text-[#475569] hover:text-[#0F172A]"
            }`}
          >
            <EnvelopeSimple size={18} />
            <span>
              SMTP<span className="hidden sm:inline"> / E-mail</span>
            </span>
          </button>
          <button
            type="button"
            onClick={() => {
              setActiveTab("legal");
              setLegalOpened(true);
            }}
            className={`inline-flex items-center gap-2 whitespace-nowrap border-b-2 px-3 sm:px-4 py-2.5 text-sm font-semibold transition cursor-pointer ${
              activeTab === "legal"
                ? "border-[#C2410C] text-[#C2410C]"
                : "border-transparent text-[#475569] hover:text-[#0F172A]"
            }`}
          >
            <Scales size={18} />
            <span>
              Termos<span className="hidden sm:inline"> e Privacidade</span>
            </span>
          </button>
          <button
            type="button"
            onClick={() => setActiveTab("audit")}
            className={`inline-flex items-center gap-2 whitespace-nowrap border-b-2 px-3 sm:px-4 py-2.5 text-sm font-semibold transition cursor-pointer ${
              activeTab === "audit"
                ? "border-[#C2410C] text-[#C2410C]"
                : "border-transparent text-[#475569] hover:text-[#0F172A]"
            }`}
          >
            <ListMagnifyingGlass size={18} />
            Auditoria
          </button>
        </div>

        {legalOpened && (
          <div hidden={activeTab !== "legal"}>
            <LegalSettingsSection />
          </div>
        )}

        {activeTab === "legal" ? null : activeTab === "users" ? (
          <div className="space-y-4">
            <PublicRegistrationCard />
            {usersError && (
              <div className="rounded-md border border-[#FECACA] bg-[#FEF2F2] px-4 py-3 text-sm text-[#B91C1C]">
                {usersError}
              </div>
            )}
            {usersSuccess && (
              <div className="rounded-md border border-[#BBF7D0] bg-[#F0FDF4] px-4 py-3 text-sm text-[#15803D]">
                {usersSuccess}
              </div>
            )}

            <div className="overflow-x-auto rounded-lg border border-[#E2E8F0] bg-white">
              <table className="min-w-full divide-y divide-[#E2E8F0] text-sm">
                <thead className="bg-[#F8FAFC] text-left text-xs font-semibold uppercase tracking-wider text-[#475569]">
                  <tr>
                    <th className="px-4 py-3">Nome / E-mail</th>
                    <th className="px-4 py-3">Perfil</th>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-4 py-3">2FA</th>
                    <th className="px-4 py-3">Criado em</th>
                    <th className="px-4 py-3 text-right">Ações</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E2E8F0]">
                  {loadingUsers ? (
                    <tr>
                      <td colSpan={6} className="px-4 py-8 text-center text-[#64748B]">
                        Carregando usuários...
                      </td>
                    </tr>
                  ) : (
                    users.map((u) => {
                      const isSelf = user?.id === u.id;
                      return (
                        <tr key={u.id} className="hover:bg-[#F8FAFC]">
                          <td className="px-4 py-3">
                            <div className="font-medium text-[#0F172A]">{u.full_name}</div>
                            <div className="text-xs text-[#64748B]">{u.email}</div>
                          </td>
                          <td className="px-4 py-3">
                            <button
                              type="button"
                              disabled={isSelf}
                              onClick={() => void handleToggleRole(u)}
                              className="rounded-full bg-[#F1F5F9] px-2.5 py-0.5 text-xs font-semibold text-[#0F172A] hover:bg-[#E2E8F0] disabled:opacity-60 cursor-pointer"
                              title={isSelf ? "Não é possível alterar o próprio perfil" : "Alternar perfil"}
                            >
                              {u.role === "admin" ? "Admin" : "Usuário"}
                            </button>
                          </td>
                          <td className="px-4 py-3">
                            <button
                              type="button"
                              disabled={isSelf}
                              onClick={() => void handleToggleActive(u)}
                              className={`rounded-full px-2.5 py-0.5 text-xs font-semibold disabled:opacity-60 cursor-pointer ${
                                u.is_active
                                  ? "bg-[#F0FDF4] text-[#15803D]"
                                  : "bg-[#FEF2F2] text-[#B91C1C]"
                              }`}
                            >
                              {u.is_active ? "Ativo" : "Inativo"}
                            </button>
                          </td>
                          <td className="px-4 py-3 text-xs text-[#475569]">
                            {u.totp_enabled ? "Ativo" : "Inativo"}
                          </td>
                          <td className="px-4 py-3 text-xs font-mono-metric text-[#64748B]">
                            {formatDate(u.created_at)}
                          </td>
                          <td className="px-4 py-3 text-right">
                            <div className="inline-flex items-center gap-1.5">
                              <button
                                type="button"
                                onClick={() => {
                                  setResetTarget(u);
                                  setResetPwd("");
                                }}
                                className="inline-flex items-center gap-1 rounded-md border border-[#CBD5E1] px-2.5 py-1 text-xs font-medium text-[#0F172A] hover:bg-[#F1F5F9] cursor-pointer"
                              >
                                <Key size={14} />
                                Senha
                              </button>
                              {!isSelf && u.totp_enabled && (
                                <button
                                  type="button"
                                  onClick={() => handleDisable2fa(u)}
                                  className="inline-flex items-center gap-1 whitespace-nowrap rounded-md border border-[#CBD5E1] px-2.5 py-1 text-xs font-medium text-[#0F172A] hover:bg-[#F1F5F9] cursor-pointer"
                                  aria-label={`Remover 2FA de ${u.email}`}
                                >
                                  <ShieldSlash size={14} />
                                  Remover 2FA
                                </button>
                              )}
                              {!isSelf && (
                                <button
                                  type="button"
                                  onClick={() => handleDeleteUser(u)}
                                  className="inline-flex items-center rounded-md border border-[#FECACA] p-1.5 text-[#B91C1C] hover:bg-[#FEF2F2] cursor-pointer"
                                  aria-label={`Excluir ${u.email}`}
                                >
                                  <Trash size={14} />
                                </button>
                              )}
                            </div>
                          </td>
                        </tr>
                      );
                    })
                  )}
                </tbody>
              </table>
            </div>
          </div>
        ) : activeTab === "audit" ? (
          <AuditLogPanel />
        ) : (
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
            <form
              onSubmit={handleSaveSmtp}
              className="lg:col-span-2 rounded-lg border border-[#E2E8F0] bg-white p-6 space-y-4"
            >
              <h2 className="text-lg font-semibold text-[#0F172A]">Servidor SMTP</h2>

              {smtpError && (
                <div className="rounded-md border border-[#FECACA] bg-[#FEF2F2] px-3.5 py-2.5 text-sm text-[#B91C1C]">
                  {smtpError}
                </div>
              )}
              {smtpFeedback && (
                <div className="rounded-md border border-[#BBF7D0] bg-[#F0FDF4] px-3.5 py-2.5 text-sm text-[#15803D]">
                  {smtpFeedback}
                </div>
              )}

              <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
                <div className="sm:col-span-2 space-y-1.5">
                  <label htmlFor="smtp-host" className="block text-sm font-medium text-[#0F172A]">
                    Host SMTP
                  </label>
                  <input
                    id="smtp-host"
                    type="text"
                    value={smtpHost}
                    onChange={(e) => setSmtpHost(e.target.value)}
                    placeholder="smtp.seudominio.com.br"
                    className="w-full rounded-md border border-[#CBD5E1] px-3 py-2 text-sm text-[#0F172A]"
                  />
                </div>
                <div className="space-y-1.5">
                  <label htmlFor="smtp-port" className="block text-sm font-medium text-[#0F172A]">
                    Porta
                  </label>
                  <input
                    id="smtp-port"
                    type="number"
                    min={1}
                    max={65535}
                    value={smtpPort}
                    onChange={(e) => setSmtpPort(e.target.value)}
                    className="w-full rounded-md border border-[#CBD5E1] px-3 py-2 text-sm font-mono-metric text-[#0F172A]"
                  />
                </div>
              </div>

              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <div className="space-y-1.5">
                  <label htmlFor="smtp-user" className="block text-sm font-medium text-[#0F172A]">
                    Usuário SMTP
                  </label>
                  <input
                    id="smtp-user"
                    type="text"
                    value={smtpUser}
                    onChange={(e) => setSmtpUser(e.target.value)}
                    className="w-full rounded-md border border-[#CBD5E1] px-3 py-2 text-sm text-[#0F172A]"
                  />
                </div>
                <div className="space-y-1.5">
                  <label htmlFor="smtp-pwd" className="block text-sm font-medium text-[#0F172A]">
                    Senha SMTP {smtp?.has_password ? "(salva — deixe vazio para manter)" : ""}
                  </label>
                  <input
                    id="smtp-pwd"
                    type="password"
                    value={smtpPassword}
                    onChange={(e) => setSmtpPassword(e.target.value)}
                    className="w-full rounded-md border border-[#CBD5E1] px-3 py-2 text-sm text-[#0F172A]"
                  />
                </div>
              </div>

              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 items-end">
                <div className="space-y-1.5">
                  <label htmlFor="smtp-from" className="block text-sm font-medium text-[#0F172A]">
                    Remetente (From)
                  </label>
                  <input
                    id="smtp-from"
                    type="email"
                    value={smtpFrom}
                    onChange={(e) => setSmtpFrom(e.target.value)}
                    className="w-full rounded-md border border-[#CBD5E1] px-3 py-2 text-sm text-[#0F172A]"
                  />
                </div>
                <label className="inline-flex items-center gap-2 pb-2 text-sm font-medium text-[#0F172A]">
                  <input
                    type="checkbox"
                    checked={smtpTls}
                    onChange={(e) => setSmtpTls(e.target.checked)}
                    className="h-4 w-4 accent-[#C2410C]"
                  />
                  Usar STARTTLS
                </label>
              </div>

              <button
                type="submit"
                disabled={savingSmtp}
                className="rounded-md bg-[#C2410C] px-4 py-2 text-sm font-semibold text-white hover:bg-[#9A3412] disabled:opacity-60 cursor-pointer"
              >
                {savingSmtp ? "Salvando..." : "Salvar configurações SMTP"}
              </button>
            </form>

            <form
              onSubmit={handleTestSmtp}
              className="rounded-lg border border-[#E2E8F0] bg-white p-6 space-y-4 h-fit"
            >
              <h2 className="text-lg font-semibold text-[#0F172A]">Testar envio</h2>
              <p className="text-sm text-[#475569]">
                Envie um e-mail de validação para confirmar se as credenciais SMTP estão corretas.
              </p>
              <div className="space-y-1.5">
                <label htmlFor="smtp-test-to" className="block text-sm font-medium text-[#0F172A]">
                  Destinatário do teste
                </label>
                <input
                  id="smtp-test-to"
                  type="email"
                  required
                  value={testEmail}
                  onChange={(e) => setTestEmail(e.target.value)}
                  className="w-full rounded-md border border-[#CBD5E1] px-3 py-2 text-sm text-[#0F172A]"
                />
              </div>
              <button
                type="submit"
                disabled={testingSmtp || !testEmail}
                className="w-full inline-flex items-center justify-center gap-2 rounded-md border border-[#CBD5E1] bg-white px-4 py-2 text-sm font-semibold text-[#0F172A] hover:bg-[#F1F5F9] disabled:opacity-60 cursor-pointer"
              >
                <PaperPlaneTilt size={16} />
                {testingSmtp ? "Enviando teste..." : "Enviar e-mail de teste"}
              </button>
            </form>
          </div>
        )}
      </div>

      {/* Create User Modal */}
      <Modal
        open={createOpen}
        title="Novo usuário"
        subtitle="Crie uma conta para outro engenheiro, arquiteto ou operador."
        onClose={() => setCreateOpen(false)}
      >
        <form onSubmit={handleCreateUser} className="space-y-4">
          <div className="space-y-1.5">
            <label htmlFor="u-name" className="block text-sm font-medium text-[#0F172A]">
              Nome completo
            </label>
            <input
              id="u-name"
              type="text"
              required
              value={newName}
              onChange={(e) => setNewName(e.target.value)}
              className="w-full rounded-md border border-[#CBD5E1] px-3 py-2 text-sm text-[#0F172A]"
            />
          </div>
          <div className="space-y-1.5">
            <label htmlFor="u-email" className="block text-sm font-medium text-[#0F172A]">
              E-mail
            </label>
            <input
              id="u-email"
              type="email"
              required
              value={newEmail}
              onChange={(e) => setNewEmail(e.target.value)}
              className="w-full rounded-md border border-[#CBD5E1] px-3 py-2 text-sm text-[#0F172A]"
            />
          </div>
          <div className="space-y-1.5">
            <label htmlFor="u-pwd" className="block text-sm font-medium text-[#0F172A]">
              Senha inicial (mínimo 8 caracteres)
            </label>
            <input
              id="u-pwd"
              type="password"
              required
              minLength={8}
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              className="w-full rounded-md border border-[#CBD5E1] px-3 py-2 text-sm text-[#0F172A]"
            />
          </div>
          <div className="space-y-1.5">
            <label htmlFor="u-role" className="block text-sm font-medium text-[#0F172A]">
              Perfil
            </label>
            <select
              id="u-role"
              value={newRole}
              onChange={(e) => setNewRole(e.target.value as UserRole)}
              className="w-full rounded-md border border-[#CBD5E1] bg-white px-3 py-2 text-sm text-[#0F172A]"
            >
              <option value="user">Usuário</option>
              <option value="admin">Administrador</option>
            </select>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => setCreateOpen(false)}
              className="rounded-md border border-[#CBD5E1] px-4 py-2 text-sm font-medium text-[#475569] hover:bg-[#F1F5F9] cursor-pointer"
            >
              Cancelar
            </button>
            <button
              type="submit"
              disabled={creating}
              className="rounded-md bg-[#C2410C] px-4 py-2 text-sm font-semibold text-white hover:bg-[#9A3412] disabled:opacity-60 cursor-pointer"
            >
              {creating ? "Criando..." : "Criar usuário"}
            </button>
          </div>
        </form>
      </Modal>

      {/* Reset User Password Modal */}
      <Modal
        open={Boolean(resetTarget)}
        title="Redefinir senha do usuário"
        subtitle={resetTarget ? `${resetTarget.full_name} (${resetTarget.email})` : undefined}
        onClose={() => setResetTarget(null)}
      >
        <form onSubmit={handleResetUserPassword} className="space-y-4">
          <div className="space-y-1.5">
            <label htmlFor="admin-reset-pwd" className="block text-sm font-medium text-[#0F172A]">
              Nova senha (mínimo 8 caracteres)
            </label>
            <input
              id="admin-reset-pwd"
              type="password"
              required
              minLength={8}
              value={resetPwd}
              onChange={(e) => setResetPwd(e.target.value)}
              className="w-full rounded-md border border-[#CBD5E1] px-3 py-2 text-sm text-[#0F172A]"
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => setResetTarget(null)}
              className="rounded-md border border-[#CBD5E1] px-4 py-2 text-sm font-medium text-[#475569] cursor-pointer"
            >
              Cancelar
            </button>
            <button
              type="submit"
              disabled={resetting || resetPwd.length < 8}
              className="rounded-md bg-[#C2410C] px-4 py-2 text-sm font-semibold text-white hover:bg-[#9A3412] disabled:opacity-60 cursor-pointer"
            >
              {resetting ? "Salvando..." : "Redefinir senha"}
            </button>
          </div>
        </form>
      </Modal>
    </AppShell>
  );
}
