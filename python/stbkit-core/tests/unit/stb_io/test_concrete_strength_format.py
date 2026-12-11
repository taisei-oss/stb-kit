# Copyright 2026 TAISEI CORPORATION
# SPDX-License-Identifier: MPL-2.0
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

from typing import Any

import pytest
from stbkit.testutils.data_model_sample.v2_1_1 import v2_1_1_minimum as minimum

from stbkit.core.data_model.common import StBridgeRoot
from stbkit.core.data_model.stb_v2_1_1 import VERSION, StbCommon, StBridge
from stbkit.core.serialization import from_dict, to_dict
from stbkit.core.stb_exceptions import SchemaError, TypeMismatchError
from stbkit.core.stb_io import dumps, loads
from stbkit.core.stb_reporting import CollectingReporter, Severity


@pytest.mark.parametrize(
    ("value", "expected", "invalid"),
    [
        ("FC18", "FC18", False),
        ("LC21", "LC21", False),
        ("FC24.0", "FC24.0", False),
        ("Fc27", "FC27", True),
        ("fc 30", "FC30", True),
        ("lc33.0", "LC33.0", True),
        ("36", "FC36", True),
        ("39.0", "FC39.0", True),
        ("A24", None, True),
        ("FC", None, True),
        ("", None, True),
    ],
)
@pytest.mark.parametrize("source", ["xml", "dict"])
def test_load_strength_concrete(
    value: str, expected: str | None, invalid: bool, source: str
) -> None:
    stb: StBridge = minimum()
    reporter = CollectingReporter()
    if source == "xml":
        xml: str = dumps(stb).replace(
            "<StbCommon ", f'<StbCommon strength_concrete="{value}" '
        )
        result: StBridge = loads(xml, version=VERSION, reporter=reporter)
    else:
        data: dict[str, Any] = to_dict(stb)
        data["ST_BRIDGE"]["StbCommon"]["strength_concrete"] = value
        loaded_stb: StBridgeRoot = from_dict(data, reporter=reporter)
        assert isinstance(loaded_stb, StBridge)
        result = loaded_stb
    common: StbCommon = result.stb_common
    assert common.strength_concrete_or_none == expected
    if not invalid:
        assert not reporter.report
        return
    assert len(reporter.report) == 1
    assert reporter.report[0].severity == Severity.ERROR
    assert reporter.report[0].value == value
    assert common._extension is not None
    invalid_values = common._extension._invalid_values
    assert invalid_values is not None and len(invalid_values) == 1
    assert invalid_values[0].value == value
    assert invalid_values[0].is_xsd_invalid is False
    output = dumps(result, reporter=CollectingReporter())
    if expected is None:
        assert "strength_concrete=" not in output
    else:
        assert f'strength_concrete="{expected}"' in output


def test_setter_strength_concrete() -> None:
    stb = minimum()
    # 正しい値
    for value in ("FC21", "LC24", "FC27.0"):
        stb.stb_common.strength_concrete = value
        assert stb.stb_common.strength_concrete == value
    stb.stb_common.strength_concrete_or_none = None
    for value in ("FC21", "LC24", "FC27.0"):
        stb.stb_common.strength_concrete_or_none = value
        assert stb.stb_common.strength_concrete_or_none == value
    for value in ("FC21", "LC24", "FC27.0"):
        common = StbCommon(
            project_name="test", app_name="test", strength_concrete=value
        )
        assert common.strength_concrete == value
    int_value: Any = 24
    with pytest.raises(TypeMismatchError):
        stb.stb_common.strength_concrete = int_value
    stb.stb_common.strength_concrete_or_none = None
    for invalid_value in ("Fc21", "24", "FC 30", "FC", ""):
        with pytest.raises(SchemaError):
            stb.stb_common.strength_concrete = invalid_value
        assert stb.stb_common.strength_concrete_or_none is None
        with pytest.raises(SchemaError):
            StbCommon(
                project_name="test", app_name="test", strength_concrete=invalid_value
            )
