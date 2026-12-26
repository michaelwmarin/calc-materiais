"use client";

import { useEffect, useState, type ChangeEvent, type FormEvent } from "react";
import { FilePdf, Trash, UploadSimple } from "@phosphor-icons/react";
import { useConfirm } from "@/components/ConfirmProvider";
import { api, ApiError } from "@/lib/api";
import type { Branding, BrandingPayload } from "@/types/domain";

/** Mesmo limite da API, em bytes */
const LOGO_MAX_BYTES = 1_000_000;
const LOGO_TYPES = ["image/png", "image/jpeg"];

const FIELDS: {
  name: keyof BrandingPayload;
  label: string;
  type: string;
  maxLength: number;
  placeholder: string;
  wide?: boolean;
}[] = [
  { name: "company_name", label: "Nome do escritório ou profissional", type: "text", maxLength: 120, placeholder: "Ex.: Estúdio Exemplo Arquitetura", wide: true },
  { name: "phone", label: "Telefone / WhatsApp", type: "tel", maxLength: 40, placeholder: "(00) 00000-0000" },
  { name: "email", label: "E-mail comercial", type: "email", maxLength: 160, placeholder: "contato@exemplo.com.br" },
  { name: "website", label: "Site", type: "text", maxLength: 160, placeholder: "www.exemplo.com.br" },
  { name: "registration", label: "Registro profissional", type: "text", maxLength: 60, placeholder: "Ex.: CAU A00000-0" },
];

const EMPTY: Record<keyof BrandingPayload, string> = {
  company_name: "",
  phone: "",
  email: "",
  website: "",
  registration: "",
};

type Notice = { ok: boolean; text: string } | null;

function NoticeBox({ notice }: { notice: Notice }) {
  if (!notice) return null;
  return (
    <div
      role={notice.ok ? "status" : "alert"}
      className={`rounded-md border px-3.5 py-2.5 text-sm ${
        notice.ok
          ? "border-[#BBF7D0] bg-[#F0FDF4] text-[#15803D]"
          : "border-[#FECACA] bg-[#FEF2F2] text-[#B91C1C]"
      }`}
    >
      {notice.text}
    </div>
  );
}

function messageOf(err: unknown, fallback: string): string {
  return err instanceof ApiError ? err.message : fallback;
}

