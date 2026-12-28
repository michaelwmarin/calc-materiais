import { withBasePath } from "@/lib/basePath";
import type {
  AuditLogFilters,
  AuditLogPage,
  AuthResponse,
  Branding,
  BrandingPayload,
  ComparisonPayload,
  ComparisonResponse,
  ConstructionStage,
  ElementItem,
  ElementPayload,
  LegalField,
  LegalSettings,
  RegistrationSettings,
  ProjectDetail,
  ProjectPayload,
  ProjectSummary,
  ProjectTemplate,
  PublicAuthConfig,
  PublicCalculation,
  PublicLegal,
  PurchaseEntryPayload,
  PurchaseSummary,
  Revision,
  RevisionComparison,
  RevisionList,
  RevisionRestore,
  RoomItem,
  RoomPayload,
  RoomTemplate,
  ShoppingListResponse,
  SmtpSettings,
  TwoFactorSetupResponse,
  UserAdminItem,
  UserProfile,
  UserRole,
} from "@/types/domain";

export class ApiError extends Error {
  status: number;
  /** Segundos do cabeçalho `Retry-After`, quando o servidor diz quanto esperar. */
  retryAfter: number | null;
  constructor(message: string, status: number, retryAfter: number | null = null) {
    super(message);
    this.status = status;
    this.retryAfter = retryAfter;
  }
}

/** O 422 traz uma lista de campos; só os textos escritos por nós estão em português. */
function describeInvalidFields(errors: { msg?: string }[]): string {
  const own = errors
    .map(({ msg }) => msg ?? "")
    .filter((msg) => msg.startsWith("Value error, "))
    .map((msg) => msg.slice("Value error, ".length));
  return own.length > 0 ? own.join(" ") : "Há valores inválidos. Confira os campos e tente de novo.";
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const url = withBasePath(path);
  const res = await fetch(url, {
    credentials: "include",
    cache: "no-store",
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers || {}),
    },
  });

  if (res.status === 204) {
    return undefined as T;
  }

  let data: unknown = null;
  try {
    data = await res.json();
  } catch {
    data = null;
  }

  if (!res.ok) {
    const detail =
      typeof data === "object" && data !== null && "detail" in data
        ? (data as { detail: unknown }).detail
        : `Erro na requisição (${res.status})`;
    throw new ApiError(
      Array.isArray(detail) ? describeInvalidFields(detail) : String(detail),
      res.status,
      Number(res.headers.get("Retry-After")) || null,
    );
  }

  return data as T;
}

