"""Plain-text shopping list, ready to paste into WhatsApp (only *bold* markup, no tables)."""

from app.schemas.calculation import ShoppingListItem, ShoppingListResponse
from app.services.formatting import _fmt_qty_pt
from app.services.units import unit_text


def _bold(text: str) -> str:
    # A stray asterisk or line break in the name would end the bold early
    return f"*{' '.join(text.replace('*', ' ').split())}*"


def _item_line(item: ShoppingListItem) -> str:
    quantity = f"{_fmt_qty_pt(item.quantity)} {unit_text(item.unit, item.quantity)}"
    if item.packaging_note:
        # Paint, sealer and primer show the calculated volume, below what the cans hold; the packs of grout add up
        label = "total" if item.package_quantity is None else "consumo"
        quantity = f"{item.packaging_note} ({label}: {quantity})"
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
    for note in (shopping_list.structural_note, shopping_list.roof_note):
        if note:
            lines += ["", note]
    lines += ["", "Quantidades já com a margem de perda."]
    return "\n".join(lines)
