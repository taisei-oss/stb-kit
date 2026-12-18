# Copyright 2025-2026 TAISEI CORPORATION
# SPDX-License-Identifier: MPL-2.0
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

from dataclasses import dataclass
from typing import Protocol

from stbkit.core.data_model.common import StBridgeRoot
from stbkit.core.stb_exceptions import SchemaError

from ..vectors import Vector3d
from .node_utils import get_node_coordinate


class GirderLike(Protocol):
    @property
    def id_node_start(self) -> int: ...
    @property
    def id_node_start_or_none(self) -> int | None: ...
    @property
    def id_node_end(self) -> int: ...
    @property
    def id_node_end_or_none(self) -> int | None: ...
    @property
    def offset_start_x_or_none(self) -> float | None: ...
    @property
    def offset_start_y_or_none(self) -> float | None: ...
    @property
    def offset_start_z_or_none(self) -> float | None: ...
    @property
    def offset_end_x_or_none(self) -> float | None: ...
    @property
    def offset_end_y_or_none(self) -> float | None: ...
    @property
    def offset_end_z_or_none(self) -> float | None: ...
    def _name_for_log(self) -> str: ...


def girder_offset_start(girder: GirderLike) -> Vector3d:
    return Vector3d(
        girder.offset_start_x_or_none or 0.0,
        girder.offset_start_y_or_none or 0.0,
        girder.offset_start_z_or_none or 0.0,
    )


def girder_offset_end(girder: GirderLike) -> Vector3d:
    return Vector3d(
        girder.offset_end_x_or_none or 0.0,
        girder.offset_end_y_or_none or 0.0,
        girder.offset_end_z_or_none or 0.0,
    )


@dataclass(slots=True)
class GirderLengthValue:
    length: float
    """部材長(節点間)"""
    length_with_offset: float
    """部材長(オフセット込み)"""
    offset_start_length: float | None
    """始端オフセットの基準線への投影長（部材のX軸方向が正）。length_with_offset=0の場合はNone。"""
    offset_end_length: float | None
    """終端オフセットの基準線への投影長（部材のX軸方向が正）。length_with_offset=0の場合はNone。"""


def girder_length(
    stb_girder: GirderLike,
    stb: StBridgeRoot,
) -> GirderLengthValue:
    if (
        stb_girder.id_node_start_or_none is None
        or stb_girder.id_node_end_or_none is None
    ):
        raise SchemaError(f"{stb_girder._name_for_log()} 節点idがNoneです")
    coord_start: Vector3d = get_node_coordinate(stb, stb_girder.id_node_start)
    coord_end: Vector3d = get_node_coordinate(stb, stb_girder.id_node_end)
    offset_start: Vector3d = girder_offset_start(stb_girder)
    offset_end: Vector3d = girder_offset_end(stb_girder)
    coord_start_with_offset: Vector3d = coord_start + offset_start
    coord_end_with_offset: Vector3d = coord_end + offset_end
    length: float = coord_start.distance_to(coord_end)
    length_with_offset: float = (coord_start + offset_start).distance_to(
        coord_end + offset_end
    )
    offset_start_length: float | None = None
    offset_end_length: float | None = None
    if length_with_offset != 0.0:
        vx_with_offset: Vector3d = (
            coord_end_with_offset - coord_start_with_offset
        ).normalize()
        offset_start_length = vx_with_offset.dot(offset_start)
        offset_end_length = vx_with_offset.dot(offset_end)

    return GirderLengthValue(
        length=length,
        length_with_offset=length_with_offset,
        offset_start_length=offset_start_length,
        offset_end_length=offset_end_length,
    )
