# Copyright 2026 TAISEI CORPORATION
# SPDX-License-Identifier: MPL-2.0
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""配筋の修復
ST-Bridgeは配筋情報がなくても成立するため、不正な配筋があった場合は配筋情報を削除する

構造計算プログラムによっては小梁やスラブは重量や剛性のみいれ、断面検定しない場合がある。
その時に配筋本数が0本のように不正になる場合があるため、その対策。
"""

from typing import Protocol, runtime_checkable

from stbkit.core.data_model.common import StBridgeElement
from stbkit.core.stb_reporting import (
    Code,
    CollectingReporter,
    Phase,
)
from stbkit.core.validation._internal.schema_validator import FieldValidator

from ._common import RepairContext


@runtime_checkable
class _StbSecBeamRcLikeV20(Protocol):
    @property
    def stb_sec_bar_arrangement_beam_rc_or_none(self) -> StBridgeElement | None: ...
    @stb_sec_bar_arrangement_beam_rc_or_none.setter
    def stb_sec_bar_arrangement_beam_rc_or_none(
        self, value: StBridgeElement | None
    ) -> None: ...


@runtime_checkable
class _StbSecBeamRcLike(Protocol):
    @property
    def stb_sec_bar_arrangement_beam_rc(self) -> list[StBridgeElement]: ...
    @stb_sec_bar_arrangement_beam_rc.setter
    def stb_sec_bar_arrangement_beam_rc(self, value: list[StBridgeElement]) -> None: ...


def _repair_stb_sec_beam_rc(
    element: StBridgeElement, /, *, context: RepairContext
) -> None:
    if element._xml_name() == "StbSecBeam_RC":
        if isinstance(element, _StbSecBeamRcLikeV20):
            if element.stb_sec_bar_arrangement_beam_rc_or_none is not None:
                tmp_reporter: CollectingReporter = CollectingReporter()
                if not FieldValidator.validate_element(
                    element.stb_sec_bar_arrangement_beam_rc_or_none,
                    tmp_reporter,
                    _report_invalid_values=False,
                ):
                    context.reporter.error(
                        "梁配筋情報に不正値が含まれていたため、配筋情報を削除しました"
                        f"{tmp_reporter.report.to_text().replace('\n', '')}",
                        code=Code.REPAIR_LOG,
                        phase=Phase.REPAIR,
                        stb_element=element.stb_sec_bar_arrangement_beam_rc_or_none,
                    )
                    element.stb_sec_bar_arrangement_beam_rc_or_none = None
        elif isinstance(element, _StbSecBeamRcLike) and isinstance(
            element.stb_sec_bar_arrangement_beam_rc, list
        ):
            tmp_reporter = CollectingReporter()
            is_valid: bool = True
            for child in element.stb_sec_bar_arrangement_beam_rc:
                is_valid &= FieldValidator.validate_element(
                    child,
                    tmp_reporter,
                    _report_invalid_values=False,
                )
            if not is_valid:
                # 配筋情報は一部のみ削除するとorderが崩れるため、
                # 不正が1か所あったらすべて削除する
                for child in element.stb_sec_bar_arrangement_beam_rc:
                    context.reporter.error(
                        "梁配筋情報に不正値が含まれていたため、配筋情報を削除しました"
                        f"{tmp_reporter.report.to_text().replace('\n', '')}",
                        code=Code.REPAIR_LOG,
                        phase=Phase.REPAIR,
                        stb_element=child,
                    )
                element.stb_sec_bar_arrangement_beam_rc.clear()


_SLAB_ARRANGEMENT_FIELDS: dict[str, str] = {
    "StbSecSlab_RC": "stb_sec_bar_arrangement_slab_rc",
    "StbSecSlab_RC_Conventional": "stb_sec_bar_arrangement_slab_rc_conventional",
    "StbSecSlab_RC_TrussProduct": "stb_sec_bar_arrangement_slab_rc_truss",
    "StbSecSlabDeck": "stb_sec_bar_arrangement_slab_deck",
    "StbSecSlabDeckProduct": "stb_sec_bar_arrangement_slab_deck",
    "StbSecSlabPrecast": "stb_sec_bar_arrangement_slab_precast",
}


def repair_stb_sec_slab(element: StBridgeElement, /, *, context: RepairContext) -> None:
    attr_name: str | None = _SLAB_ARRANGEMENT_FIELDS.get(element._xml_name())
    if attr_name is None or attr_name not in element._fields:
        return
    arrangement = element._get_attribute(attr_name)
    if arrangement is None:
        return
    if not isinstance(arrangement, StBridgeElement):
        raise TypeError(f"{element._xml_name()}の[{attr_name}]が要素ではありません")
    tmp_reporter: CollectingReporter = CollectingReporter()
    if not FieldValidator.validate_element(
        arrangement, tmp_reporter, _report_invalid_values=False
    ):
        context.reporter.error(
            "スラブ配筋情報に不正値が含まれていたため、配筋情報を削除しました"
            f"{tmp_reporter.report.to_text().replace('\n', '')}",
            code=Code.REPAIR_LOG,
            phase=Phase.REPAIR,
            stb_element=arrangement,
        )
        element._set_attribute_for_setter(attr_name, None)


def repair_stb_sec_foundation_rc(
    element: StBridgeElement, /, *, context: RepairContext
) -> None:
    if element._xml_name() != "StbSecFoundation_RC":
        return
    attr_name: str = "stb_sec_bar_arrangement_foundation_rc"
    arrangement = element._get_attribute(attr_name)
    if arrangement is None:
        return
    if not isinstance(arrangement, StBridgeElement):
        raise TypeError(f"{element._xml_name()}の[{attr_name}]が要素ではありません")
    tmp_reporter: CollectingReporter = CollectingReporter()
    if not FieldValidator.validate_element(
        arrangement, tmp_reporter, _report_invalid_values=False
    ):
        context.reporter.error(
            "基礎配筋情報に不正値が含まれていたため、基礎断面の配筋情報を削除しました"
            f"{tmp_reporter.report.to_text().replace('\n', '')}",
            code=Code.REPAIR_LOG,
            phase=Phase.REPAIR,
            stb_element=arrangement,
        )
        element._set_attribute_for_setter(attr_name, None)
