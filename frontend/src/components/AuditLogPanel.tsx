"use client";

import { useEffect, useState, type FormEvent } from "react";
import { ArrowsClockwise, CaretLeft, CaretRight, MagnifyingGlass } from "@phosphor-icons/react";
import { api, ApiError } from "@/lib/api";
import { formatDateTime } from "@/lib/format";
import { STAGE_LABELS } from "@/lib/stages";
import type {
  AuditEvent,
  AuditLogFilters,
  AuditLogPage,
  AuditStatus,
  ConstructionStage,
} from "@/types/domain";

const EVENT_LABELS: Record<string, string> = {
  login_succeeded: "Login",
  login_failed: "Falha de login",
  logout: "Logout",
  "2fa_failed": "Código 2FA incorreto",
  "2fa_enabled": "2FA ativado",
  "2fa_disabled": "2FA desativado",
  "2fa_disabled_by_admin": "2FA removido pelo administrador",
  password_confirm_failed: "Confirmação de senha incorreta",
  password_changed: "Senha alterada",
  password_reset_requested: "Recuperação de senha pedida",
  password_reset: "Senha redefinida por link",
  password_reset_by_admin: "Senha redefinida pelo administrador",
  user_registered: "Cadastro público",
  user_created: "Usuário criado",
  user_updated: "Usuário alterado",
  user_deleted: "Usuário excluído",
  smtp_updated: "SMTP alterado",
  legal_settings_updated: "Termos e privacidade atualizados",
  instance_settings_updated: "Cadastro público ligado ou desligado",
  rate_limited: "Limite de tentativas atingido",
  admin_denied: "Acesso de administrador negado",
  cross_site_blocked: "Origem não autorizada",
  project_created: "Obra criada",
  project_updated: "Obra editada",
  project_duplicated: "Obra duplicada",
  project_deleted: "Obra excluída",
  room_created: "Cômodo criado",
  room_updated: "Cômodo editado",
  room_deleted: "Cômodo excluído",
  element_created: "Elemento criado",
  element_updated: "Elemento editado",
  element_deleted: "Elemento excluído",
  export_pdf: "Exportação em PDF",
  export_csv: "Exportação em CSV",
  revision_created: "Revisão salva",
  revision_deleted: "Revisão excluída",
  revision_restored: "Revisão restaurada",
  purchase_plan_started: "Compras iniciadas",
  purchase_plan_updated: "Orçado atualizado",
  purchase_created: "Compra lançada",
  purchase_updated: "Compra editada",
  purchase_deleted: "Compra excluída",
  branding_updated: "Identidade no PDF alterada",
  branding_logo_updated: "Logo do PDF enviada",
  branding_logo_removed: "Logo do PDF removida",
};

const STATUS: Record<AuditStatus, { label: string; className: string }> = {
  success: { label: "Sucesso", className: "bg-[#F0FDF4] text-[#15803D]" },
  failure: { label: "Falha", className: "bg-[#FEF2F2] text-[#B91C1C]" },
  blocked: { label: "Bloqueado", className: "bg-[#FFFBEB] text-[#92400E]" },
};

const RESOURCE_LABELS: Record<string, string> = {
  project: "Obra",
  room: "Cômodo",
  element: "Elemento",
  user: "Usuário",
};

const DETAIL_LABELS: Record<string, string> = {
  elements: "elementos",
  fields: "campos",
  format: "formato",
  item: "material",
  items: "materiais",
  limit: "limite",
  method: "método",
  project_id: "obra",
  public_registration: "cadastro público",
  purchase: "compra",
  recreated: "recriados",
  removed: "removidos",
  revision: "revisão",
  role: "perfil",
  safety_revision: "estado anterior salvo na revisão",
  size: "tamanho em bytes",
  active: "ativo",
  rooms: "cômodos",
  source: "definido por",
  source_project: "obra de origem",
  stage: "etapa",
  template: "modelo",
  terms_version: "versão dos termos",
  two_factor: "com 2FA",
  updated: "atualizados",
};

/** Textos dos detalhes gravados como código. */
const DETAIL_VALUES: Record<string, Record<string, string>> = {
  public_registration: { on: "ligado", off: "desligado" },
  source: { panel: "painel", server: "padrão do servidor" },
};

const INITIAL: AuditLogFilters = { page: 1, pageSize: 25, days: 7, eventType: "", status: "", q: "" };

const FIELD = "w-full rounded-md border border-[#CBD5E1] bg-white px-3 py-2 text-sm text-[#0F172A]";

