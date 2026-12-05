# DC solver using Modified Nodal Analysis (MNA).

from collections import deque

import numpy as np

from model.circuit import UnionFind
from model.components import (
    Battery,
    Resistor,
    Voltmeter,
    Ammeter,
    Capacitor,
    CurrentSource,
    Inductor,
)

# Tiny conductance from every node to ground.
GMIN = 1e-12

# Largest acceptable condition number.
MAX_CONDITION = 1.0 / np.finfo(float).eps


# Raised when the circuit has no unique DC solution.
class CircuitError(Exception):
    pass


class DCSolution:

    def __init__(self, node_of, node_voltages, currents):
        self.node_of = node_of
        self.node_voltages = node_voltages
        self.currents = currents

    def voltage(self, terminal):
        return float(
            self.node_voltages[self.node_of[terminal]]
        )

    def voltage_between(self, plus, minus):
        return self.voltage(plus) - self.voltage(minus)

    def current(self, component):
        return self.currents[component]

    # V(a) - V(b)
    def component_voltage(self, component):
        return self.voltage_between(
            component.a,
            component.b,
        )

    # Positive power is absorbed, negative is supplied.
    def power(self, component):
        voltage = self.component_voltage(component)
        current = self.current(component)

        return float(voltage * current)

    def voltmeter_reading(self, component):
        if not isinstance(component, Voltmeter):
            raise TypeError("Component must be a voltmeter")

        return self.voltage_between(
            component.plus,
            component.minus,
        )

    def ammeter_reading(self, component):
        if not isinstance(component, Ammeter):
            raise TypeError("Component must be an ammeter")

        return float(self.current(component))

    def capacitor_charge(self, component):
        if not isinstance(component, Capacitor):
            raise TypeError("Component must be a capacitor")

        voltage = self.component_voltage(component)

        return float(component.charge(voltage))

    def capacitor_energy(self, component):
        if not isinstance(component, Capacitor):
            raise TypeError("Component must be a capacitor")

        voltage = self.component_voltage(component)

        return float(component.stored_energy(voltage))

    def inductor_energy(self, component):
        if not isinstance(component, Inductor):
            raise TypeError("Component must be an inductor")

        current = self.current(component)

        return float(component.stored_energy(current))


