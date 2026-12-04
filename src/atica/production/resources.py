"""Machine capacity and manpower capacity over a time window.

Both are :func:`~atica.production.production_capacity` for one resource, multiplied by the number of
identical resources.

Assumptions (stated in every result's ``assumptions``)
------------------------------------------------------
* all machines (or workers) are identical and work in parallel, independently of each other;
* each one has the same available time, lost time and efficiency;
* rounding is applied to each machine or worker **before** multiplying, because a unit started on
  one is not finished by another;
* no bottlenecks, learning curve, breakdowns or shift calendar are modelled.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from typing import Any, Optional, Tuple

from ..core.precision import dec
from ..core.results import Result
from ..core.rounding import Rounding
from ..core.validation import positive, whole_number
from ..units import UnitRegistry, default_registry
from .time import CapacityResult, _require_time, duration, production_capacity


@dataclass(frozen=True)
class ResourceCapacity(Result):
    """Result of :func:`machine_capacity` and :func:`manpower_capacity`.

    ``quantity`` is ``resources x per_resource_quantity``; ``exact_quantity`` is the same before rounding.
    ``productive_time`` is the time of **one** machine or worker, in ``time_unit``.
    """

    quantity: Decimal
    exact_quantity: Decimal
    per_resource_quantity: Decimal
    resources: Decimal
    available_time: Decimal
    productive_time: Decimal
    time_unit: str
    efficiency_percent: Decimal
    formula: str
    assumptions: Tuple[str, ...]
    rounding: Rounding = Rounding.NONE
    places: int = 0
    warnings: Tuple[str, ...] = ()


def _combine(
    count: int, one: CapacityResult, formula: str, assumptions: Tuple[str, ...], warnings: Tuple[str, ...]
) -> ResourceCapacity:
    return ResourceCapacity(
        quantity=dec(count * Fraction(one.quantity)),
        exact_quantity=dec(count * Fraction(one.exact_quantity)),
        per_resource_quantity=one.quantity,
        resources=Decimal(count),
        available_time=one.available_time,
        productive_time=one.productive_time,
        time_unit=one.time_unit,
        efficiency_percent=one.efficiency_percent,
        formula=formula,
        assumptions=assumptions,
        rounding=one.rounding,
        places=one.places,
        warnings=warnings,
    )


def machine_capacity(
    machines: Any,
    rate: Any,
    available_time: Any,
    *,
    per: str = "h",
    time_unit: str = "h",
    efficiency_percent: Any = 100,
    setup_time: Any = 0,
    rounding: Any = Rounding.NONE,
    places: int = 0,
    registry: Optional[UnitRegistry] = None,
) -> ResourceCapacity:
    """Units that ``machines`` identical machines can produce in ``available_time``.

    ``quantity = machines x round(rate x efficiency/100 x max(available_time - setup_time, 0))``

    :param machines: whole number of machines (``>= 1``).
    :param rate: units one machine makes per ``per`` at 100 % efficiency (``> 0``).
    :param available_time: time each machine is available, in ``time_unit`` or ``(number, unit)``.
    :param setup_time: setup lost by **each** machine, in ``time_unit`` or ``(number, unit)``.

    >>> str(machine_capacity(4, 250, 8, efficiency_percent=90, rounding="floor").quantity)
    '7200'
    """
    count = whole_number(machines, "machines", minimum=1)
    one = production_capacity(
        rate,
        available_time,
        per=per,
        time_unit=time_unit,
        efficiency_percent=efficiency_percent,
        setup_time=setup_time,
        rounding=rounding,
        places=places,
        registry=registry,
    )
    return _combine(
        count,
        one,
        "quantity = machines x (rate x efficiency/100 x max(available_time - setup_time, 0))",
        (
            "identical machines working in parallel, each at a constant rate",
            "efficiency scales the nominal rate",
            "setup time is lost by every machine and is not scaled by efficiency",
            "rounding is applied per machine",
        ),
        one.warnings,
    )


def manpower_capacity(
    workers: Any,
    time_per_unit: Any,
    available_time: Any,
    *,
    time_unit: str = "h",
    efficiency_percent: Any = 100,
    non_productive_time: Any = 0,
    rounding: Any = Rounding.NONE,
    places: int = 0,
    registry: Optional[UnitRegistry] = None,
) -> ResourceCapacity:
    """Units that ``workers`` can complete in ``available_time``, from a standard time per unit.

    ``quantity = workers x round(max(available_time - non_productive_time, 0) x efficiency/100 / time_per_unit)``

    :param workers: whole number of workers (``>= 1``).
    :param time_per_unit: standard labour time for one unit at 100 % efficiency (``> 0``), in
        ``time_unit`` or ``(number, unit)``.
    :param available_time: working time of each worker, in ``time_unit`` or ``(number, unit)``.
    :param non_productive_time: breaks, meetings and so on lost by **each** worker.

    >>> r = manpower_capacity(5, (12, "min"), 8, non_productive_time=1, rounding="floor")
    >>> str(r.quantity)
    '175'
    """
    reg = registry or default_registry()
    count = whole_number(workers, "workers", minimum=1)
    _require_time(reg, time_unit, "time_unit")
    standard = positive(duration(time_per_unit, "time_per_unit", time_unit, time_unit, reg), "time_per_unit")
    lost = duration(non_productive_time, "non_productive_time", time_unit, time_unit, reg)
    one = production_capacity(
        1 / standard,
        available_time,
        per=time_unit,
        time_unit=time_unit,
        efficiency_percent=efficiency_percent,
        setup_time=lost,
        rounding=rounding,
        places=places,
        registry=reg,
    )
    warnings = (
        ("Non-productive time exceeds the available time; nothing can be produced.",) if one.warnings else ()
    )
    return _combine(
        count,
        one,
        "quantity = workers x (max(available_time - non_productive_time, 0) x efficiency/100 / time_per_unit)",
        (
            "workers of equal skill working in parallel on whole units",
            "the standard time per unit applies at 100 % efficiency",
            "non-productive time is lost by every worker and is not scaled by efficiency",
            "rounding is applied per worker",
        ),
        warnings,
    )
