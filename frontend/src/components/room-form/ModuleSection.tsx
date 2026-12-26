import type { Dispatch, ReactNode, SetStateAction } from "react";

/** Propriedades comuns aos campos de um módulo: a configuração e quem a altera. */
export interface ModuleFieldsProps<T> {
  config: T;
  setConfig: Dispatch<SetStateAction<T>>;
}

interface ModuleSectionProps<T> extends ModuleFieldsProps<T> {
  title: string;
  children: ReactNode;
}

/** Cartão de um módulo de cálculo: os campos só aparecem com ele ligado. */
export function ModuleSection<T extends { enabled: boolean }>({
  title,
  config,
  setConfig,
  children,
}: ModuleSectionProps<T>) {
  return (
    <section className="rounded-md border border-[#E2E8F0] p-4 space-y-3">
      <label className="flex items-center justify-between cursor-pointer">
        <span className="text-sm font-semibold text-[#0F172A]">{title}</span>
        <input
          type="checkbox"
          checked={config.enabled}
          onChange={(e) => setConfig((prev) => ({ ...prev, enabled: e.target.checked }))}
          className="h-4 w-4 accent-[#C2410C]"
        />
      </label>
      {config.enabled && children}
    </section>
  );
}
