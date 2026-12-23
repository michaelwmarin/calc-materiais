"""Ready-to-clone construction project templates (Obras-modelo)."""

from typing import Any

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
