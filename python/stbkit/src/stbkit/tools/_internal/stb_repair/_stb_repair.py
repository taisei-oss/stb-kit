# Copyright 2026 TAISEI CORPORATION
# SPDX-License-Identifier: MPL-2.0
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

from typing import Any, Protocol, get_args, runtime_checkable

from stbkit.core._internal.name_converter import private_field_name
from stbkit.core._internal.utils.version_utils import V2_0_2
from stbkit.core.data_model._internal.stb_types import DataType
from stbkit.core.data_model.common import (
    StBridgeElement,
    StBridgeRoot,
    _FieldInfo,
    _FieldKind,
)
from stbkit.core.membership._internal.strength_concrete import (
    StrengthConcreteResolver,
    StrengthConcreteSource,
)
from stbkit.core.stb_exceptions import SchemaError
from stbkit.core.stb_reporting import (
    Code,
    Phase,
    Reporter,
    get_reporter,
)

from . import _stb_v2_0_2_repair, _stb_v2_1_0_repair, _stb_v2_1_1_repair
from ._common import (
    ElementRepairHook,
    RepairContext,
    RepairDefaults,
)
from ._repair_bar_arrangement import (
    _repair_stb_sec_beam_rc,
    repair_stb_sec_foundation_rc,
    repair_stb_sec_slab,
)
from ._repair_node import _repair_node
from ._repair_reference import repair_reference
from ._repair_unknown_section import repair_unknown_section


def _repair_required_length(
    element: StBridgeElement, *, context: RepairContext
) -> None:
    for key, field_info in element._fields.items():
        p_name: str = private_field_name(key)
        if field_info.required and field_info.data_type == DataType.LENGTH:
            value = getattr(element, p_name)
            if value is None or value <= 0:
                context.reporter.warning(
                    message=(
                        f"属性[{key}]の値[{value}]は不正な長さであるため、デフォルト値[{context.defaults.default_length}]に修復します"
                    ),
                    code=Code.REPAIR_LOG,
                    phase=Phase.REPAIR,
                    stb_element=element,
                    attr_name=key,
                )
                element._set_attribute_for_setter(key, context.defaults.default_length)
        elif field_info.required and field_info.data_type == DataType.FLOAT:
            value = getattr(element, p_name)
            if value is None:
                context.reporter.warning(
                    message=(
                        f"属性[{key}]の値がNoneであるため、デフォルト値[{context.defaults.default_float}]に修復します"
                    ),
                    code=Code.REPAIR_LOG,
                    phase=Phase.REPAIR,
                    stb_element=element,
                    attr_name=key,
                )
                element._set_attribute_for_setter(key, context.defaults.default_float)
        if field_info.kind == _FieldKind.ELEMENT:
            child = getattr(element, p_name)
            if isinstance(child, StBridgeElement):
                _repair_required_length(child, context=context)
            elif isinstance(child, list):
                for c in child:
                    if isinstance(c, StBridgeElement):
                        _repair_required_length(c, context=context)


def _default_value_for_field(
    field_info: _FieldInfo, *, defaults: RepairDefaults
) -> Any | None:
    match field_info.data_type:
        case DataType.FLOAT:
            return defaults.default_float
        case DataType.LENGTH | DataType.NON_NEGATIVE_LENGTH:
            return defaults.default_length
        case DataType.STR:
            return defaults.default_string
        case _:
            return None


def _fill_required_attributes(
    element: StBridgeElement, *, context: RepairContext
) -> None:
    for key, field_info in element._fields.items():
        if field_info.kind not in (_FieldKind.ATTRIBUTE, _FieldKind.CONTENT):
            continue
        if not field_info.required:
            continue
        p_name: str = private_field_name(key)
        if getattr(element, p_name) is not None:
            continue
        default_value = _default_value_for_field(field_info, defaults=context.defaults)
        if default_value is None:
            continue
        context.reporter.warning(
            message=(
                f"属性[{key}]が存在しないため、デフォルト値[{default_value}]に修復します"
            ),
            code=Code.REPAIR_LOG,
            phase=Phase.REPAIR,
            stb_element=element,
            attr_name=key,
        )
        element._set_attribute_for_setter(key, default_value)


def _instantiate_child(
    field_info: _FieldInfo, *, context: RepairContext
) -> StBridgeElement | None:
    element_cls = field_info.py_type
    if not isinstance(element_cls, type):
        args = get_args(element_cls)
        if not args or not isinstance(args[0], type):
            return None
        element_cls = args[0]
    if not issubclass(element_cls, StBridgeElement):
        return None
    instance: StBridgeElement = element_cls()
    _fill_required_attributes(instance, context=context)
    return instance


