# Copyright 2026 TAISEI CORPORATION
# SPDX-License-Identifier: MPL-2.0
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""節点の修復"""

from typing import Protocol, runtime_checkable

from stbkit.core.data_model.common import StBridgeElement
from stbkit.core.stb_reporting import Code, Phase

from ._common import RepairContext


@runtime_checkable
class _NodeLike(Protocol):
    @property
    def kind_or_none(self) -> str | None: ...
    @kind_or_none.setter
    def kind_or_none(self, value: str | None) -> None: ...
    @property
    def id_member_or_none(self) -> str | None: ...
    @id_member_or_none.setter
    def id_member_or_none(self, value: str | None) -> None: ...


def _repair_node(element: StBridgeElement, /, *, context: RepairContext) -> None:
    # ON_GRIDの節点はid_memberを指定しないため削除する(仕様書 v2.1.1 p.4-4(4))
    if element._xml_name() == "StbNode" and isinstance(element, _NodeLike):
        if (
            element.kind_or_none == "ON_GRID"
        ) and element.id_member_or_none is not None:
            before_id_member = element.id_member_or_none
            element.id_member_or_none = None
            context.reporter.warning(
                f"節点種類[{element.kind_or_none}]はid_memberが不要であるため、削除しました",
                code=Code.REPAIR_LOG,
                phase=Phase.REPAIR,
                stb_element=element,
                attr_name="id_member",
                value=before_id_member,
            )
        if (
            element.kind_or_none not in ("ON_GRID", "OTHER")
            and element.id_member_or_none is None
        ):
            # 流通しているデータの中には、id_memberが未設定の節点が存在しているため、
            # それを修復するために、kindを'OTHER'に変更する。
            # ただし、節点種類をOTHERにするというのは、
            # 節点の場所によってはST-Bridgeの仕様上正しくない可能性がある。
            # それでも、id_memberが未設定の節点をそのままとし、参照切れなどが生じる
            # よりは安全であると判断している。
            before_kind: str | None = element.kind_or_none
            element.kind_or_none = "OTHER"
            context.reporter.error(
                f"節点種類[{before_kind}]はid_memberが必須であるため、kindを'OTHER'に変更します",
                code=Code.REPAIR_LOG,
                phase=Phase.REPAIR,
                stb_element=element,
                attr_name="id_member",
                value=before_kind,
            )
