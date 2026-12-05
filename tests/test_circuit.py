# Tests for Circuit helpers.

from model.circuit import Circuit
from model.components import Battery, Ground, Junction, Resistor


def test_display_node_numbers_put_ground_first():
    c = Circuit()
    r = c.add(Resistor(100.0))
    bat = c.add(Battery(9.0))
    j = c.add(Junction())
    c.connect(bat.plus, r.a)
    c.connect(r.b, j.terminal)
    c.connect(j.terminal, bat.minus)

    node_of = c.node_map()
    display = c.display_node_numbers()

    # No Ground part: the first battery's minus terminal is the reference.
    assert display[node_of[bat.minus]] == 0
    assert display[node_of[j.terminal]] == 0
    assert display[node_of[bat.plus]] == 1
    assert sorted(display.values()) == list(range(len(display)))


def test_display_node_numbers_follow_the_ground_part():
    c = Circuit()
    bat = c.add(Battery(9.0))
    r = c.add(Resistor(100.0))
    gnd = c.add(Ground())
    c.connect(bat.plus, r.a)
    c.connect(r.b, bat.minus)
    c.connect(bat.plus, gnd.terminal)

    display = c.display_node_numbers()

    assert display[c.node_map()[bat.plus]] == 0
    assert display[c.node_map()[bat.minus]] == 1


def test_disconnect_removes_the_connection_in_either_order():
    c = Circuit()
    r1, r2 = c.add(Resistor(1.0)), c.add(Resistor(2.0))
    c.connect(r1.b, r2.a)

    c.disconnect(r2.a, r1.b)

    assert c.connections == []
    assert c.node_map()[r1.b] != c.node_map()[r2.a]


def test_restore_hidden_values_ignores_unknown_keys():
    r = Resistor(100.0)

    r.restore_hidden_values(["current", "no_such_value"])

    assert r.get_hidden_values() == ["current"]
