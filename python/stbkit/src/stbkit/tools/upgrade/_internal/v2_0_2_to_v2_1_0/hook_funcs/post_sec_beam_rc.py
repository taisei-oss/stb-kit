# Copyright 2025-2026 TAISEI CORPORATION
# SPDX-License-Identifier: MPL-2.0
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

import contextlib
import copy
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Protocol

from stbkit.core._internal.transform.guid_tools import generate_uuid
from stbkit.core.data_model import stb_v2_0_2, stb_v2_1_0
from stbkit.core.data_model.common import StBridgeElement
from stbkit.core.stb_exceptions import NoneAccessError
from stbkit.core.stb_reporting import Code, Phase, Reporter


class HasSize(Protocol):
    @property
    def width(self) -> float: ...
    @property
    def depth(self) -> float: ...


class HasPosAndSize(HasSize, Protocol):
    @property
    def pos(self) -> str: ...


@dataclass(frozen=True, kw_only=True, slots=True)
class ConcreteBeamKind[T: StBridgeElement]:
    """RCとSRCで分ける処理"""

    straight_figure: Callable[[int, stb_v2_1_0.StbSecBeamStraight], T]
    taper_figure: Callable[[int, stb_v2_1_0.StbSecBeamTaper], T]


BEAM_KIND_RC: ConcreteBeamKind[stb_v2_1_0.StbSecFigureBeamRc] = ConcreteBeamKind(
    straight_figure=lambda order, straight: stb_v2_1_0.StbSecFigureBeamRc(
        order=order, stb_sec_beam_straight=straight
    ),
    taper_figure=lambda order, taper: stb_v2_1_0.StbSecFigureBeamRc(
        order=order, stb_sec_beam_taper=taper
    ),
)

BEAM_KIND_SRC: ConcreteBeamKind[stb_v2_1_0.StbSecFigureBeamSrc] = ConcreteBeamKind(
    straight_figure=lambda order, straight: stb_v2_1_0.StbSecFigureBeamSrc(
        order=order, stb_sec_beam_straight=straight
    ),
    taper_figure=lambda order, taper: stb_v2_1_0.StbSecFigureBeamSrc(
        order=order, stb_sec_beam_taper=taper
    ),
)


