# Copyright 2026 TAISEI CORPORATION
# SPDX-License-Identifier: MPL-2.0
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

import copy
from contextlib import ExitStack
from importlib import import_module
from typing import Any, Final
from unittest.mock import patch

import pytest
import stbkit.core._internal.constants
import stbkit.core.stb_io._internal.serializer
from freezegun import freeze_time
from stbkit.core.data_model.common import StBridgeRoot
from stbkit.core.stb_io._internal.xml_io import load
from stbkit.core.stb_reporting import (
    Code,
    CollectingReporter,
    Phase,
    Severity,
    get_reporter,
)
from stbkit.testutils.fixture_repository import (
    ConversionNodeSpec,
    FixtureFormat,
    RoundTripSpec,
)
from stbkit.testutils.golden_runner import (
    RunContext,
    run_conversion_node_spec,
    run_roundtrip_dict_spec,
    run_roundtrip_spec,
    run_schema_check_line_count_spec,
    run_schema_check_spec,
)
from stbkit.testutils.patches import IncrementalUUID
from stbkit.tools._internal.stb_repair._common import get_repair_defaults
from stbkit.tools._internal.stb_repair._stb_repair import repair_stb
from stbkit.tools.converters._internal.pipeline.data import _DataFormat

PATCHES: Final[tuple[tuple[Any, str, str], ...]] = (
    (stbkit.core._internal.constants, "PACKAGE_VERSION", "0.0.0"),
    (stbkit.core.stb_io._internal.serializer, "PACKAGE_VERSION", "0.0.0"),
)


def _set_patch(monkeypatch: pytest.MonkeyPatch) -> None:
    for module, attr_name, value in PATCHES:
        monkeypatch.setattr(module, attr_name, value)


@freeze_time("2026-09-11 12:00:00")  # IFC出力の日時を固定
def test_conversions(
    spec: ConversionNodeSpec, run_context: RunContext, monkeypatch: pytest.MonkeyPatch
) -> None:
    if FixtureFormat.IFC4 in spec.route_formats:
        # ifcopenshell.guidを使うとguidの利用カウントが増えてしまうため、
        # UUIDモック適用前に読み込んでおいてカウンタが増えるのを防ぐ。
        import_module("ifcopenshell.guid")

    inc_uuid = IncrementalUUID()
    _set_patch(monkeypatch)
    with ExitStack() as stack:
        for target in IncrementalUUID.TARGETS:
            stack.enter_context(patch(target, inc_uuid))
        run_conversion_node_spec(spec, context=run_context)


def test_roundtrip_stb_v202(
    spec: RoundTripSpec, monkeypatch: pytest.MonkeyPatch
) -> None:
    _set_patch(monkeypatch)
    run_roundtrip_spec(spec)


def test_roundtrip_stb_v210(
    spec: RoundTripSpec, monkeypatch: pytest.MonkeyPatch
) -> None:
    _set_patch(monkeypatch)
    run_roundtrip_spec(spec)


def test_roundtrip_stb_v2_1_1(
    spec: RoundTripSpec, monkeypatch: pytest.MonkeyPatch
) -> None:
    _set_patch(monkeypatch)
    run_roundtrip_spec(spec)


def test_roundtrip_dict_stb_v210(
    spec: RoundTripSpec, monkeypatch: pytest.MonkeyPatch
) -> None:
    _set_patch(monkeypatch)
    run_roundtrip_dict_spec(spec)


def test_roundtrip_dict_stb_v2_1_1(
    spec: RoundTripSpec, monkeypatch: pytest.MonkeyPatch
) -> None:
    _set_patch(monkeypatch)
    run_roundtrip_dict_spec(spec)


@pytest.mark.requires_xsd
def test_schema_check(
    spec: RoundTripSpec, run_context: RunContext, monkeypatch: pytest.MonkeyPatch
) -> None:
    run_schema_check_spec(spec, context=run_context, use_xsd=True)


def test_schema_check_no_xsd(
    spec: RoundTripSpec, run_context: RunContext, monkeypatch: pytest.MonkeyPatch
) -> None:
    run_schema_check_spec(spec, context=run_context, use_xsd=False)


def test_schema_check_line_count(spec: RoundTripSpec) -> None:
    run_schema_check_line_count_spec(spec)


@pytest.mark.requires_ifcopenshell
def test_ifc_validate(
    spec: RoundTripSpec, run_context: RunContext, monkeypatch: pytest.MonkeyPatch
) -> None:
    import ifcopenshell
    import ifcopenshell.validate
    from ifcopenshell.validate import json_logger

    if spec.format.to_data_format_set().format != _DataFormat.IFC:
        raise NotImplementedError("スキーマチェックはIFC形式のみ行います。")
    ifc_file = ifcopenshell.open(spec.source_path)
    logger = json_logger()  # type: ignore[no-untyped-call]
    ifcopenshell.validate.validate(ifc_file, logger)
    reporter = get_reporter()
    for issue in logger.statements:
        reporter.error(str(issue), code=Code.SCHEMA_ERROR, phase=Phase.VALIDATE)
        raise RuntimeError("IFCがスキーマ違反です")


def test_stb_repair(spec: RoundTripSpec) -> None:
    """修復のテスト

    修復でエラーが発生しないことをチェックする。
    仕様違反のないSTBデータは修復後も変更されないことをチェックする。
    """
    if spec.format.to_data_format_set().format != _DataFormat.STB:
        raise NotImplementedError("修復テストはST-Bridge形式のみ行います。")
    reporter: CollectingReporter = CollectingReporter()
    stb: StBridgeRoot = load(spec.source_path, reporter=reporter)
    original_stb: StBridgeRoot = copy.deepcopy(stb)
    is_valid: bool = reporter.is_valid(min_level=Severity.INFO)
    repair_stb(stb, reporter=reporter, defaults=get_repair_defaults())
    if is_valid:
        assert stb == original_stb