function describeDetails({ details }: AuditEvent): string {
  if (!details) return "";
  const { suppressed, suppressed_scope: scope, ...rest } = details;
  const parts = Object.entries(rest).map(([key, value]) => {
    let text = typeof value === "boolean" ? (value ? "sim" : "não") : String(value);
    if (key === "stage") text = STAGE_LABELS[value as ConstructionStage] ?? text;
    text = DETAIL_VALUES[key]?.[text] ?? text;
    return `${DETAIL_LABELS[key] ?? key}: ${text}`;
  });
  if (suppressed !== undefined) {
    const from = scope === "all" ? "somando todas as origens" : "desta origem";
    parts.unshift(`Resumo: ao menos ${suppressed} evento(s) além do limite de gravação, ${from}`);
  }
  return parts.join(" · ");
}

function StatusBadge({ status }: { status: AuditStatus }) {
  const { label, className } = STATUS[status];
  return (
    <span className={`whitespace-nowrap rounded-full px-2.5 py-0.5 text-xs font-semibold ${className}`}>
      {label}
    </span>
  );
}

function Actor({ event }: { event: AuditEvent }) {
  if (!event.actor_name) return <span>{event.actor_label ?? "Não identificado"}</span>;
  return (
    <>
      <span className="font-medium text-[#0F172A]">{event.actor_name}</span>
      <span className="block break-all text-xs text-[#64748B]">{event.actor_email}</span>
    </>
  );
}

function Resource({ event }: { event: AuditEvent }) {
  const details = describeDetails(event);
  const name = event.resource_label ?? event.resource_id;
  return (
    <>
      {event.resource_type && (
        <span className="block break-words text-[#0F172A]">
          {RESOURCE_LABELS[event.resource_type] ?? event.resource_type}: {name}
        </span>
      )}
      {details && <span className="block break-words text-xs text-[#64748B]">{details}</span>}
      {!event.resource_type && !details && "—"}
    </>
  );
}

