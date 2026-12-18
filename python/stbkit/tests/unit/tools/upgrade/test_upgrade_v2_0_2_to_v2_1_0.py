# Copyright 2026 TAISEI CORPORATION
# SPDX-License-Identifier: MPL-2.0
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

from typing import Literal
from uuid import UUID

import pytest
from stbkit.core.data_model import stb_v2_1_0
from stbkit.core.data_model.stb_v2_0_2 import (
    VERSION,
    StbCommon,
    StbGirder,
    StbGirderKindStructure,
    StbMembers,
    StbModel,
    StbNode,
    StbNodeKind,
    StbOpen,
    StbOpenId,
    StbOpenIdList,
    StbOpens,
    StBridge,
    StbSecBeamSrc,
    StbSecBeamSrcHaunch,
    StbSecBeamSrcHaunchPos,
    StbSecBeamSrcStraight,
    StbSecBuildH,
    StbSecFigureBeamSrc,
    StbSecSteelBeamSrcHaunch,
    StbSecSteelBeamSrcHaunchPos,
    StbSecSteelBeamSrcStraight,
    StbSecSteelFigureBeamSrc,
    StbWall,
    StbWalls,
)
from stbkit.core.stb_reporting import CollectingReporter, Severity
from stbkit.core.validation import validate_schema
from stbkit.testutils.data_model_sample.v2_0_2 import v2_0_2_minimum

from stbkit.tools.upgrade import upgrade_to

V2_1_0 = stb_v2_1_0.VERSION


@pytest.mark.parametrize(
    "open_guid", [UUID("11111111-2222-3333-4444-555555555555"), None]
)
def test_upgrade_shared_open(open_guid: UUID | None) -> None:
    """1つのStbOpenを3枚の壁が参照する場合、壁ごとに開口配置が作られる。"""
    stb: StBridge = StBridge(
        version=VERSION,
        stb_common=StbCommon(
            project_name="upgrade test", app_name="stbkit", app_version="0.0.0"
        ),
        stb_model=StbModel(
            stb_members=StbMembers(
                stb_walls=StbWalls(
                    stb_wall=[
                        StbWall(
                            id=1,
                            id_section=1,
                            kind_layout="ON_GIRDER",
                            stb_open_id_list=StbOpenIdList(
                                stb_open_id=[StbOpenId(id=1)]
                            ),
                        ),
                        StbWall(
                            id=2,
                            id_section=1,
                            kind_layout="ON_GIRDER",
                            stb_open_id_list=StbOpenIdList(
                                stb_open_id=[StbOpenId(id=1)]
                            ),
                        ),
                        StbWall(
                            id=3,
                            id_section=1,
                            kind_layout="ON_GIRDER",
                            stb_open_id_list=StbOpenIdList(
                                stb_open_id=[StbOpenId(id=1)]
                            ),
                        ),
                    ]
                ),
                stb_opens=StbOpens(
                    stb_open=[
                        StbOpen(
                            id=1,
                            guid=open_guid,
                            position_x=100.0,
                            position_y=200.0,
                            length_x=300.0,
                            length_y=400.0,
                        )
                    ]
                ),
            )
        ),
    )

    upgraded: stb_v2_1_0.StBridge = upgrade_to(
        stb, V2_1_0, reporter=CollectingReporter()
    )

    arrangements: stb_v2_1_0.StbOpenArrangements = (
        upgraded.stb_model.stb_members.stb_open_arrangements
    )
    arrs: list[stb_v2_1_0.StbOpenArrangement] = arrangements.stb_open_arrangement
    assert sorted(placement.id_member for placement in arrs) == [1, 2, 3]
    # 壁ごとに別インスタンス・別IDでなければ、後から設定した部材で上書きされる
    assert len({id(placement) for placement in arrs}) == 3
    assert len({placement.id for placement in arrs}) == 3
    guids = [placement.guid_or_none for placement in arrs]
    assert guids[0] == open_guid
    if open_guid is None:
        assert guids == [None, None, None]
    else:
        assert all(guid is not None for guid in guids)
        assert len(set(guids)) == 3
        # guidが決定的に生成されることの確認
        upgraded_again = upgrade_to(stb, V2_1_0, reporter=CollectingReporter())
        arrangements_again = upgraded_again.stb_model.stb_members.stb_open_arrangements
        arrs_again = arrangements_again.stb_open_arrangement
        assert [placement.guid_or_none for placement in arrs_again] == guids
    # 形状は同じなので、断面は3枚で共有する
    assert len({placement.id_section for placement in arrs}) == 1


