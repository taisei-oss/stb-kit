# Copyright 2025-2026 TAISEI CORPORATION
# SPDX-License-Identifier: MPL-2.0
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

from stbkit.core.data_model import stb_v2_0_2, stb_v2_1_0
from stbkit.core.data_model.common import StBridgeElement
from stbkit.core.stb_reporting import Code, Phase, Reporter

from ...common import convert_element

_BPos = stb_v2_0_2.StbSecBarSlabRc2WayPos
_APos = stb_v2_1_0.StbSecBarSlabRcConventional2WayPos


def convert_sec_bar_arrangement_slab_rc_conventional(
    before: stb_v2_0_2.StbSecBarArrangementSlabRc, *, reporter: Reporter
) -> stb_v2_1_0.StbSecBarArrangementSlabRcConventional:
    result: stb_v2_1_0.StbSecBarArrangementSlabRcConventional = (
        stb_v2_1_0.StbSecBarArrangementSlabRcConventional()
    )
    result.depth_cover_top_or_none = before.depth_cover_top_or_none
    result.depth_cover_bottom_or_none = before.depth_cover_bottom_or_none
    bar_types = (
        (
            before.stb_sec_bar_slab_rc_standard,
            result.stb_sec_bar_slab_rc_conventional_standard,
            stb_v2_1_0.StbSecBarSlabRcConventionalStandard,
        ),
        (
            before.stb_sec_bar_slab_rc_1_way1,
            result.stb_sec_bar_slab_rc_conventional1_way1,
            stb_v2_1_0.StbSecBarSlabRcConventional1Way1,
        ),
        (
            before.stb_sec_bar_slab_rc_1_way2,
            result.stb_sec_bar_slab_rc_conventional1_way2,
            stb_v2_1_0.StbSecBarSlabRcConventional1Way2,
        ),
        (
            before.stb_sec_bar_slab_rc_open,
            result.stb_sec_bar_slab_rc_open,
            stb_v2_1_0.StbSecBarSlabRcOpen,
        ),
    )
    for before_list, after_list, after_class in bar_types:
        for item_before in before_list:
            item_after: StBridgeElement | None = convert_element(
                item_before,
                module_to=stb_v2_1_0,
                class_name_table={
                    item_before._xml_class_name(): after_class._xml_class_name()
                },
                reporter=reporter,
            )
            if not isinstance(item_after, after_class):
                reporter.error(
                    "スラブ配筋の変換に失敗しました",
                    code=Code.DEVELOPER_ERROR,
                    phase=Phase.UPGRADE,
                    stb_element=item_before,
                )
            else:
                # after_listの型の中身の型を判定できないため、mypyを抑制する
                # _StBridgeElementListのappend時チェックがあるため、
                # 実行時は型の不一致は検出される
                after_list.append(item_after)  # type:ignore[arg-type]

    pos_mapping: dict[_BPos, tuple[_APos, _APos]] = {
        _BPos.SHORT_TOP: (_APos.SHORT_TOP_END, _APos.SHORT_TOP_CENTER),
        _BPos.SHORT_BOTTOM: (_APos.SHORT_BOTTOM_END, _APos.SHORT_BOTTOM_CENTER),
        _BPos.LONG_TOP: (_APos.LONG_TOP_END, _APos.LONG_TOP_CENTER),
        _BPos.LONG_BOTTOM: (_APos.LONG_BOTTOM_END, _APos.LONG_BOTTOM_CENTER),
    }
    for before_2way in before.stb_sec_bar_slab_rc_2_way:
        pos_before: _BPos | None = before_2way.pos_or_none
        if pos_before is None:
            reporter.warning(
                message="2-wayスラブ配筋の位置が指定されていないため変換できません",
                code=Code.SCHEMA_ERROR,
                phase=Phase.UPGRADE,
                stb_element=before_2way,
            )
            continue
        for pos_after in pos_mapping[pos_before]:
            after_2way: stb_v2_1_0.StbSecBarSlabRcConventional2Way = (
                stb_v2_1_0.StbSecBarSlabRcConventional2Way(
                    pos=pos_after,
                    strength=before_2way.strength_or_none,
                    d=before_2way.d_or_none,
                    pitch=before_2way.pitch_or_none,
                )
            )
            result.stb_sec_bar_slab_rc_conventional2_way.append(after_2way)
    return result