export function AuditLogPanel() {
  const [filters, setFilters] = useState<AuditLogFilters>(INITIAL);
  const [search, setSearch] = useState("");
  const [data, setData] = useState<AuditLogPage | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let current = true;
    setLoading(true);
    api
      .listAuditLogs(filters)
      .then((result) => {
        if (!current) return;
        setData(result);
        setError(null);
      })
      .catch((err: unknown) => {
        if (!current) return;
        setData(null);
        setError(err instanceof ApiError ? err.message : "Não foi possível carregar a auditoria.");
      })
      .finally(() => {
        if (current) setLoading(false);
      });
    return () => {
      current = false;
    };
  }, [filters]);

  function change(values: Partial<AuditLogFilters>) {
    setFilters((previous) => ({ ...previous, q: search.trim(), page: 1, ...values }));
  }

  function handleSearch(event: FormEvent) {
    event.preventDefault();
    change({});
  }

  const items = data?.items ?? [];
  const pages = data ? Math.max(1, Math.ceil(data.total / data.page_size)) : 1;
  const message = loading && !data ? "Carregando eventos..." : "Nenhum evento encontrado com esses filtros.";

  return (
    <div className="space-y-4">
      <form
        onSubmit={handleSearch}
        className="grid grid-cols-1 gap-3 rounded-lg border border-[#E2E8F0] bg-white p-4 sm:grid-cols-2 lg:grid-cols-4"
      >
        <div className="space-y-1.5">
          <label htmlFor="audit-search" className="block text-sm font-medium text-[#0F172A]">
            Busca
          </label>
          <div className="flex gap-2">
            <input
              id="audit-search"
              type="search"
              maxLength={80}
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Usuário, IP ou obra"
              className={`${FIELD} min-w-0`}
            />
            <button
              type="submit"
              aria-label="Buscar"
              className="rounded-md border border-[#CBD5E1] px-3 text-[#0F172A] hover:bg-[#F1F5F9] cursor-pointer"
            >
              <MagnifyingGlass size={18} />
            </button>
          </div>
        </div>
        <div className="space-y-1.5">
          <label htmlFor="audit-event" className="block text-sm font-medium text-[#0F172A]">
            Evento
          </label>
          <select
            id="audit-event"
            value={filters.eventType}
            onChange={(e) => change({ eventType: e.target.value })}
            className={FIELD}
          >
            <option value="">Todos</option>
            {Object.entries(EVENT_LABELS).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </div>
        <div className="space-y-1.5">
          <label htmlFor="audit-status" className="block text-sm font-medium text-[#0F172A]">
            Status
          </label>
          <select
            id="audit-status"
            value={filters.status}
            onChange={(e) => change({ status: e.target.value as AuditStatus | "" })}
            className={FIELD}
          >
            <option value="">Todos</option>
            {Object.entries(STATUS).map(([value, { label }]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </div>
        <div className="space-y-1.5">
          <label htmlFor="audit-days" className="block text-sm font-medium text-[#0F172A]">
            Período
          </label>
          <select
            id="audit-days"
            value={filters.days}
            onChange={(e) => change({ days: Number(e.target.value) })}
            className={FIELD}
          >
            <option value={1}>Últimas 24 horas</option>
            <option value={7}>Últimos 7 dias</option>
            <option value={30}>Últimos 30 dias</option>
            <option value={90}>Últimos 90 dias</option>
          </select>
        </div>
      </form>

      {error && (
        <div
          role="alert"
          className="rounded-md border border-[#FECACA] bg-[#FEF2F2] px-4 py-3 text-sm text-[#B91C1C]"
        >
          {error}
        </div>
      )}

      {!error && items.length === 0 && (
        <div className="rounded-lg border border-[#E2E8F0] bg-white px-4 py-8 text-center text-sm text-[#64748B]">
          {message}
        </div>
      )}

      {items.length > 0 && (
        <div aria-busy={loading} className={loading ? "opacity-60" : undefined}>
          <ul className="space-y-3 lg:hidden">
            {items.map((event) => (
              <li
                key={event.id}
                className="space-y-2 rounded-lg border border-[#E2E8F0] bg-white p-4 text-sm text-[#475569]"
              >
                <div className="flex items-start justify-between gap-3">
                  <span className="font-semibold text-[#0F172A]">
                    {EVENT_LABELS[event.event_type] ?? event.event_type}
                  </span>
                  <StatusBadge status={event.status} />
                </div>
                <div>
                  <Actor event={event} />
                </div>
                {(event.resource_type || event.details) && (
                  <div>
                    <Resource event={event} />
                  </div>
                )}
                <div className="flex flex-wrap justify-between gap-x-4 gap-y-1 font-mono-metric text-xs text-[#64748B]">
                  <span>{formatDateTime(event.created_at)}</span>
                  <span className="break-all">{event.ip_address}</span>
                </div>
              </li>
            ))}
          </ul>

          <div className="hidden overflow-x-auto rounded-lg border border-[#E2E8F0] bg-white lg:block">
            <table className="min-w-full divide-y divide-[#E2E8F0] text-sm">
              <thead className="bg-[#F8FAFC] text-left text-xs font-semibold uppercase tracking-wider text-[#475569]">
                <tr>
                  <th className="px-4 py-3">Data e hora</th>
                  <th className="px-4 py-3">Evento</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Usuário</th>
                  <th className="px-4 py-3">IP</th>
                  <th className="px-4 py-3">Recurso e detalhes</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E2E8F0] align-top text-[#475569]">
                {items.map((event) => (
                  <tr key={event.id} className="hover:bg-[#F8FAFC]">
                    <td className="whitespace-nowrap px-4 py-3 font-mono-metric text-xs">
                      {formatDateTime(event.created_at)}
                    </td>
                    <td className="px-4 py-3 font-medium text-[#0F172A]">
                      {EVENT_LABELS[event.event_type] ?? event.event_type}
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge status={event.status} />
                    </td>
                    <td className="px-4 py-3">
                      <Actor event={event} />
                    </td>
                    <td className="min-w-32 break-all px-4 py-3 font-mono-metric text-xs">{event.ip_address}</td>
                    <td className="max-w-xs px-4 py-3">
                      <Resource event={event} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <div className="flex flex-wrap items-center justify-between gap-3 text-sm text-[#475569]">
        <span>
          {data ? `${data.total} evento(s). Guardados por ${data.retention_days} dias.` : ""}
        </span>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => change({})}
            disabled={loading}
            className="inline-flex items-center gap-1.5 rounded-md border border-[#CBD5E1] bg-white px-3 py-1.5 font-medium text-[#0F172A] hover:bg-[#F1F5F9] disabled:opacity-60 cursor-pointer"
          >
            <ArrowsClockwise size={16} />
            Atualizar
          </button>
          <button
            type="button"
            aria-label="Página anterior"
            onClick={() => setFilters((f) => ({ ...f, page: f.page - 1 }))}
            disabled={loading || filters.page <= 1}
            className="rounded-md border border-[#CBD5E1] bg-white p-2 text-[#0F172A] hover:bg-[#F1F5F9] disabled:opacity-40 cursor-pointer"
          >
            <CaretLeft size={16} />
          </button>
          <span className="whitespace-nowrap">
            {filters.page} de {pages}
          </span>
          <button
            type="button"
            aria-label="Próxima página"
            onClick={() => setFilters((f) => ({ ...f, page: f.page + 1 }))}
            disabled={loading || filters.page >= pages}
            className="rounded-md border border-[#CBD5E1] bg-white p-2 text-[#0F172A] hover:bg-[#F1F5F9] disabled:opacity-40 cursor-pointer"
          >
            <CaretRight size={16} />
          </button>
        </div>
      </div>
    </div>
  );
}
