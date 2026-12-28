"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { PublicAuthConfig } from "@/types/domain";

let pending: Promise<PublicAuthConfig> | null = null;

/** Configuração pública do servidor, pedida uma vez por carregamento da página. Uma falha não fica guardada. */
export function loadPublicConfig(): Promise<PublicAuthConfig> {
  pending ??= api.authConfig().catch((error: unknown) => {
    pending = null;
    throw error;
  });
  return pending;
}

/** `null` enquanto carrega ou quando o servidor não responde: quem usa deve funcionar sem ela. */
export function usePublicConfig(): PublicAuthConfig | null {
  const [config, setConfig] = useState<PublicAuthConfig | null>(null);
  useEffect(() => {
    let active = true;
    loadPublicConfig()
      .then((loaded) => {
        if (active) setConfig(loaded);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, []);
  return config;
}
