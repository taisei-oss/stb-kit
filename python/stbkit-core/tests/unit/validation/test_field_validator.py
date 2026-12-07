# Copyright 2025-2026 TAISEI CORPORATION
# SPDX-License-Identifier: MPL-2.0
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

from stbkit.core.data_model.stb_v2_1_0 import StbNode, StbNodeIdOrder, StBridge
from stbkit.core.stb_io import loads
from stbkit.core.stb_reporting import CollectingReporter
from stbkit.core.validation._internal.schema_validator import FieldValidator


def test_field_required_invalid() -> None:
    node: StbNode = StbNode()

    reporter: CollectingReporter = CollectingReporter()
    assert not FieldValidator.validate_element(node, reporter)
    assert len(reporter.report) == 5
    assert not reporter.is_valid()


def test_field_required_valid() -> None:
    node: StbNode = StbNode(id=1, x=0.0, y=0.0, z=0.0, kind="ON_GRID")

    reporter: CollectingReporter = CollectingReporter()
    assert FieldValidator.validate_element(node, reporter)
    assert len(reporter.report) == 0
    assert reporter.is_valid()


def test_field_choice_invalid() -> None:
    stb = loads(
        """<?xml version="1.0" encoding="UTF-8"?>
<ST_BRIDGE xmlns="https://www.building-smart.or.jp/dl" version="2.1.0">
<StbModel><StbNodes>
<StbNode id="1" X="0" Y="0" Z="0" kind="INVALID_KIND" />
</StbNodes></StbModel>
</ST_BRIDGE>"""
    )
    assert isinstance(stb, StBridge)
    node: StbNode = stb.stb_model.stb_nodes.stb_node[0]

    reporter: CollectingReporter = CollectingReporter()
    assert not FieldValidator.validate_element(node, reporter)
    assert len(reporter.report) == 1
    assert not reporter.is_valid()


def test_content_invalid() -> None:
    order: StbNodeIdOrder = StbNodeIdOrder()

    reporter: CollectingReporter = CollectingReporter()
    assert not FieldValidator.validate_element(order, reporter)
    assert len(reporter.report) == 1


def test_content_valid() -> None:
    order: StbNodeIdOrder = StbNodeIdOrder()
    order.content = [1, 2, 3]

    reporter: CollectingReporter = CollectingReporter()
    assert FieldValidator.validate_element(order, reporter)
    assert len(reporter.report) == 0
