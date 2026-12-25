# Copyright 2025-2026 TAISEI CORPORATION
# SPDX-License-Identifier: MPL-2.0
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

from stbkit.core.data_model import stb_v2_0_2, stb_v2_1_0
from stbkit.core.data_model.common import StBridgeElement
from stbkit.core.stb_reporting import Code, Phase, Reporter

_MainPos = stb_v2_1_0.StbSecBarBeamSimpleMainPos


def _warning_unsupported(before: StBridgeElement, reporter: Reporter) -> None:
    reporter.warning(
        f"{before._xml_name()}のupgradeは未対応のため、配筋情報は引き継がれません。",
        phase=Phase.UPGRADE,
        code=Code.NOT_IMPLEMENTED,
        stb_element=before,
    )


def _convert_same(
    before: stb_v2_0_2.StbSecBarBeamRcSame | stb_v2_0_2.StbSecBarBeamSrcSame,
    parent: stb_v2_0_2.StbSecBarArrangementBeamRc
    | stb_v2_0_2.StbSecBarArrangementBeamSrc,
    reporter: Reporter,
) -> stb_v2_1_0.StbSecBarBeamSimple:
    simple: stb_v2_1_0.StbSecBarBeamSimple = stb_v2_1_0.StbSecBarBeamSimple()
    simple.depth_cover_left_or_none = parent.depth_cover_left_or_none
    simple.depth_cover_right_or_none = parent.depth_cover_right_or_none
    simple.depth_cover_top_or_none = parent.depth_cover_top_or_none
    simple.depth_cover_bottom_or_none = parent.depth_cover_bottom_or_none
    simple.center_top_or_none = parent.center_top_or_none
    simple.center_bottom_or_none = parent.center_bottom_or_none
    if parent.center_side_or_none is not None:
        # v2.1.0のxsdに数値がない。v2.1.1にはあるので、
        # 拡張などで退避して移行を今後検討
        reporter.warning(
            "center_sideのupgradeは未対応です。",
            phase=Phase.UPGRADE,
            code=Code.SPECIFICATION_MISMATCH,
            stb_element=parent,
            attr_name="center_side",
        )
    simple.center_interval_or_none = parent.center_interval_or_none
    if (
        parent.length_bar_start_or_none is not None
        or parent.length_bar_end_or_none is not None
    ):
        reporter.warning(
            "配筋切り替えのupgradeは未対応です。",
            phase=Phase.UPGRADE,
            code=Code.SPECIFICATION_MISMATCH,
            stb_element=parent,
        )
    main_bars = (
        (
            _MainPos.TOP,
            1,
            before.n_main_top_1st_or_none,
        ),
        (
            _MainPos.TOP,
            2,
            before.n_main_top_2nd_or_none,
        ),
        (
            _MainPos.TOP,
            3,
            before.n_main_top_3rd_or_none,
        ),
        (
            _MainPos.BOTTOM,
            1,
            before.n_main_bottom_1st_or_none,
        ),
        (
            _MainPos.BOTTOM,
            2,
            before.n_main_bottom_2nd_or_none,
        ),
        (
            _MainPos.BOTTOM,
            3,
            before.n_main_bottom_3rd_or_none,
        ),
    )
    for pos, step, n in main_bars:
        if not n:
            continue
        bar_main: stb_v2_1_0.StbSecBarBeamSimpleMain = (
            stb_v2_1_0.StbSecBarBeamSimpleMain(
                pos=pos,
                step=step,
                d=before.d_main_or_none,
                strength=before.strength_main_or_none,
                n=n,
                interval=parent.interval_or_none,
            )
        )
        simple.stb_sec_bar_beam_simple_main.append(bar_main)
    simple.d_stirrup_or_none = before.d_stirrup_or_none
    simple.d_web_or_none = before.d_web_or_none
    simple.strength_stirrup_or_none = before.strength_stirrup_or_none
    simple.strength_web_or_none = before.strength_web_or_none
    simple.n_stirrup_or_none = before.n_stirrup_or_none
    simple.pitch_stirrup_or_none = before.pitch_stirrup_or_none
    simple.n_web_or_none = before.n_web_or_none

    if (
        before.d_2nd_main_or_none is not None
        or before.strength_2nd_main_or_none is not None
        or before.n_2nd_main_top_1st_or_none is not None
        or before.n_2nd_main_top_2nd_or_none is not None
        or before.n_2nd_main_top_3rd_or_none is not None
        or before.n_2nd_main_bottom_1st_or_none is not None
        or before.n_2nd_main_bottom_2nd_or_none is not None
        or before.n_2nd_main_bottom_3rd_or_none is not None
    ):
        reporter.warning(
            "副主筋のupgradeは未対応です。",
            phase=Phase.UPGRADE,
            code=Code.SPECIFICATION_MISMATCH,
            stb_element=before,
        )

    return simple


