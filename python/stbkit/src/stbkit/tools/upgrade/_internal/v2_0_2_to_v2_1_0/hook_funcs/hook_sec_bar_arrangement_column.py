# Copyright 2025-2026 TAISEI CORPORATION
# SPDX-License-Identifier: MPL-2.0
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

from stbkit.core.data_model import stb_v2_0_2, stb_v2_1_0
from stbkit.core.data_model.common import StBridgeElement
from stbkit.core.stb_reporting import Code, Phase, Reporter


def _convert_rect_same(
    before: stb_v2_0_2.StbSecBarColumnRcRectSame
    | stb_v2_0_2.StbSecBarColumnSrcRectSame,
    parent: stb_v2_0_2.StbSecBarArrangementColumnRc
    | stb_v2_0_2.StbSecBarArrangementColumnSrc,
    *,
    reporter: Reporter,
) -> stb_v2_1_0.StbSecBarColumnRectSame:
    """TODO:副主筋、2段筋の対応（Complexが必要かもしれない）"""
    simple: stb_v2_1_0.StbSecBarColumnRectSameSimple = (
        stb_v2_1_0.StbSecBarColumnRectSameSimple()
    )
    result: stb_v2_1_0.StbSecBarColumnRectSame = stb_v2_1_0.StbSecBarColumnRectSame(
        stb_sec_bar_column_rect_same_simple=simple
    )

    simple.depth_cover_start_x_or_none = parent.depth_cover_start_x_or_none
    simple.depth_cover_end_x_or_none = parent.depth_cover_end_x_or_none
    simple.depth_cover_start_y_or_none = parent.depth_cover_start_y_or_none
    simple.depth_cover_end_y_or_none = parent.depth_cover_end_y_or_none
    simple.interval_or_none = parent.interval_or_none
    if parent.is_spiral_or_none and parent.is_spiral:
        simple.hoop_type = stb_v2_1_0.StbSecBarColumnRectSameSimpleHoopType.SPIRAL
    simple.center_start_x_or_none = parent.center_start_x_or_none
    simple.center_end_x_or_none = parent.center_end_x_or_none
    simple.center_start_y_or_none = parent.center_start_y_or_none
    simple.center_end_y_or_none = parent.center_end_y_or_none
    simple.center_interval_or_none = parent.center_interval_or_none
    if (
        parent.kind_corner_or_none is not None
        and parent.kind_corner_or_none
        != stb_v2_0_2.StbSecBarArrangementColumnRcKindCorner.NONE
    ):
        reporter.warning(
            "寄せ筋のupgradeは未対応です。",
            phase=Phase.UPGRADE,
            code=Code.SPECIFICATION_MISMATCH,
            stb_element=parent,
            attr_name="kind_corner",
        )

    simple.d_main_or_none = before.d_main_or_none
    simple.d_sub_or_none = before.d_2nd_main_or_none
    simple.d_axial_or_none = before.d_axial_or_none
    simple.d_hoop_or_none = before.d_band_or_none
    result.d_bar_spacing_or_none = before.d_bar_spacing_or_none
    simple.strength_main_or_none = before.strength_main_or_none
    simple.strength_sub_or_none = before.strength_2nd_main_or_none
    simple.strength_axial_or_none = before.strength_axial_or_none
    simple.strength_hoop_or_none = before.strength_band_or_none
    result.strength_bar_spacing_or_none = before.strength_bar_spacing_or_none
    simple.n_x_or_none = before.n_main_x_1st_or_none
    simple.n_y_or_none = before.n_main_y_1st_or_none
    simple.n_axial_or_none = before.n_axial_or_none
    simple.pitch_hoop_or_none = before.pitch_band_or_none
    simple.n_hoop_x_or_none = before.n_band_direction_x_or_none
    simple.n_hoop_y_or_none = before.n_band_direction_y_or_none
    result.pitch_bar_spacing_or_none = before.pitch_bar_spacing_or_none
    if (
        before.n_main_x_2nd_or_none is not None
        or before.n_main_y_2nd_or_none is not None
        or before.n_2nd_main_x_1st_or_none is not None
        or before.n_2nd_main_x_2nd_or_none is not None
        or before.n_2nd_main_y_1st_or_none is not None
        or before.n_2nd_main_y_2nd_or_none is not None
    ):
        reporter.warning(
            "副主筋、2段筋のupgradeは未対応です。",
            phase=Phase.UPGRADE,
            code=Code.SPECIFICATION_MISMATCH,
            stb_element=before,
        )
    else:
        n_main_total: int = before.n_main_total_or_none or 0
        n_x: int = before.n_main_x_1st_or_none or 0
        n_y: int = before.n_main_y_1st_or_none or 0
        if n_main_total != n_x * 2 + n_y * 2 - 4:
            reporter.warning(
                "主筋の本数が一致しません。"
                f"x方向本数{n_x}, y方向本数{n_y}, 合計本数{n_main_total}",
                phase=Phase.UPGRADE,
                code=Code.REPAIR_LOG,
                stb_element=before,
            )
    if (
        before.n_bar_spacing_x_or_none is not None
        or before.n_bar_spacing_y_or_none is not None
    ):
        reporter.warning(
            "幅止め筋本数のupgradeは未対応です。",
            phase=Phase.UPGRADE,
            code=Code.SPECIFICATION_MISMATCH,
            stb_element=before,
        )
    return result


