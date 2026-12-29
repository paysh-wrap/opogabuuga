"""D253 loss steps (risk/strategy_sizing.loss_step_contracts)."""

from decimal import Decimal as D

import pytest

from app.risk.strategy_sizing import loss_step_contracts


@pytest.mark.parametrize(
    ("cushion", "n"),
    [(3500, 3), (3000, 3), (1901, 3), (1900, 2), (801, 2), (800, 1), (500, 1), (0, 1), (-50, 1)],
)
def test_one_third_less_per_full_step(cushion, n):
    assert loss_step_contracts(3, D(3000), D(cushion), D(1100)) == n


def test_fast_size_steps_by_thirds():
    assert [loss_step_contracts(10, D(3000), D(3000 - x), D(1100)) for x in (0, 1100, 2200, 2999)] == [10, 6, 3, 3]


def test_never_raises_the_size():
    assert loss_step_contracts(1, D(3000), D(100), D(1100)) == 1
    assert loss_step_contracts(0, D(3000), D(3000), D(1100)) == 0
