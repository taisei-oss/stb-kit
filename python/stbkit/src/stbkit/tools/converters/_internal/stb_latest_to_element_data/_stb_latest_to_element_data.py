# Copyright 2025-2026 TAISEI CORPORATION
# SPDX-License-Identifier: MPL-2.0
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

import contextlib
from typing import TYPE_CHECKING

from stbkit.core.data_model.common import StBridgeElement
from stbkit.core.membership import MembershipRepository
from stbkit.core.repository import get_repository
from stbkit.core.stb_exceptions import NoneAccessError
from stbkit.core.stb_reporting import Code, Phase, Reporter

from stbkit.api.stb_latest import (
    StbBeam,
    StbBrace,
    StbColumn,
    StbFoundationColumn,
    StbGirder,
    StbMembers,
    StbModel,
    StbNodes,
    StbOpenArrangementKindMember,
    StbParapet,
    StbPile,
    StbPost,
    StBridge,
    StbStripFooting,
)

from ...._internal.data_model.element_data import (
    ElementData,
    ElementPlane,
    Node,
)
from ...._internal.vectors import Vector3d
from ..stb_to_ifc_data.convert_option_stb_to_ifc import StoryMode
from . import open
from .member.member_footing import stb_footing_to_line_element
from .member.member_line import stb_element_to_element_line
from .member.member_plane import (
    stb_slab_to_element_plane,
    stb_wall_to_element_plane,
)

if TYPE_CHECKING:
    from stbkit.api.experimental.repository import RepositoryLatest


def node_coords_from_stb_nodes(stb_nodes: StbNodes) -> dict[int, Vector3d]:
    return {node.id: Vector3d.from_stb_node(node) for node in stb_nodes.stb_node}


def node_infos_from_stb_nodes(stb_nodes: StbNodes) -> dict[int, Node]:
    return {
        node.id: Node(
            position=Vector3d.from_stb_node(node),
            xpath=node._path_xml(),
            guid=node.guid_or_none,
        )
        for node in stb_nodes.stb_node
    }


