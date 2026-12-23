import type { Metadata } from "next";
import { AuthProvider } from "@/components/AuthProvider";
import "./globals.css";

export const metadata: Metadata = {
  title: "CalcMateriais — Cálculo de Materiais de Construção | CalcObra",
  description:
    "Calculadora open source de materiais de construção (alvenaria, revestimento, pisos, azulejos e pintura) com margem de perda e lista de compras. Módulo da suíte CalcObra.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="pt-BR">
      <body className="min-h-screen bg-[#F6F7F8] text-[#0F172A]">
        <AuthProvider>{children}</AuthProvider>
      </body>
    </html>
  );
}
