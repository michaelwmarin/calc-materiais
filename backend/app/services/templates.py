"""Ready-to-clone project templates (obras-modelo) and starting points for a single room."""

from typing import Any

from app.services.stages import MODULE_LABELS

# --- Openings of the templates ----------------------------------------------------------
# The list takes the place of `openings_area_m2` and adds up to the same area. It turns no module on.


def _door(width_m: float, label: str = "") -> dict[str, Any]:
    return {"kind": "porta", "width_m": width_m, "height_m": 2.1, "quantity": 1, "label": label}


def _window(width_m: float, height_m: float) -> dict[str, Any]:
    return {"kind": "janela", "width_m": width_m, "height_m": height_m, "quantity": 1, "label": ""}


def _openings(*openings: dict[str, Any]) -> dict[str, Any]:
    return {"openings": list(openings), "openings_source": "LISTA"}


PROJECT_TEMPLATES: dict[str, dict[str, Any]] = {
    "reforma-banheiro": {
        "slug": "reforma-banheiro",
        "name": "Reforma de Banheiro",
        "usage_type": "REFORMA",
        "description": "Banheiro completo com regularização de contrapiso e reboco, piso e azulejos até o teto (AC-II) e pintura acrílica no teto.",
        "notes": "Obra-modelo de reforma de banheiro social (1,80 m x 2,60 m). Ajuste as dimensões e o rendimento conforme o porcelanato escolhido.",
        "modules": ["Revestimento de Base", "Pisos e Azulejos", "Pintura"],
        "rooms": [
            {
                "name": "Banheiro Social",
                "surface_type": "AMBIENTE",
                "width_m": 1.8,
                "length_m": 2.6,
                "ceiling_height_m": 2.6,
                "openings_area_m2": 2.1,
                "extras_config": _openings(_door(0.8), _window(0.7, 0.6)),
                "masonry_config": {"enabled": False},
                "plaster_config": {
                    "enabled": True,
                    "chapisco": {"enabled": True, "thickness_mm": 5.0, "mix": "1:3", "faces": 1},
                    "reboco": {"enabled": True, "thickness_mm": 20.0, "mix": "1:6", "faces": 1},
                    "contrapiso": {"enabled": True, "thickness_mm": 40.0, "mix": "1:4", "faces": 1},
                    "loss_pct": 10.0,
                },
                "tiling_config": {
                    "enabled": True,
                    "floor_enabled": True,
                    "wall_enabled": True,
                    "wall_tile_height_m": None,
                    "laying_pattern": "RETO",
                    "loss_pct": 10.0,
                    "box_area_m2": 2.0,
                    "adhesive_type": "AC-II",
                    "adhesive_consumption_kg_m2": 5.5,
                    "grout_consumption_kg_m2": 0.5,
                },
                "painting_config": {
                    "enabled": True,
                    "include_walls": False,
                    "include_ceiling": True,
                    "wall_faces": 1,
                    "coats": 2,
                    "include_sealer": True,
                    "sealer_yield_m2_per_l": 10.0,
                    "putty_type": "MASSA_ACRILICA",
                    "putty_consumption_kg_m2": 1.0,
                    "paint_yield_m2_per_l": 10.0,
                    "loss_pct": 5.0,
                },
            }
        ],
    },
    "pintura-apartamento-2-quartos": {
        "slug": "pintura-apartamento-2-quartos",
        "name": "Pintura de Apartamento 2 Quartos",
        "usage_type": "REFORMA",
        "description": "Pintura interna completa de sala, 2 dormitórios e circulação (paredes + teto), incluindo selador, massa corrida e 2 demãos de tinta.",
        "notes": "Obra-modelo para apartamento padrão de ~58 m² com 4 ambientes pintáveis. Vãos de portas e janelas já descontados.",
        "modules": ["Pintura"],
        "rooms": [
            {
                "name": "Sala de Estar e Jantar",
                "surface_type": "AMBIENTE",
                "width_m": 4.0,
                "length_m": 5.2,
                "ceiling_height_m": 2.7,
                "openings_area_m2": 6.5,
                "extras_config": _openings(_door(0.8), _door(0.8), _window(1.7, 1.0), _window(1.2, 1.2)),
                "painting_config": {
                    "enabled": True,
                    "include_walls": True,
                    "include_ceiling": True,
                    "wall_faces": 1,
                    "coats": 2,
                    "include_sealer": True,
                    "sealer_yield_m2_per_l": 10.0,
                    "putty_type": "MASSA_CORRIDA",
                    "putty_consumption_kg_m2": 1.0,
                    "paint_yield_m2_per_l": 10.0,
                    "loss_pct": 5.0,
                },
            },
            {
                "name": "Quarto Casal",
                "surface_type": "AMBIENTE",
                "width_m": 3.2,
                "length_m": 3.8,
                "ceiling_height_m": 2.7,
                "openings_area_m2": 3.8,
                "extras_config": _openings(_door(0.8), _window(1.4, 0.8), _window(1.0, 1.0)),
                "painting_config": {
                    "enabled": True,
                    "include_walls": True,
                    "include_ceiling": True,
                    "wall_faces": 1,
                    "coats": 2,
                    "include_sealer": True,
                    "sealer_yield_m2_per_l": 10.0,
                    "putty_type": "MASSA_CORRIDA",
                    "putty_consumption_kg_m2": 1.0,
                    "paint_yield_m2_per_l": 10.0,
                    "loss_pct": 5.0,
                },
            },
            {
                "name": "Quarto Solteiro",
                "surface_type": "AMBIENTE",
                "width_m": 2.8,
                "length_m": 3.2,
                "ceiling_height_m": 2.7,
                "openings_area_m2": 3.2,
                "extras_config": _openings(_door(0.8), _window(1.9, 0.8)),
                "painting_config": {
                    "enabled": True,
                    "include_walls": True,
                    "include_ceiling": True,
                    "wall_faces": 1,
                    "coats": 2,
                    "include_sealer": True,
                    "sealer_yield_m2_per_l": 10.0,
                    "putty_type": "MASSA_CORRIDA",
                    "putty_consumption_kg_m2": 1.0,
                    "paint_yield_m2_per_l": 10.0,
                    "loss_pct": 5.0,
                },
            },
            {
                "name": "Circulação / Corredor",
                "surface_type": "AMBIENTE",
                "width_m": 1.1,
                "length_m": 3.5,
                "ceiling_height_m": 2.7,
                # No list: no usual set of doors adds up to this area
                "openings_area_m2": 4.8,
                "painting_config": {
                    "enabled": True,
                    "include_walls": True,
                    "include_ceiling": True,
                    "wall_faces": 1,
                    "coats": 2,
                    "include_sealer": True,
                    "sealer_yield_m2_per_l": 10.0,
                    "putty_type": "MASSA_CORRIDA",
                    "putty_consumption_kg_m2": 1.0,
                    "paint_yield_m2_per_l": 10.0,
                    "loss_pct": 5.0,
                },
            },
        ],
    },
    "construcao-muro-20m": {
        "slug": "construcao-muro-20m",
        "name": "Construção de Muro 20m",
        "usage_type": "RESIDENCIAL",
        "description": "Muro de divisa com 20 m de extensão por 2,20 m de altura em blocos de concreto 14x19x39 cm, chapisco, reboco e pintura externa nas duas faces.",
        "notes": "Obra-modelo de muro linear (20 m x 2,20 m = 44 m² por face). Revestimento de base e pintura configurados para as 2 faces.",
        "modules": ["Alvenaria", "Revestimento de Base", "Pintura"],
        "rooms": [
            {
                "name": "Muro de Divisa 20m",
                "surface_type": "MURO",
                "width_m": 0.14,
                "length_m": 20.0,
                "ceiling_height_m": 2.2,
                "openings_area_m2": 0.0,
                "masonry_config": {
                    "enabled": True,
                    "block_type": "CONCRETO_14x19x39",
                    "mortar_mix": "1:6",
                    "loss_pct": 10.0,
                },
                "plaster_config": {
                    "enabled": True,
                    "chapisco": {"enabled": True, "thickness_mm": 5.0, "mix": "1:3", "faces": 2},
                    "reboco": {"enabled": True, "thickness_mm": 20.0, "mix": "1:6", "faces": 2},
                    "contrapiso": {"enabled": False, "thickness_mm": 40.0, "mix": "1:4", "faces": 1},
                    "loss_pct": 10.0,
                },
                "tiling_config": {"enabled": False},
                "painting_config": {
                    "enabled": True,
                    "include_walls": True,
                    "include_ceiling": False,
                    "wall_faces": 2,
                    "coats": 2,
                    "include_sealer": True,
                    "sealer_yield_m2_per_l": 9.0,
                    "putty_type": "NENHUMA",
                    "putty_consumption_kg_m2": 1.0,
                    "paint_yield_m2_per_l": 9.0,
                    "loss_pct": 10.0,
                },
            }
        ],
    },
}


