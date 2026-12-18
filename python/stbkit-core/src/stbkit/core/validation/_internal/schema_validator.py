# Copyright 2025-2026 TAISEI CORPORATION
# SPDX-License-Identifier: MPL-2.0
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

import math
import os
from collections.abc import Iterator
from pathlib import Path
from typing import Any, ClassVar

from ..._internal import constants
from ..._internal.name_converter import private_field_name
from ..._internal.optional_dependencies.xmlschema_validator import (
    validate_by_xsd,
)
from ...data_model._internal.stb_types import DataType
from ...data_model.common import StBridgeElement, StBridgeRoot, _FieldKind
from ...stb_exceptions import ReferenceElementNotFoundError, SchemaError
from ...stb_reporting import Code, Phase, Reporter
from .common import BaseValidator, CompositeValidator, ValidationContext
from .validators.axes_validator import ParallelAxisValidator
from .validators.strength_concrete_validator import StrengthConcreteValidator


def _uses_xsd(*, xsd_path: Path | None, require_xsd: bool) -> bool:
    """XSDによるスキーマチェックを実行するかどうか。

    XSDを明示的に指定した場合は、require_xsdによらずXSDチェックを実施する。
    """
    return xsd_path is not None or require_xsd


class FieldValidator(BaseValidator):
    """field_infoによるチェック"""

    def validate(self, ctx: ValidationContext) -> bool:
        return FieldValidator.validate_element(
            obj=ctx.obj(),
            reporter=ctx.reporter,
            _report_invalid_values=ctx._report_invalid_values,
            use_xsd=ctx._use_xsd,
        )

    @staticmethod
    def validate_element(
        obj: StBridgeElement,
        reporter: Reporter,
        *,
        _report_invalid_values: bool = False,
        use_xsd: bool = False,
    ) -> bool:
        is_valid = True
        # invalid_valueチェック
        if _report_invalid_values:
            ext = obj._extension
            if ext is not None and ext._invalid_values is not None:
                for invalid_value in ext._invalid_values:
                    if invalid_value.is_xsd_invalid and use_xsd:
                        continue
                    reporter.error(
                        message=invalid_value.reason,
                        code=Code.SCHEMA_ERROR,
                        phase=Phase.VALIDATE,
                        xpath=invalid_value.path,
                        value=invalid_value.value,
                        stb_element=obj,
                    )
                    is_valid = False
        for field_name, field_info in obj._fields.items():
            p_field_name = private_field_name(field_name)
            value: Any = getattr(obj, p_field_name)
            # 非数はdouble型なのでスキーマ違反とは言えないが、
            # 問題が生じやすいためinfoで報告する
            if (
                field_info.kind == _FieldKind.ATTRIBUTE
                and field_info.data_type
                in (
                    DataType.FLOAT,
                    DataType.LENGTH,
                    DataType.NON_NEGATIVE_LENGTH,
                    DataType.ANGLE,
                    DataType.RATIO,
                )
                and value is not None
                and not math.isfinite(value)
            ):
                reporter.info(
                    message=f"属性[{obj._xml_name(field_name)}]の値[{value}]が無限大またはNaNです",
                    code=Code.SCHEMA_ERROR,
                    phase=Phase.VALIDATE,
                    stb_element=obj,
                    attr_name=field_name,
                    value=value,
                )
            elif (
                field_info.kind == _FieldKind.CONTENT
                and field_info.data_type == DataType.MONOLIST_LENGTH
                and value is not None
                and any(not math.isfinite(item) for item in value)
            ):
                reporter.info(
                    message=f"要素[{obj._xml_name()}]の内容[{value}]に無限大またはNaNが含まれています",
                    code=Code.SCHEMA_ERROR,
                    phase=Phase.VALIDATE,
                    stb_element=obj,
                    attr_name=field_name,
                    value=value,
                )
            if use_xsd:
                if field_info.kind == _FieldKind.ELEMENT:
                    if isinstance(value, StBridgeElement):
                        children = [value]
                    elif isinstance(value, list):
                        children = value
                    else:
                        continue
                    for child in children:
                        if isinstance(child, StBridgeElement):
                            is_valid &= FieldValidator.validate_element(
                                child,
                                reporter,
                                _report_invalid_values=_report_invalid_values,
                                use_xsd=True,
                            )
                continue
            match field_info.kind:
                case _FieldKind.ATTRIBUTE:
                    if value is None:
                        if field_info.required:
                            msg = f"必須属性[{obj._xml_name(field_name)}]がnullです"
                            if (
                                obj._extension is not None
                                and obj._extension._invalid_values is not None
                                and any(
                                    invalid_value.kind == _FieldKind.ATTRIBUTE
                                    and invalid_value.key == field_name
                                    for invalid_value in obj._extension._invalid_values
                                )
                            ):
                                msg = f"不正値を退避したため、{msg}"
                            reporter.warning(
                                message=msg,
                                code=Code.SCHEMA_ERROR,
                                phase=Phase.VALIDATE,
                                stb_element=obj,
                                attr_name=field_name,
                            )
                            is_valid = False
                    else:
                        choice_value: str = (
                            str(int(value))
                            if field_info.data_type == DataType.INT_ENUM
                            and isinstance(value, int)
                            else value
                        )
                        if (
                            field_info.choices
                            and choice_value not in field_info.choices
                        ):
                            reporter.warning(
                                message=(
                                    f"属性[{obj._xml_name(field_name)}]の値[{value}]が不正です。"
                                    f"許容値: {field_info.choices}"
                                ),
                                code=Code.SCHEMA_ERROR,
                                phase=Phase.VALIDATE,
                                stb_element=obj,
                                attr_name=field_name,
                                value=value,
                                ref_value=str(field_info.choices),
                            )
                            is_valid = False
                case _FieldKind.CONTENT:
                    if value is None or (isinstance(value, list) and not value):
                        reporter.warning(
                            message=f"要素[{obj._xml_name()}]の内容がありません",
                            code=Code.SCHEMA_ERROR,
                            phase=Phase.VALIDATE,
                            stb_element=obj,
                            attr_name=field_name,
                            value="",
                        )
                        is_valid = False
                case _FieldKind.ELEMENT:
                    if field_info.max_occurs == 1:
                        if value is None and field_info.min_occurs == 1:
                            reporter.warning(
                                message=f"必須要素[{obj._xml_name(field_name)}]の最小回数は1です",
                                code=Code.SCHEMA_ERROR,
                                phase=Phase.VALIDATE,
                                stb_element=obj,
                                attr_name=field_name,
                            )
                            is_valid = False
                        if isinstance(value, StBridgeElement):
                            is_valid &= FieldValidator.validate_element(
                                value,
                                reporter,
                                _report_invalid_values=_report_invalid_values,
                            )
                    else:
                        if not isinstance(value, list):
                            raise AssertionError(
                                f"{obj.__class__.__name__}の[{field_name}]の値がリストではありません"
                            )
                        else:
                            if (
                                field_info.min_occurs is not None
                                and len(value) < field_info.min_occurs
                            ):
                                reporter.warning(
                                    message=(f"最小回数は{field_info.min_occurs}です"),
                                    code=Code.SCHEMA_ERROR,
                                    phase=Phase.VALIDATE,
                                    stb_element=obj,
                                    attr_name=field_name,
                                    value=str(len(value)),
                                    ref_value=f">={field_info.min_occurs}",
                                )
                                is_valid = False
                            if (
                                field_info.max_occurs is not None
                                and len(value) > field_info.max_occurs
                            ):
                                reporter.warning(
                                    message=(f"最大回数は{field_info.max_occurs}です"),
                                    code=Code.SCHEMA_ERROR,
                                    phase=Phase.VALIDATE,
                                    stb_element=obj,
                                    attr_name=field_name,
                                    value=str(len(value)),
                                    ref_value=f"<={field_info.max_occurs}",
                                )
                                is_valid = False
                            for item in value:
                                if isinstance(item, StBridgeElement):
                                    is_valid &= FieldValidator.validate_element(
                                        item,
                                        reporter,
                                        _report_invalid_values=_report_invalid_values,
                                    )
                                else:
                                    raise TypeError(
                                        f"{obj.__class__.__name__}の[{field_name}]の要素がStBridgeElementではありません"
                                    )
        return is_valid


