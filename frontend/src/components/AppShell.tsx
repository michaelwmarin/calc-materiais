"use client";

import { useEffect, useState, type ReactNode } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Buildings,
  GearSix,
  List,
  SignOut,
  UserCircle,
  Wall,
  X,
} from "@phosphor-icons/react";
import { useAuth } from "@/components/AuthProvider";
import { LegalFooter } from "@/components/legal/LegalFooter";
import { withBasePath } from "@/lib/basePath";

interface AppShellProps {
  children: ReactNode;
  requireAdmin?: boolean;
}

export function AppShell({ children, requireAdmin = false }: AppShellProps) {
  const { user, loading, loggingOut, logout } = useAuth();
  const pathname = usePathname();
  const [mobileOpen, setMobileOpen] = useState(false);

  useEffect(() => {
    if (!loading && !user) {
      window.location.assign(withBasePath("/login"));
    }
  }, [loading, user]);

  if (loading || !user) {
    return (
      <div className="min-h-screen bg-[#F6F7F8] flex items-center justify-center p-6">
        <div className="w-full max-w-md rounded-lg border border-[#E2E8F0] bg-white p-6 space-y-3">
          <div className="h-5 w-40 rounded bg-[#E2E8F0] animate-pulse" />
          <div className="h-4 w-full rounded bg-[#F1F5F9] animate-pulse" />
          <div className="h-4 w-2/3 rounded bg-[#F1F5F9] animate-pulse" />
        </div>
      </div>
    );
  }

  const navItems = [
    { href: "/obras", label: "Obras", icon: Buildings, show: true },
    { href: "/conta", label: "Minha conta", icon: UserCircle, show: true },
    { href: "/configuracoes", label: "Configurações", icon: GearSix, show: user.role === "admin" },
  ].filter((item) => item.show);

  const isActive = (href: string) =>
    pathname === href || pathname.startsWith(`${href}/`);

  return (
    <div className="min-h-screen flex flex-col bg-[#F6F7F8]">
      <header className="sticky top-0 z-30 h-16 border-b border-[#E2E8F0] bg-white">
        <div className="mx-auto flex h-full max-w-7xl items-center justify-between gap-4 px-4 sm:px-6 lg:px-8">
          <div className="flex shrink-0 items-center gap-4 lg:gap-6">
            <Link
              href="/obras"
              className="flex items-center gap-2.5 text-[#0F172A] hover:opacity-90 transition-opacity"
            >
              <span className="flex h-9 w-9 items-center justify-center rounded-md bg-[#C2410C] text-white">
                <Wall size={20} weight="bold" />
              </span>
              <div className="leading-tight">
                <div className="text-base font-bold tracking-tight">CalcMateriais</div>
                <div className="text-[11px] font-medium text-[#64748B]">Suíte CalcObra</div>
              </div>
            </Link>

            <nav className="hidden md:flex items-center gap-1" aria-label="Navegação principal">
              {navItems.map((item) => {
                const Icon = item.icon;
                const active = isActive(item.href);
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    className={`inline-flex items-center gap-2 rounded-md px-2.5 py-2 text-sm font-medium whitespace-nowrap transition-colors lg:px-3 ${
                      active
                        ? "bg-[#FFF7ED] text-[#C2410C]"
                        : "text-[#475569] hover:bg-[#F1F5F9] hover:text-[#0F172A]"
                    }`}
                  >
                    <Icon size={18} weight={active ? "bold" : "regular"} className="hidden lg:block" />
                    {item.label}
                  </Link>
                );
              })}
            </nav>
          </div>

          <div className="hidden min-w-0 items-center gap-4 md:flex">
            <div className="min-w-0 text-right leading-tight">
              <div className="truncate text-sm font-medium text-[#0F172A]" title={user.full_name}>{user.full_name}</div>
              <div className="text-xs text-[#64748B]">
                {user.role === "admin" ? "Administrador" : "Usuário"}
              </div>
            </div>
            <button
              type="button"
              onClick={() => void logout()}
              disabled={loggingOut}
              className="inline-flex shrink-0 items-center gap-1.5 rounded-md border border-[#CBD5E1] bg-white px-3 py-1.5 text-sm font-medium text-[#0F172A] hover:bg-[#F1F5F9] active:scale-[0.98] disabled:opacity-60 transition cursor-pointer whitespace-nowrap"
            >
              <SignOut size={16} />
              {loggingOut ? "Saindo..." : "Sair"}
            </button>
          </div>

          <button
            type="button"
            onClick={() => setMobileOpen((prev) => !prev)}
            className="md:hidden inline-flex items-center justify-center rounded-md border border-[#CBD5E1] p-2 text-[#0F172A]"
            aria-label={mobileOpen ? "Fechar menu" : "Abrir menu"}
          >
            {mobileOpen ? <X size={20} /> : <List size={20} />}
          </button>
        </div>

        {mobileOpen && (
          <div className="md:hidden border-b border-[#E2E8F0] bg-white px-4 pb-4 pt-2 space-y-1 shadow-sm">
            {navItems.map((item) => {
              const Icon = item.icon;
              const active = isActive(item.href);
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  onClick={() => setMobileOpen(false)}
                  className={`flex items-center gap-2.5 rounded-md px-3 py-2 text-sm font-medium ${
                    active
                      ? "bg-[#FFF7ED] text-[#C2410C]"
                      : "text-[#475569] hover:bg-[#F1F5F9]"
                  }`}
                >
                  <Icon size={18} />
                  {item.label}
                </Link>
              );
            })}
            <div className="pt-2 mt-2 border-t border-[#E2E8F0] flex items-center justify-between">
              <div className="text-xs text-[#475569]">
                <span className="font-semibold text-[#0F172A]">{user.full_name}</span>
                {" · "}
                {user.email}
              </div>
              <button
                type="button"
                onClick={() => void logout()}
                disabled={loggingOut}
                className="inline-flex items-center gap-1.5 rounded-md border border-[#CBD5E1] px-3 py-1.5 text-xs font-medium text-[#0F172A]"
              >
                <SignOut size={15} />
                {loggingOut ? "Saindo..." : "Sair"}
              </button>
            </div>
          </div>
        )}
      </header>

      <main tabIndex={-1} className="outline-none mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-6 lg:px-8">
        {requireAdmin && user.role !== "admin" ? (
          <div className="rounded-lg border border-[#FDBA74] bg-[#FFF7ED] p-6 text-sm text-[#9A3412]">
            Acesso restrito a administradores. Solicite permissão ao responsável pela instância.
          </div>
        ) : (
          children
        )}
      </main>

      <footer className="border-t border-[#E2E8F0] bg-white py-4">
        <div className="mx-auto flex max-w-7xl flex-col gap-1 px-4 text-xs text-[#64748B] sm:flex-row sm:items-center sm:justify-between sm:px-6 lg:px-8">
          <span>CalcMateriais v1.0 — Módulo open source (MIT) da suíte CalcObra</span>
          <span>Estimativas sujeitas às normas ABNT NBR 15575 e ABNT NBR 16280</span>
        </div>
        <LegalFooter className="mx-auto mt-2 max-w-7xl px-4 sm:px-6 lg:px-8" />
      </footer>
    </div>
  );
}
