# Copyright 2026 TAISEI CORPORATION
# SPDX-License-Identifier: MPL-2.0
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

from collections.abc import Iterator, Sequence
from dataclasses import dataclass, replace
from enum import Enum, StrEnum
from typing import Final, Protocol, runtime_checkable

from ...data_model.common import StBridgeElement, StBridgeRoot
from ...repository import RepositoryBase, get_repository
from ...stb_exceptions import DeveloperError, ReferenceElementNotFoundError
from ...stb_reporting import Code, Phase, Reporter
from .membership_repository import MembershipRepository

_STRENGTH_CONCRETE_ATTR_NAME: Final = "strength_concrete"
_HAS_CONCRETE_KIND_STRUCTURES: Final = frozenset({"RC", "SRC", "CFT", "PC"})


@runtime_checkable
class _StbStoriesLike(Protocol):
    @property
    def stb_story(self) -> Sequence[StBridgeElement]: ...


@runtime_checkable
class _StbModelLike(Protocol):
    @property
    def stb_stories_or_none(self) -> _StbStoriesLike | None: ...
    @property
    def stb_members_or_none(self) -> StBridgeElement | None: ...


@runtime_checkable
class _StBridgeLike(Protocol):
    @property
    def stb_common_or_none(self) -> StBridgeElement | None: ...
    @property
    def stb_model_or_none(self) -> _StbModelLike | None: ...


@runtime_checkable
class _HasId(Protocol):
    @property
    def id_or_none(self) -> int | None: ...


@runtime_checkable
class _HasSectionId(Protocol):
    @property
    def id_section_or_none(self) -> int | None: ...


@runtime_checkable
class _FoundationColumnLike(Protocol):
    @property
    def id_section_fd_or_none(self) -> int | None: ...
    @property
    def id_section_wr_or_none(self) -> int | None: ...
    @property
    def length_fd_or_none(self) -> float | None: ...
    @property
    def length_wr_or_none(self) -> float | None: ...


@runtime_checkable
class _HasStrengthConcrete(Protocol):
    @property
    def strength_concrete_or_none(self) -> str | None: ...


@runtime_checkable
class _HasKindStructure(Protocol):
    @property
    def kind_structure_or_none(self) -> str | Enum | None: ...


class StrengthConcreteSource(StrEnum):
    """コンクリート強度の値が決まった根拠"""

    MEMBER = "member"
    SECTION = "section"
    STORY = "story"
    COMMON = "common"
    UNKNOWN = "unknown"
    """不明（コンクリート部材だが、強度が設定されていない）"""
    NOT_CONCRETE = "not_concrete"
    """コンクリート部材ではない"""
    NO_PART = "no_part"
    """指定した基礎柱の部分が存在しない"""
    NOT_CHECKED = "not_checked"
    """強度属性のない製品コード指定の既製杭。"""


class FoundationColumnPart(StrEnum):
    """基礎柱の強度を取得する対象部分。"""

    FD = "FD"
    WR = "WR"


@dataclass(frozen=True, slots=True, kw_only=True)
class StrengthConcrete:
    value: str | None
    """強度。不明の時はNone。"""
    source: StrengthConcreteSource
    """強度の決定根拠。"""
    element: StBridgeElement | None
    """決定根拠の要素。不明の時はNone。"""
    foundation_column_part: FoundationColumnPart | None = None
    """基礎柱の場合FDかWRか。それ以外はNone。"""
    pile_section_element: StBridgeElement | None = None
    """RC杭の工法要素、または既製杭の継杭要素。"""


def _get_strength_concrete(element: object) -> str | None:
    if not isinstance(element, _HasStrengthConcrete):
        return None
    value = element.strength_concrete_or_none
    return value if isinstance(value, str) else None


