"use client";

import { ConcreteElementForm } from "@/components/element-form/ConcreteElementForm";
import type { ElementFormProps } from "@/components/element-form/ElementFormShell";
import { RoofElementForm } from "@/components/element-form/RoofElementForm";
import { Modal } from "@/components/Modal";
import type { ElementType } from "@/types/domain";

const NEW_TITLES: Record<ElementType, string> = {
  CONCRETO: "Novo elemento de concreto",
  TELHADO: "Novo telhado",
};

interface ElementFormModalProps extends ElementFormProps {
  open: boolean;
  type: ElementType;
}

/** O formulário nasce de novo a cada abertura, já com os valores do elemento. */
export function ElementFormModal({ open, type, initialElement, onClose, onSubmit }: ElementFormModalProps) {
  const common = { onClose, onSubmit };
  return (
    <Modal
      open={open}
      title={initialElement ? `Editar ${initialElement.name}` : NEW_TITLES[type]}
      subtitle="Parte da obra que não pertence a um cômodo."
      onClose={onClose}
      maxWidthClass="max-w-3xl"
    >
      {type === "TELHADO" ? (
        <RoofElementForm
          {...common}
          initialElement={initialElement?.element_type === "TELHADO" ? initialElement : null}
        />
      ) : (
        <ConcreteElementForm
          {...common}
          initialElement={initialElement?.element_type === "CONCRETO" ? initialElement : null}
        />
      )}
    </Modal>
  );
}
