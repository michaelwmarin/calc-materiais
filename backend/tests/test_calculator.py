"""Unit tests for the isolated construction material calculation engine."""

import pytest
from pydantic import ValidationError

from app.schemas.calculation import (
    MasonryConfig,
    PaintingConfig,
    PlasterConfig,
    PlasterLayerConfig,
    TilingConfig,
)
from app.services.calculator import (
    calculate_masonry,
    calculate_painting,
    calculate_plaster,
    calculate_room,
    calculate_room_geometry,
    calculate_tiling,
    format_grout_packs,
    format_paint_containers,
    split_paint_containers,
)


class TestGeometry:
    def test_standard_room_geometry(self) -> None:
        geo = calculate_room_geometry(
            width_m=4.0,
            length_m=5.0,
            ceiling_height_m=2.8,
            openings_area_m2=4.4,
            surface_type="AMBIENTE",
        )
        assert geo.perimeter_m == 18.0
        assert geo.gross_wall_area_m2 == 50.4
        assert geo.net_wall_area_m2 == 46.0
        assert geo.floor_area_m2 == 20.0
        assert geo.ceiling_area_m2 == 20.0

    def test_muro_geometry(self) -> None:
        geo = calculate_room_geometry(
            width_m=0.14,
            length_m=20.0,
            ceiling_height_m=2.2,
            openings_area_m2=0.0,
            surface_type="MURO",
        )
        assert geo.gross_wall_area_m2 == 44.0
        assert geo.net_wall_area_m2 == 44.0
        assert geo.floor_area_m2 == 0.0
        assert geo.ceiling_area_m2 == 0.0

    def test_openings_exceeding_wall_clamps_to_zero(self) -> None:
        geo = calculate_room_geometry(width_m=2.0, length_m=2.0, ceiling_height_m=2.0, openings_area_m2=50.0)
        assert geo.net_wall_area_m2 == 0.0


class TestMasonryModule:
    @pytest.mark.parametrize(
        ("block_type", "expected_blocks"),
        [
            ("CERAMICO_9x19x19", 275),   # 10 m² * 25 * 1.10 = 275
            ("CERAMICO_14x19x19", 275),  # 10 m² * 25 * 1.10 = 275
            ("CONCRETO_14x19x39", 138),  # 10 m² * 12.5 * 1.10 = 137.5 -> 138
            ("TIJOLO_MACICO", 825),      # 10 m² * 75 * 1.10 = 825
        ],
    )
    def test_all_block_types(self, block_type: str, expected_blocks: int) -> None:
        geo = calculate_room_geometry(width_m=0.0, length_m=5.0, ceiling_height_m=2.0, surface_type="MURO")
        cfg = MasonryConfig(enabled=True, block_type=block_type, mortar_mix="1:6", loss_pct=10.0)  # type: ignore[arg-type]
        res = calculate_masonry(geo, cfg)
        assert res.blocks_count == expected_blocks
        assert res.cement_bags_50kg >= 1
        assert res.sand_m3 > 0
        assert res.lime_bags_20kg == 0

    def test_mortar_mix_with_lime_and_loss_override(self) -> None:
        geo = calculate_room_geometry(width_m=0.0, length_m=20.0, ceiling_height_m=2.2, surface_type="MURO")
        cfg = MasonryConfig(enabled=True, block_type="CONCRETO_14x19x39", mortar_mix="1:2:8", loss_pct=10.0)
        res_base = calculate_masonry(geo, cfg)
        res_high = calculate_masonry(geo, cfg, loss_override_pct=20.0)
        assert res_base.lime_bags_20kg > 0
        assert res_high.blocks_count > res_base.blocks_count
        assert res_high.loss_pct == 20.0

    def test_keeps_fractional_blocks_besides_the_room_count(self) -> None:
        geo = calculate_room_geometry(width_m=3.01, length_m=3.01, ceiling_height_m=2.7)
        res = calculate_masonry(geo, MasonryConfig(enabled=True, loss_pct=10.0))
        # 32.51 m² * 25 * 1.10 = 894.025
        assert res.blocks_exact == 894.025
        assert res.blocks_count == 895