def convert_figure[T: StBridgeElement](
    kind: ConcreteBeamKind[T],
    *,
    straight: HasSize | None,
    tapers: Sequence[HasPosAndSize],
    haunches: Sequence[HasPosAndSize],
    element: StBridgeElement,
    reporter: Reporter,
    is_drop_start: bool = False,
    is_drop_end: bool = False,
) -> list[T]:
    figures: list[T] = []
    if straight is not None:
        figures.append(
            kind.straight_figure(
                1,
                stb_v2_1_0.StbSecBeamStraight(
                    width=straight.width,
                    depth=straight.depth,
                ),
            )
        )
    if tapers:
        if len(tapers) != 2:
            reporter.warning(
                message="Taperの回数がスキーマ違反のため変換できません",
                code=Code.SCHEMA_ERROR,
                phase=Phase.UPGRADE,
                stb_element=element,
            )
            return []
        try:
            taper_start: HasPosAndSize = next(
                segment for segment in tapers if segment.pos == "START"
            )
            taper_end: HasPosAndSize = next(
                segment for segment in tapers if segment.pos == "END"
            )
        except StopIteration:
            reporter.warning(
                message="TaperのSTART,ENDが1回ずつ使われていないため変換できません",
                code=Code.SCHEMA_ERROR,
                phase=Phase.UPGRADE,
                stb_element=element,
            )
            return []
        figures.append(
            kind.taper_figure(
                1,
                stb_v2_1_0.StbSecBeamTaper(
                    start_width=taper_start.width,
                    start_depth=taper_start.depth,
                    end_width=taper_end.width,
                    end_depth=taper_end.depth,
                ),
            )
        )
    if haunches:
        if len(haunches) != 3:
            reporter.warning(
                message="Haunchの回数がスキーマ違反のため変換できません",
                code=Code.SCHEMA_ERROR,
                phase=Phase.UPGRADE,
                stb_element=element,
            )
            return []
        try:
            haunch_start: HasPosAndSize = next(
                segment for segment in haunches if segment.pos == "START"
            )
            haunch_center: HasPosAndSize = next(
                segment for segment in haunches if segment.pos == "CENTER"
            )
            haunch_end: HasPosAndSize = next(
                segment for segment in haunches if segment.pos == "END"
            )
        except StopIteration:
            reporter.warning(
                message="HaunchのSTART,CENTER,ENDが1回ずつ使われていないため変換できません",
                code=Code.SCHEMA_ERROR,
                phase=Phase.UPGRADE,
                stb_element=element,
            )
            return []
        if is_drop_start:
            figures.append(
                kind.straight_figure(
                    1,
                    stb_v2_1_0.StbSecBeamStraight(
                        width=haunch_start.width,
                        depth=haunch_start.depth,
                    ),
                )
            )
        else:
            figures.append(
                kind.taper_figure(
                    1,
                    stb_v2_1_0.StbSecBeamTaper(
                        start_width=haunch_start.width,
                        start_depth=haunch_start.depth,
                        end_width=haunch_center.width,
                        end_depth=haunch_center.depth,
                    ),
                )
            )
        figures.append(
            kind.straight_figure(
                2,
                stb_v2_1_0.StbSecBeamStraight(
                    width=haunch_center.width,
                    depth=haunch_center.depth,
                ),
            )
        )
        if is_drop_end:
            figures.append(
                kind.straight_figure(
                    3,
                    stb_v2_1_0.StbSecBeamStraight(
                        width=haunch_end.width,
                        depth=haunch_end.depth,
                    ),
                )
            )
        else:
            figures.append(
                kind.taper_figure(
                    3,
                    stb_v2_1_0.StbSecBeamTaper(
                        start_width=haunch_center.width,
                        start_depth=haunch_center.depth,
                        end_width=haunch_end.width,
                        end_depth=haunch_end.depth,
                    ),
                )
            )
    return figures


def post_sec_beam_rc(
    v202: stb_v2_0_2.StBridge, v210: stb_v2_1_0.StBridge, *, reporter: Reporter
) -> None:
    try:
        v202_sections: list[stb_v2_0_2.StbSecBeamRc] = (
            v202.stb_model.stb_sections.stb_sec_beam_rc
        )
        v210_sections: list[stb_v2_1_0.StbSecBeamRc] = (
            v210.stb_model.stb_sections.stb_sec_beam_rc
        )
        for v202_section, v210_section in zip(
            v202_sections, v210_sections, strict=False
        ):
            v202_figure: stb_v2_0_2.StbSecFigureBeamRc | None = (
                v202_section.stb_sec_figure_beam_rc_or_none
            )
            if v202_figure is None:
                v210_section.stb_sec_figure_beam_rc = []
                continue
            v210_section.stb_sec_figure_beam_rc = convert_figure(
                BEAM_KIND_RC,
                straight=v202_figure.stb_sec_beam_rc_straight_or_none,
                tapers=v202_figure.stb_sec_beam_rc_taper,
                haunches=v202_figure.stb_sec_beam_rc_haunch,
                element=v202_figure,
                reporter=reporter,
            )
    except NoneAccessError:
        return


