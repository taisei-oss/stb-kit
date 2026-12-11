# Copyright 2026 TAISEI CORPORATION
# SPDX-License-Identifier: MPL-2.0
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

from typing import Final, Protocol, runtime_checkable

from ...._internal.utils.version_utils import V2_0_2, Version
from ....data_model.common import StBridgeElement, StBridgeRoot
from ....stb_exceptions import (
    NoneAccessError,
    ReferenceElementNotFoundError,
    SchemaError,
)
from ....stb_reporting import Code, Phase, Reporter, Severity
from ..common import BaseValidator, ValidationContext

_STRENGTH_CONCRETE_ATTR_NAME: Final = "strength_concrete"


@runtime_checkable
class _StbCommonLike(Protocol):
    @property
    def strength_concrete_or_none(self) -> str | None: ...


@runtime_checkable
class _StbModelLike(Protocol):
    @property
    def stb_members_or_none(self) -> StBridgeElement | None: ...


@runtime_checkable
class _StBridgeLike(Protocol):
    @property
    def stb_common_or_none(self) -> _StbCommonLike | None: ...
    @property
    def stb_model_or_none(self) -> _StbModelLike | None: ...


class _HasErrorReporter(Reporter):
    def __init__(self, reporter: Reporter) -> None:
        self._reporter = reporter
        self.has_errors = False

    def _emit(
        self,
        severity: Severity,
        message: str,
        *,
        code: Code | None = None,
        phase: Phase | None = None,
        element_guid: str | None = None,
        xpath: str | None = None,
        value: str | None = None,
        stb_element: StBridgeElement | None = None,
        attr_name: str | None = None,
        ref_element_guid: str | None = None,
        ref_xpath: str | None = None,
        ref_value: str | None = None,
        ref_stb_element: StBridgeElement | None = None,
        ref_attr_name: str | None = None,
    ) -> None:
        if severity >= Severity.ERROR:
            self.has_errors = True
        self._reporter._emit(
            severity,
            message,
            code=code,
            phase=phase,
            element_guid=element_guid,
            xpath=xpath,
            value=value,
            stb_element=stb_element,
            attr_name=attr_name,
            ref_element_guid=ref_element_guid,
            ref_xpath=ref_xpath,
            ref_value=ref_value,
            ref_stb_element=ref_stb_element,
            ref_attr_name=ref_attr_name,
        )


class StrengthConcreteValidator(BaseValidator):
    def validate(self, ctx: ValidationContext) -> bool:
        stb: StBridgeRoot = ctx.obj()
        if not isinstance(stb, _StBridgeLike):
            ctx.reporter.info(
                "StBridge形式ではないため、コンクリート強度のチェックは省略します",
                code=Code.PROGRESS_INFO,
                phase=Phase.VALIDATE,
            )
            return True
        stb_common: _StbCommonLike | None = stb.stb_common_or_none
        if stb_common is not None and stb_common.strength_concrete_or_none is not None:
            return True
        stb_model: _StbModelLike | None = stb.stb_model_or_none
        if stb_model is None or stb_model.stb_members_or_none is None:
            return True
        try:
            version: Version = Version(stb.version)
        except (NoneAccessError, NotImplementedError):
            ctx.reporter.info(
                "バージョンを取得できないため、コンクリート強度のチェックを省略します",
                code=Code.SCHEMA_ERROR,
                phase=Phase.VALIDATE,
            )
            return True
        if version < V2_0_2:
            ctx.reporter.info(
                "ST-Bridge 2.0.2未満のため、コンクリート強度のチェックを省略します",
                code=Code.VERSION_UNSUPPORTED,
                phase=Phase.VALIDATE,
            )
            return True

        from ....membership._internal.strength_concrete import (
            StrengthConcreteResolver,
            StrengthConcreteSource,
        )

        reporter: _HasErrorReporter = _HasErrorReporter(ctx.reporter)
        try:
            resolver: StrengthConcreteResolver = StrengthConcreteResolver(
                stb, repository=ctx.repository(), reporter=reporter
            )
        except NoneAccessError as error:
            reporter.info(
                "階の判定に必要な要素がないため、"
                f"コンクリート強度のチェックは省略します: {error}",
                code=Code.SPECIFICATION_INFO,
                phase=Phase.VALIDATE,
            )
            return not reporter.has_errors
        try:
            for member, strength in resolver.iter_members(only_concrete=True):
                if strength.source is StrengthConcreteSource.UNKNOWN:
                    part = strength.foundation_column_part
                    suffix: str = f"（{part.value}）" if part is not None else ""
                    target = (
                        strength.pile_section_element
                        if strength.pile_section_element is not None
                        else member
                    )
                    reporter.error(
                        "コンクリート強度が、部材・断面・階・全体の"
                        f"どこにも設定されていません{suffix}",
                        code=Code.SCHEMA_ERROR,
                        phase=Phase.VALIDATE,
                        stb_element=target,
                        attr_name=_STRENGTH_CONCRETE_ATTR_NAME
                        if _STRENGTH_CONCRETE_ATTR_NAME in target._fields
                        else None,
                    )
        except (NoneAccessError, ReferenceElementNotFoundError, SchemaError) as error:
            reporter.error(
                f"コンクリート強度を取得できません: {error}",
                code=Code.SCHEMA_ERROR,
                phase=Phase.VALIDATE,
            )
        return not reporter.has_errors
