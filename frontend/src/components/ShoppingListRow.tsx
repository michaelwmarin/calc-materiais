import { useId } from "react";
import { CaretDown, CaretUp } from "@phosphor-icons/react";
import { CalculationMemory } from "@/components/CalculationMemory";
import { formatNumber } from "@/lib/format";
import type { ShoppingListItem } from "@/types/domain";

interface ShoppingListItemProps {
  item: ShoppingListItem;
  isOpen: boolean;
  onToggle: () => void;
}

interface MemoryToggleProps extends ShoppingListItemProps {
  memoryId: string;
  className: string;
}

function MemoryToggle({ item, isOpen, onToggle, memoryId, className }: MemoryToggleProps) {
  if (!item.calculation) return null;
  const label = isOpen ? "Ocultar cálculo" : "Ver cálculo";
  return (
    <button
      type="button"
      onClick={onToggle}
      aria-expanded={isOpen}
      aria-controls={isOpen ? memoryId : undefined}
      aria-label={`${label}: ${item.material}`}
      className={`flex items-center gap-1 rounded text-xs font-medium text-[#64748B] hover:text-[#C2410C] cursor-pointer whitespace-nowrap ${className}`}
    >
      {isOpen ? <CaretUp size={12} /> : <CaretDown size={12} />}
      {label}
    </button>
  );
}

function Specification({ item }: { item: ShoppingListItem }) {
  return (
    <>
      <div className="break-words">{item.specification}</div>
      {item.packaging_note && (
        <div className="mt-0.5 text-xs font-semibold text-[#0F766E]">
          Compra sugerida: {item.packaging_note}
        </div>
      )}
    </>
  );
}

/** Linha da tabela, usada a partir de `md`. */
export function ShoppingListRow({ item, isOpen, onToggle }: ShoppingListItemProps) {
  const memoryId = useId();
  return (
    <>
      <tr className="hover:bg-[#F8FAFC]">
        <td className="px-4 py-3 font-medium text-[#0F172A]">
          {item.material}
          <MemoryToggle
            item={item}
            isOpen={isOpen}
            onToggle={onToggle}
            memoryId={memoryId}
            className="-ml-1 px-1 py-1"
          />
        </td>
        <td className="px-4 py-3 text-[#475569]">
          <Specification item={item} />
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
            <CalculationMemory calculation={item.calculation} />
          </td>
        </tr>
      )}
    </>
  );
}

interface ShoppingListCardProps extends ShoppingListItemProps {
  /** Nome da etapa, exibido quando a lista mostra todas. */
  stageLabel?: string;
}

/** Cartão vertical, usado no celular no lugar da linha da tabela. */
export function ShoppingListCard({ item, isOpen, onToggle, stageLabel }: ShoppingListCardProps) {
  const memoryId = useId();
  return (
    <li className="min-w-0 space-y-2 rounded-lg border border-[#E2E8F0] bg-white p-4 text-sm text-[#475569]">
      {stageLabel && (
        <span className="inline-block rounded-full bg-[#F1F5F9] px-2.5 py-0.5 text-xs font-semibold text-[#475569]">
          {stageLabel}
        </span>
      )}
      <div className="break-words font-semibold text-[#0F172A]">{item.material}</div>
      <div>
        <span className="text-xl font-bold font-mono-metric text-[#C2410C]">
          {formatNumber(item.quantity)}
        </span>{" "}
        <span className="font-medium">{item.unit}</span>
      </div>
      <div>
        <Specification item={item} />
      </div>
      <MemoryToggle
        item={item}
        isOpen={isOpen}
        onToggle={onToggle}
        memoryId={memoryId}
        className="-mx-2 -mb-2 min-h-11 px-2"
      />
      {isOpen && item.calculation && (
        <div id={memoryId}>
          <CalculationMemory calculation={item.calculation} />
        </div>
      )}
    </li>
  );
}
