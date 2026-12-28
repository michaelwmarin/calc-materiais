"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowLeft, Wall } from "@phosphor-icons/react";
import { QuickCalculator } from "@/components/quick-calculator/QuickCalculator";
import { LegalFooter } from "@/components/legal/LegalFooter";
import { loadPublicConfig } from "@/lib/publicConfig";

type Availability = "loading" | "on" | "off";

/** Fora do AppShell: não exige conta nem redireciona para o login. */
export function QuickCalculatorPage() {
  const [availability, setAvailability] = useState<Availability>("loading");
  const [allowRegistration, setAllowRegistration] = useState(false);

  useEffect(() => {
    let active = true;
    loadPublicConfig()
      .then((config) => {
        if (!active) return;
        setAllowRegistration(config.allow_public_registration);
        setAvailability(config.public_calculator_enabled === true ? "on" : "off");
      })
      .catch(() => {
        if (active) setAvailability("off");
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <div className="flex min-h-[100dvh] flex-col bg-[#F6F7F8]">
      <header className="border-b border-[#E2E8F0] bg-white">
        <div className="mx-auto flex h-16 max-w-4xl items-center justify-between gap-4 px-4 sm:px-6">
          <div className="flex items-center gap-2.5">
            <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-md bg-[#C2410C] text-white">
              <Wall size={20} weight="bold" />
            </span>
            <span className="text-base font-bold text-[#0F172A]">CalcMateriais</span>
          </div>
          {availability === "on" && (
            <Link
              href="/login"
              className="rounded-md border border-[#CBD5E1] px-3.5 py-2 text-sm font-semibold text-[#0F172A] hover:bg-[#F1F5F9]"
            >
              Entrar
            </Link>
          )}
        </div>
      </header>

      <main className="mx-auto w-full max-w-4xl flex-1 space-y-6 px-4 py-6 sm:px-6 sm:py-8">
        {availability === "loading" && (
          <div aria-label="Carregando" className="h-40 animate-pulse rounded-lg border border-[#E2E8F0] bg-white" />
        )}

        {availability === "off" && (
          <div className="mx-auto max-w-md space-y-5 rounded-lg border border-[#CBD5E1] bg-white p-6 sm:p-8">
            <div>
              <h1 className="text-lg font-semibold text-[#0F172A]">Calculadora rápida desativada</h1>
              <p className="mt-1 text-sm text-[#475569]">
                O cálculo sem conta não está disponível neste endereço. Entre na sua conta para calcular os
                materiais das suas obras.
              </p>
            </div>
            <Link
              href="/login"
              className="inline-flex items-center gap-1.5 text-sm font-medium text-[#C2410C] hover:text-[#9A3412]"
            >
              <ArrowLeft size={16} />
              Ir para o login
            </Link>
          </div>
        )}

        {availability === "on" && (
          <>
            <div className="space-y-1">
              <h1 className="text-2xl font-bold tracking-tight text-[#0F172A]">Calculadora rápida</h1>
              <p className="text-sm text-[#475569]">
                Materiais de um cômodo, sem criar conta. Nada é salvo: ao sair da página, os dados se perdem.
              </p>
            </div>
            <QuickCalculator allowRegistration={allowRegistration} />
          </>
        )}
      </main>

      <footer className="border-t border-[#E2E8F0] bg-white py-4">
        <LegalFooter newTab className="mx-auto max-w-4xl px-4 sm:px-6" />
      </footer>
    </div>
  );
}