def post_sec_beam_src_rc(
    v202: stb_v2_0_2.StBridge, v210: stb_v2_1_0.StBridge, *, reporter: Reporter
) -> None:
    try:
        v202_sections: list[stb_v2_0_2.StbSecBeamSrc] = (
            v202.stb_model.stb_sections.stb_sec_beam_src
        )
        v210_sections: list[stb_v2_1_0.StbSecBeamSrc] = (
            v210.stb_model.stb_sections.stb_sec_beam_src
        )
        for v202_section, v210_section in zip(
            v202_sections, v210_sections, strict=False
        ):
            v202_figure: stb_v2_0_2.StbSecFigureBeamSrc | None = (
                v202_section.stb_sec_figure_beam_src_or_none
            )
            if v202_figure is None:
                v210_section.stb_sec_figure_beam_src = []
                continue
            v210_section.stb_sec_figure_beam_src = convert_figure(
                BEAM_KIND_SRC,
                straight=v202_figure.stb_sec_beam_src_straight_or_none,
                tapers=v202_figure.stb_sec_beam_src_taper,
                haunches=v202_figure.stb_sec_beam_src_haunch,
                element=v202_figure,
                reporter=reporter,
            )
    except NoneAccessError:
        return


def _drop_figures(
    v202_section: stb_v2_0_2.StbSecBeamRc | stb_v2_0_2.StbSecBeamSrc,
    is_drop_start: bool,
    is_drop_end: bool,
    reporter: Reporter,
) -> list[stb_v2_1_0.StbSecFigureBeamRc] | list[stb_v2_1_0.StbSecFigureBeamSrc] | None:
    """段差のハンチを持つ部材用の、コンクリートの区間の並び。ハンチの断面でなければNone。"""
    if isinstance(v202_section, stb_v2_0_2.StbSecBeamRc):
        figure_rc: stb_v2_0_2.StbSecFigureBeamRc | None = (
            v202_section.stb_sec_figure_beam_rc_or_none
        )
        if figure_rc is None or not figure_rc.stb_sec_beam_rc_haunch:
            return None
        return (
            convert_figure(
                BEAM_KIND_RC,
                straight=None,
                tapers=[],
                haunches=figure_rc.stb_sec_beam_rc_haunch,
                element=figure_rc,
                reporter=reporter,
                is_drop_start=is_drop_start,
                is_drop_end=is_drop_end,
            )
            or None
        )
    figure_src: stb_v2_0_2.StbSecFigureBeamSrc | None = (
        v202_section.stb_sec_figure_beam_src_or_none
    )
    if figure_src is None or not figure_src.stb_sec_beam_src_haunch:
        return None
    return (
        convert_figure(
            BEAM_KIND_SRC,
            straight=None,
            tapers=[],
            haunches=figure_src.stb_sec_beam_src_haunch,
            element=figure_src,
            reporter=reporter,
            is_drop_start=is_drop_start,
            is_drop_end=is_drop_end,
        )
        or None
    )


