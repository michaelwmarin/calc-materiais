import type { Metadata } from "next";
import { QuickCalculatorPage } from "@/components/quick-calculator/QuickCalculatorPage";

export const metadata: Metadata = {
  title: "Calculadora rápida de materiais | CalcMateriais",
  description: "Calcule os materiais de um cômodo sem criar conta. Nada é salvo.",
};

export default function CalcularPage() {
  return <QuickCalculatorPage />;
}
