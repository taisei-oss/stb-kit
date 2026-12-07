# Copyright 2026 TAISEI CORPORATION
# SPDX-License-Identifier: MPL-2.0
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

from typing import Protocol, runtime_checkable

from ...._internal.utils.version_utils import V2_0_2, Version
from ....data_model.common import StBridgeElement, StBridgeRoot
from ....stb_exceptions import (
    DeveloperError,
    NoneAccessError,
    ReferenceElementNotFoundError,
)
from ....stb_reporting import Code, Phase
from ..common import BaseValidator, ValidationContext


@runtime_checkable
class _StbNodeLike(Protocol):
    @property
    def kind(self) -> str: ...


@runtime_checkable
class _StbNodeIdListLike(Protocol):
    @property
    def stb_node_id(self) -> list[StBridgeElement]: ...


@runtime_checkable
class _StbParallelAxisLike(Protocol):
    @property
    def id_or_none(self) -> int | None: ...
    @property
    def stb_node_id_list(self) -> _StbNodeIdListLike: ...


@runtime_checkable
class _StbParallelAxesLike(Protocol):
    @property
    def stb_parallel_axis(self) -> list[_StbParallelAxisLike]: ...


@runtime_checkable
class _StbAxesLike(Protocol):
    @property
    def stb_parallel_axes(self) -> list[_StbParallelAxesLike]: ...


@runtime_checkable
class _StbModelLike(Protocol):
    @property
    def stb_axes(self) -> _StbAxesLike: ...


@runtime_checkable
class _StBridgeLike(Protocol):
    @property
    def stb_model(self) -> _StbModelLike: ...


class ParallelAxisValidator(BaseValidator):
    def validate(self, ctx: ValidationContext) -> bool:
        stb: StBridgeRoot = ctx.obj()
        # repositoryが2.0.2以降にしか対応していないため、
        # 2.0.2未満では平行軸チェックをスキップする
        try:
            version = Version(stb.version)
        except (NoneAccessError, NotImplementedError):
            ctx.reporter.info(
                message="ST-Bridgeのバージョンが取得できないため、平行軸チェックをスキップします",
                code=Code.SPECIFICATION_INFO,
                phase=Phase.VALIDATE,
            )
            return True
        if version < V2_0_2:
            ctx.reporter.info(
                message="ST-Bridge 2.0.2未満の場合、平行軸チェックをスキップします",
                code=Code.SPECIFICATION_INFO,
                phase=Phase.VALIDATE,
            )
            return True
        if not isinstance(stb, _StBridgeLike):
            ctx.reporter.info(
                message="stbがStBridge形式ではないため、平行軸チェックをスキップします",
                code=Code.SPECIFICATION_INFO,
                phase=Phase.VALIDATE,
            )
            return True
        try:
            stb_parallel_axes: list[_StbParallelAxesLike] = (
                stb.stb_model.stb_axes.stb_parallel_axes
            )
        except NoneAccessError:
            return True
        repository = ctx.repository()
        for parallel_axes in stb_parallel_axes:
            for stb_parallel_axis in parallel_axes.stb_parallel_axis:
                try:
                    for stb_node_id in stb_parallel_axis.stb_node_id_list.stb_node_id:
                        try:
                            node = repository._deref_field(stb_node_id, "id")
                            if not isinstance(node, _StbNodeLike):
                                raise DeveloperError(
                                    "stb_node_idの参照先がStbNode形式ではありません"
                                )
                            if node.kind != "ON_GRID":
                                # 仕様書違反であるが、現状多くのプログラムでは通り心上の
                                # ON_GIRDER等の中間節点なども含んでいる。
                                # errorにすると、出力できないST-Bridgeファイルが多いため
                                # ここでは暫定としてinfoで扱い、validateの違反とはしない
                                ctx.reporter.info(
                                    message=(
                                        "StbParallelAxis id="
                                        f"{stb_parallel_axis.id_or_none}に属するStbNodeのkindがON_GRIDではありません"
                                    ),
                                    code=Code.SCHEMA_ERROR,
                                    phase=Phase.VALIDATE,
                                    stb_element=stb_node_id,
                                    attr_name="id",
                                )

                        except ReferenceElementNotFoundError:
                            continue
                except NoneAccessError:
                    continue
        return True
