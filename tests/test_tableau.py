# Tests for the 2b solver: known answers and agreement with MNA.

import pytest

from model.circuit import Circuit
from model.components import (
    Ammeter,
    Battery,
    Capacitor,
    CurrentSource,
    Ground,
    Inductor,
    Junction,
    Resistor,
    Voltmeter,
    Wire,
)
from solver.mna import CircuitError, solve_dc
from solver.tableau import solve_2b


def approx(value):
    return pytest.approx(value, rel=1e-9, abs=1e-12)


# Connect parts in a ring.
def series_loop(circuit, *parts):
    for left, right in zip(parts, parts[1:] + parts[:1]):
        circuit.connect(left.b, right.a)




def test_voltage_divider():
    c = Circuit()
    bat = c.add(Battery(10.0))
    r1 = c.add(Resistor(1000.0))
    r2 = c.add(Resistor(2000.0))
    series_loop(c, bat, r1, r2)

    sol = solve_2b(c)

    assert sol.voltage(bat.minus) == 0.0  # automatic ground
    assert sol.voltage(bat.plus) == approx(10.0)
    assert sol.voltage(r1.b) == approx(10.0 * 2000 / 3000)
    assert sol.current(bat) == approx(10.0 / 3000)


def test_battery_with_internal_resistance():
    c = Circuit()
    bat = c.add(Battery(9.0, internal_resistance=1.0))
    load = c.add(Resistor(8.0))
    series_loop(c, bat, load)

    sol = solve_2b(c)

    assert sol.current(bat) == approx(1.0)
    assert sol.voltage_between(bat.plus, bat.minus) == approx(8.0)


def test_ammeter_in_loop_carries_the_loop_current():
    c = Circuit()
    bat = c.add(Battery(9.0))
    meter = c.add(Ammeter())
    load = c.add(Resistor(9.0))
    series_loop(c, bat, meter, load)

    sol = solve_2b(c)

    assert sol.ammeter_reading(meter) == pytest.approx(9.0 / 9.001)


def test_current_source_into_resistor():
    c = Circuit()
    src = c.add(CurrentSource(2.0))
    load = c.add(Resistor(5.0))
    series_loop(c, src, load)

    sol = solve_2b(c)

    assert sol.current(load) == approx(2.0)
    # The source pushes current out of terminal b, so b is the high side.
    assert sol.voltage_between(src.b, src.a) == approx(10.0)
    assert sol.power(src) == approx(-20.0)  # supplied


def test_inductor_is_a_short_and_capacitor_is_open_at_dc():
    c = Circuit()
    bat = c.add(Battery(12.0))
    r = c.add(Resistor(4.0))
    ind = c.add(Inductor(0.01))
    cap = c.add(Capacitor(10e-6))
    series_loop(c, bat, r, ind)
    c.connect(cap.a, r.a)       # capacitor across the resistor
    c.connect(cap.b, r.b)

    sol = solve_2b(c)

    assert sol.current(ind) == approx(3.0)
    assert sol.component_voltage(ind) == approx(0.0)
    assert sol.current(cap) == 0.0
    assert sol.component_voltage(cap) == approx(12.0)
    assert sol.capacitor_charge(cap) == approx(12.0 * 10e-6)


def test_capacitor_in_series_blocks_current():
    c = Circuit()
    bat = c.add(Battery(9.0))
    cap = c.add(Capacitor())
    r = c.add(Resistor(100.0))
    series_loop(c, bat, cap, r)

    sol = solve_2b(c)

    assert sol.current(r) == approx(0.0)
    assert sol.component_voltage(cap) == approx(9.0)


def test_ground_component_sets_the_reference():
    c = Circuit()
    bat = c.add(Battery(9.0))
    r = c.add(Resistor(100.0))
    gnd = c.add(Ground())
    series_loop(c, bat, r)
    c.connect(bat.plus, gnd.terminal)

    sol = solve_2b(c)

    assert sol.voltage(bat.plus) == 0.0
    assert sol.voltage(bat.minus) == approx(-9.0)


def test_unconnected_parts_do_not_break_the_solution():
    c = Circuit()
    bat = c.add(Battery(5.0))
    load = c.add(Resistor(10.0))
    series_loop(c, bat, load)
    # Freshly dropped parts that are not wired up yet.
    c.add(Capacitor())
    c.add(Junction())
    c.add(Resistor(100.0))
    c.add(Battery(3.0))

    sol = solve_2b(c)

    assert sol.current(load) == approx(0.5)


def test_floating_island_is_measured_from_its_own_reference():
    c = Circuit()
    main_bat = c.add(Battery(3.0))
    main_r = c.add(Resistor(30.0))
    series_loop(c, main_bat, main_r)
    island_bat = c.add(Battery(9.0))
    island_r = c.add(Resistor(1000.0))
    series_loop(c, island_bat, island_r)

    sol = solve_2b(c)

    assert sol.current(main_r) == approx(0.1)
    assert sol.current(island_r) == approx(9.0 / 1000.0)
    assert sol.voltage_between(island_bat.plus, island_bat.minus) == approx(9.0)




