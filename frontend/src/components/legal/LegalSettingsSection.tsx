"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import { ArrowSquareOut, Eraser, FileText, Scales } from "@phosphor-icons/react";
import { useConfirm } from "@/components/ConfirmProvider";
import { api, ApiError } from "@/lib/api";
import { withBasePath } from "@/lib/basePath";
import { formatDateTime } from "@/lib/format";
import { refreshPublicConfig } from "@/lib/publicConfig";
import type { LegalField, LegalSettings } from "@/types/domain";

type Form = Record<LegalField, string>;
type Notice = { ok: boolean; text: string } | null;

/** Mesmos limites da API */
const BODY_MAX = 20_000;
const METADATA: {
  name: Exclude<LegalField, "terms_body" | "privacy_body">;
  label: string;
  type: string;
  maxLength: number;
  hint?: string;
  wide?: boolean;
}[] = [
  { name: "operator_name", label: "Nome do responsável / projeto", type: "text", maxLength: 160, wide: true },
  { name: "contact_email", label: "E-mail de contato", type: "email", maxLength: 254 },
  {
    name: "contact_url",
    label: "Link de contato / repositório (opcional)",
    type: "url",
    maxLength: 500,
    hint: "Endereço completo, com https://. Aparece no rodapé como “Canal de contato”.",
  },
  { name: "document", label: "Documento (opcional — CPF/CNPJ)", type: "text", maxLength: 40 },
  {
    name: "version",
    label: "Versão dos termos",
    type: "text",
    maxLength: 32,
    hint: "Ao alterar um texto, atualize a data, como 2027-01-31. Cada cadastro registra a versão aceita.",
  },
];
const BODIES = [
  { name: "terms_body", label: "Texto de Termos de Uso" },
  { name: "privacy_body", label: "Texto de Política de Privacidade" },
] as const;
const EMPTY: Form = {
  operator_name: "",
  contact_email: "",
  contact_url: "",
  document: "",
  version: "",
  terms_body: "",
  privacy_body: "",
};
const NAMES = Object.keys(EMPTY) as LegalField[];

const FIELD =
  "w-full rounded-md border border-[#CBD5E1] px-3 py-2 text-sm text-[#0F172A] read-only:bg-[#F8FAFC] focus:border-[#C2410C] focus:outline-none focus:ring-2 focus:ring-[#C2410C]/20";
const SECONDARY =
  "inline-flex items-center gap-2 rounded-md border border-[#CBD5E1] px-3.5 py-2 text-sm font-semibold text-[#0F172A] hover:bg-[#F1F5F9] disabled:opacity-60 cursor-pointer";
const PAGE_LINK =
  "inline-flex items-center gap-1.5 text-sm font-medium text-[#C2410C] underline-offset-2 hover:text-[#9A3412] hover:underline";

function toForm(saved: LegalSettings["saved"]): Form {
  return Object.fromEntries(NAMES.map((name) => [name, saved[name] ?? ""])) as Form;
}

function describeError(err: unknown, fallback: string): string {
  if (!(err instanceof ApiError)) return `${fallback} Verifique a conexão e tente de novo.`;
  if (err.status === 429) return "Muitas requisições em pouco tempo. Aguarde um minuto e tente de novo.";
  if (err.status >= 500) return `${fallback} O servidor não respondeu como esperado. Tente de novo.`;
  return err.message;
}