def solve_dc(circuit, gmin=GMIN):

    node_of = circuit.node_map()
    ground_terminal = circuit.ground_terminal()

    if ground_terminal is None:
        return DCSolution(node_of, np.zeros(0), {})

    n_nodes = len(set(node_of.values()))
    ground = node_of[ground_terminal]

    resistors = []
    ideal = []
    norton = []
    current_sources = []
    capacitors = []
    inductors = []

    for comp in circuit.components:

        # Meters are modelled as resistors.
        if isinstance(comp, (Resistor, Voltmeter, Ammeter)):
            resistors.append(comp)

        elif isinstance(comp, Battery):

            if comp.is_ideal:
                ideal.append(comp)
            else:
                norton.append(comp)

        elif isinstance(comp, CurrentSource):

            current_sources.append(comp)

        elif isinstance(comp, Capacitor):

            capacitors.append(comp)

        elif isinstance(comp, Inductor):

            inductors.append(comp)

    check_ideal_batteries(ideal, node_of)

    check_ideal_inductors(
        ideal,
        inductors,
        node_of,
    )

    check_current_sources(
        resistors + ideal + norton + current_sources + inductors,
        node_of,
    )

    # Every node except ground gets a row.
    row_of_node = {}
    next_row = 0

    for node in range(n_nodes):

        if node != ground:
            row_of_node[node] = next_row
            next_row += 1

    n = len(row_of_node)

    # Ideal batteries and inductors each add an unknown current.
    m = len(ideal) + len(inductors)

    coeff = np.zeros((n + m, n + m))
    known = np.zeros(n + m)

    for r in resistors:

        stamp_conductance(
            coeff,
            get_row(r.a, node_of, row_of_node),
            get_row(r.b, node_of, row_of_node),
            1.0 / r.resistance,
        )

    # Batteries with internal resistance (Norton equivalent).
    for b in norton:

        g = 1.0 / b.internal_resistance

        minus_row = get_row(
            b.minus, node_of, row_of_node
        )

        plus_row = get_row(
            b.plus, node_of, row_of_node
        )

        stamp_conductance(
            coeff, minus_row, plus_row, g
        )

        stamp_current_source(
            known,
            minus_row,
            plus_row,
            b.voltage * g,
        )

    for source in current_sources:

        a_row = get_row(
            source.a,
            node_of,
            row_of_node,
        )

        b_row = get_row(
            source.b,
            node_of,
            row_of_node,
        )

        # Positive current flows from a to b.
        stamp_current_source(
            known,
            a_row,
            b_row,
            source.current,
        )

    for k, b in enumerate(ideal):

        col = n + k

        plus_row = get_row(
            b.plus, node_of, row_of_node
        )

        minus_row = get_row(
            b.minus, node_of, row_of_node
        )

        stamp_voltage_source(
            coeff,
            known,
            plus_row,
            minus_row,
            col,
            b.voltage,
        )

    # Inductors: 0 V at DC, but their current is still unknown.
    for k, inductor in enumerate(inductors):

        col = n + len(ideal) + k

        a_row = get_row(
            inductor.a,
            node_of,
            row_of_node,
        )

        b_row = get_row(
            inductor.b,
            node_of,
            row_of_node,
        )

        stamp_voltage_source(
            coeff,
            known,
            a_row,
            b_row,
            col,
            0.0,
        )

    # Capacitors are open at DC, so they add nothing.

    # If part of the circuit has no path to ground, its rows in G add up to
    # zero, so they are linearly dependent and G is singular. (A node connected
    # to nothing gives an actual zero row.) Adding 10⁻¹² S from every node to
    # ground makes G invertible, at the cost of a tiny error of about
    # R × 10⁻¹².
    for i in range(n):
        coeff[i, i] += gmin

    unknown = solve_system(coeff, known)

    node_voltages = np.zeros(n_nodes)

    for node, row in row_of_node.items():
        node_voltages[node] = unknown[row]

    # Currents are positive from terminal a to terminal b.
    currents = {}

    for r in resistors:

        v_a = node_voltages[node_of[r.a]]
        v_b = node_voltages[node_of[r.b]]

        currents[r] = (
            v_a - v_b
        ) / r.resistance

    for b in norton:

        v_across = (
            node_voltages[node_of[b.plus]]
            - node_voltages[node_of[b.minus]]
        )

        currents[b] = (
            b.voltage - v_across
        ) / b.internal_resistance

    for k, b in enumerate(ideal):

        currents[b] = -float(unknown[n + k])

    for source in current_sources:

        currents[source] = float(source.current)

    for capacitor in capacitors:

        currents[capacitor] = 0.0

    for k, inductor in enumerate(inductors):

        col = n + len(ideal) + k

        currents[inductor] = float(unknown[col])

    return DCSolution(
        node_of,
        node_voltages,
        currents,
    )


# None for ground, which has no row.
def get_row(terminal, node_of, row_of_node):
    node = node_of[terminal]

    if node in row_of_node:
        return row_of_node[node]

    return None


# Each resistor adds its individual conductance into variable G as a 2x2 matrix
# or a single diagonal entry if one end is ground. Two parallel resistors add
# into the same entries, so they act like one resistor of conductance g1 + g2.
# Altogether G = A x diag(1/R) x A^T, which uses matrix product rules and a
# diagonal inverse and is symmetric.
def stamp_conductance(coeff, p, q, g):
    if p is not None:
        coeff[p, p] += g

    if q is not None:
        coeff[q, q] += g

    if p is not None and q is not None:
        coeff[p, q] -= g
        coeff[q, p] -= g


# Current sources go straight into the right-hand side vector. A battery with
# internal resistance is replaced by its Norton equivalent, so E/r goes into
# the right side and 1/r into G. Norton equivalents are some circuit theory
# concepts we needed to research.
def stamp_current_source(known, src, dst, current):
    if dst is not None:
        known[dst] += current

    if src is not None:
        known[src] -= current


# Each ideal battery or inductor adds one row and one column, giving
# [G C; C^T 0] x [e; j] = [i; E]. It's a block matrix where C records which
# nodes each voltage source touches and j holds those source currents and we
# use modified nodal analysis as a method. We also had to look up other
# concepts like "saddle-point" for this block shape.
def stamp_voltage_source(
    coeff,
    known,
    positive,
    negative,
    col,
    voltage,
):
    if positive is not None:

        coeff[positive, col] += 1
        coeff[col, positive] += 1

    if negative is not None:

        coeff[negative, col] -= 1
        coeff[col, negative] -= 1

    known[col] = voltage


