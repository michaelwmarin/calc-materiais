"use client";

import { useEffect, useState, type FormEvent } from "react";
import { Modal } from "@/components/Modal";
import type { ProjectPayload, ProjectSummary, UsageType } from "@/types/domain";

interface ProjectFormModalProps {
  open: boolean;
  initialProject?: ProjectSummary | null;
  onClose: () => void;
  onSubmit: (payload: ProjectPayload) => Promise<void>;
}

export function ProjectFormModal({
  open,
  initialProject,
  onClose,
  onSubmit,
}: ProjectFormModalProps) {
  const [name, setName] = useState("");
  const [usageType, setUsageType] = useState<UsageType>("RESIDENCIAL");
  const [notes, setNotes] = useState("");
  const [technicalResponsible, setTechnicalResponsible] = useState("");
  const [artRrtNumber, setArtRrtNumber] = useState("");
  const [permitNumber, setPermitNumber] = useState("");
  const [address, setAddress] = useState("");
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (!open) return;
    if (initialProject) {
      setName(initialProject.name);
      setUsageType(initialProject.usage_type);
      setNotes(initialProject.notes || "");
      setTechnicalResponsible(initialProject.technical_responsible || "");
      setArtRrtNumber(initialProject.art_rrt_number || "");
      setPermitNumber(initialProject.permit_number || "");
      setAddress(initialProject.address || "");
    } else {
      setName("");
      setUsageType("RESIDENCIAL");
      setNotes("");
      setTechnicalResponsible("");
      setArtRrtNumber("");
      setPermitNumber("");
      setAddress("");
    }
  }, [open, initialProject]);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    if (!name.trim()) return;
    setSubmitting(true);
    try {
      await onSubmit({
        name: name.trim(),
        usage_type: usageType,
        notes: notes.trim() || null,
        technical_responsible: technicalResponsible.trim() || null,
        art_rrt_number: artRrtNumber.trim() || null,
        permit_number: permitNumber.trim() || null,
        address: address.trim() || null,
      });
    } finally {
      setSubmitting(false);
      onClose();
    }
  }

  return (
    <Modal
      open={open}
      title={initialProject ? "Editar dados da obra" : "Nova obra"}
      subtitle="Defina os dados gerais e o cabeçalho técnico opcional para os relatórios."
      onClose={onClose}
      maxWidthClass="max-w-2xl"
    >
      <form onSubmit={handleSubmit} className="space-y-5">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
          <div className="sm:col-span-2 space-y-1.5">
            <label htmlFor="proj-name" className="block text-sm font-medium text-[#0F172A]">
              Nome da obra *
            </label>
            <input
              id="proj-name"
              type="text"
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Ex.: Reforma Cozinha Ap. 402"
              className="w-full rounded-md border border-[#CBD5E1] px-3 py-2 text-sm text-[#0F172A] focus:border-[#C2410C] focus:outline-none focus:ring-2 focus:ring-[#C2410C]/20"
            />
          </div>

          <div className="space-y-1.5">
            <label htmlFor="proj-usage" className="block text-sm font-medium text-[#0F172A]">
              Tipo / Uso
            </label>
            <select
              id="proj-usage"
              value={usageType}
              onChange={(e) => setUsageType(e.target.value as UsageType)}
              className="w-full rounded-md border border-[#CBD5E1] bg-white px-3 py-2 text-sm text-[#0F172A] focus:border-[#C2410C] focus:outline-none"
            >
              <option value="RESIDENCIAL">Residencial</option>
              <option value="COMERCIAL">Comercial</option>
              <option value="REFORMA">Reforma</option>
            </select>
          </div>
        </div>

        <div className="rounded-md border border-[#E2E8F0] bg-[#F8FAFC] p-4 space-y-4">
          <div>
            <h3 className="text-sm font-semibold text-[#0F172A]">
              Cabeçalho técnico (opcional — exibido no PDF/CSV)
            </h3>
            <p className="text-xs text-[#64748B]">
              Preencha para identificar a responsabilidade técnica e o local da obra.
            </p>
          </div>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div className="space-y-1.5">
              <label htmlFor="proj-resp" className="block text-xs font-semibold text-[#334155]">
                Responsável Técnico
              </label>
              <input
                id="proj-resp"
                type="text"
                value={technicalResponsible}
                onChange={(e) => setTechnicalResponsible(e.target.value)}
                placeholder="Ex.: Eng. Maria Souza (CREA-SP 000000)"
                className="w-full rounded-md border border-[#CBD5E1] bg-white px-3 py-2 text-sm text-[#0F172A]"
              />
            </div>
            <div className="space-y-1.5">
              <label htmlFor="proj-art" className="block text-xs font-semibold text-[#334155]">
                Número de ART / RRT
              </label>
              <input
                id="proj-art"
                type="text"
                value={artRrtNumber}
                onChange={(e) => setArtRrtNumber(e.target.value)}
                placeholder="Ex.: ART-2026-123456"
                className="w-full rounded-md border border-[#CBD5E1] bg-white px-3 py-2 text-sm text-[#0F172A]"
              />
            </div>
            <div className="space-y-1.5">
              <label htmlFor="proj-permit" className="block text-xs font-semibold text-[#334155]">
                Alvará
              </label>
              <input
                id="proj-permit"
                type="text"
                value={permitNumber}
                onChange={(e) => setPermitNumber(e.target.value)}
                placeholder="Ex.: ALV-2026/0098"
                className="w-full rounded-md border border-[#CBD5E1] bg-white px-3 py-2 text-sm text-[#0F172A]"
              />
            </div>
            <div className="space-y-1.5">
              <label htmlFor="proj-address" className="block text-xs font-semibold text-[#334155]">
                Endereço / Município
              </label>
              <input
                id="proj-address"
                type="text"
                value={address}
                onChange={(e) => setAddress(e.target.value)}
                placeholder="Ex.: Av. Brasil, 500 — Campinas/SP"
                className="w-full rounded-md border border-[#CBD5E1] bg-white px-3 py-2 text-sm text-[#0F172A]"
              />
            </div>
          </div>
        </div>

        <div className="space-y-1.5">
          <label htmlFor="proj-notes" className="block text-sm font-medium text-[#0F172A]">
            Observações
          </label>
          <textarea
            id="proj-notes"
            rows={3}
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
            placeholder="Notas de execução, padrão de acabamento ou premissas de orçamento..."
            className="w-full rounded-md border border-[#CBD5E1] px-3 py-2 text-sm text-[#0F172A] focus:border-[#C2410C] focus:outline-none"
          />
        </div>

        <div className="flex justify-end gap-2 pt-2">
          <button
            type="button"
            onClick={onClose}
            className="rounded-md border border-[#CBD5E1] px-4 py-2 text-sm font-medium text-[#475569] hover:bg-[#F1F5F9] cursor-pointer"
          >
            Cancelar
          </button>
          <button
            type="submit"
            disabled={submitting || !name.trim()}
            className="rounded-md bg-[#C2410C] px-4 py-2 text-sm font-semibold text-white hover:bg-[#9A3412] disabled:opacity-60 cursor-pointer"
          >
            {submitting ? "Salvando..." : initialProject ? "Salvar alterações" : "Criar obra"}
          </button>
        </div>
      </form>
    </Modal>
  );
}