def hook_sec_beam_rc(
    before: StBridgeElement, after: StBridgeElement, *, reporter: Reporter
) -> None:
    if not isinstance(before, stb_v2_0_2.StbSecBeamRc) or not isinstance(
        after, stb_v2_1_0.StbSecBeamRc
    ):
        return
    if before.stb_sec_bar_arrangement_beam_rc_or_none is None:
        return
    before_arrangement = before.stb_sec_bar_arrangement_beam_rc
    for three_types in before_arrangement.stb_sec_bar_beam_rc_three_types:
        _warning_unsupported(three_types, reporter)
    for start_end in before_arrangement.stb_sec_bar_beam_rc_start_end:
        _warning_unsupported(start_end, reporter)
    x_reinforced = before_arrangement.stb_sec_bar_beam_x_reinforced_or_none
    if x_reinforced is not None:
        _warning_unsupported(x_reinforced, reporter)
    before_same = before_arrangement.stb_sec_bar_beam_rc_same_or_none
    if before_same is not None:
        simple: stb_v2_1_0.StbSecBarBeamSimple = _convert_same(
            before_same,
            parent=before_arrangement,
            reporter=reporter,
        )
        after_arrangement: stb_v2_1_0.StbSecBarArrangementBeamRc = (
            stb_v2_1_0.StbSecBarArrangementBeamRc()
        )
        after_arrangement.order = 1
        after_arrangement.d_bar_spacing_or_none = before_same.d_bar_spacing_or_none
        after_arrangement.strength_bar_spacing_or_none = (
            before_same.strength_bar_spacing_or_none
        )
        after_arrangement.pitch_bar_spacing_or_none = (
            before_same.pitch_bar_spacing_or_none
        )
        if before_same.n_bar_spacing_or_none is not None:
            reporter.warning(
                "幅止め筋本数のupgradeは未対応です。",
                phase=Phase.UPGRADE,
                code=Code.SPECIFICATION_MISMATCH,
                stb_element=before_same,
                attr_name="n_bar_spacing",
            )
        after_arrangement.stb_sec_bar_beam_simple = simple
        after.stb_sec_bar_arrangement_beam_rc.append(after_arrangement)


def hook_sec_beam_src(
    before: StBridgeElement, after: StBridgeElement, *, reporter: Reporter
) -> None:
    if not isinstance(before, stb_v2_0_2.StbSecBeamSrc) or not isinstance(
        after, stb_v2_1_0.StbSecBeamSrc
    ):
        return
    if before.stb_sec_bar_arrangement_beam_src_or_none is None:
        return
    before_arrangement = before.stb_sec_bar_arrangement_beam_src
    for three_types in before_arrangement.stb_sec_bar_beam_src_three_types:
        _warning_unsupported(three_types, reporter)
    for start_end in before_arrangement.stb_sec_bar_beam_src_start_end:
        _warning_unsupported(start_end, reporter)
    before_same = before_arrangement.stb_sec_bar_beam_src_same_or_none
    if before_same is not None:
        simple: stb_v2_1_0.StbSecBarBeamSimple = _convert_same(
            before_same,
            parent=before_arrangement,
            reporter=reporter,
        )
        after_arrangement: stb_v2_1_0.StbSecBarArrangementBeamSrc = (
            stb_v2_1_0.StbSecBarArrangementBeamSrc()
        )
        after_arrangement.order = 1
        after_arrangement.d_bar_spacing_or_none = before_same.d_bar_spacing_or_none
        after_arrangement.strength_bar_spacing_or_none = (
            before_same.strength_bar_spacing_or_none
        )
        after_arrangement.pitch_bar_spacing_or_none = (
            before_same.pitch_bar_spacing_or_none
        )
        if before_same.n_bar_spacing_or_none is not None:
            reporter.warning(
                "幅止め筋本数のupgradeは未対応です。",
                phase=Phase.UPGRADE,
                code=Code.SPECIFICATION_MISMATCH,
                stb_element=before_same,
                attr_name="n_bar_spacing",
            )
        after_arrangement.stb_sec_bar_beam_simple = simple
        after.stb_sec_bar_arrangement_beam_src.append(after_arrangement)
