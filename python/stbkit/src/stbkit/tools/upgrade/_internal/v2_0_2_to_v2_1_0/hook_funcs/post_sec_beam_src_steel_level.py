# Copyright 2026 TAISEI CORPORATION
# SPDX-License-Identifier: MPL-2.0
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""SRC梁の鉄骨のレベルを、v2.0.2のlevel省略時の位置に合わせる

v2.0.2のStbSecSteelFigureBeam_SRCのlevelは、省略するとRCの図心の位置であるが、
v2.1.0のvertical_offsetは、省略すると基準位置であるため、梁の天端合わせとなる。
upgrade処理はNoneをそのまま移行させるため、Noneである値があった場合は図心位置に来るように調整する。

RCのせいが途中で変わる場合は、図心までずらすオフセット値も変わるため、
RCの断面切換位置で鉄骨の区間を分ける。
"""

import contextlib
import copy
import itertools
from dataclasses import dataclass, field

from stbkit.core._internal.transform.guid_tools import generate_uuid
from stbkit.core.data_model import stb_v2_0_2, stb_v2_1_0
from stbkit.core.data_model.common import StBridgeElement
from stbkit.core.repository import RepositoryV2_1_0
from stbkit.core.stb_exceptions import (
    NoneAccessError,
    ReferenceElementNotFoundError,
    StbError,
    ZeroLengthMemberError,
)
from stbkit.core.stb_reporting import Code, Phase, Reporter

from ....._internal.utils import girder_utils

type _V202Member = stb_v2_0_2.StbGirder | stb_v2_0_2.StbBeam
type _V210Member = stb_v2_1_0.StbGirder | stb_v2_1_0.StbBeam


class _CannotConvertSrcSteelOffsetError(Exception):
    """変換がうまくいかなかった場合のエラー"""


@dataclass(frozen=True, slots=True, kw_only=True)
class _ConcreteSpan:
    start: float
    end: float
    center_start: float
    """始端の図心のレベル(基準点からのレベル)"""
    center_end: float
    """終端の図心のレベル(基準点からのレベル)"""

    def center_at(self, position: float) -> float:
        return self.center_start + (position - self.start) * self.slope

    @property
    def slope(self) -> float:
        return (self.center_end - self.center_start) / (self.end - self.start)


@dataclass(frozen=True, slots=True, kw_only=True)
class _SteelSpan:
    # 断面のグループ化では部材ごとの区間位置を比較しない。
    start: float = field(compare=False)
    end: float = field(compare=False)
    is_taper: bool
    start_shape: str
    end_shape: str
    strength_main: str | None
    strength_web: str | None
    start_horizontal: float | None
    end_horizontal: float | None
    start_vertical: float = 0.0
    end_vertical: float = 0.0


@dataclass(frozen=True, slots=True)
class _SteelPositionResult:
    steel_spans: tuple[_SteelSpan, ...]
    switches: tuple[float, ...]


class _SecSteels:
    def __init__(
        self, v210_sec_steel: stb_v2_1_0.StbSecSteel | None, *, reporter: Reporter
    ) -> None:
        self._sec_steel: stb_v2_1_0.StbSecSteel | None = v210_sec_steel
        self._repo: RepositoryV2_1_0 | None = (
            RepositoryV2_1_0(v210_sec_steel) if v210_sec_steel is not None else None
        )
        self._reporter: Reporter = reporter
        self._reported_interpolations: set[tuple[str, str, float]] = set()

    def _get(self, name: str) -> StBridgeElement:
        if self._repo is None:
            raise _CannotConvertSrcSteelOffsetError(f"鋼材断面[{name}]が見つかりません")
        try:
            return self._repo.get_steel(name)
        except StbError:
            raise _CannotConvertSrcSteelOffsetError(
                f"鋼材断面[{name}]が見つかりません"
            ) from None

    def height(self, name: str) -> float:
        steel: StBridgeElement = self._get(name)
        value: float | None
        match steel:
            case (
                stb_v2_1_0.StbSecRollH()
                | stb_v2_1_0.StbSecBuildH()
                | stb_v2_1_0.StbSecRollBox()
                | stb_v2_1_0.StbSecBuildBox()
                | stb_v2_1_0.StbSecRollT()
                | stb_v2_1_0.StbSecRollC()
                | stb_v2_1_0.StbSecRollL()
            ):
                value = steel.a_or_none
            case stb_v2_1_0.StbSecPipe():
                value = steel.d_or_none
            case stb_v2_1_0.StbSecLipC():
                value = steel.h_or_none
            case stb_v2_1_0.StbSecFlatBar():
                value = steel.b_or_none
            case stb_v2_1_0.StbSecRoundBar():
                value = steel.r_or_none
            case _:
                value = None
        if value is None:
            raise _CannotConvertSrcSteelOffsetError(f"鋼材断面[{name}]の成が不明です")
        return value

    def interpolate(self, start_name: str, end_name: str, pos_ratio: float) -> str:
        """Taperの途中(始端からpos_ratioの位置)の断面を作成し、nameを返す。

        寸法は両端の断面を線形補間する。同じ寸法の断面が既にあればそれを使う。
        """
        start: StBridgeElement = self._get(start_name)
        end: StBridgeElement = self._get(end_name)
        if self._sec_steel is None or self._repo is None:
            raise _CannotConvertSrcSteelOffsetError("鋼材断面がありません")

        def shape_warning(result_name: str) -> str:
            key: tuple[str, str, float] = (start_name, end_name, pos_ratio)
            if key not in self._reported_interpolations and (
                isinstance(start, (stb_v2_1_0.StbSecRollH, stb_v2_1_0.StbSecRollBox))
                or isinstance(end, (stb_v2_1_0.StbSecRollH, stb_v2_1_0.StbSecRollBox))
            ):
                self._reporter.warning(
                    message=f"鋼材断面[{start_name},{end_name}]の補間位置{pos_ratio}の断面を"
                    f"組立断面[{result_name}]として生成したため、圧延断面の形状タイプや"
                    "rの情報が欠落します",
                    code=Code.CONVERT_LOG,
                    phase=Phase.UPGRADE,
                )
                self._reported_interpolations.add(key)
            return result_name

        def calc(a: float | None, b: float | None) -> float:
            if a is None or b is None:
                raise _CannotConvertSrcSteelOffsetError(
                    f"鋼材断面{start_name},{end_name}の寸法が不足しています"
                )
            return a + (b - a) * pos_ratio

        base_name: str = f"stbkit-{start_name}-{end_name}({pos_ratio!r})"
        name: str = base_name
        num: int = 2
        while True:
            try:
                self._repo.get_steel(name)
            except ReferenceElementNotFoundError:
                break
            name = f"{base_name}_{num}"
            num += 1
        if isinstance(
            start, (stb_v2_1_0.StbSecRollH, stb_v2_1_0.StbSecBuildH)
        ) and isinstance(end, (stb_v2_1_0.StbSecRollH, stb_v2_1_0.StbSecBuildH)):
            new_h: stb_v2_1_0.StbSecBuildH = stb_v2_1_0.StbSecBuildH(
                name=name,
                a=calc(start.a_or_none, end.a_or_none),
                b=calc(start.b_or_none, end.b_or_none),
                t1=calc(start.t1_or_none, end.t1_or_none),
                t2=calc(start.t2_or_none, end.t2_or_none),
            )
            exist_h: stb_v2_1_0.StbSecBuildH | None = self._repo.find_equivalent(
                new_h, exclude_fields=["name"]
            )
            if exist_h is not None:
                return shape_warning(exist_h.name)
            self._sec_steel.stb_sec_build_h.append(new_h)
            self._repo.refresh()
            return shape_warning(name)

        if isinstance(
            start, (stb_v2_1_0.StbSecRollBox, stb_v2_1_0.StbSecBuildBox)
        ) and isinstance(end, (stb_v2_1_0.StbSecRollBox, stb_v2_1_0.StbSecBuildBox)):

            def thickness(
                box: stb_v2_1_0.StbSecRollBox | stb_v2_1_0.StbSecBuildBox,
            ) -> tuple[float | None, float | None]:
                if isinstance(box, stb_v2_1_0.StbSecRollBox):
                    return box.t_or_none, box.t_or_none
                return box.t1_or_none, box.t2_or_none

            start_thickness: tuple[float | None, float | None] = thickness(start)
            end_thickness: tuple[float | None, float | None] = thickness(end)
            new_box: stb_v2_1_0.StbSecBuildBox = stb_v2_1_0.StbSecBuildBox(
                name=name,
                a=calc(start.a_or_none, end.a_or_none),
                b=calc(start.b_or_none, end.b_or_none),
                t1=calc(start_thickness[0], end_thickness[0]),
                t2=calc(start_thickness[1], end_thickness[1]),
            )
            exist_box: stb_v2_1_0.StbSecBuildBox | None = self._repo.find_equivalent(
                new_box, exclude_fields=["name"]
            )
            if exist_box is not None:
                return shape_warning(exist_box.name)
            self._sec_steel.stb_sec_build_box.append(new_box)
            self._repo.refresh()
            return shape_warning(name)
        raise _CannotConvertSrcSteelOffsetError(
            f"鋼材断面{start_name},{end_name}を補間した断面を作れません"
            "(H形鋼・角形鋼管のみ対応しています)"
        )


def _span_positions(
    switches: list[float], span_count: int, length: float, kind: str
) -> list[float]:
    positions: list[float] = [0.0, *switches, length]
    if len(positions) != span_count + 1:
        raise _CannotConvertSrcSteelOffsetError(
            f"{kind}の区間の数({span_count})と断面切換位置の数({len(switches)})が合いません"
        )
    if any(a >= b for a, b in itertools.pairwise(positions)):
        raise _CannotConvertSrcSteelOffsetError(
            f"{kind}の断面切換位置が部材の範囲外か、重なっている部分があります"
        )
    return positions


def _concrete_spans(
    section: stb_v2_1_0.StbSecBeamSrc, switches: list[float], length: float
) -> list[_ConcreteSpan]:
    figures: list[stb_v2_1_0.StbSecFigureBeamSrc] = sorted(
        section.stb_sec_figure_beam_src, key=lambda figure: figure.order_or_none or 0
    )
    if not figures:
        raise _CannotConvertSrcSteelOffsetError("RCの断面形状がありません")
    positions: list[float] = _span_positions(switches, len(figures), length, "RC")
    spans: list[_ConcreteSpan] = []
    for index, figure in enumerate(figures):
        straight: stb_v2_1_0.StbSecBeamStraight | None = (
            figure.stb_sec_beam_straight_or_none
        )
        taper: stb_v2_1_0.StbSecBeamTaper | None = figure.stb_sec_beam_taper_or_none
        if straight is not None:
            depth_start: float | None = straight.depth_or_none
            depth_end: float | None = straight.depth_or_none
            offset_start: float = straight.vertical_offset_or_none or 0.0
            offset_end: float = offset_start
        elif taper is not None:
            depth_start = taper.start_depth_or_none
            depth_end = taper.end_depth_or_none
            offset_start = taper.start_vertical_offset_or_none or 0.0
            offset_end = taper.end_vertical_offset_or_none or 0.0
        else:
            raise _CannotConvertSrcSteelOffsetError("RCの断面形状がありません")
        if depth_start is None or depth_end is None:
            raise _CannotConvertSrcSteelOffsetError("RCの成がありません")
        spans.append(
            _ConcreteSpan(
                start=positions[index],
                end=positions[index + 1],
                center_start=offset_start - depth_start / 2.0,
                center_end=offset_end - depth_end / 2.0,
            )
        )
    return spans


def _steel_spans(
    section: stb_v2_1_0.StbSecBeamSrc, switches: list[float], length: float
) -> list[_SteelSpan]:
    figure: stb_v2_1_0.StbSecSteelFigureBeamSrc | None = (
        section.stb_sec_steel_figure_beam_src_or_none
    )
    shapes: list[stb_v2_1_0.StbSecSteelBeamSrcShape] = sorted(
        figure.stb_sec_steel_beam_src_shape if figure is not None else [],
        key=lambda shape: shape.order_or_none or 0,
    )
    if not shapes:
        raise _CannotConvertSrcSteelOffsetError("鉄骨の断面形状がありません")
    positions: list[float] = _span_positions(switches, len(shapes), length, "鉄骨")
    spans: list[_SteelSpan] = []
    for index, shape in enumerate(shapes):
        straight: stb_v2_1_0.StbSecSteelBeamStraight | None = (
            shape.stb_sec_steel_beam_straight_or_none
        )
        taper: stb_v2_1_0.StbSecSteelBeamTaper | None = (
            shape.stb_sec_steel_beam_taper_or_none
        )
        if straight is not None:
            if straight.shape_or_none is None:
                raise _CannotConvertSrcSteelOffsetError("鉄骨の断面の名前がありません")
            spans.append(
                _SteelSpan(
                    start=positions[index],
                    end=positions[index + 1],
                    is_taper=False,
                    start_shape=straight.shape,
                    end_shape=straight.shape,
                    strength_main=straight.strength_main_or_none,
                    strength_web=straight.strength_web_or_none,
                    start_horizontal=straight.horizontal_offset_or_none,
                    end_horizontal=straight.horizontal_offset_or_none,
                )
            )
        elif taper is not None:
            if taper.start_shape_or_none is None or taper.end_shape_or_none is None:
                raise _CannotConvertSrcSteelOffsetError("鉄骨の断面の名前がありません")
            spans.append(
                _SteelSpan(
                    start=positions[index],
                    end=positions[index + 1],
                    is_taper=True,
                    start_shape=taper.start_shape,
                    end_shape=taper.end_shape,
                    strength_main=taper.strength_main_or_none,
                    strength_web=taper.strength_web_or_none,
                    start_horizontal=taper.start_horizontal_offset_or_none,
                    end_horizontal=taper.end_horizontal_offset_or_none,
                )
            )
        else:
            raise _CannotConvertSrcSteelOffsetError("鉄骨の断面形状がありません")
    return spans


def _needed_concrete_switches(spans: list[_ConcreteSpan]) -> list[float]:
    """RCの切換位置で、図心の高さが折れる位置"""
    result: list[float] = []
    for left, right in itertools.pairwise(spans):
        if left.center_end != right.center_start or left.slope != right.slope:
            result.append(left.end)
    return result


def _steel_position(
    concrete: list[_ConcreteSpan],
    steel: list[_SteelSpan],
    steel_shapes: _SecSteels,
) -> _SteelPositionResult:
    """Sの図心がRCの図心に合うように、Sの区間とオフセットを計算する"""
    positions: list[float] = [span.start for span in steel]
    positions.append(steel[-1].end)
    for position in _needed_concrete_switches(concrete):
        if not any(position == existing for existing in positions):
            positions.append(position)
    positions.sort()

    def calc_shape(span: _SteelSpan, position: float) -> str:
        if not span.is_taper or position == span.start:
            return span.start_shape
        if position == span.end:
            return span.end_shape
        if span.start_shape == span.end_shape:
            return span.start_shape
        pos_ratio: float = (position - span.start) / (span.end - span.start)
        return steel_shapes.interpolate(span.start_shape, span.end_shape, pos_ratio)

    def calc_horizontal(span: _SteelSpan, position: float) -> float | None:
        if span.start_horizontal is None and span.end_horizontal is None:
            return None
        start: float = span.start_horizontal or 0.0
        end: float = span.end_horizontal or 0.0
        pos_ratio: float = (position - span.start) / (span.end - span.start)
        return start + (end - start) * pos_ratio

    steel_spans: list[_SteelSpan] = []
    for start, end in itertools.pairwise(positions):
        span_center: float = (start + end) / 2.0
        steel_span: _SteelSpan = next(
            span for span in steel if span.start <= span_center <= span.end
        )
        concrete_span: _ConcreteSpan = next(
            span for span in concrete if span.start <= span_center <= span.end
        )
        start_shape: str = calc_shape(steel_span, start)
        end_shape: str = calc_shape(steel_span, end)
        # Sの図心を、RCの図心に合わせる
        start_vertical: float = (
            concrete_span.center_at(start) + steel_shapes.height(start_shape) / 2.0
        )
        end_vertical: float = (
            concrete_span.center_at(end) + steel_shapes.height(end_shape) / 2.0
        )
        steel_spans.append(
            _SteelSpan(
                start=start,
                end=end,
                is_taper=steel_span.is_taper or start_vertical != end_vertical,
                start_shape=start_shape,
                end_shape=end_shape,
                strength_main=steel_span.strength_main,
                strength_web=steel_span.strength_web,
                start_horizontal=calc_horizontal(steel_span, start),
                end_horizontal=calc_horizontal(steel_span, end),
                start_vertical=start_vertical,
                end_vertical=end_vertical,
            )
        )
    return _SteelPositionResult(
        steel_spans=tuple(steel_spans), switches=tuple(positions[1:-1])
    )


def _to_shapes(
    steel_spans: tuple[_SteelSpan, ...],
) -> list[stb_v2_1_0.StbSecSteelBeamSrcShape]:
    shapes: list[stb_v2_1_0.StbSecSteelBeamSrcShape] = []
    for index, steel_span in enumerate(steel_spans):
        if steel_span.is_taper:
            # 両端とも0は基準位置になるので省略する
            has_vertical: bool = (
                steel_span.start_vertical != 0 or steel_span.end_vertical != 0
            )

            shapes.append(
                stb_v2_1_0.StbSecSteelBeamSrcShape(
                    order=index + 1,
                    stb_sec_steel_beam_taper=stb_v2_1_0.StbSecSteelBeamTaper(
                        start_shape=steel_span.start_shape,
                        end_shape=steel_span.end_shape,
                        strength_main=steel_span.strength_main,
                        strength_web=steel_span.strength_web,
                        start_horizontal_offset=steel_span.start_horizontal,
                        start_vertical_offset=(
                            steel_span.start_vertical if has_vertical else None
                        ),
                        end_horizontal_offset=steel_span.end_horizontal,
                        end_vertical_offset=(
                            steel_span.end_vertical if has_vertical else None
                        ),
                    ),
                )
            )
        else:
            shapes.append(
                stb_v2_1_0.StbSecSteelBeamSrcShape(
                    order=index + 1,
                    stb_sec_steel_beam_straight=stb_v2_1_0.StbSecSteelBeamStraight(
                        shape=steel_span.start_shape,
                        strength_main=steel_span.strength_main,
                        strength_web=steel_span.strength_web,
                        horizontal_offset=steel_span.start_horizontal,
                        # 0は基準位置になるので省略する
                        vertical_offset=steel_span.start_vertical or None,
                    ),
                )
            )
    return shapes


def post_sec_beam_src_steel_level(
    v202: stb_v2_0_2.StBridge, v210: stb_v2_1_0.StBridge, *, reporter: Reporter
) -> None:
    """v2.0.2でlevelを省略したSRC梁の鉄骨位置を、RCの中央にする。

    RC、Sの区間と断面切換位置が決まった後(他の後処理後)に実行する。
    """
    try:
        v202_src: list[stb_v2_0_2.StbSecBeamSrc] = (
            v202.stb_model.stb_sections.stb_sec_beam_src
        )
        v210_sections: stb_v2_1_0.StbSections = v210.stb_model.stb_sections
    except NoneAccessError:
        return
    # levelを省略した断面のID
    target_ids: set[int] = set()
    for v202_section in v202_src:
        steel_figure: stb_v2_0_2.StbSecSteelFigureBeamSrc | None = (
            v202_section.stb_sec_steel_figure_beam_src_or_none
        )
        if (
            v202_section.id_or_none is not None
            and steel_figure is not None
            and steel_figure.level_or_none is None
        ):
            target_ids.add(v202_section.id)
    if not target_ids:
        return
    sec_steels: _SecSteels = _SecSteels(
        v210_sections.stb_sec_steel_or_none, reporter=reporter
    )

    def find_section(id_section: int) -> stb_v2_1_0.StbSecBeamSrc | None:
        return next(
            (s for s in v210_sections.stb_sec_beam_src if s.id_or_none == id_section),
            None,
        )

    # 変換後の断面ID → (その断面を参照する部材,結果(求められなければNone))
    results: dict[int, list[tuple[_V210Member, _SteelPositionResult | None]]] = {}
    pairs: list[tuple[_V202Member, _V210Member]] = []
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
    for v202_member, v210_member in pairs:
        if v210_member.kind_structure_or_none != "SRC":
            continue
        v210_id: int | None = v210_member.id_section_or_none
        if v210_id is None:
            continue
        is_target: bool = (
            v202_member.kind_structure_or_none == "SRC"
            and v202_member.id_section_or_none in target_ids
        )
        result: _SteelPositionResult | None = None
        v210_section: stb_v2_1_0.StbSecBeamSrc | None = find_section(v210_id)
        if is_target and v210_section is not None:
            try:
                length: float = girder_utils.girder_length(
                    v210_member, v210
                ).length_with_offset
                if length == 0.0:
                    raise ZeroLengthMemberError("梁の基準点間距離が0です")
                if isinstance(v210_member, stb_v2_1_0.StbGirder):
                    switches: tuple[list[float], list[float]] = (
                        sorted(s.distance for s in v210_member.stb_girder_steel_switch),
                        sorted(
                            s.distance for s in v210_member.stb_girder_concrete_switch
                        ),
                    )
                else:
                    switches = (
                        sorted(s.distance for s in v210_member.stb_beam_steel_switch),
                        sorted(
                            s.distance for s in v210_member.stb_beam_concrete_switch
                        ),
                    )
                result = _steel_position(
                    _concrete_spans(v210_section, switches[1], length),
                    _steel_spans(v210_section, switches[0], length),
                    sec_steels,
                )
            except ZeroLengthMemberError as e:
                reporter.error(
                    message=f"{v210_member._name_for_log()} {e}。"
                    "SRC梁の鉄骨位置を補正しませんでした",
                    code=Code.CONVERT_LOG,
                    phase=Phase.UPGRADE,
                    stb_element=v210_member,
                )
            except (_CannotConvertSrcSteelOffsetError, StbError) as e:
                reporter.warning(
                    message=f"{v210_member._name_for_log()} "
                    "SRC梁の鉄骨をRCの中央に置く位置を算出できないため、"
                    f"鉄骨位置の補正ができません: {e}",
                    code=Code.CONVERT_LOG,
                    phase=Phase.UPGRADE,
                    stb_element=v210_member,
                )
        results.setdefault(v210_id, []).append((v210_member, result))

    for v210_id, member_results in results.items():
        sec_original: stb_v2_1_0.StbSecBeamSrc | None = find_section(v210_id)
        if sec_original is None:
            continue
        # Sの区間が同じ部材をまとめる。断面切換位置は部材ごと
        groups: dict[
            tuple[_SteelSpan, ...], list[tuple[_V210Member, _SteelPositionResult]]
        ] = {}
        for member, member_result in member_results:
            if member_result is not None:
                groups.setdefault(member_result.steel_spans, []).append(
                    (member, member_result)
                )
        # 補正しない部材がある場合は、元の断面を書き換えない
        keep_original: bool = any(result is None for _, result in member_results)
        for index, (pieces, group) in enumerate(groups.items()):
            section: stb_v2_1_0.StbSecBeamSrc = sec_original
            if keep_original or index > 0:
                section = copy.deepcopy(sec_original)
                section.id = (
                    max(s.id for s in v210_sections.stb_sec_beam_src if s.id_or_none)
                    + 1
                )
                section.guid = generate_uuid()
                v210_sections.stb_sec_beam_src = [
                    *v210_sections.stb_sec_beam_src,
                    section,
                ]
                for member, _ in group:
                    member.id_section = section.id
            section.stb_sec_steel_figure_beam_src.stb_sec_steel_beam_src_shape = (
                _to_shapes(pieces)
            )
            for member, group_result in group:
                if isinstance(member, stb_v2_1_0.StbGirder):
                    member.stb_girder_steel_switch = [
                        stb_v2_1_0.StbGirderSteelSwitch(order=i + 1, distance=distance)
                        for i, distance in enumerate(group_result.switches)
                    ]
                else:
                    member.stb_beam_steel_switch = [
                        stb_v2_1_0.StbBeamSteelSwitch(order=i + 1, distance=distance)
                        for i, distance in enumerate(group_result.switches)
                    ]

    # 部材から参照されていない断面は、部材情報がなくても決まる場合だけ補正する
    for v210_section in list(v210_sections.stb_sec_beam_src):
        if (
            v210_section.id_or_none is None
            or v210_section.id not in target_ids
            or v210_section.id in results
        ):
            continue
        try:
            figures: list[stb_v2_1_0.StbSecFigureBeamSrc] = (
                v210_section.stb_sec_figure_beam_src
            )
            if len(figures) != 1 or figures[0].stb_sec_beam_straight_or_none is None:
                raise _CannotConvertSrcSteelOffsetError(
                    "RCの成が一定でなく、参照している部材がありません"
                )
            steel_figure_v210: stb_v2_1_0.StbSecSteelFigureBeamSrc | None = (
                v210_section.stb_sec_steel_figure_beam_src_or_none
            )
            count: int = (
                len(steel_figure_v210.stb_sec_steel_beam_src_shape)
                if steel_figure_v210 is not None
                else 0
            )
            section_result: _SteelPositionResult = _steel_position(
                _concrete_spans(v210_section, [], float(max(count, 1))),
                _steel_spans(
                    v210_section,
                    [float(i) for i in range(1, count)],
                    float(max(count, 1)),
                ),
                sec_steels,
            )
        except (_CannotConvertSrcSteelOffsetError, StbError) as e:
            reporter.info(
                message=f"{v210_section._name_for_log()} 鉄骨位置の補正ができません: "
                f" {e}",
                code=Code.CONVERT_LOG,
                phase=Phase.UPGRADE,
                stb_element=v210_section,
            )
            continue
        v210_section.stb_sec_steel_figure_beam_src.stb_sec_steel_beam_src_shape = (
            _to_shapes(section_result.steel_spans)
        )