class TestPlasterModule:
    def test_chapisco_reboco_and_contrapiso(self) -> None:
        geo = calculate_room_geometry(width_m=3.0, length_m=4.0, ceiling_height_m=2.7, openings_area_m2=2.8)
        cfg = PlasterConfig(
            enabled=True,
            chapisco=PlasterLayerConfig(enabled=True, thickness_mm=5.0, mix="1:3", faces=1),
            reboco=PlasterLayerConfig(enabled=True, thickness_mm=20.0, mix="1:6", faces=1),
            contrapiso=PlasterLayerConfig(enabled=True, thickness_mm=40.0, mix="1:4", faces=1),
            loss_pct=10.0,
        )
        res = calculate_plaster(geo, cfg)
        assert len(res.layers) == 3
        assert res.total_volume_m3 > 1.0
        assert res.cement_bags_50kg >= 8
        assert res.sand_m3 > 1.0

    def test_double_sided_wall_plaster(self) -> None:
        geo = calculate_room_geometry(width_m=0.14, length_m=20.0, ceiling_height_m=2.2, surface_type="MURO")
        cfg_one = PlasterConfig(
            enabled=True,
            chapisco=PlasterLayerConfig(enabled=False),
            reboco=PlasterLayerConfig(enabled=True, thickness_mm=20.0, mix="1:6", faces=1),
            contrapiso=PlasterLayerConfig(enabled=False),
            loss_pct=10.0,
        )
        cfg_two = PlasterConfig(
            enabled=True,
            chapisco=PlasterLayerConfig(enabled=False),
            reboco=PlasterLayerConfig(enabled=True, thickness_mm=20.0, mix="1:6", faces=2),
            contrapiso=PlasterLayerConfig(enabled=False),
            loss_pct=10.0,
        )
        r1 = calculate_plaster(geo, cfg_one)
        r2 = calculate_plaster(geo, cfg_two)
        assert pytest.approx(r2.total_volume_m3, rel=1e-3) == r1.total_volume_m3 * 2


class TestTilingModule:
    def test_reto_vs_diagonal_default_loss(self) -> None:
        geo = calculate_room_geometry(width_m=4.0, length_m=5.0, ceiling_height_m=2.7)
        reto = calculate_tiling(
            geo,
            2.7,
            0.0,
            TilingConfig(enabled=True, floor_enabled=True, wall_enabled=False, laying_pattern="RETO", box_area_m2=2.0),
        )
        diag = calculate_tiling(
            geo,
            2.7,
            0.0,
            TilingConfig(enabled=True, floor_enabled=True, wall_enabled=False, laying_pattern="DIAGONAL", box_area_m2=2.0),
        )
        assert reto.loss_pct == 10.0
        assert reto.area_with_loss_m2 == 22.0
        assert reto.boxes_count == 11
        assert diag.loss_pct == 15.0
        assert diag.area_with_loss_m2 == 23.0
        assert diag.boxes_count == 12

    def test_floor_and_partial_wall_tiling_with_ac_iii(self) -> None:
        geo = calculate_room_geometry(width_m=2.0, length_m=3.0, ceiling_height_m=2.8, openings_area_m2=2.0)
        cfg = TilingConfig(
            enabled=True,
            floor_enabled=True,
            wall_enabled=True,
            wall_tile_height_m=1.4,
            laying_pattern="RETO",
            loss_pct=10.0,
            box_area_m2=1.5,
            adhesive_type="AC-III",
            adhesive_consumption_kg_m2=6.0,
            grout_consumption_kg_m2=0.6,
        )
        res = calculate_tiling(geo, 2.8, 2.0, cfg)
        assert res.floor_area_m2 == 6.0
        assert res.wall_area_m2 == 13.0  # 10m * 1.4m - 2.0 * 0.5 = 13.0
        assert res.net_area_m2 == 19.0
        assert res.adhesive_type == "AC-III"
        assert res.adhesive_bags_20kg >= 6
        assert res.grout_kg > 12.0


    @pytest.mark.parametrize("reserve", [-1, 1.5, 101, "duas"])
    def test_reserve_must_be_a_whole_number_of_boxes(self, reserve: object) -> None:
        for field in ("floor_reserve_boxes", "wall_reserve_boxes"):
            with pytest.raises(ValidationError):
                TilingConfig.model_validate({"enabled": True, field: reserve})

    @pytest.mark.parametrize(
        ("kilos", "expected"),
        [
            (1, "1 saco de 1 kg"),
            (4, "4 sacos de 1 kg"),
            (5, "1 saco de 5 kg"),
            (6, "1 saco de 5 kg + 1 de 1 kg"),
            (10, "2 sacos de 5 kg"),
            (12, "2 sacos de 5 kg + 2 de 1 kg"),
        ],
    )
    def test_grout_packs(self, kilos: int, expected: str) -> None:
        assert format_grout_packs(kilos) == expected


