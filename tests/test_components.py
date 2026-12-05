# Tests for which values start hidden.

import pytest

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
)


@pytest.mark.parametrize(
    "component, given, calculated",
    [
        (Resistor(100.0), {"resistance"}, {"voltage", "current", "power"}),
        (Battery(9.0), {"source_voltage", "internal_resistance"}, {"voltage", "current", "power"}),
        (Capacitor(), {"capacitance"}, {"voltage", "current", "power", "charge", "energy"}),
        (Inductor(), {"inductance"}, {"voltage", "current", "power", "energy"}),
        (CurrentSource(), {"source_current", "current"}, {"voltage", "power"}),
        (Voltmeter(), set(), {"voltage", "current", "power"}),
        (Ammeter(), set(), {"voltage", "current", "power"}),
        (Junction(), set(), {"voltage"}),
        (Ground(), set(), set()),
    ],
)
def test_calculated_readings_start_hidden_and_given_values_start_shown(
    component, given, calculated
):
    assert set(component.get_hideable_values()) == given | calculated

    for key in calculated:
        assert component.is_value_hidden(key), key

    for key in given:
        assert not component.is_value_hidden(key), key


def test_hide_all_and_show_all():
    r = Resistor(100.0)

    r.show_all_values()
    assert not r.get_hidden_values()

    r.hide_all_values()
    assert set(r.get_hidden_values()) == set(r.get_hideable_values())
