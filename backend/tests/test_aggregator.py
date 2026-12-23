"""Tests for project shopping-list aggregation and ready-to-clone templates."""

from app.models.project import Project
from app.models.room import Room
from app.services.aggregator import build_shopping_list
from app.services.templates import PROJECT_TEMPLATES, list_templates


def test_all_three_templates_aggregate_cleanly() -> None:
    templates = list_templates()
    assert len(templates) == 3
    names = {t["name"] for t in templates}
    assert names == {
        "Reforma de Banheiro",
        "Pintura de Apartamento 2 Quartos",
        "Construção de Muro 20m",
    }

    for slug, tpl in PROJECT_TEMPLATES.items():
        project = Project(id=f"proj-{slug}", owner_id="u1", name=tpl["name"], usage_type=tpl["usage_type"])
        rooms = [
            Room(
                id=f"room-{idx}",
                project_id=project.id,
                name=r["name"],
                surface_type=r.get("surface_type", "AMBIENTE"),
                width_m=r.get("width_m", 0.0),
                length_m=r.get("length_m", 1.0),
                ceiling_height_m=r.get("ceiling_height_m", 2.7),
                openings_area_m2=r.get("openings_area_m2", 0.0),
                masonry_config=r.get("masonry_config"),
                plaster_config=r.get("plaster_config"),
                tiling_config=r.get("tiling_config"),
                painting_config=r.get("painting_config"),
            )
            for idx, r in enumerate(tpl["rooms"])
        ]
        shopping = build_shopping_list(project, rooms)
        assert shopping.room_count == len(rooms)
        assert len(shopping.items) > 0
        assert len(shopping.categories) > 0


def test_loss_override_increases_consolidated_quantities() -> None:
    tpl = PROJECT_TEMPLATES["construcao-muro-20m"]
    project = Project(id="p-muro", owner_id="u1", name=tpl["name"], usage_type=tpl["usage_type"])
    r = tpl["rooms"][0]
    room = Room(
        id="r-muro",
        project_id=project.id,
        name=r["name"],
        surface_type=r["surface_type"],
        width_m=r["width_m"],
        length_m=r["length_m"],
        ceiling_height_m=r["ceiling_height_m"],
        openings_area_m2=r["openings_area_m2"],
        masonry_config=r["masonry_config"],
        plaster_config=r["plaster_config"],
        painting_config=r["painting_config"],
    )

    low = build_shopping_list(project, [room], loss_override_pct=5.0)
    high = build_shopping_list(project, [room], loss_override_pct=25.0)

    low_blocks = next(i.quantity for i in low.items if "Bloco de concreto" in i.material)
    high_blocks = next(i.quantity for i in high.items if "Bloco de concreto" in i.material)
    assert high_blocks > low_blocks