def _repair_occurs(element: StBridgeElement, *, context: RepairContext) -> None:
    for key, field_info in element._fields.items():
        if field_info.kind != _FieldKind.ELEMENT:
            continue
        p_name: str = private_field_name(key)
        value = getattr(element, p_name)
        if field_info.max_occurs == 1:
            if value is None and (field_info.min_occurs or 0) >= 1:
                new_child = _instantiate_child(field_info, context=context)
                if new_child is not None:
                    context.reporter.warning(
                        message=f"必須要素[{key}]が存在しないため追加しました",
                        code=Code.REPAIR_LOG,
                        phase=Phase.REPAIR,
                        stb_element=element,
                    )
                    element._set_attribute_for_setter(key, new_child)
                    value = new_child
            if isinstance(value, StBridgeElement):
                _repair_occurs(value, context=context)
        elif isinstance(value, list):
            if field_info.max_occurs is not None and len(value) > field_info.max_occurs:
                del value[field_info.max_occurs :]
                context.reporter.warning(
                    message=(
                        f"要素[{key}]が最大回数[{field_info.max_occurs}]を"
                        "超過しているため削除しました"
                    ),
                    code=Code.REPAIR_LOG,
                    phase=Phase.REPAIR,
                    stb_element=element,
                )
                element._clear_invalid_value(key)
            if field_info.min_occurs is not None and len(value) < field_info.min_occurs:
                while len(value) < field_info.min_occurs:
                    new_child = _instantiate_child(field_info, context=context)
                    if new_child is None:
                        break
                    value.append(new_child)
                context.reporter.warning(
                    message=(
                        f"要素[{key}]が最小回数[{field_info.min_occurs}]に"
                        "満たないため追加しました"
                    ),
                    code=Code.REPAIR_LOG,
                    phase=Phase.REPAIR,
                    stb_element=element,
                )
                element._clear_invalid_value(key)
            for item in value:
                if isinstance(item, StBridgeElement):
                    _repair_occurs(item, context=context)


_ELEMENT_HOOKS: tuple[ElementRepairHook, ...] = (
    _repair_node,
    repair_unknown_section,
    repair_reference,
)


@runtime_checkable
class _HasStrengthConcrete(Protocol):
    @property
    def strength_concrete_or_none(self) -> str | None: ...

    @strength_concrete_or_none.setter
    def strength_concrete_or_none(self, value: str | None) -> None: ...


def _repair_strength_concrete(*, context: RepairContext) -> None:
    if context.version < V2_0_2:
        return

    stb_common = context.stb._get_attribute("stb_common")
    if (
        isinstance(stb_common, _HasStrengthConcrete)
        and stb_common.strength_concrete_or_none is not None
    ):
        return
    stb_model = context.stb._get_attribute("stb_model")
    if (
        not isinstance(stb_model, StBridgeElement)
        or stb_model._get_attribute("stb_members") is None
    ):
        return
    resolver = StrengthConcreteResolver(
        context.stb, repository=context.repo, reporter=context.reporter
    )
    missing_strength: bool = False
    for _, strength in resolver.iter_members(only_concrete=True):
        if strength.source is StrengthConcreteSource.UNKNOWN:
            missing_strength = True
    if not missing_strength:
        return

    if not isinstance(stb_common, StBridgeElement) or not isinstance(
        stb_common, _HasStrengthConcrete
    ):
        raise SchemaError("StbCommonがありません")
    stb_common.strength_concrete_or_none = context.defaults.strength_concrete
    context.reporter.warning(
        "コンクリート強度が取得できない部材があるため、"
        f"StbCommonのコンクリート強度にデフォルト値[{context.defaults.strength_concrete}]を設定しました",
        code=Code.REPAIR_LOG,
        phase=Phase.REPAIR,
        stb_element=stb_common,
        attr_name="strength_concrete",
    )


def repair_stb(
    stb: StBridgeRoot,
    *,
    defaults: RepairDefaults,
    reporter: Reporter | None = None,
) -> None:
    if reporter is None:
        reporter = get_reporter()
    context: RepairContext = RepairContext(
        stb=stb, defaults=defaults, reporter=reporter
    )
    for element in stb.iter_descendants():
        # 配筋については不正値があった場合、既定値補完などをするより削除したほうが
        # 適切と思われるため、他の修復処理の前に実施する。
        _repair_stb_sec_beam_rc(element, context=context)
        repair_stb_sec_slab(element, context=context)
        repair_stb_sec_foundation_rc(element, context=context)
    _repair_occurs(stb, context=context)
    _repair_required_length(stb, context=context)
    for element in stb.iter_descendants():
        for hook in _ELEMENT_HOOKS:
            hook(element, context=context)
    from stbkit.core.data_model import stb_v2_0_2, stb_v2_1_0, stb_v2_1_1

    match stb:
        case stb_v2_1_1.StBridge():
            _stb_v2_1_1_repair.repair_stb(stb, context=context)
        case stb_v2_1_0.StBridge():
            _stb_v2_1_0_repair.repair_stb(stb, context=context)
        case stb_v2_0_2.StBridge():
            _stb_v2_0_2_repair.repair_stb(stb, context=context)
        case _:
            pass

    _repair_strength_concrete(context=context)
