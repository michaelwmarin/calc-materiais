"""Quick calculator without an account: the shopping list of one room, cut down to what a visitor needs."""

from itertools import groupby

from app.schemas.public import PublicCalculation, PublicMaterial, PublicRoom, PublicRoomSummary, PublicStage
from app.services.comparison import calculate_room_list, material_list, of_the_place
from app.services.finishes import effective_openings_area
from app.services.stages import STAGE_LABELS

_PLACE = "cômodo"
DISCLAIMER = (
    "Estimativa de materiais com consumos de referência. Não substitui projeto nem a avaliação de um "
    "profissional habilitado. Confira as medidas e as fichas técnicas antes de comprar."
)


def calculate_public_room(room: PublicRoom) -> PublicCalculation:
    shopping_list = calculate_room_list(room)
    materials = of_the_place(material_list(shopping_list), _PLACE)
    whatsapp = shopping_list.whatsapp_text
    if whatsapp:
        whatsapp = whatsapp.replace("\nObra: ", "\nCômodo: ", 1)
        if shopping_list.cement_note and materials.cement_note:
            whatsapp = whatsapp.replace(shopping_list.cement_note, materials.cement_note)
    return PublicCalculation(
        room=PublicRoomSummary(
            name=room.name,
            surface_type=room.surface_type,
            floor_area_m2=materials.floor_area_m2,
            wall_area_m2=materials.wall_area_m2,
            openings_area_m2=round(effective_openings_area(room.openings_area_m2, room.extras_config), 2),
        ),
        item_count=len(materials.items),
        stages=[
            PublicStage(
                stage=stage,
                label=STAGE_LABELS[stage],
                items=[PublicMaterial(**item.model_dump(include=set(PublicMaterial.model_fields))) for item in items],
            )
            for stage, items in groupby(materials.items, key=lambda item: item.stage)
        ],
        cement_note=materials.cement_note,
        whatsapp_text=whatsapp,
        disclaimer=DISCLAIMER,
    )