class ReferenceValidator(BaseValidator):
    """キーの一意性と参照先の存在をチェックする。"""

    def validate(self, ctx: ValidationContext) -> bool:
        stb: StBridgeRoot = ctx.obj()
        repository = ctx.repository()
        elements: list[StBridgeElement] = list(self._iter_elements(stb))
        is_valid: bool = True

        seen_keys: dict[
            tuple[frozenset[type[StBridgeElement]], int | str],
            StBridgeElement,
        ] = {}
        for element in elements:
            key_field_name: str | None = repository._key_field_names.get(type(element))
            if key_field_name is not None:
                key_value: Any = getattr(element, private_field_name(key_field_name))
                if isinstance(key_value, (int, str)):
                    key_types: frozenset[type[StBridgeElement]] = frozenset(
                        (type(element),)
                    )
                    for group in repository._ref_map.unique_key_groups:
                        if type(element) in group:
                            key_types = group
                            break
                    key = (key_types, key_value)
                    ref_element: StBridgeElement | None = seen_keys.get(key)
                    if ref_element is not None:
                        ctx.reporter.warning(
                            message=(
                                f"キー属性[{key_field_name}]の値[{key_value}]が重複しています"
                            ),
                            code=Code.SCHEMA_ERROR,
                            phase=Phase.VALIDATE,
                            stb_element=element,
                            attr_name=key_field_name,
                            value=str(key_value),
                            ref_stb_element=ref_element,
                            ref_attr_name=key_field_name,
                            ref_value=str(key_value),
                        )
                        is_valid = False
                    else:
                        seen_keys[key] = element

            for ref_field_name in repository._reference_field_names(element):
                ref_value: Any = getattr(element, private_field_name(ref_field_name))
                if ref_value is None:
                    # StbNodeはON_GRID,OTHER以外の場合はid_memberが必要
                    # 仕様書 v2.1.1 p.4-3,4-4
                    if (
                        element._xml_name() == "StbNode"
                        and hasattr(element, "kind_or_none")
                        and element.kind_or_none not in ("ON_GRID", "OTHER", None)
                    ):
                        ctx.reporter.error(
                            message="StbNodeのkindがON_GRID,OTHER以外の場合はid_memberが必要です",
                            code=Code.SCHEMA_ERROR,
                            phase=Phase.VALIDATE,
                            stb_element=element,
                            attr_name="id_member",
                            value=None,
                        )
                        is_valid = False
                    continue
                else:
                    # StbNodeはON_GRIDの場合はid_memberを指定しない
                    # 仕様書 v2.1.1 p.4-4
                    if (
                        element._xml_name() == "StbNode"
                        and hasattr(element, "kind_or_none")
                        and element.kind_or_none == "ON_GRID"
                    ):
                        ctx.reporter.error(
                            message="StbNodeのkindがON_GRIDの場合はid_memberを指定しません",
                            code=Code.SCHEMA_ERROR,
                            phase=Phase.VALIDATE,
                            stb_element=element,
                            attr_name="id_member",
                            value=str(ref_value),
                        )
                        is_valid = False
                        continue
                try:
                    repository._deref_field(element, ref_field_name)
                except ReferenceElementNotFoundError as e:
                    ctx.reporter.warning(
                        message=(
                            f"{type(element).__name__}.{ref_field_name}の参照先が"
                            f"見つかりません: {e}"
                        ),
                        # 仕様違反なのでスキーマエラーとして扱う
                        code=Code.SCHEMA_ERROR,
                        phase=Phase.VALIDATE,
                        stb_element=element,
                        attr_name=ref_field_name,
                        value=str(ref_value),
                    )
                    is_valid = False
                except SchemaError as e:
                    # StbNodeのkindがOTHERの場合のid_memberの扱いは
                    # 下記で議論中のためinfoとする
                    # https://github.com/taisei-oss/stb-kit/discussions/4
                    if (
                        element._xml_name() == "StbNode"
                        and hasattr(element, "kind_or_none")
                        and element.kind_or_none == "OTHER"
                        and ref_field_name == "id_member"
                    ):
                        ctx.reporter.info(
                            message=(
                                'kind="OTHER"のStbNodeにid_memberが設定されています: '
                                f"{ref_value}"
                            ),
                            code=Code.SPECIFICATION_INFO,
                            phase=Phase.VALIDATE,
                            stb_element=element,
                            attr_name=ref_field_name,
                            value=str(ref_value),
                        )
                        continue
                    ctx.reporter.warning(
                        message=e.message,
                        code=Code.SCHEMA_ERROR,
                        phase=Phase.VALIDATE,
                        stb_element=element,
                        attr_name=ref_field_name,
                        value=str(ref_value),
                    )
                    is_valid = False

        return is_valid

    @classmethod
    def _iter_elements(cls, element: StBridgeElement) -> Iterator[StBridgeElement]:
        yield element
        for field_name, field_info in element._fields.items():
            if field_info.kind is not _FieldKind.ELEMENT:
                continue
            value: Any = getattr(element, private_field_name(field_name))
            if isinstance(value, StBridgeElement):
                yield from cls._iter_elements(value)
            elif isinstance(value, list):
                for item in value:
                    if isinstance(item, StBridgeElement):
                        yield from cls._iter_elements(item)


