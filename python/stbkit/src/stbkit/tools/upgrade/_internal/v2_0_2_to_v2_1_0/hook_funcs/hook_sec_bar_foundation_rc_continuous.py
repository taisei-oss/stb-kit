# Copyright 2025-2026 TAISEI CORPORATION
# SPDX-License-Identifier: MPL-2.0
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

from stbkit.core.data_model import stb_v2_0_2, stb_v2_1_0
from stbkit.core.data_model.common import StBridgeElement
from stbkit.core.stb_exceptions import DeveloperError
from stbkit.core.stb_reporting import Reporter


def hook_sec_bar_foundation_rc_continuous(
    before: StBridgeElement, after: StBridgeElement, *, reporter: Reporter
) -> None:
    if not isinstance(
        before, stb_v2_0_2.StbSecBarFoundationRcContinuous
    ) or not isinstance(after, stb_v2_1_0.StbSecBarFoundationRcContinuous):
        return
    # v2.0.2は元端、先端の区別がない
    # 仕様書v2.1.0の補足図により、先端穂配筋が通しで入るため、
    # v2.0.2の配筋は先端配筋に含める。
    match before.pos_or_none:
        case None:
            after.pos_or_none = None
        case stb_v2_0_2.StbSecBarFoundationRcContinuousPos.MAIN_TOP:
            after.pos_or_none = (
                stb_v2_1_0.StbSecBarFoundationRcContinuousPos.MAIN_TIP_TOP
            )
        case stb_v2_0_2.StbSecBarFoundationRcContinuousPos.MAIN_BOTTOM:
            after.pos_or_none = (
                stb_v2_1_0.StbSecBarFoundationRcContinuousPos.MAIN_TIP_BOTTOM
            )
        case stb_v2_0_2.StbSecBarFoundationRcContinuousPos.TRANSVERSE_TOP:
            after.pos_or_none = (
                stb_v2_1_0.StbSecBarFoundationRcContinuousPos.TRANSVERSE_TOP
            )
        case stb_v2_0_2.StbSecBarFoundationRcContinuousPos.TRANSVERSE_BOTTOM:
            after.pos_or_none = (
                stb_v2_1_0.StbSecBarFoundationRcContinuousPos.TRANSVERSE_BOTTOM
            )
        case stb_v2_0_2.StbSecBarFoundationRcContinuousPos.HORIZONTAL:
            after.pos_or_none = stb_v2_1_0.StbSecBarFoundationRcContinuousPos.HORIZONTAL
        case _:
            raise DeveloperError("到達しないコードです")