def list_templates() -> list[dict[str, Any]]:
    return [
        {
            "slug": tpl["slug"],
            "name": tpl["name"],
            "usage_type": tpl["usage_type"],
            "description": tpl["description"],
            "rooms_count": len(tpl["rooms"]),
            "modules": tpl["modules"],
        }
        for tpl in PROJECT_TEMPLATES.values()
    ]


def get_template(slug: str) -> dict[str, Any] | None:
    return PROJECT_TEMPLATES.get(slug)


# --- Room templates ---------------------------------------------------------------------
# They only prefill the room form, so every value must be visible and editable there: partial tile
# height, for instance, has no field. Painting does not subtract tiled walls, so rooms tiled up to
# the ceiling paint the ceiling only.


def _base_coat() -> dict[str, Any]:
    """Chapisco and reboco on the walls, contrapiso on the floor."""
    return {
        "enabled": True,
        "chapisco": {"enabled": True, "thickness_mm": 5.0, "mix": "1:3", "faces": 1},
        "reboco": {"enabled": True, "thickness_mm": 20.0, "mix": "1:6", "faces": 1},
        "contrapiso": {"enabled": True, "thickness_mm": 40.0, "mix": "1:4", "faces": 1},
        "loss_pct": 10.0,
    }


def _tiles(*, walls: bool) -> dict[str, Any]:
    return {
        "enabled": True,
        "floor_enabled": True,
        "wall_enabled": walls,
        "wall_tile_height_m": None,
        "laying_pattern": "RETO",
        "loss_pct": 10.0,
        "box_area_m2": 2.0,
        "adhesive_type": "AC-II",
        "adhesive_consumption_kg_m2": 5.0,
        "grout_consumption_kg_m2": 0.5,
    }