export const api = {
  // Auth
  login: (email: string, password: string) =>
    request<AuthResponse>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),
  authConfig: () => request<PublicAuthConfig>("/api/auth/config"),
  /** Textos de /termos e /privacidade: sem sessão. */
  legal: () => request<PublicLegal>("/api/legal"),
  /** Calculadora rápida: sem sessão, e nada é salvo. */
  calculatePublicRoom: (payload: RoomPayload) =>
    request<PublicCalculation>("/api/public/calculate", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  register: (payload: { full_name: string; email: string; password: string; accepted_terms: boolean }) =>
    request<AuthResponse>("/api/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  verify2fa: (temp_token: string, code: string) =>
    request<AuthResponse>("/api/auth/verify-2fa", {
      method: "POST",
      body: JSON.stringify({ temp_token, code }),
    }),
  logout: () => request<{ message: string }>("/api/auth/logout", { method: "POST" }),
  me: () => request<UserProfile>("/api/auth/me"),
  changePassword: (current_password: string, new_password: string) =>
    request<{ message: string }>("/api/auth/change-password", {
      method: "POST",
      body: JSON.stringify({ current_password, new_password }),
    }),
  forgotPassword: (email: string) =>
    request<{ message: string }>("/api/auth/forgot-password", {
      method: "POST",
      body: JSON.stringify({ email }),
    }),
  resetPassword: (token: string, new_password: string) =>
    request<{ message: string }>("/api/auth/reset-password", {
      method: "POST",
      body: JSON.stringify({ token, new_password }),
    }),
  setup2fa: () => request<TwoFactorSetupResponse>("/api/auth/2fa/setup", { method: "POST" }),
  enable2fa: (code: string) =>
    request<UserProfile>("/api/auth/2fa/enable", {
      method: "POST",
      body: JSON.stringify({ code }),
    }),
  disable2fa: (password: string, code: string) =>
    request<UserProfile>("/api/auth/2fa/disable", {
      method: "POST",
      body: JSON.stringify({ password, code }),
    }),

  // Identidade no PDF
  getBranding: () => request<Branding>("/api/account/branding"),
  updateBranding: (payload: BrandingPayload) =>
    request<Branding>("/api/account/branding", { method: "PUT", body: JSON.stringify(payload) }),
  uploadLogo: (file: File) =>
    request<Branding>("/api/account/branding/logo", {
      method: "PUT",
      headers: { "Content-Type": file.type },
      body: file,
    }),
  deleteLogo: () => request<Branding>("/api/account/branding/logo", { method: "DELETE" }),
  /** A versão no endereço faz a prévia mudar assim que a logo é trocada */
  getLogoUrl: (version: string | null) =>
    withBasePath(`/api/account/branding/logo?v=${encodeURIComponent(version ?? "")}`),

  // Admin Users
  listUsers: () => request<UserAdminItem[]>("/api/users"),
  createUser: (payload: {
    email: string;
    full_name: string;
    password: string;
    role: UserRole;
    is_active: boolean;
  }) =>
    request<UserAdminItem>("/api/users", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateUser: (
    userId: string,
    payload: { full_name?: string; role?: UserRole; is_active?: boolean },
  ) =>
    request<UserAdminItem>(`/api/users/${userId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  adminResetUserPassword: (userId: string, new_password: string) =>
    request<{ message: string }>(`/api/users/${userId}/reset-password`, {
      method: "POST",
      body: JSON.stringify({ new_password }),
    }),
  adminDisable2fa: (userId: string) =>
    request<UserAdminItem>(`/api/users/${userId}/2fa/disable`, { method: "POST" }),
  deleteUser: (userId: string) =>
    request<void>(`/api/users/${userId}`, { method: "DELETE" }),

  // Admin SMTP
  getLegalSettings: () => request<LegalSettings>("/api/settings/legal"),
  updateLegalSettings: (payload: Record<LegalField, string>) =>
    request<LegalSettings>("/api/settings/legal", { method: "PUT", body: JSON.stringify(payload) }),
  getRegistrationSettings: () => request<RegistrationSettings>("/api/settings/registration"),
  /** `null` volta ao valor do servidor. */
  updateRegistrationSettings: (public_registration_enabled: boolean | null) =>
    request<RegistrationSettings>("/api/settings/registration", {
      method: "PUT",
      body: JSON.stringify({ public_registration_enabled }),
    }),
  getSmtp: () => request<SmtpSettings>("/api/settings/smtp"),
  updateSmtp: (payload: {
    host: string;
    port: number;
    username: string;
    password?: string;
    from_email: string;
    use_tls: boolean;
  }) =>
    request<SmtpSettings>("/api/settings/smtp", {
      method: "PUT",
      body: JSON.stringify(payload),
    }),
  testSmtp: (to_email: string) =>
    request<{ message: string }>("/api/settings/smtp/test", {
      method: "POST",
      body: JSON.stringify({ to_email }),
    }),

  // Audit (admin)
  listAuditLogs: ({ page, pageSize, days, eventType, status, q }: AuditLogFilters) => {
    const params = new URLSearchParams({
      page: String(page),
      page_size: String(pageSize),
      days: String(days),
    });
    if (eventType) params.set("event_type", eventType);
    if (status) params.set("status", status);
    if (q) params.set("q", q);
    return request<AuditLogPage>(`/api/admin/audit-logs?${params}`);
  },

  // Templates & Projects
  listTemplates: () => request<ProjectTemplate[]>("/api/templates"),
  listRoomTemplates: () => request<RoomTemplate[]>("/api/templates/rooms"),
  cloneTemplate: (slug: string) =>
    request<ProjectDetail>(`/api/templates/${slug}/clone`, { method: "POST" }),
  listProjects: () => request<ProjectSummary[]>("/api/projects"),
  getProject: (id: string) => request<ProjectDetail>(`/api/projects/${id}`),
  createProject: (payload: ProjectPayload) =>
    request<ProjectDetail>("/api/projects", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateProject: (id: string, payload: Partial<ProjectPayload>) =>
    request<ProjectDetail>(`/api/projects/${id}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),
  duplicateProject: (id: string) =>
    request<ProjectDetail>(`/api/projects/${id}/duplicate`, { method: "POST" }),
  deleteProject: (id: string) =>
    request<void>(`/api/projects/${id}`, { method: "DELETE" }),

  // Rooms
  createRoom: (projectId: string, payload: RoomPayload) =>
    request<RoomItem>(`/api/projects/${projectId}/rooms`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateRoom: (projectId: string, roomId: string, payload: RoomPayload) =>
    request<RoomItem>(`/api/projects/${projectId}/rooms/${roomId}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),
  deleteRoom: (projectId: string, roomId: string) =>
    request<void>(`/api/projects/${projectId}/rooms/${roomId}`, {
      method: "DELETE",
    }),

  /** Só calcula: nada é salvo. */
  // Revisões
  getRevisions: (projectId: string) => request<RevisionList>(`/api/projects/${projectId}/revisions`),
  createRevision: (projectId: string, note: string) =>
    request<Revision>(`/api/projects/${projectId}/revisions`, {
      method: "POST",
      body: JSON.stringify({ note }),
    }),
  /** `against` é o id de outra revisão ou "current", o estado atual da obra. */
  compareRevision: (projectId: string, revisionId: string, against: string) =>
    request<RevisionComparison>(
      `/api/projects/${projectId}/revisions/${revisionId}/compare?against=${encodeURIComponent(against)}`,
    ),
  restoreRevision: (projectId: string, revisionId: string) =>
    request<RevisionRestore>(`/api/projects/${projectId}/revisions/${revisionId}/restore`, { method: "POST" }),
  deleteRevision: (projectId: string, revisionId: string) =>
    request<void>(`/api/projects/${projectId}/revisions/${revisionId}`, { method: "DELETE" }),
  compareScenarios: (projectId: string, payload: ComparisonPayload) =>
    request<ComparisonResponse>(`/api/projects/${projectId}/compare`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  // Elementos fora dos cômodos
  createElement: (projectId: string, payload: ElementPayload) =>
    request<ElementItem>(`/api/projects/${projectId}/elements`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateElement: (projectId: string, elementId: string, payload: ElementPayload) =>
    request<ElementItem>(`/api/projects/${projectId}/elements/${elementId}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),
  deleteElement: (projectId: string, elementId: string) =>
    request<void>(`/api/projects/${projectId}/elements/${elementId}`, { method: "DELETE" }),

  // Shopping List & Export URLs
  getShoppingList: (projectId: string, lossOverridePct?: number | null) => {
    const query =
      lossOverridePct !== null && lossOverridePct !== undefined
        ? `?loss_override_pct=${encodeURIComponent(lossOverridePct)}`
        : "";
    return request<ShoppingListResponse>(`/api/projects/${projectId}/shopping-list${query}`);
  },
  getExportUrl: (
    projectId: string,
    format: "csv" | "pdf",
    lossOverridePct?: number | null,
    stage?: ConstructionStage | null,
  ) => {
    const params = new URLSearchParams();
    if (lossOverridePct !== null && lossOverridePct !== undefined) {
      params.set("loss_override_pct", String(lossOverridePct));
    }
    if (stage) params.set("stage", stage);
    const query = params.toString();
    return withBasePath(`/api/projects/${projectId}/export/${format}${query && `?${query}`}`);
  },

  // Compras (Orçado × Comprado): toda alteração devolve o resumo atualizado
  getPurchases: (projectId: string) => request<PurchaseSummary>(`/api/projects/${projectId}/purchases`),
  startPurchases: (projectId: string) =>
    request<PurchaseSummary>(`/api/projects/${projectId}/purchases/start`, { method: "POST" }),
  refreshBudget: (projectId: string) =>
    request<PurchaseSummary>(`/api/projects/${projectId}/purchases/refresh`, { method: "POST" }),
  updatePurchaseItem: (
    projectId: string,
    itemKey: string,
    payload: { planned_unit_price?: string | null; checked?: boolean },
  ) =>
    request<PurchaseSummary>(
      `/api/projects/${projectId}/purchases/items/${encodeURIComponent(itemKey)}`,
      { method: "PATCH", body: JSON.stringify(payload) },
    ),
  createPurchase: (projectId: string, itemKey: string, payload: PurchaseEntryPayload) =>
    request<PurchaseSummary>(`/api/projects/${projectId}/purchases/entries`, {
      method: "POST",
      body: JSON.stringify({ ...payload, item_key: itemKey }),
    }),
  updatePurchase: (projectId: string, entryId: string, payload: PurchaseEntryPayload) =>
    request<PurchaseSummary>(`/api/projects/${projectId}/purchases/entries/${entryId}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),
  deletePurchase: (projectId: string, entryId: string) =>
    request<PurchaseSummary>(`/api/projects/${projectId}/purchases/entries/${entryId}`, {
      method: "DELETE",
    }),
};
