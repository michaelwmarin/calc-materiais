import { useId } from "react";
import { CaretDown, CaretUp } from "@phosphor-icons/react";
import { CalculationMemory } from "@/components/CalculationMemory";
import { formatNumber } from "@/lib/format";
import type { ShoppingListItem } from "@/types/domain";

interface ShoppingListRowProps {
  item: ShoppingListItem;
  isOpen: boolean;
  onToggle: () => void;
}

export function ShoppingListRow({ item, isOpen, onToggle }: ShoppingListRowProps) {
  const memoryId = useId();
  return (
    <>
      <tr className="hover:bg-[#F8FAFC]">
        <td className="px-4 py-3 font-medium text-[#0F172A]">
          {item.material}
          {item.calculation && (
            <button
              type="button"
              onClick={onToggle}
              aria-expanded={isOpen}
              aria-controls={isOpen ? memoryId : undefined}
              aria-label={`${isOpen ? "Ocultar cálculo" : "Ver cálculo"}: ${item.material}`}
              className="-ml-1 flex items-center gap-1 rounded px-1 py-1 text-xs font-medium text-[#64748B] hover:text-[#C2410C] cursor-pointer whitespace-nowrap"
            >
              {isOpen ? <CaretUp size={12} /> : <CaretDown size={12} />}
              {isOpen ? "Ocultar cálculo" : "Ver cálculo"}
            </button>
          )}
        </td>
        <td className="px-4 py-3 text-[#475569]">
          <div>{item.specification}</div>
          {item.packaging_note && (
            <div className="mt-0.5 text-xs font-semibold text-[#0F766E]">
              Compra sugerida: {item.packaging_note}
            </div>
          )}
        </td>
        <td className="px-4 py-3 text-right whitespace-nowrap">
          <span className="text-base font-bold font-mono-metric text-[#C2410C]">
            {formatNumber(item.quantity)}
          </span>{" "}
          <span className="text-xs font-medium text-[#475569]">{item.unit}</span>
        </td>
      </tr>
      {isOpen && item.calculation && (
        <tr id={memoryId} className="bg-[#F8FAFC]">
          <td colSpan={3} className="px-4 pb-3 pt-1">
            {/* No celular a tabela rola para o lado; a memória fica na largura visível */}
            <div className="sticky left-4 w-[calc(100cqw-2rem)]">
              <CalculationMemory calculation={item.calculation} />
            </div>
          </td>
        </tr>
      )}
    </>
  );
}
