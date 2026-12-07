# Copyright 2026 TAISEI CORPORATION
# SPDX-License-Identifier: MPL-2.0
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

from stbkit.testutils.constants import ALL_MODELS

from stbkit.core.validation._internal.validators.axes_validator import (
    _StbAxesLike,
    _StbModelLike,
    _StbNodeIdListLike,
    _StbNodeLike,
    _StbParallelAxesLike,
    _StbParallelAxisLike,
    _StBridgeLike,
)


def test_parallel_axis_validator_protocol() -> None:
    for m in ALL_MODELS:
        assert isinstance(m.StBridge(), _StBridgeLike)
        assert isinstance(m.StbModel(), _StbModelLike)
        assert isinstance(m.StbAxes(), _StbAxesLike)
        assert isinstance(m.StbParallelAxes(), _StbParallelAxesLike)
        assert isinstance(m.StbParallelAxis(), _StbParallelAxisLike)
        assert isinstance(m.StbNodeIdList(), _StbNodeIdListLike)
        assert isinstance(m.StbNode(), _StbNodeLike)
