# Copyright 2026 TAISEI CORPORATION
# SPDX-License-Identifier: MPL-2.0
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

from decimal import Decimal
from typing import Any
from uuid import UUID


def any_to_xml_str(value: Any) -> str:
    if isinstance(value, UUID):
        # 根拠: ST-Bridge v2.1.1 仕様書 1.7節
        return value.hex
    if isinstance(value, bool):
        # 根拠: ST-Bridge v2.1.1 仕様書 1.5節
        return "true" if value else "false"
    if isinstance(value, float):
        # 根拠: ST-Bridge v2.1.1 仕様書 1.5節
        s: str = repr(value)
        if "e" in s.lower():
            return format(Decimal(repr(value)), "f")
        elif "inf" in s.lower() or "nan" in s.lower():
            return s.replace("inf", "INF").replace("nan", "NaN")
        else:
            return s
    return str(value)
