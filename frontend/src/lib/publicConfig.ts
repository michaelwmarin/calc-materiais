"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { PublicAuthConfig } from "@/types/domain";

let pending: Promise<PublicAuthConfig> | null = null;
/** Componentes na tela que mostram a configuração. */
const listeners = new Set<() => void>();

/** Configuração pública do servidor, pedida uma vez por carregamento da página. Uma falha não fica guardada. */
export function loadPublicConfig(): Promise<PublicAuthConfig> {
  pending ??= api.authConfig().catch((error: unknown) => {
    pending = null;
    throw error;
  });
  return pending;
}

/** Depois de alterar a configuração no painel: o rodapé já aberto mostra os valores novos. */
export function refreshPublicConfig(): void {
  pending = null;
  listeners.forEach((reload) => reload());
}

/** `null` enquanto carrega ou quando o servidor não responde: quem usa deve funcionar sem ela. */
export function usePublicConfig(): PublicAuthConfig | null {
  const [config, setConfig] = useState<PublicAuthConfig | null>(null);
  useEffect(() => {
    let active = true;
    const load = () => {
      loadPublicConfig()
        .then((loaded) => {
          if (active) setConfig(loaded);
        })
        .catch(() => {});
    };
    load();
    listeners.add(load);
    return () => {
      active = false;
      listeners.delete(load);
    };
  }, []);
  return config;
}