class StrengthConcreteResolver:
    """部材のコンクリート強度を取得する。

    モデル変更後はrefresh()を呼ぶ必要がある。

    Args:
        stb: 対象のST-Bridgeモデル。
        repository: 対象モデルの参照解決リポジトリ。省略時は作成する。
        membership: 対象モデルの階所属リポジトリ。省略時は作成する。
        reporter: 階所属の判定結果を記録するレポーター。

    Raises:
        DeveloperError: 異なるモデルのリポジトリを指定した場合、
            あるいは階所属リポジトリがhas_strength_concrete=Trueでない場合。
    """

    def __init__(
        self,
        stb: StBridgeRoot,
        *,
        repository: RepositoryBase | None = None,
        membership: MembershipRepository | None = None,
        reporter: Reporter,
    ) -> None:
        self._stb: StBridgeRoot = stb
        self._repository: RepositoryBase = (
            repository if repository is not None else get_repository(stb)
        )
        if self._repository._stb is not stb:
            raise DeveloperError("対象のStBridgeと異なるリポジトリが指定されています")
        if membership is not None:
            if not membership.has_strength_concrete:
                raise DeveloperError(
                    "MembershipRepositoryはhas_strength_concrete=Trueで作成してください"
                )
            if membership._stb is not stb:
                raise DeveloperError(
                    "対象のStBridgeと異なるMembershipRepositoryが指定されています"
                )
        self._membership: MembershipRepository | None = membership
        self._stb_common: StBridgeElement | None = None
        self._stories: dict[int, StBridgeElement] = {}
        self._member_to_story: dict[tuple[type[StBridgeElement], int], int] = {}
        self.reporter: Reporter = reporter
        self._build()

    def refresh(
        self, with_repository: bool = True, with_membership: bool = True
    ) -> None:
        """モデルの変更を反映する。

        Args:
            with_repository: 参照解決リポジトリもrefreshするかどうか。
            with_membership: 階所属リポジトリもrefreshするかどうか。
        """
        if with_membership and self._membership is not None:
            self._membership.refresh(with_repository=with_repository)
        if with_repository and (
            not with_membership
            or self._membership is None
            or self._membership._repository is not self._repository
        ):
            self._repository.refresh()
        self._build()

    def _build(self) -> None:
        membership: MembershipRepository | None = self._membership
        if membership is None:
            membership = MembershipRepository(
                self._stb,
                reporter=self.reporter,
                repository=self._repository,
                has_strength_concrete=True,
            )
        self._stb_common = (
            self._stb.stb_common_or_none
            if isinstance(self._stb, _StBridgeLike)
            else None
        )
        self._stories = {}
        stb_model = (
            self._stb.stb_model_or_none
            if isinstance(self._stb, _StBridgeLike)
            else None
        )
        stb_stories = (
            stb_model.stb_stories_or_none
            if isinstance(stb_model, _StbModelLike)
            else None
        )
        if isinstance(stb_stories, _StbStoriesLike):
            for story in stb_stories.stb_story:
                story_id_holder: object = story
                if isinstance(story_id_holder, _HasId):
                    story_id = story_id_holder.id_or_none
                    if isinstance(story_id, int):
                        self._stories[story_id] = story
        self._member_to_story = {
            key: story_id
            for story_id, story_membership in membership.stories.items()
            for key in story_membership.strength_concrete_member_ids
        }

    def _section_or_none(
        self, member: StBridgeElement, part: FoundationColumnPart | None = None
    ) -> StBridgeElement | None:
        """部材の断面。断面を持たない、参照先がない場合はNone。"""
        if part is not None and isinstance(member, _FoundationColumnLike):
            if part is FoundationColumnPart.FD:
                id_section_attr_name: str = "id_section_fd"
                section_id = member.id_section_fd_or_none
            else:
                id_section_attr_name = "id_section_wr"
                section_id = member.id_section_wr_or_none
            if section_id is None:
                self.reporter.error(
                    "基礎柱の高さが指定されていますが、対応する断面IDがありません",
                    code=Code.SCHEMA_ERROR,
                    phase=Phase.EXTRACT,
                    stb_element=member,
                    attr_name=id_section_attr_name,
                )
                return None
        else:
            id_section_attr_name = "id_section"
            if id_section_attr_name not in self._repository._reference_field_names(
                member
            ):
                return None
            if (
                not isinstance(member, _HasSectionId)
                or member.id_section_or_none is None
            ):
                return None
        try:
            return self._repository._deref_field(member, id_section_attr_name)
        except ReferenceElementNotFoundError as error:
            if part is not None:
                self.reporter.error(
                    f"基礎柱の断面が見つかりません: {error}",
                    code=Code.SCHEMA_ERROR,
                    phase=Phase.EXTRACT,
                    stb_element=member,
                    attr_name=id_section_attr_name,
                )
            return None

    def _story_or_none(self, member: StBridgeElement) -> StBridgeElement | None:
        """所属階。決まらない場合はNone。"""
        if not isinstance(member, _HasId):
            return None
        member_id = member.id_or_none
        if not isinstance(member_id, int):
            return None
        story_id = self._member_to_story.get((type(member), member_id))
        return None if story_id is None else self._stories.get(story_id)

    def resolve(
        self,
        member: StBridgeElement,
        *,
        foundation_column_part: FoundationColumnPart | None = None,
        pile_section_index: int = 0,
    ) -> StrengthConcrete:
        """部材の強度と決定元を返す。

        基礎柱はfoundation_column_partを指定する。指定部分の高さがなければNO_PARTを返す。
        断面IDがない、または参照先がない場合はエラーを記録して階以降を探す。
        RC杭の工法要素や既製杭の継杭要素が複数ある場合はpile_section_indexで選択する。
        指定しない場合は先頭を返す。全要素を取得するにはresolve_allを使用する。

        Raises:
            IndexError: pile_section_indexが結果の範囲外の場合。
        """
        if isinstance(member, _FoundationColumnLike) and foundation_column_part is None:
            raise DeveloperError("基礎柱の強度取得にはFDまたはWRの指定が必要です")
        if foundation_column_part is not None:
            results = [
                self._resolve(member, foundation_column_part=foundation_column_part)
            ]
        else:
            results = list(self.resolve_all(member))
        return results[pile_section_index]

    def resolve_all(
        self,
        member: StBridgeElement,
    ) -> Iterator[StrengthConcrete]:
        """部材の強度と決定元を返す。

        基礎柱はFDとWRを返す。
        RC杭の工法要素や既製杭の継杭要素が複数ある場合はすべて返す。
        強度属性のない製品コード指定の継杭はNOT_CHECKEDを返す。
        """
        if isinstance(member, _FoundationColumnLike):
            for part in FoundationColumnPart:
                yield self._resolve(member, foundation_column_part=part)
            return
        pile_elements: list[StBridgeElement] = []
        if member._xml_name() == "StbPile":
            section = self._section_or_none(member)
            if section is not None and section._xml_name() == "StbSecPile_RC":
                pile_elements = [
                    child
                    for child in section.iter_descendants(min_depth=1, max_depth=1)
                    if child._xml_name()
                    in ("StbSecPile_RC_Conventional", "StbSecPile_RC_Certified")
                ]
            elif section is not None and section._xml_name() in (
                "StbSecPileProduct",
                "StbSecPilePrecast",
            ):
                for figure in section.iter_descendants():
                    if figure._xml_name() in (
                        "StbSecFigurePileProduct",
                        "StbSecFigurePilePrecast",
                    ):
                        pile_elements.extend(
                            figure.iter_descendants(min_depth=1, max_depth=1)
                        )
        if not pile_elements:
            yield self._resolve(member)
            return
        for pile_element in pile_elements:
            if pile_element._xml_name() == "StbSecPilePrecastProduct":
                yield StrengthConcrete(
                    value=None,
                    source=StrengthConcreteSource.NOT_CHECKED,
                    element=None,
                    pile_section_element=pile_element,
                )
                continue
            result = self._resolve(
                member,
                pile_section_element=pile_element,
            )
            yield replace(result, pile_section_element=pile_element)

    def _resolve(
        self,
        member: StBridgeElement,
        *,
        foundation_column_part: FoundationColumnPart | None = None,
        pile_section_element: StBridgeElement | None = None,
    ) -> StrengthConcrete:
        if isinstance(member, _FoundationColumnLike):
            if not isinstance(foundation_column_part, FoundationColumnPart):
                raise DeveloperError("基礎柱の強度取得にはFDまたはWRの指定が必要です")
            length: float | None = (
                member.length_fd_or_none
                if foundation_column_part is FoundationColumnPart.FD
                else member.length_wr_or_none
            )
            if length is None:
                return StrengthConcrete(
                    value=None,
                    source=StrengthConcreteSource.NO_PART,
                    element=None,
                    foundation_column_part=foundation_column_part,
                )
        elif foundation_column_part is not None:
            raise DeveloperError("FDまたはWRは基礎柱にのみ指定できます")
        strength_by_member: str | None = _get_strength_concrete(member)
        if strength_by_member is not None:
            return StrengthConcrete(
                value=strength_by_member,
                source=StrengthConcreteSource.MEMBER,
                element=member,
                foundation_column_part=foundation_column_part,
            )
        section: StBridgeElement | None = self._section_or_none(
            member, foundation_column_part
        )
        if not (
            foundation_column_part is not None and section is None
        ) and not self._is_concrete_element(member, section):
            return StrengthConcrete(
                value=None,
                source=StrengthConcreteSource.NOT_CONCRETE,
                element=None,
                foundation_column_part=foundation_column_part,
            )
        strength_element = (
            pile_section_element if pile_section_element is not None else section
        )
        strength_by_section: str | None = _get_strength_concrete(strength_element)
        if strength_by_section is not None:
            return StrengthConcrete(
                value=strength_by_section,
                source=StrengthConcreteSource.SECTION,
                element=strength_element,
                foundation_column_part=foundation_column_part,
            )
        story: StBridgeElement | None = self._story_or_none(member)
        strength_by_story: str | None = _get_strength_concrete(story)
        if strength_by_story is not None:
            return StrengthConcrete(
                value=strength_by_story,
                source=StrengthConcreteSource.STORY,
                element=story,
                foundation_column_part=foundation_column_part,
            )
        strength_by_common: str | None = _get_strength_concrete(self._stb_common)
        if strength_by_common is not None:
            return StrengthConcrete(
                value=strength_by_common,
                source=StrengthConcreteSource.COMMON,
                element=self._stb_common,
                foundation_column_part=foundation_column_part,
            )
        return StrengthConcrete(
            value=None,
            source=StrengthConcreteSource.UNKNOWN,
            element=None,
            foundation_column_part=foundation_column_part,
        )

    @staticmethod
    def _is_concrete_element(
        member: StBridgeElement, section: StBridgeElement | None
    ) -> bool:
        if isinstance(member, _HasKindStructure):
            structure = member.kind_structure_or_none
            value = structure.value if isinstance(structure, Enum) else structure
            if str(value) in _HAS_CONCRETE_KIND_STRUCTURES:
                return True
        return section is not None and _STRENGTH_CONCRETE_ATTR_NAME in section._fields

    def iter_members(
        self, *, only_concrete: bool = False
    ) -> Iterator[tuple[StBridgeElement, StrengthConcrete]]:
        """全部材とそのコンクリート強度を返す。

        Args:
            only_concrete: コンクリートのある部材のみ返す。
                (NOT_CONCRETE、NO_PART、NOT_CHECKEDを除く。UNKNOWNは含める。)
        """
        model = (
            self._stb.stb_model_or_none
            if isinstance(self._stb, _StBridgeLike)
            else None
        )
        members = (
            model.stb_members_or_none if isinstance(model, _StbModelLike) else None
        )
        if members is None:
            return
        for member in members.iter_descendants(min_depth=2, max_depth=2):
            for strength in self.resolve_all(member):
                if only_concrete and strength.source in (
                    StrengthConcreteSource.NOT_CONCRETE,
                    StrengthConcreteSource.NO_PART,
                    StrengthConcreteSource.NOT_CHECKED,
                ):
                    continue
                yield member, strength