class TestPaintingModule:
    @pytest.mark.parametrize(
        ("liters", "expected"),
        [
            (0.0, (0, 0)),
            (3.6, (0, 1)),
            (7.2, (0, 2)),
            (9.7, (0, 3)),
            (10.8, (0, 3)),
            (10.800000000000002, (0, 3)),  # next double after 10.8: noise must not add a 4th gallon
            (28.800000000000004, (1, 3)),
            (10.81, (1, 0)),  # 4 gallons -> 1 can of 18 L
            (12.1, (1, 0)),
            (14.4, (1, 0)),
            (15.0, (1, 0)),
            (18.0, (1, 0)),
            (18.000000000000004, (1, 0)),
            (21.5, (1, 1)),
            (35.0, (2, 0)),
            (60.14, (3, 2)),
            (120.28, (7, 0)),
        ],
    )
    def test_paint_container_breakdown(self, liters: float, expected: tuple[int, int]) -> None:
        assert split_paint_containers(liters) == expected

    @pytest.mark.parametrize(
        ("liters", "expected"),
        [
            (0.0, ""),
            (3.6, "1 galão de 3,6 L"),
            (9.7, "3 galões de 3,6 L"),
            (12.1, "1 lata de 18 L"),
            (21.6, "1 lata de 18 L + 1 galão de 3,6 L"),
            (60.14, "3 latas de 18 L + 2 galões de 3,6 L"),
            (120.28, "7 latas de 18 L"),
        ],
    )
    def test_paint_container_text(self, liters: float, expected: str) -> None:
        assert format_paint_containers(*split_paint_containers(liters)) == expected

    def test_painting_walls_and_ceiling(self) -> None:
        geo = calculate_room_geometry(width_m=4.0, length_m=5.0, ceiling_height_m=2.7, openings_area_m2=3.6)
        cfg = PaintingConfig(
            enabled=True,
            include_walls=True,
            include_ceiling=True,
            coats=2,
            include_sealer=True,
            sealer_yield_m2_per_l=10.0,
            putty_type="MASSA_CORRIDA",
            putty_consumption_kg_m2=1.0,
            paint_yield_m2_per_l=10.0,
            loss_pct=5.0,
        )
        res = calculate_painting(geo, cfg)
        # net wall = 18*2.7 - 3.6 = 45.0; ceiling = 20.0 -> 65.0 m²
        assert res.paintable_area_m2 == 65.0
        # paint liters = 65 * 2 / 10 * 1.05 = 13.65 L -> 4 gallons -> 1 can of 18 L
        assert res.paint_liters == 13.65
        assert (res.paint_cans_18l, res.paint_gallons_3_6l) == (1, 0)
        assert res.paint_packaging == "1 lata de 18 L"
        assert res.sealer_liters == 6.825
        assert res.putty_kg == 68.25
        assert res.putty_pails_25kg == 3


def test_calculate_room_orchestrator_skips_disabled_modules() -> None:
    summary = calculate_room(
        width_m=3.0,
        length_m=4.0,
        ceiling_height_m=2.7,
        masonry_config={"enabled": False},
        painting_config={"enabled": True, "coats": 2},
    )
    assert summary.masonry is None
    assert summary.plaster is None
    assert summary.tiling is None
    assert summary.painting is not None
    assert summary.painting.paint_liters > 0