export function BrandingSection() {
  const confirm = useConfirm();
  const [branding, setBranding] = useState<Branding | null>(null);
  const [form, setForm] = useState(EMPTY);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [formNotice, setFormNotice] = useState<Notice>(null);
  const [logoNotice, setLogoNotice] = useState<Notice>(null);

  function fillForm(data: Branding) {
    setForm({
      company_name: data.company_name ?? "",
      phone: data.phone ?? "",
      email: data.email ?? "",
      website: data.website ?? "",
      registration: data.registration ?? "",
    });
  }

  useEffect(() => {
    let active = true;
    api
      .getBranding()
      .then((data) => {
        if (!active) return;
        setBranding(data);
        fillForm(data);
      })
      .catch((err) => {
        if (active) setLoadError(messageOf(err, "Não foi possível carregar a identidade do PDF."));
      });
    return () => {
      active = false;
    };
  }, []);

  async function handleSave(event: FormEvent) {
    event.preventDefault();
    setFormNotice(null);
    setSaving(true);
    try {
      const saved = await api.updateBranding(form);
      setBranding(saved);
      fillForm(saved);
      setFormNotice({ ok: true, text: "Dados salvos. Eles aparecem nos próximos PDFs das suas obras." });
    } catch (err) {
      setFormNotice({ ok: false, text: messageOf(err, "Não foi possível salvar os dados.") });
    } finally {
      setSaving(false);
    }
  }

  async function handleFile(event: ChangeEvent<HTMLInputElement>) {
    const input = event.target;
    const file = input.files?.[0];
    if (!file) return;
    setLogoNotice(null);
    if (!LOGO_TYPES.includes(file.type)) {
      setLogoNotice({ ok: false, text: "Formato não aceito. Escolha uma imagem PNG ou JPEG." });
    } else if (file.size > LOGO_MAX_BYTES) {
      setLogoNotice({ ok: false, text: "A imagem tem mais de 1 MB. Escolha um arquivo menor." });
    } else {
      setUploading(true);
      try {
        // Os textos ainda não salvos no formulário não são alterados
        setBranding(await api.uploadLogo(file));
        setLogoNotice({ ok: true, text: "Logo salva." });
      } catch (err) {
        setLogoNotice({ ok: false, text: messageOf(err, "Não foi possível enviar a logo.") });
      } finally {
        setUploading(false);
      }
    }
    // Permite escolher o mesmo arquivo de novo
    input.value = "";
  }

  function handleRemove() {
    setLogoNotice(null);
    confirm({
      title: "Remover logo",
      message: "Remover a logo dos seus PDFs? O nome e os contatos continuam no cabeçalho.",
      confirmLabel: "Remover logo",
      busyLabel: "Removendo...",
      destructive: true,
      onConfirm: async () => {
        setBranding(await api.deleteLogo());
        setLogoNotice({ ok: true, text: "Logo removida." });
      },
    });
  }

  return (
    <section
      aria-labelledby="branding-title"
      className="rounded-lg border border-[#E2E8F0] bg-white p-6 space-y-5"
    >
      <div>
        <div className="flex items-center gap-2">
          <FilePdf size={20} className="shrink-0 text-[#C2410C]" weight="bold" />
          <h2 id="branding-title" className="text-lg font-semibold text-[#0F172A]">
            Identidade no PDF
          </h2>
        </div>
        <p className="mt-1 text-sm text-[#475569]">
          Marca e contatos exibidos no cabeçalho dos relatórios em PDF das suas obras. Todos os campos
          são opcionais.
        </p>
      </div>

      {loadError ? (
        <NoticeBox notice={{ ok: false, text: loadError }} />
      ) : !branding ? (
        <p className="text-sm text-[#475569]">Carregando...</p>
      ) : (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-[18rem_minmax(0,1fr)]">
          <div className="space-y-3">
            <h3 className="text-sm font-medium text-[#0F172A]">Logo</h3>
            <div className="flex h-36 items-center justify-center rounded-md border border-dashed border-[#CBD5E1] bg-white p-3">
              {branding.has_logo ? (
                // eslint-disable-next-line @next/next/no-img-element
                <img
                  src={api.getLogoUrl(branding.logo_updated_at)}
                  alt="Logo exibida no PDF"
                  className="max-h-full max-w-full object-contain"
                />
              ) : (
                <span className="text-sm text-[#64748B]">Nenhuma logo enviada</span>
              )}
            </div>
            <NoticeBox notice={logoNotice} />
            <div className="flex flex-wrap items-center gap-2">
              <label
                className={`relative inline-flex items-center gap-2 rounded-md border border-[#CBD5E1] px-3.5 py-2 text-sm font-semibold text-[#0F172A] focus-within:ring-2 focus-within:ring-[#C2410C]/40 ${
                  uploading ? "opacity-60" : "cursor-pointer hover:bg-[#F1F5F9]"
                }`}
              >
                <UploadSimple size={18} />
                {uploading ? "Enviando..." : branding.has_logo ? "Trocar logo" : "Enviar logo"}
                <input
                  id="brand-logo"
                  type="file"
                  accept="image/png,image/jpeg"
                  disabled={uploading}
                  onChange={(e) => void handleFile(e)}
                  className="sr-only"
                />
              </label>
              {branding.has_logo && (
                <button
                  type="button"
                  onClick={handleRemove}
                  disabled={uploading}
                  className="inline-flex items-center gap-2 rounded-md border border-[#FECACA] px-3.5 py-2 text-sm font-semibold text-[#B91C1C] hover:bg-[#FEF2F2] disabled:opacity-60 cursor-pointer"
                >
                  <Trash size={18} />
                  Remover logo
                </button>
              )}
            </div>
            <p className="text-xs text-[#64748B]">PNG ou JPEG de até 1 MB. O fundo do PDF é branco.</p>
          </div>

          <form onSubmit={handleSave} className="space-y-4" noValidate>
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              {FIELDS.map(({ name, label, type, maxLength, placeholder, wide }) => (
                <div key={name} className={`space-y-1.5 ${wide ? "sm:col-span-2" : ""}`}>
                  <label htmlFor={`brand-${name}`} className="block text-sm font-medium text-[#0F172A]">
                    {label}
                  </label>
                  <input
                    id={`brand-${name}`}
                    type={type}
                    maxLength={maxLength}
                    placeholder={placeholder}
                    value={form[name]}
                    onChange={(e) => setForm((current) => ({ ...current, [name]: e.target.value }))}
                    className="w-full rounded-md border border-[#CBD5E1] px-3 py-2 text-sm text-[#0F172A] placeholder:text-[#94A3B8] focus:border-[#C2410C] focus:outline-none focus:ring-2 focus:ring-[#C2410C]/20"
                  />
                </div>
              ))}
            </div>
            <NoticeBox notice={formNotice} />
            <button
              type="submit"
              disabled={saving}
              className="rounded-md bg-[#C2410C] px-4 py-2 text-sm font-semibold text-white hover:bg-[#9A3412] disabled:opacity-60 cursor-pointer"
            >
              {saving ? "Salvando..." : "Salvar identidade"}
            </button>
          </form>
        </div>
      )}
    </section>
  );
}