class EmptyValueValidator(BaseValidator):
    """空文字列のチェック。XSDチェックでは検出されないため別途実施する。"""

    def validate(self, ctx: ValidationContext) -> bool:
        return EmptyValueValidator.validate_element(
            obj=ctx.obj(), reporter=ctx.reporter
        )

    @staticmethod
    def validate_element(obj: StBridgeElement, reporter: Reporter) -> bool:
        result: bool = True
        for field_name, field_info in obj._fields.items():
            p_field_name = private_field_name(field_name)
            value: Any = getattr(obj, p_field_name)
            if (
                field_info.kind == _FieldKind.ATTRIBUTE
                and isinstance(value, str)
                and value == ""
            ):
                reporter.error(
                    message=f"要素[{obj._xml_name(field_name)}]の値がemptyです",
                    code=Code.SCHEMA_ERROR,
                    phase=Phase.VALIDATE,
                    stb_element=obj,
                    attr_name=field_name,
                )
                result = False
            elif field_info.kind == _FieldKind.ELEMENT and isinstance(
                value, StBridgeElement
            ):
                if not EmptyValueValidator.validate_element(value, reporter):
                    result = False
            elif field_info.kind == _FieldKind.ELEMENT and isinstance(value, list):
                for item in value:
                    if isinstance(
                        item, StBridgeElement
                    ) and not EmptyValueValidator.validate_element(item, reporter):
                        result = False
            elif (
                field_info.kind == _FieldKind.CONTENT
                and isinstance(value, str)
                and value == ""
            ):
                reporter.error(
                    message="要素の内容の値がemptyです",
                    code=Code.SCHEMA_ERROR,
                    phase=Phase.VALIDATE,
                    stb_element=obj,
                    attr_name=field_name,
                )
                result = False
        return result