def test_upgrade_open() -> None:
    """開口は配置と断面へ分かれる"""
    stb: StBridge = StBridge(
        version=VERSION,
        stb_common=StbCommon(
            project_name="upgrade test", app_name="stbkit", app_version="0.0.0"
        ),
        stb_model=StbModel(
            stb_members=StbMembers(
                stb_walls=StbWalls(
                    stb_wall=[
                        StbWall(
                            id=1,
                            id_section=1,
                            kind_layout="ON_GIRDER",
                            stb_open_id_list=StbOpenIdList(
                                stb_open_id=[StbOpenId(id=1)]
                            ),
                        )
                    ]
                ),
                stb_opens=StbOpens(
                    stb_open=[
                        StbOpen(
                            id=1,
                            position_x=100.0,
                            position_y=200.0,
                            length_x=300.0,
                            length_y=400.0,
                        )
                    ]
                ),
            )
        ),
    )
    reporter: CollectingReporter = CollectingReporter()

    upgraded: stb_v2_1_0.StBridge = upgrade_to(stb, V2_1_0, reporter=reporter)

    # 配置には部材と位置が移る
    arrangements: stb_v2_1_0.StbOpenArrangements = (
        upgraded.stb_model.stb_members.stb_open_arrangements
    )
    arr: stb_v2_1_0.StbOpenArrangement = arrangements.stb_open_arrangement[0]
    assert arr.kind_member is stb_v2_1_0.StbOpenArrangementKindMember.WALL
    assert arr.id_member == 1
    assert (arr.position_x, arr.position_y) == (100.0, 200.0)

    # 寸法は断面へ移る
    sections: list[stb_v2_1_0.StbSecOpenRc] = (
        upgraded.stb_model.stb_sections.stb_sec_open_rc
    )
    assert len(sections) == 1
    assert sections[0].id == arr.id_section
    assert (sections[0].length_x, sections[0].length_y) == (300.0, 400.0)

    # 開口は変換できたのでエラーなし
    warnings: list[str] = [
        item.message
        for item in reporter.report
        if item.severity == Severity.WARNING.value
    ]
    assert not [
        message for message in warnings if "変換後のバージョンに属性" in message
    ]


