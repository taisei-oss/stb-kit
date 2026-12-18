# Copyright 2025-2026 TAISEI CORPORATION
# SPDX-License-Identifier: MPL-2.0
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

from stbkit.core.data_model import stb_v2_0_2, stb_v2_1_0
from stbkit.core.data_model._internal.type_validation import validate_length
from stbkit.core.data_model.common import StBridgeElement
from stbkit.core.repository import RepositoryV2_0_2
from stbkit.core.stb_exceptions import NoneAccessError, ZeroLengthMemberError
from stbkit.core.stb_reporting import Code, Phase, Reporter

from ....._internal.utils import girder_utils
from ...common import checked_value


def _switch_distances(
    v202_member: stb_v2_0_2.StbGirder | stb_v2_0_2.StbBeam,
    v202: stb_v2_0_2.StBridge,
    repo_v202: RepositoryV2_0_2,
) -> tuple[list[float], list[float]]:
    """SとRCの断面切換位置

    Returns:
        (Sの切換位置, RCの切換位置)
    """
    v202_sec: StBridgeElement = repo_v202.deref(v202_member).id_section
    has_steel_haunch: bool = False
    has_steel_joint: bool = False
    has_concrete_haunch: bool = False
    match v202_sec:
        case stb_v2_0_2.StbSecBeamRc():
            has_concrete_haunch = bool(
                v202_sec.stb_sec_figure_beam_rc.stb_sec_beam_rc_haunch
            )
        case stb_v2_0_2.StbSecBeamS():
            figure_s = v202_sec.stb_sec_steel_figure_beam_s
            has_steel_haunch = bool(
                figure_s.stb_sec_steel_beam_s_haunch
                or figure_s.stb_sec_steel_beam_s_five_types
            )

            has_steel_joint = bool(
                figure_s.stb_sec_steel_beam_s_joint
                or figure_s.stb_sec_steel_beam_s_five_types
            )
        case stb_v2_0_2.StbSecBeamSrc():
            figure_s_src = v202_sec.stb_sec_steel_figure_beam_src_or_none
            if figure_s_src is not None:
                has_steel_haunch = bool(
                    figure_s_src.stb_sec_steel_beam_src_haunch
                    or figure_s_src.stb_sec_steel_beam_src_five_types
                )
                has_steel_joint = bool(
                    figure_s_src.stb_sec_steel_beam_src_joint
                    or figure_s_src.stb_sec_steel_beam_src_five_types
                )
            has_concrete_haunch = bool(
                v202_sec.stb_sec_figure_beam_src.stb_sec_beam_src_haunch
            )
    distances_s: list[float] = []
    distances_rc: list[float] = []
    if not (
        (has_steel_haunch or has_concrete_haunch)
        and (
            v202_member.haunch_start_or_none is not None
            or v202_member.haunch_end_or_none is not None
        )
        or has_steel_joint
        and (
            v202_member.joint_start_or_none is not None
            or v202_member.joint_end_or_none is not None
        )
    ):
        return distances_s, distances_rc
    girder_length_value = girder_utils.girder_length(v202_member, v202)
    length_with_offset: float = girder_length_value.length_with_offset
    offset_start_length: float | None = girder_length_value.offset_start_length
    offset_end_length: float | None = girder_length_value.offset_end_length
    if offset_start_length is None or offset_end_length is None:
        raise ZeroLengthMemberError("梁の基準点間距離が0です")
    if has_steel_haunch or has_concrete_haunch:
        haunch_distances: list[float] = []
        if v202_member.haunch_start_or_none is not None:
            haunch_distances.append(v202_member.haunch_start)
        if v202_member.haunch_end_or_none is not None:
            haunch_distances.append(length_with_offset - v202_member.haunch_end)
        if has_steel_haunch:
            distances_s.extend(haunch_distances)
        if has_concrete_haunch:
            distances_rc.extend(haunch_distances)
    if has_steel_joint:
        if v202_member.joint_start_or_none is not None:
            distances_s.append(v202_member.joint_start - offset_start_length)
        if v202_member.joint_end_or_none is not None:
            distances_s.append(
                length_with_offset - offset_end_length - v202_member.joint_end
            )
    distances_s.sort()
    distances_rc.sort()
    return distances_s, distances_rc