def post_sec_beam_concrete_haunch_drop(
    v202: stb_v2_0_2.StBridge, v210: stb_v2_1_0.StBridge, *, reporter: Reporter
) -> None:
    """ドロップハンチの断面生成。

    v2.0.2のハンチ種別は部材の属性であるため、
    同断面でDROPとSLOPEの両方が存在する可能性がある。
    v2.1.0では断面でDROPかSLOPEかが決まる。
    そのため、同断面でハンチ種別が違う梁がある場合は、断面を複製する。
    Sの変換でも断面が増える場合があるため、その後に実行する。
    """
    try:
        v202_sections: stb_v2_0_2.StbSections = v202.stb_model.stb_sections
        v210_sections: stb_v2_1_0.StbSections = v210.stb_model.stb_sections
    except NoneAccessError:
        return
    pairs: list[
        tuple[
            stb_v2_0_2.StbGirder | stb_v2_0_2.StbBeam,
            stb_v2_1_0.StbGirder | stb_v2_1_0.StbBeam,
        ]
    ] = []
    with contextlib.suppress(NoneAccessError):
        pairs.extend(
            zip(
                v202.stb_model.stb_members.stb_girders.stb_girder,
                v210.stb_model.stb_members.stb_girders.stb_girder,
                strict=False,
            )
        )
    with contextlib.suppress(NoneAccessError):
        pairs.extend(
            zip(
                v202.stb_model.stb_members.stb_beams.stb_beam,
                v210.stb_model.stb_members.stb_beams.stb_beam,
                strict=False,
            )
        )

    # 下記の辞書
    # key: (kind_structure, id_section(変換後), is_drop_start, is_drop_end)
    # value: (v2.0.2の断面, v2.1.0の部材)
    update_groups: dict[
        tuple[str, int, bool, bool],
        tuple[
            stb_v2_0_2.StbSecBeamRc | stb_v2_0_2.StbSecBeamSrc,
            list[stb_v2_1_0.StbGirder | stb_v2_1_0.StbBeam],
        ],
    ] = {}
    for v202_member, v210_member in pairs:
        is_drop_start: bool = v202_member.kind_haunch_start_or_none == "DROP"
        is_drop_end: bool = v202_member.kind_haunch_end_or_none == "DROP"
        if not is_drop_start and not is_drop_end:
            continue
        kind_structure: str | None = v202_member.kind_structure_or_none
        v202_id: int | None = v202_member.id_section_or_none
        v210_id: int | None = v210_member.id_section_or_none
        if v202_id is None or v210_id is None:
            continue
        if kind_structure == "RC":
            v202_section: stb_v2_0_2.StbSecBeamRc | stb_v2_0_2.StbSecBeamSrc | None = (
                next(
                    (
                        s
                        for s in v202_sections.stb_sec_beam_rc
                        if s.id_or_none == v202_id
                    ),
                    None,
                )
            )
        elif kind_structure == "SRC":
            v202_section = next(
                (s for s in v202_sections.stb_sec_beam_src if s.id_or_none == v202_id),
                None,
            )
        else:
            continue
        if v202_section is None:
            continue
        update_groups.setdefault(
            (kind_structure, v210_id, is_drop_start, is_drop_end), (v202_section, [])
        )[1].append(v210_member)

    for (kind_structure, v210_id, is_drop_start, is_drop_end), (
        v202_section,
        v210_beams,
    ) in update_groups.items():
        figures: (
            list[stb_v2_1_0.StbSecFigureBeamRc]
            | list[stb_v2_1_0.StbSecFigureBeamSrc]
            | None
        ) = _drop_figures(v202_section, is_drop_start, is_drop_end, reporter)
        if figures is None:
            continue
        v210_list: list[stb_v2_1_0.StbSecBeamRc] | list[stb_v2_1_0.StbSecBeamSrc] = (
            v210_sections.stb_sec_beam_rc
            if kind_structure == "RC"
            else v210_sections.stb_sec_beam_src
        )
        v210_section: stb_v2_1_0.StbSecBeamRc | stb_v2_1_0.StbSecBeamSrc | None = next(
            (s for s in v210_list if s.id_or_none == v210_id), None
        )
        if v210_section is None:
            continue
        use_count: int = sum(
            1
            for _, member in pairs
            if member.kind_structure_or_none == kind_structure
            and member.id_section_or_none == v210_id
        )
        if use_count != len(v210_beams):
            # 数が合わない場合は、他の部材も参照しているので、
            # 断面を複製する
            v210_section = copy.deepcopy(v210_section)
            v210_section.id = max(s.id for s in v210_list if s.id_or_none) + 1
            v210_section.guid = generate_uuid()
            if isinstance(v210_section, stb_v2_1_0.StbSecBeamRc):
                v210_sections.stb_sec_beam_rc = [
                    *v210_sections.stb_sec_beam_rc,
                    v210_section,
                ]
            else:
                v210_sections.stb_sec_beam_src = [
                    *v210_sections.stb_sec_beam_src,
                    v210_section,
                ]
            for member in v210_beams:
                member.id_section = v210_section.id
        if isinstance(v210_section, stb_v2_1_0.StbSecBeamRc):
            v210_section.stb_sec_figure_beam_rc = [
                f for f in figures if isinstance(f, stb_v2_1_0.StbSecFigureBeamRc)
            ]
        else:
            v210_section.stb_sec_figure_beam_src = [
                f for f in figures if isinstance(f, stb_v2_1_0.StbSecFigureBeamSrc)
            ]