@pytest.mark.parametrize(
    ("level", "expected_offset", "beam_case"),
    [
        pytest.param(None, -150.0, "straight", id="default"),
        pytest.param(-100.0, -100.0, "straight", id="specified"),
        pytest.param(0.0, None, "straight", id="zero"),
        pytest.param(None, -150.0, "rc_haunch_default", id="rc_haunch_default"),
        pytest.param(None, -150.0, "s_haunch_default", id="s_haunch_default"),
        pytest.param(-150.0, -150.0, "rc_haunch_specified", id="rc_haunch_specified"),
        pytest.param(-150.0, -150.0, "s_haunch_specified", id="s_haunch_specified"),
    ],
)
def test_upgrade_src_beam_steel_level(
    level: float | None,
    expected_offset: float | None,
    beam_case: Literal[
        "straight",
        "rc_haunch_default",
        "rc_haunch_specified",
        "s_haunch_default",
        "s_haunch_specified",
    ],
) -> None:
    v202: StBridge = v2_0_2_minimum()
    v202.stb_common.strength_concrete = "FC30"
    model = v202.stb_model
    node1: StbNode = StbNode(id=1, x=0.0, y=0.0, z=0.0, kind=StbNodeKind.OTHER)
    node2: StbNode = StbNode(id=2, x=5000.0, y=0.0, z=0.0, kind=StbNodeKind.OTHER)
    model.ensure.stb_nodes().stb_node.extend([node1, node2])

    sections = model.ensure.stb_sections()
    steel_figure_v202: StbSecSteelFigureBeamSrc = StbSecSteelFigureBeamSrc(
        level=level,
        stb_sec_steel_beam_src_straight=StbSecSteelBeamSrcStraight(
            shape="BH-700x300x12x16", strength_main="SN490B"
        ),
    )
    figure_beam_src: StbSecFigureBeamSrc = StbSecFigureBeamSrc(
        stb_sec_beam_src_straight=StbSecBeamSrcStraight(width=600.0, depth=1000.0)
    )
    sec: StbSecBeamSrc = StbSecBeamSrc(
        id=1,
        name="G1",
        stb_sec_figure_beam_src=figure_beam_src,
        stb_sec_steel_figure_beam_src=steel_figure_v202,
    )
    sections.stb_sec_beam_src.append(sec)
    build_h: StbSecBuildH = StbSecBuildH(
        name="BH-700x300x12x16", a=700.0, b=300.0, t1=12.0, t2=16.0
    )
    build_h_2: StbSecBuildH = StbSecBuildH(
        name="BH-800x300x12x16", a=800.0, b=300.0, t1=12.0, t2=16.0
    )
    sections.ensure.stb_sec_steel().stb_sec_build_h.append(build_h)
    sections.ensure.stb_sec_steel().stb_sec_build_h.append(build_h_2)

    girder: StbGirder = StbGirder(
        id=1,
        name="G1",
        id_node_start=1,
        id_node_end=2,
        id_section=1,
        is_foundation=False,
        kind_structure=StbGirderKindStructure.SRC,
    )
    v202.stb_model.ensure.stb_members().ensure.stb_girders().stb_girder.append(girder)
    reporter: CollectingReporter = CollectingReporter()

    match beam_case:
        case "rc_haunch_default" | "rc_haunch_specified":
            figure_beam_src.stb_sec_beam_src_straight_or_none = None
            figure_beam_src.stb_sec_beam_src_haunch.extend(
                [
                    StbSecBeamSrcHaunch(
                        pos=StbSecBeamSrcHaunchPos.START, width=600.0, depth=1600.0
                    ),
                    StbSecBeamSrcHaunch(
                        pos=StbSecBeamSrcHaunchPos.CENTER, width=600.0, depth=1000.0
                    ),
                    StbSecBeamSrcHaunch(
                        pos=StbSecBeamSrcHaunchPos.END, width=600.0, depth=1400.0
                    ),
                ]
            )
            girder.haunch_start = 1500.0
            girder.haunch_end = 1000.0
        case "s_haunch_default" | "s_haunch_specified":
            steel_figure_v202.stb_sec_steel_beam_src_straight_or_none = None
            steel_figure_v202.stb_sec_steel_beam_src_haunch.extend(
                [
                    StbSecSteelBeamSrcHaunch(
                        pos=StbSecSteelBeamSrcHaunchPos.START,
                        shape="BH-800x300x12x16",
                        strength_main="SN490B",
                    ),
                    StbSecSteelBeamSrcHaunch(
                        pos=StbSecSteelBeamSrcHaunchPos.CENTER,
                        shape="BH-700x300x12x16",
                        strength_main="SN490B",
                    ),
                    StbSecSteelBeamSrcHaunch(
                        pos=StbSecSteelBeamSrcHaunchPos.END,
                        shape="BH-800x300x12x16",
                        strength_main="SN490B",
                    ),
                ]
            )
            girder.haunch_start = 1500.0
            girder.haunch_end = 1000.0
        case "straight":
            pass

    assert validate_schema(v202, reporter=reporter), reporter.report.to_text()
    upgraded: stb_v2_1_0.StBridge = upgrade_to(v202, V2_1_0, reporter=reporter)
    assert reporter.is_valid(), reporter.report.to_text()
    sec_beam_srcs_210 = upgraded.stb_model.stb_sections.stb_sec_beam_src
    assert len(sec_beam_srcs_210) == 1
    sec_210 = sec_beam_srcs_210[0]
    assert sec_210.id == 1
    sec_steel_beam_src_shapes = (
        sec_210.stb_sec_steel_figure_beam_src.stb_sec_steel_beam_src_shape
    )
    match beam_case:
        case "straight" | "rc_haunch_specified":
            assert len(sec_steel_beam_src_shapes) == 1
            assert sec_steel_beam_src_shapes[0].order == 1
            straight_v210 = sec_steel_beam_src_shapes[0].stb_sec_steel_beam_straight
            assert straight_v210.horizontal_offset_or_none is None
            assert straight_v210.shape == "BH-700x300x12x16"
            assert straight_v210.strength_main == "SN490B"
            assert straight_v210.vertical_offset_or_none == expected_offset
        case "rc_haunch_default":
            assert len(sec_steel_beam_src_shapes) == 3
            assert sec_steel_beam_src_shapes[0].order == 1
            taper_start_v210 = sec_steel_beam_src_shapes[0].stb_sec_steel_beam_taper
            assert taper_start_v210.start_horizontal_offset_or_none is None
            assert taper_start_v210.end_horizontal_offset_or_none is None
            assert taper_start_v210.start_shape == "BH-700x300x12x16"
            assert taper_start_v210.end_shape == "BH-700x300x12x16"
            assert taper_start_v210.strength_main == "SN490B"
            assert taper_start_v210.start_vertical_offset == -450.0
            assert taper_start_v210.end_vertical_offset == -150.0
            straight_center_v210 = sec_steel_beam_src_shapes[
                1
            ].stb_sec_steel_beam_straight
            assert straight_center_v210.horizontal_offset_or_none is None
            assert straight_center_v210.shape == "BH-700x300x12x16"
            assert straight_center_v210.strength_main == "SN490B"
            assert straight_center_v210.vertical_offset == expected_offset
            taper_end_v210 = sec_steel_beam_src_shapes[2].stb_sec_steel_beam_taper
            assert taper_end_v210.start_horizontal_offset_or_none is None
            assert taper_end_v210.end_horizontal_offset_or_none is None
            assert taper_end_v210.start_shape == "BH-700x300x12x16"
            assert taper_end_v210.end_shape == "BH-700x300x12x16"
            assert taper_end_v210.strength_main == "SN490B"
            assert taper_end_v210.start_vertical_offset == -150.0
            assert taper_end_v210.end_vertical_offset == -350.0
        case "s_haunch_default" | "s_haunch_specified":
            assert len(sec_steel_beam_src_shapes) == 3
            assert sec_steel_beam_src_shapes[0].order == 1
            taper_start_v210 = sec_steel_beam_src_shapes[0].stb_sec_steel_beam_taper
            assert taper_start_v210.start_horizontal_offset_or_none is None
            assert taper_start_v210.end_horizontal_offset_or_none is None
            assert taper_start_v210.start_shape == "BH-800x300x12x16"
            assert taper_start_v210.end_shape == "BH-700x300x12x16"
            assert taper_start_v210.strength_main == "SN490B"
            if beam_case == "s_haunch_default":
                assert taper_start_v210.start_vertical_offset == -100.0
                assert taper_start_v210.end_vertical_offset == -150.0
            elif beam_case == "s_haunch_specified":
                assert taper_start_v210.start_vertical_offset == -150.0
                assert taper_start_v210.end_vertical_offset == -150.0
            else:
                raise ValueError(f"Unknown beam_case: {beam_case}")
            straight_center_v210 = sec_steel_beam_src_shapes[
                1
            ].stb_sec_steel_beam_straight
            assert straight_center_v210.horizontal_offset_or_none is None
            assert straight_center_v210.shape == "BH-700x300x12x16"
            assert straight_center_v210.strength_main == "SN490B"
            assert straight_center_v210.vertical_offset == expected_offset
            taper_end_v210 = sec_steel_beam_src_shapes[2].stb_sec_steel_beam_taper
            assert taper_end_v210.start_horizontal_offset_or_none is None
            assert taper_end_v210.end_horizontal_offset_or_none is None
            assert taper_end_v210.start_shape == "BH-700x300x12x16"
            assert taper_end_v210.end_shape == "BH-800x300x12x16"
            assert taper_end_v210.strength_main == "SN490B"
            if beam_case == "s_haunch_default":
                assert taper_end_v210.start_vertical_offset == -150.0
                assert taper_end_v210.end_vertical_offset == -100.0
            elif beam_case == "s_haunch_specified":
                assert taper_end_v210.start_vertical_offset == -150.0
                assert taper_end_v210.end_vertical_offset == -150.0
            else:
                raise ValueError(f"Unknown beam_case: {beam_case}")