def _paint(*, walls: bool) -> dict[str, Any]:
    """Walls and ceiling of a dry room, or only the ceiling of a tiled one."""
    return {
        "enabled": True,
        "include_walls": walls,
        "include_ceiling": True,
        "wall_faces": 1,
        "coats": 2,
        "include_sealer": True,
        "sealer_yield_m2_per_l": 10.0,
        "putty_type": "MASSA_CORRIDA" if walls else "MASSA_ACRILICA",
        "putty_consumption_kg_m2": 1.0,
        "paint_yield_m2_per_l": 10.0,
        "loss_pct": 5.0,
    }


ROOM_TEMPLATES: dict[str, dict[str, Any]] = {
    "banheiro-padrao": {
        "name": "Banheiro padrão",
        "description": "Porta de 0,70 × 2,10 m e janela de 0,60 × 0,60 m. Piso e azulejo até o teto.",
        "room": {
            "name": "Banheiro",
            "width_m": 1.5,
            "length_m": 2.5,
            "ceiling_height_m": 2.6,
            "openings_area_m2": 1.83,
            "extras_config": _openings(_door(0.7), _window(0.6, 0.6)),
            "plaster_config": _base_coat(),
            "tiling_config": _tiles(walls=True),
            "painting_config": _paint(walls=False),
        },
    },
    "quarto-3x3": {
        "name": "Quarto 3×3",
        "description": "Porta de 0,80 × 2,10 m e janela de 1,20 × 1,20 m. Piso e pintura completa.",
        "room": {
            "name": "Quarto",
            "width_m": 3.0,
            "length_m": 3.0,
            "ceiling_height_m": 2.7,
            "openings_area_m2": 3.12,
            "extras_config": _openings(_door(0.8), _window(1.2, 1.2)),
            "tiling_config": _tiles(walls=False),
            "painting_config": _paint(walls=True),
        },
    },
    "cozinha": {
        "name": "Cozinha",
        "description": "Porta de 0,80 × 2,10 m e janela de 1,20 × 1,00 m. Piso e azulejo até o teto.",
        "room": {
            "name": "Cozinha",
            "width_m": 2.5,
            "length_m": 3.5,
            "ceiling_height_m": 2.7,
            "openings_area_m2": 2.88,
            "extras_config": _openings(_door(0.8), _window(1.2, 1.0)),
            "plaster_config": _base_coat(),
            "tiling_config": _tiles(walls=True),
            "painting_config": _paint(walls=False),
        },
    },
    "sala": {
        "name": "Sala",
        "description": (
            "Porta e passagem de 0,90 × 2,10 m e janela de 2,00 × 1,20 m. Piso e pintura completa."
        ),
        "room": {
            "name": "Sala",
            "width_m": 4.0,
            "length_m": 5.0,
            "ceiling_height_m": 2.7,
            "openings_area_m2": 6.18,
            "extras_config": _openings(_door(0.9), _door(0.9, "Passagem"), _window(2.0, 1.2)),
            "tiling_config": _tiles(walls=False),
            "painting_config": _paint(walls=True),
        },
    },
    "area-de-servico": {
        "name": "Área de serviço / Lavanderia",
        "description": "Porta de 0,80 × 2,10 m e janela de 1,00 × 0,60 m. Piso e azulejo até o teto.",
        "room": {
            "name": "Área de serviço",
            "width_m": 1.8,
            "length_m": 2.2,
            "ceiling_height_m": 2.7,
            "openings_area_m2": 2.28,
            "extras_config": _openings(_door(0.8), _window(1.0, 0.6)),
            "plaster_config": _base_coat(),
            "tiling_config": _tiles(walls=True),
            "painting_config": _paint(walls=False),
        },
    },
}


def list_room_templates() -> list[dict[str, Any]]:
    return [
        {
            "slug": slug,
            **tpl,
            "modules": [label for field, label in MODULE_LABELS.items() if field in tpl["room"]],
        }
        for slug, tpl in ROOM_TEMPLATES.items()
    ]
