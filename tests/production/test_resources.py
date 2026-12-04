"""Machine and manpower capacity, checked against hand calculations."""

from decimal import Decimal

import pytest

from atica.core import IncompatibleUnitError, ValidationError
from atica.production import machine_capacity, manpower_capacity


def test_machine_capacity_by_hand():
    # 3 machines x 100/h x 80 % x (8 - 0.5) h = 1800
    r = machine_capacity(3, 100, 8, efficiency_percent=80, setup_time=(30, "min"))
    assert (r.quantity, r.per_resource_quantity, r.productive_time) == (1800, 600, Decimal("7.5"))


def test_rounding_is_per_machine():
    # one machine makes 2.5 units -> 2 whole units; four make 8, not 10
    r = machine_capacity(4, "2.5", 1, rounding="floor")
    assert (r.quantity, r.exact_quantity) == (8, 10)


def test_manpower_capacity_by_hand():
    # 5 workers, 12 min each, 7 productive hours -> 35 units each
    r = manpower_capacity(5, (12, "min"), 8, non_productive_time=1)
    assert (r.quantity, r.per_resource_quantity) == (175, 35)


def test_manpower_efficiency_and_repeating_rate():
    # 1/3 h per unit, 8 h at 50 % -> exactly 12 units
    assert manpower_capacity(1, (20, "min"), 8, efficiency_percent=50, rounding="floor").quantity == 12


def test_all_time_lost_gives_zero_and_a_warning():
    assert machine_capacity(2, 10, 1, setup_time=2).quantity == 0
    r = manpower_capacity(2, 1, 1, non_productive_time=2)
    assert r.quantity == 0 and "Non-productive" in r.warnings[0]


@pytest.mark.parametrize(
    "call",
    [
        lambda: machine_capacity(0, 10, 8),
        lambda: machine_capacity("1.5", 10, 8),
        lambda: machine_capacity(None, 10, 8),
        lambda: machine_capacity(1, 0, 8),
        lambda: machine_capacity(1, 10, -1),
        lambda: machine_capacity(1, 10, 8, efficiency_percent=0),
        lambda: machine_capacity(1, 10, 8, efficiency_percent=101),
        lambda: manpower_capacity(0, 1, 8),
        lambda: manpower_capacity(1, 0, 8),
        lambda: manpower_capacity(1, (1, "kg"), 8),
        lambda: manpower_capacity(1, 1, 8, time_unit="kg"),
        lambda: manpower_capacity(1, 1, 8, non_productive_time=-1),
    ],
)
def test_invalid_input_is_rejected(call):
    with pytest.raises((ValidationError, IncompatibleUnitError)):
        call()