class XsdSchemaValidator(BaseValidator):
    """XSDによるスキーマチェック"""

    _env_var_mapping: ClassVar[dict[str, str]] = {
        "2.0.0": constants.ENV_NAME_SCHEMA_PATH_STB_V2_0_0,
        "2.0.1": constants.ENV_NAME_SCHEMA_PATH_STB_V2_0_1,
        "2.0.2": constants.ENV_NAME_SCHEMA_PATH_STB_V2_0_2,
        "2.1.0": constants.ENV_NAME_SCHEMA_PATH_STB_V2_1_0,
        "2.1.1": constants.ENV_NAME_SCHEMA_PATH_STB_V2_1_1,
    }

    def __init__(
        self,
        *,
        xsd_path: Path | None = None,
        require_xsd: bool,
        exclude_legal_extensions: bool = False,
    ) -> None:
        self._xsd_path: Path | None = xsd_path
        self._require_xsd: bool = require_xsd
        self._exclude_legal_extensions: bool = exclude_legal_extensions

    def validate(self, ctx: ValidationContext) -> bool:
        if self._xsd_path is not None:
            return validate_by_xsd(
                self._xsd_path,
                ctx,
                require_xsd=self._require_xsd,
                exclude_legal_extensions=self._exclude_legal_extensions,
            )

        version: str
        if ctx._stb is not None:
            version = ctx._stb.version
        elif ctx._xml is not None:
            # 読み込み時の循環参照を避けるため、遅延インポートする。
            from ...stb_io._internal.loader import _detect_version

            version = _detect_version(ctx._xml)
        else:
            ctx.reporter.error(
                message="STBridgeオブジェクトもXML文字列も提供されていません。スキーマバリデーションを実行できません。",
                code=Code.SCHEMA_ERROR,
                phase=Phase.VALIDATE,
            )
            return False
        if version not in self._env_var_mapping:
            ctx.reporter.error(
                message=f"STBridgeバージョン[{version}]のxsdチェックは対応していません。",
                code=Code.SCHEMA_ERROR,
                phase=Phase.VALIDATE,
            )
            return not self._require_xsd
        xsd_path: Path | None = self.get_xsd_path_for_version(version)
        if xsd_path is None:
            ctx.reporter.error(
                message=(
                    f"STBridgeバージョン[{version}]に対応するXSDファイルが見つかりません。"
                    f"環境変数[{self._env_var_mapping[version]}]にXSDファイルのパスを設定してください。"
                ),
                code=Code.SCHEMA_ERROR,
                phase=Phase.VALIDATE,
            )
            return not self._require_xsd
        return validate_by_xsd(
            xsd_path,
            ctx,
            require_xsd=self._require_xsd,
            exclude_legal_extensions=self._exclude_legal_extensions,
        )

    @classmethod
    def get_xsd_path_for_version(cls, version: str) -> Path | None:
        env_var_name: str | None = cls._env_var_mapping.get(version)
        if env_var_name:
            xsd_path_str = os.getenv(env_var_name)
            if xsd_path_str:
                return Path(xsd_path_str)
        return None


class SchemaValidator(CompositeValidator):
    """総合的なスキーマチェックを行うためのばりでーたー。XSDで検出されないエラー検出も含む"""

    def __init__(
        self,
        *,
        xsd_path: Path | None = None,
        require_xsd: bool = False,
        exclude_legal_extensions: bool = False,
    ) -> None:
        validators: list[BaseValidator] = []
        if _uses_xsd(xsd_path=xsd_path, require_xsd=require_xsd):
            validators.append(
                XsdSchemaValidator(
                    xsd_path=xsd_path,
                    require_xsd=require_xsd,
                    exclude_legal_extensions=exclude_legal_extensions,
                )
            )
        validators.append(FieldValidator())
        validators.append(EmptyValueValidator())
        validators.append(ReferenceValidator())
        validators.append(ParallelAxisValidator())
        validators.append(StrengthConcreteValidator())
        super().__init__(validators)