def _convert_circle_same(
    before: stb_v2_0_2.StbSecBarColumnRcCircleSame
    | stb_v2_0_2.StbSecBarColumnSrcCircleSame,
    parent: stb_v2_0_2.StbSecBarArrangementColumnRc
    | stb_v2_0_2.StbSecBarArrangementColumnSrc,
    *,
    reporter: Reporter,
) -> stb_v2_1_0.StbSecBarColumnCircleSame:
    simple: stb_v2_1_0.StbSecBarColumnCircleSameSimple = (
        stb_v2_1_0.StbSecBarColumnCircleSameSimple()
    )
    result: stb_v2_1_0.StbSecBarColumnCircleSame = stb_v2_1_0.StbSecBarColumnCircleSame(
        stb_sec_bar_column_circle_same_simple=simple
    )

    def error_circle_message(value: object, attr_name: str) -> None:
        if value is not None:
            reporter.warning(
                f"{attr_name}の値が円形配筋に設定されています",
                code=Code.SCHEMA_ERROR,
                phase=Phase.UPGRADE,
                stb_element=parent,
                attr_name=attr_name,
            )

    simple.depth_cover_or_none = parent.depth_cover_start_x_or_none
    error_circle_message(parent.depth_cover_end_x_or_none, "depth_cover_end_x")
    error_circle_message(parent.depth_cover_start_y_or_none, "depth_cover_start_y")
    error_circle_message(parent.depth_cover_end_y_or_none, "depth_cover_end_y")
    error_circle_message(parent.interval_or_none, "interval")
    if parent.is_spiral_or_none and parent.is_spiral:
        simple.hoop_type = stb_v2_1_0.StbSecBarColumnCircleSameSimpleHoopType.SPIRAL
    simple.center_or_none = parent.center_start_x_or_none
    error_circle_message(parent.center_end_x_or_none, "center_end_x")
    error_circle_message(parent.center_start_y_or_none, "center_start_y")
    error_circle_message(parent.center_end_y_or_none, "center_end_y")
    error_circle_message(parent.center_interval_or_none, "center_interval")

    if (
        parent.kind_corner_or_none is not None
        and parent.kind_corner_or_none
        != stb_v2_0_2.StbSecBarArrangementColumnRcKindCorner.NONE
    ):
        reporter.warning(
            "寄せ筋のupgradeは未対応です。",
            phase=Phase.UPGRADE,
            code=Code.SPECIFICATION_MISMATCH,
            stb_element=parent,
            attr_name="kind_corner",
        )

    simple.d_main_or_none = before.d_main_or_none
    simple.d_axial_or_none = before.d_axial_or_none
    simple.d_hoop_or_none = before.d_band_or_none
    result.d_bar_spacing_or_none = before.d_bar_spacing_or_none
    simple.strength_main_or_none = before.strength_main_or_none
    simple.strength_axial_or_none = before.strength_axial_or_none
    simple.strength_hoop_or_none = before.strength_band_or_none
    result.strength_bar_spacing_or_none = before.strength_bar_spacing_or_none
    simple.n_main_or_none = before.n_main_or_none
    simple.n_axial_or_none = before.n_axial_or_none
    simple.n_hoop_x_or_none = before.n_band_or_none
    simple.n_hoop_y_or_none = before.n_band_or_none
    simple.pitch_hoop_or_none = before.pitch_band_or_none
    result.pitch_bar_spacing_or_none = before.pitch_bar_spacing_or_none
    if (
        before.n_bar_spacing_x_or_none is not None
        or before.n_bar_spacing_y_or_none is not None
    ):
        reporter.warning(
            "幅止め筋本数のupgradeは未対応です。",
            phase=Phase.UPGRADE,
            code=Code.SPECIFICATION_MISMATCH,
            stb_element=before,
        )

    return result


def hook_sec_bar_arrangement_column_rc(
    before: StBridgeElement, after: StBridgeElement, *, reporter: Reporter
) -> None:
    """柱配筋のupgrade

    TODO:stb_sec_bar_column_rc_rect_same, stb_sec_bar_column_rc_circle_same以外の対応
    """
    if not isinstance(
        before, stb_v2_0_2.StbSecBarArrangementColumnRc
    ) or not isinstance(after, stb_v2_1_0.StbSecBarArrangementColumnRc):
        return
    if before.stb_sec_bar_column_rc_rect_same_or_none is not None:
        after.stb_sec_bar_column_rect_same_or_none = _convert_rect_same(
            before.stb_sec_bar_column_rc_rect_same, parent=before, reporter=reporter
        )
    if before.stb_sec_bar_column_rc_circle_same_or_none is not None:
        after.stb_sec_bar_column_circle_same_or_none = _convert_circle_same(
            before.stb_sec_bar_column_rc_circle_same, parent=before, reporter=reporter
        )


def hook_sec_bar_arrangement_column_src(
    before: StBridgeElement, after: StBridgeElement, *, reporter: Reporter
) -> None:
    """柱配筋のupgrade

    TODO:stb_sec_bar_column_rc_rect_same, stb_sec_bar_column_rc_circle_same以外の対応
    """
    if not isinstance(
        before, stb_v2_0_2.StbSecBarArrangementColumnSrc
    ) or not isinstance(after, stb_v2_1_0.StbSecBarArrangementColumnSrc):
        return
    if before.stb_sec_bar_column_src_rect_same_or_none is not None:
        after.stb_sec_bar_column_rect_same_or_none = _convert_rect_same(
            before.stb_sec_bar_column_src_rect_same, parent=before, reporter=reporter
        )
    if before.stb_sec_bar_column_src_circle_same_or_none is not None:
        after.stb_sec_bar_column_circle_same_or_none = _convert_circle_same(
            before.stb_sec_bar_column_src_circle_same, parent=before, reporter=reporter
        )