export function LegalSettingsSection() {
  const confirm = useConfirm();
  const [settings, setSettings] = useState<LegalSettings | null>(null);
  const [form, setForm] = useState(EMPTY);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [notice, setNotice] = useState<Notice>(null);
  // O estado só muda na próxima renderização; a ref barra o segundo clique antes disso
  const savingRef = useRef(false);

  useEffect(() => {
    let active = true;
    api
      .getLegalSettings()
      .then((loaded) => {
        if (!active) return;
        setSettings(loaded);
        setForm(toForm(loaded.saved));
      })
      .catch((err) => {
        if (active) setLoadError(describeError(err, "Não foi possível carregar os textos legais."));
      });
    return () => {
      active = false;
    };
  }, []);

  function apply(updated: LegalSettings) {
    setSettings(updated);
    setForm(toForm(updated.saved));
    refreshPublicConfig();
  }

  async function handleSave(event: FormEvent) {
    event.preventDefault();
    if (savingRef.current) return;
    savingRef.current = true;
    setSaving(true);
    setNotice(null);
    try {
      apply(await api.updateLegalSettings(form));
      setNotice({ ok: true, text: "Alterações salvas. As páginas públicas já mostram os novos dados." });
    } catch (err) {
      // O que foi digitado continua nos campos
      setNotice({ ok: false, text: describeError(err, "Não foi possível salvar.") });
    } finally {
      savingRef.current = false;
      setSaving(false);
    }
  }

  if (loadError || !settings) {
    return (
      <section className="rounded-lg border border-[#E2E8F0] bg-white p-6">
        {loadError ? <NoticeBox notice={{ ok: false, text: loadError }} /> : <p className="text-sm text-[#475569]">Carregando...</p>}
      </section>
    );
  }

  const { defaults, open_source_preset: preset, updated_at: updatedAt } = settings;
  const saved = toForm(settings.saved);
  const changed = NAMES.filter((name) => form[name].trim() !== saved[name]);
  const sameVersion = !changed.includes("version") && BODIES.some(({ name }) => changed.includes(name));

  function loadPreset() {
    const fill = () => {
      setForm((current) => ({ ...current, ...preset }));
      setNotice({ ok: true, text: "Modelo carregado nos campos. Revise os textos e clique em Salvar para publicar." });
    };
    if (changed.length === 0) {
      fill();
      return;
    }
    confirm({
      title: "Carregar modelo open source",
      message: "Há alterações não salvas. O modelo substitui o nome, o documento e os dois textos que estão nos campos.",
      details: ["O e-mail, o link e a versão não mudam.", "Nada é publicado até você clicar em Salvar."],
      confirmLabel: "Carregar modelo",
      busyLabel: "Carregando...",
      onConfirm: async () => fill(),
    });
  }

  function clearAll() {
    setNotice(null);
    confirm({
      title: "Limpar personalização",
      message:
        "Apagar os textos e os dados salvos aqui? As páginas voltam ao texto padrão do sistema e aos valores definidos no servidor.",
      details: ["A mudança é publicada na hora.", "Os aceites já registrados não mudam."],
      warning: "Os textos personalizados não ficam guardados. Copie-os antes, se quiser usá-los de novo.",
      confirmLabel: "Limpar",
      busyLabel: "Limpando...",
      destructive: true,
      onConfirm: async () => {
        try {
          apply(await api.updateLegalSettings(EMPTY));
        } catch (err) {
          throw new ApiError(
            describeError(err, "Não foi possível limpar."),
            err instanceof ApiError ? err.status : 0,
          );
        }
        setNotice({ ok: true, text: "Personalização removida. As páginas voltaram ao texto padrão." });
      },
    });
  }

  function update(name: LegalField, value: string) {
    setForm((current) => ({ ...current, [name]: value }));
  }

  return (
    <section aria-labelledby="legal-title" className="space-y-5 rounded-lg border border-[#E2E8F0] bg-white p-4 sm:p-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <div className="flex items-center gap-2">
            <Scales size={20} className="shrink-0 text-[#C2410C]" weight="bold" aria-hidden />
            <h2 id="legal-title" className="text-lg font-semibold text-[#0F172A]">
              Termos e Privacidade
            </h2>
          </div>
          <p className="mt-1 text-sm text-[#475569]">
            {updatedAt ? `Última alteração em ${formatDateTime(updatedAt)}.` : "O site usa os textos padrão do sistema."}
          </p>
        </div>
        <div className="flex shrink-0 flex-wrap gap-x-4 gap-y-2">
          {["/termos", "/privacidade"].map((path) => (
            <a key={path} href={withBasePath(path)} target="_blank" rel="noopener" className={PAGE_LINK}>
              Ver {path}
              <ArrowSquareOut size={16} aria-hidden />
            </a>
          ))}
        </div>
      </div>

      <div className="space-y-1.5 rounded-md border border-[#FDE68A] bg-[#FFFBEB] px-3.5 py-2.5 text-sm text-[#92400E]">
        <p>
          <strong>Estes campos são públicos</strong> e aparecem para qualquer visitante, sem login. Informe só o que
          pode ser divulgado.
        </p>
        <p>
          HTML não é executado: uma tag aparece como texto. Nos textos, uma linha em branco separa parágrafos,{" "}
          <code>## </code> no início da linha cria um subtítulo e <code>- </code> cria um item de lista. A tabela de
          cookies e os dados técnicos do sistema continuam sempre abaixo do texto.
        </p>
      </div>

      <form onSubmit={handleSave} className="space-y-5" noValidate>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          {METADATA.map(({ name, label, type, maxLength, hint, wide }) => {
            const fallback = name === "contact_url" ? "" : defaults[name];
            return (
              <div key={name} className={`min-w-0 space-y-1.5 ${wide ? "sm:col-span-2" : ""}`}>
                <label htmlFor={`legal-${name}`} className="block text-sm font-medium text-[#0F172A]">
                  {label}
                </label>
                <input
                  id={`legal-${name}`}
                  type={type}
                  maxLength={maxLength}
                  value={form[name]}
                  readOnly={saving}
                  aria-describedby={`legal-${name}-hint`}
                  onChange={(e) => update(name, e.target.value)}
                  className={FIELD}
                />
                <div id={`legal-${name}-hint`} className="space-y-1 text-xs text-[#64748B]">
                  {hint && <p>{hint}</p>}
                  {!form[name].trim() && fallback && (
                    <p className="[overflow-wrap:anywhere]">
                      Vazio, vale o valor do servidor: <strong className="font-semibold">{fallback}</strong>
                    </p>
                  )}
                </div>
              </div>
            );
          })}
        </div>

        {BODIES.map(({ name, label }) => (
          <div key={name} className="space-y-1.5">
            <label htmlFor={`legal-${name}`} className="block text-sm font-medium text-[#0F172A]">
              {label}
            </label>
            <textarea
              id={`legal-${name}`}
              rows={12}
              maxLength={BODY_MAX}
              value={form[name]}
              readOnly={saving}
              aria-describedby={`legal-${name}-hint`}
              onChange={(e) => update(name, e.target.value)}
              className={`${FIELD} resize-y leading-relaxed`}
            />
            <p id={`legal-${name}-hint`} className="text-xs text-[#64748B]">
              {form[name].trim() ? "" : "Vazio, a página mostra o texto padrão do sistema. "}
              {form[name].length.toLocaleString("pt-BR")} de {BODY_MAX.toLocaleString("pt-BR")} caracteres.
            </p>
          </div>
        ))}

        {sameVersion && (
          <p className="text-sm text-[#92400E]">
            O texto mudou, mas a versão não. Atualize a versão para distinguir os próximos aceites.
          </p>
        )}
        <NoticeBox notice={notice} />

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="submit"
            disabled={saving}
            className="rounded-md bg-[#C2410C] px-4 py-2 text-sm font-semibold text-white hover:bg-[#9A3412] disabled:opacity-60 cursor-pointer"
          >
            {saving ? "Salvando..." : "Salvar"}
          </button>
          <button type="button" onClick={loadPreset} disabled={saving} className={SECONDARY}>
            <FileText size={18} aria-hidden />
            Carregar modelo open source
          </button>
          <button type="button" onClick={clearAll} disabled={saving} className={SECONDARY}>
            <Eraser size={18} aria-hidden />
            Limpar personalização
          </button>
          {changed.length > 0 && !saving && <span className="text-sm text-[#64748B]">Há alterações não salvas.</span>}
        </div>
      </form>
    </section>
  );
}

function NoticeBox({ notice }: { notice: Notice }) {
  if (!notice) return null;
  return (
    <div
      role={notice.ok ? "status" : "alert"}
      className={`rounded-md border px-3.5 py-2.5 text-sm ${
        notice.ok ? "border-[#BBF7D0] bg-[#F0FDF4] text-[#15803D]" : "border-[#FECACA] bg-[#FEF2F2] text-[#B91C1C]"
      }`}
    >
      {notice.text}
    </div>
  );
}
