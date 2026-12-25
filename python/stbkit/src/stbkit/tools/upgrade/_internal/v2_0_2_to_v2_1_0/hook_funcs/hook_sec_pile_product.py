# Copyright 2025-2026 TAISEI CORPORATION
# SPDX-License-Identifier: MPL-2.0
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

from stbkit.core.data_model import stb_v2_0_2, stb_v2_1_0
from stbkit.core.data_model.common import StBridgeElement
from stbkit.core.stb_reporting import Reporter

from ...common import convert_element


def hook_sec_pile_product(
    before: StBridgeElement, after: StBridgeElement, *, reporter: Reporter
) -> None:
    if not isinstance(before, stb_v2_0_2.StbSecPileProduct) or not isinstance(
        after, stb_v2_1_0.StbSecPilePrecast
    ):
        return
    if before.stb_sec_figure_pile_product_or_none is not None:
        after_figure: StBridgeElement | None = convert_element(
            before.stb_sec_figure_pile_product,
            stb_v2_1_0,
            reporter=reporter,
            class_name_table={
                "StbSecFigurePileProduct": "StbSecFigurePilePrecast",
                "StbSecPileProduct_PHC": "StbSecPilePrecast_PHC",
                "StbSecPileProduct_ST": "StbSecPilePrecast_ST",
                "StbSecPileProduct_SC": "StbSecPilePrecast_SC",
                "StbSecPileProduct_PRC": "StbSecPilePrecast_PRC",
                "StbSecPileProduct_CPRC": "StbSecPilePrecast_CPRC",
                "StbSecPileProductNodular_PHC": "StbSecPilePrecastNodular_PHC",
                "StbSecPileProductNodular_PRC": "StbSecPilePrecastNodular_PRC",
                "StbSecPileProductNodular_CPRC": "StbSecPilePrecastNodular_CPRC",
            },
        )
        if isinstance(after_figure, stb_v2_1_0.StbSecFigurePilePrecast):
            conventional: stb_v2_1_0.StbSecPilePrecastConventional = (
                stb_v2_1_0.StbSecPilePrecastConventional(
                    stb_sec_figure_pile_precast=after_figure
                )
            )
            after.stb_sec_pile_precast_conventional = conventional