def post_girder(
    v202: stb_v2_0_2.StBridge,
    v210: stb_v2_1_0.StBridge,
    repo_v202: RepositoryV2_0_2,
    reporter: Reporter,
) -> None:
    try:
        v202_girders: list[stb_v2_0_2.StbGirder] = (
            v202.stb_model.stb_members.stb_girders.stb_girder
        )
    except NoneAccessError:
        return
    v210_girders: list[stb_v2_1_0.StbGirder] = (
        v210.stb_model.stb_members.stb_girders.stb_girder
    )
    for v202_girder, v210_girder in zip(v202_girders, v210_girders, strict=False):
        try:
            distances_s, distances_rc = _switch_distances(v202_girder, v202, repo_v202)
        except ZeroLengthMemberError as e:
            reporter.error(
                message=f"{e}。断面切替位置を作成しませんでした",
                code=Code.CONVERT_LOG,
                phase=Phase.UPGRADE,
                stb_element=v210_girder,
            )
            continue
        if distances_s and _check_distances(
            distances_s, "StbGirderSteelSwitch", v210_girder, reporter
        ):
            v210_girder.stb_girder_steel_switch = [
                stb_v2_1_0.StbGirderSteelSwitch(order=index + 1, distance=distance)
                for index, distance in enumerate(distances_s)
            ]
        if distances_rc and _check_distances(
            distances_rc, "StbGirderConcreteSwitch", v210_girder, reporter
        ):
            v210_girder.stb_girder_concrete_switch = [
                stb_v2_1_0.StbGirderConcreteSwitch(order=index + 1, distance=distance)
                for index, distance in enumerate(distances_rc)
            ]


def post_beam(
    v202: stb_v2_0_2.StBridge,
    v210: stb_v2_1_0.StBridge,
    repo_v202: RepositoryV2_0_2,
    reporter: Reporter,
) -> None:
    try:
        v202_beams: list[stb_v2_0_2.StbBeam] = (
            v202.stb_model.stb_members.stb_beams.stb_beam
        )
    except NoneAccessError:
        return
    v210_beams: list[stb_v2_1_0.StbBeam] = v210.stb_model.stb_members.stb_beams.stb_beam
    for v202_beam, v210_beam in zip(v202_beams, v210_beams, strict=False):
        try:
            distances_s, distances_rc = _switch_distances(v202_beam, v202, repo_v202)
        except ZeroLengthMemberError as e:
            reporter.error(
                message=f"{e}。断面切替位置を作成しませんでした",
                code=Code.CONVERT_LOG,
                phase=Phase.UPGRADE,
                stb_element=v210_beam,
            )
            continue
        if distances_s and _check_distances(
            distances_s, "StbBeamSteelSwitch", v210_beam, reporter
        ):
            v210_beam.stb_beam_steel_switch = [
                stb_v2_1_0.StbBeamSteelSwitch(order=index + 1, distance=distance)
                for index, distance in enumerate(distances_s)
            ]
        if distances_rc and _check_distances(
            distances_rc, "StbBeamConcreteSwitch", v210_beam, reporter
        ):
            v210_beam.stb_beam_concrete_switch = [
                stb_v2_1_0.StbBeamConcreteSwitch(order=index + 1, distance=distance)
                for index, distance in enumerate(distances_rc)
            ]


def _check_distances(
    distances: list[float],
    switch_name: str,
    v210_beam: stb_v2_1_0.StbGirder | stb_v2_1_0.StbBeam,
    reporter: Reporter,
) -> bool:
    is_valid: bool = True
    for distance in distances:
        checked: float | None = checked_value(
            distance,
            validate_length,
            description=f"変換後の{switch_name}のdistance",
            action=f"この梁の{switch_name}を作成しませんでした",
            calculated=True,
            stb_element=v210_beam,
            reporter=reporter,
        )
        if checked is None:
            is_valid = False
    return is_valid
