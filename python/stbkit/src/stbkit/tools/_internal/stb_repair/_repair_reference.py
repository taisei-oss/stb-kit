# Copyright 2026 TAISEI CORPORATION
# SPDX-License-Identifier: MPL-2.0
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""参照の修復

参照切れを起こしている際に、任意項目であれば削除する。
"""

from stbkit.core.data_model.common import StBridgeElement, _FieldInfo, _FieldKind
from stbkit.core.stb_exceptions import ReferenceElementNotFoundError, SchemaError
from stbkit.core.stb_reporting import Code, Phase

from ._common import RepairContext


def repair_reference(element: StBridgeElement, /, *, context: RepairContext) -> None:
    if element._xml_name() == "StbNode":
        # StbNodeの参照は別途修復のためここでは修復しない
        return
    repo = context.repo
    for ref_field_name in repo._reference_field_names(element):
        try:
            repo._deref_field(element, ref_field_name)
        except (ReferenceElementNotFoundError, SchemaError) as e:
            fi: _FieldInfo | None = element._fields.get(ref_field_name)
            if (
                fi is None
                or fi.kind is not _FieldKind.ATTRIBUTE
                or fi.required
                or element._get_attribute(ref_field_name) is None
            ):
                continue
            context.reporter.warning(
                message=(
                    f"{type(element).__name__}.{ref_field_name}の参照先が"
                    f"見つからないため、削除します: {e}".replace("\n", " ")
                ),
                code=Code.REPAIR_LOG,
                phase=Phase.REPAIR,
                stb_element=element,
                attr_name=ref_field_name,
                value=str(element._get_attribute(ref_field_name)),
            )
            element._set_attribute(ref_field_name, None)