# If a circuit has a loop made of only ideal voltage constraints (ideal
# batteries, inductors at 0 V, etc.), the constraint columns are in turn
# linearly dependent. A consistent system (right side in the column space) then
# has infinitely many solutions, and an inconsistent one has none. Finding
# these loops uses the union-find function and breadth-first search.
def check_ideal_batteries(ideal, node_of):
    uf = UnionFind()
    adjacency = {}

    for b in ideal:

        p = node_of[b.plus]
        q = node_of[b.minus]

        if p == q:

            raise CircuitError(
                b.label
                + " is short-circuited: a wire connects its terminals with no "
                "resistance in between, so the current would be infinite. "
                "Add a resistor or give the battery an internal resistance."
            )

        if not uf.union(p, q):

            labels = []

            for other in find_path(adjacency, p, q):
                labels.append(other.label)

            labels.append(b.label)

            raise CircuitError(
                "Ideal batteries "
                + ", ".join(labels)
                + " form a loop with no resistance in it. "
                "Kirchhoff's voltage law around that loop either "
                "contradicts itself or leaves the current undetermined. "
                "Give one of them an internal resistance."
            )

        adjacency.setdefault(p, []).append((q, b))
        adjacency.setdefault(q, []).append((p, b))


# Inductors (0 V at DC) may not close a loop of ideal parts.
def check_ideal_inductors(ideal, inductors, node_of):
    uf = UnionFind()
    adjacency = {}

    # Include existing ideal battery constraints.
    for battery in ideal:

        p = node_of[battery.plus]
        q = node_of[battery.minus]

        uf.union(p, q)

        adjacency.setdefault(p, []).append(
            (q, battery)
        )

        adjacency.setdefault(q, []).append(
            (p, battery)
        )

    for inductor in inductors:

        p = node_of[inductor.a]
        q = node_of[inductor.b]

        if p == q:

            raise CircuitError(
                inductor.label
                + " has both terminals connected to the same node. "
                "Its ideal DC branch current cannot be determined."
            )

        if not uf.union(p, q):

            labels = []

            for other in find_path(adjacency, p, q):
                labels.append(other.label)

            labels.append(inductor.label)

            raise CircuitError(
                "Ideal components "
                + ", ".join(labels)
                + " form a loop of ideal voltage constraints. "
                "The branch currents may be undetermined or "
                "the voltage constraints may conflict. "
                "Add resistance to the loop."
            )

        adjacency.setdefault(p, []).append(
            (q, inductor)
        )

        adjacency.setdefault(q, []).append(
            (p, inductor)
        )


# A current source needs a closed path (capacitors are open at DC).
def check_current_sources(branches, node_of):
    uf = UnionFind()

    for branch in branches:
        if not isinstance(branch, CurrentSource):
            uf.union(node_of[branch.a], node_of[branch.b])

    for branch in branches:
        if not isinstance(branch, CurrentSource):
            continue

        if uf.find(node_of[branch.a]) != uf.find(node_of[branch.b]):
            raise CircuitError(
                branch.label
                + " has no closed path for its current: its terminals are "
                "not connected through the rest of the circuit (a capacitor "
                "is an open circuit at DC). Connect it to a load."
            )


# Breadth-first search, used to name the parts in a loop.
def find_path(adjacency, start, goal):
    came_from = {start: None}
    queue = deque([start])

    while queue:

        node = queue.popleft()

        if node == goal:
            break

        for next_node, bat in adjacency.get(node, []):

            if next_node not in came_from:

                came_from[next_node] = (node, bat)
                queue.append(next_node)

    path = []
    step = came_from.get(goal)

    while step is not None:

        prev, bat = step
        path.append(bat)
        step = came_from[prev]

    return path


def solve_system(coeff, known):
    if coeff.size == 0:
        return np.zeros(0)

    try:
        # This is essentially applying Gaussian elimination and a condition
        # number check to the MNA matrix.
        unknown = np.linalg.solve(coeff, known)

    except np.linalg.LinAlgError:

        raise CircuitError(
            "The circuit equations have no unique solution "
            "(singular matrix)."
        )

    condition = np.linalg.cond(coeff)

    if (
        not np.all(np.isfinite(unknown))
        or condition > MAX_CONDITION
    ):

        raise CircuitError(
            "The circuit equations are numerically ill-conditioned "
            "(condition number "
            + format(condition, ".1e")
            + "); check for extreme component values."
        )

    return unknown