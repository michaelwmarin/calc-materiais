"""Plain-text shopping list, ready to paste into WhatsApp (only *bold* markup, no tables)."""

from app.schemas.calculation import ShoppingListItem, ShoppingListResponse
from app.services.formatting import _fmt_qty_pt

# Purchase unit as read in a sentence: (singular, plural)
_UNIT_TEXT = {
    "sacos 50 kg": ("saco de 50 kg", "sacos de 50 kg"),
    "sacos 20 kg": ("saco de 20 kg", "sacos de 20 kg"),
    "barricas 25 kg": ("barrica de 25 kg", "barricas de 25 kg"),
    "caixas": ("caixa", "caixas"),
}


def _bold(text: str) -> str:
    # A stray asterisk or line break in the name would end the bold early
    return f"*{' '.join(text.replace('*', ' ').split())}*"


def _item_line(item: ShoppingListItem) -> str:
    singular, plural = _UNIT_TEXT.get(item.unit, (item.unit, item.unit))
    quantity = f"{_fmt_qty_pt(item.quantity)} {singular if item.quantity == 1 else plural}"
    if item.packaging_note:
        quantity = f"{item.packaging_note} (total: {quantity})"
    material = item.material
    if item.unit == "caixas":
        # The store needs the box size; the trailing parenthesis only repeats the estimated consumption
        essential = item.specification.split(" (")[0].replace(" • ", ", ")
        material += f", {essential[:1].lower()}{essential[1:]}"
    return f"- {material}: {quantity}"


def build_whatsapp_text(shopping_list: ShoppingListResponse) -> str | None:
    """Return None when there is nothing to buy yet."""
    if not shopping_list.categories:
        return None
    lines = ["*Lista de materiais*", f"Obra: {_bold(shopping_list.project_name)}"]
    for group in shopping_list.categories:
        # With a single stage, the title goes in the header instead of above the only group
        lines += [f"Etapa: {_bold(group.category)}", ""] if shopping_list.stage else ["", _bold(group.category)]
        lines += map(_item_line, group.items)
    if shopping_list.cement_note:
        lines += ["", shopping_list.cement_note]
    lines += ["", "Quantidades já com a margem de perda."]
    return "\n".join(lines)