@pytest.mark.parametrize("resistance", [1e-6, 1e6, 1e8, 1e9])
def test_extreme_resistances_solve_exactly(resistance):
    # The panel allows 1 µΩ to 1 GΩ; none of these is singular.
    c = Circuit()
    bat = c.add(Battery(1.0))
    r1, r2 = c.add(Resistor(resistance)), c.add(Resistor(resistance))
    series_loop(c, bat, r1, r2)

    sol = solve_2b(c)

    assert sol.current(r1) == approx(1.0 / (2 * resistance))
    assert sol.voltage(r1.b) == approx(0.5)


def test_shorted_ideal_battery_raises():
    c = Circuit()
    bat = c.add(Battery(9.0, name="B1"))
    wire = c.add(Wire())
    c.connect(bat.plus, wire.a)
    c.connect(wire.b, bat.minus)

    with pytest.raises(CircuitError, match="B1 is short-circuited"):
        solve_2b(c)


def test_parallel_ideal_batteries_raise():
    c = Circuit()
    b1 = c.add(Battery(5.0, name="B1"))
    b2 = c.add(Battery(9.0, name="B2"))
    c.connect(b1.plus, b2.plus)
    c.connect(b1.minus, b2.minus)

    with pytest.raises(CircuitError, match="B1, B2 form a loop"):
        solve_2b(c)


@pytest.mark.parametrize("blocker", ["capacitor", "open end"])
def test_current_source_without_a_path_raises(blocker):
    c = Circuit()
    src = c.add(CurrentSource(1.0, name="I1"))
    r = c.add(Resistor(100.0))

    if blocker == "capacitor":
        cap = c.add(Capacitor())
        series_loop(c, src, cap, r)
    else:
        c.connect(src.b, r.a)

    with pytest.raises(CircuitError, match="I1 has no closed path"):
        solve_2b(c)




def wheatstone_bridge(c):
    bat = c.add(Battery(10.0, internal_resistance=0.5))
    top, left, right = c.add(Junction()), c.add(Junction()), c.add(Junction())
    bottom = c.add(Ground())
    r1, r2, r3, r4 = (c.add(Resistor(r)) for r in (100.0, 220.0, 330.0, 470.0))
    meter = c.add(Voltmeter())
    c.connect(bat.plus, top.terminal)
    c.connect(bat.minus, bottom.terminal)
    for r, upper, lower in ((r1, top, left), (r2, left, bottom), (r3, top, right), (r4, right, bottom)):
        c.connect(r.a, upper.terminal)
        c.connect(r.b, lower.terminal)
    c.connect(meter.plus, left.terminal)
    c.connect(meter.minus, right.terminal)


def two_sources_and_meters(c):
    bat = c.add(Battery(6.0))
    src = c.add(CurrentSource(-0.25))
    ra, rb, rc = c.add(Resistor(10.0)), c.add(Resistor(20.0)), c.add(Resistor(40.0))
    meter = c.add(Ammeter())
    ind = c.add(Inductor(0.5))
    series_loop(c, bat, meter, ra, ind, rb)
    c.connect(src.a, ra.b)
    c.connect(src.b, rc.a)
    c.connect(rc.b, bat.minus)


def charged_capacitor_network(c):
    bat = c.add(Battery(12.0, internal_resistance=2.0))
    r1, r2 = c.add(Resistor(100.0)), c.add(Resistor(300.0))
    c1, c2 = c.add(Capacitor(1e-6)), c.add(Capacitor(4.7e-6))
    series_loop(c, bat, r1, r2)
    c.connect(c1.a, r1.a)       # each capacitor across one resistor
    c.connect(c1.b, r1.b)
    c.connect(c2.a, r2.a)
    c.connect(c2.b, r2.b)


def wired_parallel_loads(c):
    bat = c.add(Battery(9.0))
    r1, r2 = c.add(Resistor(100.0)), c.add(Resistor(300.0))
    w1, w2 = c.add(Wire()), c.add(Wire())
    c.connect(bat.plus, r1.a)
    c.connect(r1.b, bat.minus)
    c.connect(r1.a, w1.a)
    c.connect(w1.b, r2.a)
    c.connect(r1.b, w2.a)
    c.connect(w2.b, r2.b)


@pytest.mark.parametrize(
    "build",
    [wheatstone_bridge, two_sources_and_meters, charged_capacitor_network, wired_parallel_loads],
)
def test_2b_agrees_with_nodal_analysis(build):
    c = Circuit()
    build(c)

    nodal = solve_dc(c)
    tableau = solve_2b(c)

    # MNA carries a tiny gmin leak to ground, hence the tolerance.
    for component in c.components:
        if isinstance(component, (Wire, Junction)):
            continue
        assert tableau.current(component) == pytest.approx(
            nodal.current(component), rel=1e-7, abs=1e-9
        ), component.label
        assert tableau.component_voltage(component) == pytest.approx(
            nodal.component_voltage(component), rel=1e-7, abs=1e-9
        ), component.label

    for terminal in nodal.node_of:
        assert tableau.voltage(terminal) == pytest.approx(
            nodal.voltage(terminal), rel=1e-7, abs=1e-9
        )