def stb_to_element_data(
    stb: StBridge,
    *,
    reporter: Reporter,
    include_src_concrete: bool = True,
    include_src_steel: bool = True,
    include_cft_concrete: bool = True,
    include_cft_steel: bool = True,
    story_mode: StoryMode = StoryMode.UNDEFINED,
) -> ElementData:
    reporter.debug(
        "---ST-Bridge->ジオメトリデータ変換処理開始---",
        code=Code.PROGRESS_INFO,
        phase=Phase.CONVERT_GEOMETRY,
    )
    result: ElementData = ElementData()
    repo: RepositoryLatest = get_repository(stb)
    try:
        stb_model: StbModel = stb.stb_model
        stb_members: StbMembers = stb_model.stb_members
    except NoneAccessError:
        reporter.error(
            "部材情報がありません",
            code=Code.MEMBER_NOT_FOUND,
            phase=Phase.CONVERT_GEOMETRY,
        )
        return result
    try:
        stb_nodes: StbNodes = stb.stb_model.stb_nodes
    except NoneAccessError:
        reporter.error(
            "節点情報がありません",
            code=Code.MEMBER_NOT_FOUND,
            phase=Phase.CONVERT_GEOMETRY,
        )
        return result
    node_coords: dict[int, Vector3d] = node_coords_from_stb_nodes(stb_nodes)
    try:
        _ = stb.stb_model.stb_sections
    except NoneAccessError:
        reporter.error(
            "断面情報がありません",
            code=Code.MEMBER_NOT_FOUND,
            phase=Phase.CONVERT_GEOMETRY,
        )
        return result
    stb_member_lines: list[
        StbColumn
        | StbPost
        | StbGirder
        | StbBeam
        | StbBrace
        | StbPile
        | StbStripFooting
        | StbFoundationColumn
        | StbParapet
    ] = []
    with contextlib.suppress(NoneAccessError):
        stb_member_lines.extend(stb_members.stb_columns.stb_column)
    with contextlib.suppress(NoneAccessError):
        stb_member_lines.extend(stb_members.stb_posts.stb_post)
    with contextlib.suppress(NoneAccessError):
        stb_member_lines.extend(stb_members.stb_girders.stb_girder)
    with contextlib.suppress(NoneAccessError):
        stb_member_lines.extend(stb_members.stb_beams.stb_beam)
    with contextlib.suppress(NoneAccessError):
        stb_member_lines.extend(stb_members.stb_braces.stb_brace)
    with contextlib.suppress(NoneAccessError):
        stb_member_lines.extend(stb_members.stb_strip_footings.stb_strip_footing)
    with contextlib.suppress(NoneAccessError):
        stb_member_lines.extend(stb_members.stb_piles.stb_pile)
    with contextlib.suppress(NoneAccessError):
        stb_member_lines.extend(
            stb_members.stb_foundation_columns.stb_foundation_column
        )
    with contextlib.suppress(NoneAccessError):
        stb_member_lines.extend(stb_members.stb_parapets.stb_parapet)

    result.extend(
        [
            stb_element_to_element_line(
                repo,
                ele,
                node_coords,
                reporter,
                include_composite_concrete=(
                    include_cft_concrete
                    if ele.kind_structure_or_none == "CFT"
                    else include_src_concrete
                ),
                include_composite_steel=(
                    include_cft_steel
                    if ele.kind_structure_or_none == "CFT"
                    else include_src_steel
                ),
            )
            for ele in stb_member_lines
        ]
    )
    stb_id_to_planes: dict[tuple[StbOpenArrangementKindMember, int], ElementPlane] = {}
    if stb_members.stb_slabs_or_none:
        for stb_slab in stb_members.stb_slabs.stb_slab:
            slab_element_plane: ElementPlane | None = stb_slab_to_element_plane(
                stb_slab,
                node_coords,
                repo,
                stb_id_to_planes,
                reporter,
            )
            if slab_element_plane is not None:
                result.append(slab_element_plane)
    if stb_members.stb_walls_or_none:
        for stb_wall in stb_members.stb_walls.stb_wall:
            result.append(
                stb_wall_to_element_plane(
                    stb_wall,
                    node_coords,
                    repo,
                    stb_id_to_planes,
                    reporter,
                )
            )
    if stb_members.stb_open_arrangements_or_none:
        open.add_open(stb_model, stb_id_to_planes, reporter=reporter)

    if stb_members.stb_footings_or_none and stb_members.stb_footings.stb_footing:
        for stb_footing in stb_members.stb_footings.stb_footing:
            result.append(
                stb_footing_to_line_element(repo, stb_footing, node_coords, reporter)
            )
    # 階の処理
    if story_mode in (
        StoryMode.STRENGTH_CONCRETE,
        StoryMode.LOOKING_DOWN,
        StoryMode.LOOKING_UP,
    ):
        if story_mode == StoryMode.STRENGTH_CONCRETE:
            m_repo = MembershipRepository(
                stb=stb, repository=repo, has_strength_concrete=True, reporter=reporter
            )
        elif story_mode == StoryMode.LOOKING_DOWN:
            m_repo = MembershipRepository(
                stb=stb, repository=repo, has_looking_down=True, reporter=reporter
            )
        else:
            m_repo = MembershipRepository(
                stb=stb, repository=repo, has_looking_up=True, reporter=reporter
            )
        member_to_story: dict[tuple[type[StBridgeElement], int], int] = {}
        for story_id, membership in m_repo.stories.items():
            if story_mode == StoryMode.STRENGTH_CONCRETE:
                member_ids = membership.strength_concrete_member_ids
            elif story_mode == StoryMode.LOOKING_UP:
                member_ids = membership.looking_up_member_ids
            else:
                member_ids = membership.looking_down_member_ids
            for item in member_ids:
                member_to_story[item] = story_id
        for ele in result:
            if (
                ele.source_type
                and ele.source_id
                and issubclass(ele.source_type, StBridgeElement)
            ):
                ele.story_id = member_to_story.get((ele.source_type, ele.source_id))
    return result
