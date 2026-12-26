"""Purchase units as read in a sentence: `sacos 50 kg` becomes `1 saco de 50 kg` or `3 sacos de 50 kg`."""

# Whatever is counted; units of measure (kg, L, m², un) do not change with the quantity
_COUNTED = {
    "saco": "sacos",
    "barrica": "barricas",
    "caixa": "caixas",
    "barra": "barras",
    "chapa": "chapas",
    "rolo": "rolos",
    "balde": "baldes",
    "lata": "latas",
    "galão": "galões",
    "telha": "telhas",
    "peça": "peças",
    "parafuso": "parafusos",
}
_SINGULAR = {plural: singular for singular, plural in _COUNTED.items()}


def unit_text(unit: str, quantity: float) -> str:
    """The unit may carry a size, such as `barras 3 m`, and come in the singular or in the plural."""
    name, _, size = unit.partition(" ")
    singular = _SINGULAR.get(name, name)
    if singular not in _COUNTED:
        return unit
    text = singular if quantity == 1 else _COUNTED[singular]
    return f"{text} de {size}" if size else text
