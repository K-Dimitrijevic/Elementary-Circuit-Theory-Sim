# Circuit components. Current is positive from terminal a to terminal b.

import itertools
import math

_next_uid = itertools.count(1)


class Terminal:
    # One connection point of a component.
    def __init__(self, component, index):
        self.component = component
        self.index = index

    def __eq__(self, other):
        return (
            isinstance(other, Terminal)
            and self.component is other.component
            and self.index == other.index
        )

    def __hash__(self):
        return hash((id(self.component), self.index))

    def __repr__(self):
        return self.component.label + "." + "ab"[self.index]


class Component:
    HIDEABLE_VALUES = {}

    # Values the user sets; every other hideable value is calculated.
    GIVEN_VALUES = frozenset()

    def __init__(self, name=""):
        self.name = name
        self.uid = next(_next_uid)
        self.a = Terminal(self, 0)
        self.b = Terminal(self, 1)
        self.terminals = (self.a, self.b)

        # Calculated readings start hidden (for Problem Solving Mode).
        self.hidden_values = self.default_hidden_values()

    @property
    def label(self):
        if self.name:
            return self.name

        return type(self).__name__ + " #" + str(self.uid)

    def default_hidden_values(self):
        return set(self.HIDEABLE_VALUES) - self.GIVEN_VALUES

    def get_hideable_values(self):
        return dict(self.HIDEABLE_VALUES)

    def set_value_hidden(self, value_name, hidden=True):
        if value_name not in self.HIDEABLE_VALUES:
            raise ValueError(
                f"Cannot hide value: {value_name}"
            )

        if hidden:
            self.hidden_values.add(value_name)
        else:
            self.hidden_values.discard(value_name)

    def is_value_hidden(self, value_name):
        return value_name in self.hidden_values

    def hide_all_values(self):
        self.hidden_values = set(
            self.HIDEABLE_VALUES
        )

    def show_all_values(self):
        self.hidden_values.clear()

    def get_hidden_values(self):
        return sorted(self.hidden_values)

    # Unknown names are ignored.
    def restore_hidden_values(self, values):
        self.hidden_values = {
            value
            for value in values
            if value in self.HIDEABLE_VALUES
        }


class Resistor(Component):

    HIDEABLE_VALUES = {
        "resistance": "Resistance",
        "voltage": "Voltage",
        "current": "Current",
        "power": "Power",
    }

    GIVEN_VALUES = frozenset({"resistance"})

    def __init__(self, resistance, name=""):
        super().__init__(name)

        if not math.isfinite(resistance) or resistance <= 0:
            raise ValueError(
                "resistance must be a finite number > 0"
            )

        self.resistance = resistance


class Battery(Component):

    HIDEABLE_VALUES = {
        "source_voltage": "Battery Voltage",
        "internal_resistance": "Internal Resistance",
        "voltage": "Terminal Voltage",
        "current": "Current",
        "power": "Power",
    }

    GIVEN_VALUES = frozenset({"source_voltage", "internal_resistance"})

    def __init__(self, voltage, internal_resistance=0.0, name=""):
        super().__init__(name)

        if not math.isfinite(voltage):
            raise ValueError(
                "voltage must be a finite number"
            )

        if (
            not math.isfinite(internal_resistance)
            or internal_resistance < 0
        ):
            raise ValueError(
                "internal_resistance must be a finite number >= 0"
            )

        self.voltage = voltage
        self.internal_resistance = internal_resistance

        self.minus = self.a
        self.plus = self.b

    @property
    def is_ideal(self):
        return self.internal_resistance == 0.0


# Ideal wire: both ends are one node.
class Wire(Component):
    HIDEABLE_VALUES = {}


# Open circuit at DC.
class Capacitor(Component):
    HIDEABLE_VALUES = {
        "capacitance": "Capacitance",
        "voltage": "Voltage",
        "current": "Current",
        "power": "Power",
        "charge": "Charge",
        "energy": "Stored Energy",
    }

    GIVEN_VALUES = frozenset({"capacitance"})

    def __init__(self, capacitance=10e-6, name=""):
        super().__init__(name)

        if (
            not math.isfinite(capacitance)
            or capacitance <= 0
        ):
            raise ValueError(
                "capacitance must be a finite number > 0"
            )

        self.capacitance = capacitance

    # Q = C·V
    def charge(self, voltage):
        return self.capacitance * voltage

    # E = ½·C·V²
    def stored_energy(self, voltage):
        return 0.5 * self.capacitance * voltage ** 2


# High resistance, connected in parallel.
class Voltmeter(Component):
    HIDEABLE_VALUES = {
        "voltage": "Voltage",
        "current": "Current",
        "power": "Power",
    }

    def __init__(self, resistance=10_000_000.0, name=""):
        super().__init__(name)

        if not math.isfinite(resistance) or resistance <= 0:
            raise ValueError(
                "Voltmeter resistance must be finite and > 0"
            )

        self.resistance = resistance

        self.plus = self.a
        self.minus = self.b


# Low resistance, connected in series.
class Ammeter(Component):
    HIDEABLE_VALUES = {
        "voltage": "Voltage",
        "current": "Current",
        "power": "Power",
    }

    def __init__(self, resistance=0.001, name=""):
        super().__init__(name)

        if not math.isfinite(resistance) or resistance <= 0:
            raise ValueError(
                "Ammeter resistance must be finite and > 0"
            )

        self.resistance = resistance

        self.plus = self.a
        self.minus = self.b


# One terminal shared by several wires.
class Junction(Component):
    HIDEABLE_VALUES = {
        "voltage": "Node Voltage",
    }

    def __init__(self, name=""):
        super().__init__(name)

        self.b = self.a
        self.terminals = (self.a,)

    @property
    def terminal(self):
        return self.a

    @property
    def label(self):
        if self.name:
            return self.name

        return "Junction #" + str(self.uid)


# 0 V reference.
class Ground(Junction):
    # Always 0 V, so nothing to hide.
    HIDEABLE_VALUES = {}

    def __init__(self, name=""):
        super().__init__(name)

    @property
    def label(self):
        if self.name:
            return self.name

        return "Ground"


# Ideal source; positive current flows from a to b.
class CurrentSource(Component):
    HIDEABLE_VALUES = {
        "source_current": "Source Current",
        "voltage": "Voltage",
        "current": "Branch Current",
        "power": "Power",
    }

    # The branch current always equals the source current.
    GIVEN_VALUES = frozenset({"source_current", "current"})

    def __init__(self, current=1.0, name=""):
        super().__init__(name)

        if not math.isfinite(current):
            raise ValueError(
                "current must be a finite number"
            )

        self.current = current


# Short circuit at DC.
class Inductor(Component):
    HIDEABLE_VALUES = {
        "inductance": "Inductance",
        "voltage": "Voltage",
        "current": "Current",
        "power": "Power",
        "energy": "Stored Energy",
    }

    GIVEN_VALUES = frozenset({"inductance"})

    def __init__(self, inductance=0.01, name=""):
        super().__init__(name)

        if (
            not math.isfinite(inductance)
            or inductance <= 0
        ):
            raise ValueError(
                "inductance must be a finite number > 0"
            )

        self.inductance = inductance

    # E = ½·L·I²
    def stored_energy(self, current):
        return 0.5 * self.inductance * current ** 2