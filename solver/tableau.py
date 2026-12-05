# DC solver using the 2b (tableau) method.
# Unknowns: b branch voltages and b branch currents, 2b in total.
# KCL: A*I = 0, KVL: B*V = 0, constitutive rows: M*V + N*I = S.
# Wires merge nodes and capacitors are open at DC, so neither is a branch.

from collections import deque

import numpy as np

from model.circuit import UnionFind
from model.components import (
    Ammeter,
    Battery,
    Capacitor,
    CurrentSource,
    Inductor,
    Resistor,
    Voltmeter,
)
from solver.mna import (
    MAX_CONDITION,
    CircuitError,
    DCSolution,
    check_current_sources,
    check_ideal_batteries,
    check_ideal_inductors,
)

BRANCH_TYPES = (
    Resistor,
    Voltmeter,
    Ammeter,
    Battery,
    CurrentSource,
    Inductor,
)

NO_UNIQUE_SOLUTION = (
    "The 2b equations have no unique solution: some branch voltage or "
    "current is not determined by the circuit, or the equations contradict "
    "each other."
)


# 2b variable
def get_branches(circuit):
    return [
        component
        for component in circuit.components
        if isinstance(component, BRANCH_TYPES)
    ]


# One reference node per separate piece of the circuit, ground where possible.
def reference_nodes(branches, node_of, ground):
    uf = UnionFind()
    nodes = set()

    for branch in branches:
        node_a = node_of[branch.a]
        node_b = node_of[branch.b]

        nodes.update((node_a, node_b))
        uf.union(node_a, node_b)

    reference_of_piece = {}

    for node in sorted(nodes):
        root = uf.find(node)

        if root not in reference_of_piece or node == ground:
            reference_of_piece[root] = node

    return sorted(nodes), set(reference_of_piece.values())


# The incidence matrix function creates a homogeneous system where each row is
# Kirchhoff's current law at a node. Every column has one +1 and one −1, so the
# rows add up to zero and are linearly dependent. We drop the ground row which
# removes the dependence, and the rank is n − 1 for a connected circuit. This
# also applies graph theory which we needed to look up while writing this.
def incidence_matrix(branches, node_of, nodes, references):

    #Which matrix row of each of those nodes get
    rows = [node for node in nodes if node not in references]
    row_of = {node: row for row, node in enumerate(rows)}

    #start from all zeros, line creates matrix of all zero's via numpy
    A = np.zeros((len(rows), len(branches)))

    #fill col per branch
    for col, branch in enumerate(branches):
        node_a = node_of[branch.a]
        node_b = node_of[branch.b]

        #+1 to matrix entry
        if node_a in row_of:
            A[row_of[node_a], col] += 1

        if node_b in row_of:
            A[row_of[node_b], col] -= 1

    return A


# Create a Breadth-First Search Tree for Loop Matrix
def tree_path(tree, start, goal):
    came_from = {start: None}   # node -> (previous node, column, sign)
    queue = deque([start])

    while queue:
        node = queue.popleft()

        if node == goal:
            break

        for other, col, sign in tree.get(node, []):
            if other not in came_from:
                came_from[other] = (node, col, sign)
                queue.append(other)

    # walk back from goal to start, collecting each step
    steps = []
    node = goal

    while came_from[node] is not None:
        prev, col, sign = came_from[node]
        steps.append((col, sign))
        node = prev

    return steps


# This builds a homogeneous system B x V = 0, which is one row per independent
# loop of Kirchhoff's voltage law. In order to find the loops we made a
# spanning tree with the union-find function and trace each loop with
# Breadth-First Search. The linear algebra in this code is that each loop has a
# branch of its own, so the rows are linearly independent and the number of
# loops is the dimension of the null space of A.
def loop_matrix(branches, node_of):
    uf = UnionFind()
    tree = {}
    rows = []

    for col, branch in enumerate(branches):
        node_a = node_of[branch.a]
        node_b = node_of[branch.b]

        if uf.union(node_a, node_b):
            tree.setdefault(node_a, []).append((node_b, col, +1))
            tree.setdefault(node_b, []).append((node_a, col, -1))
        else:
            row = [0.0] * len(branches)
            row[col] = 1.0

            for column, sign in tree_path(tree, node_b, node_a):
                row[column] = sign

            rows.append(row)

    if not rows:
        return np.zeros((0, len(branches)))

    return np.array(rows)


# These are two diagonal matrices and a vector that hold an equation per
# branch, M x V + N x I = S. M and N are diagonal because each equation uses
# only its own branch. The equations themselves come from circuit theory V - R
# x I = 0 for a resistor, V - r x I = -E for batteries, I = I_s for current
# source, and V = 0 for an inductor.
# Constitutive rows: M*V + N*I = S, one per branch
def branch_equations(branches):
    b = len(branches)

    M = np.zeros((b, b))
    N = np.zeros((b, b))
    S = np.zeros(b)

    for k, branch in enumerate(branches):

        if isinstance(branch, (Resistor, Voltmeter, Ammeter)):
            # V - R*I = 0
            M[k, k] = 1.0
            N[k, k] = -branch.resistance

        elif isinstance(branch, Battery):
            # V - r*I = -E
            M[k, k] = 1.0
            N[k, k] = -branch.internal_resistance
            S[k] = -branch.voltage

        elif isinstance(branch, CurrentSource):
            # I = source current
            N[k, k] = 1.0
            S[k] = branch.current

        elif isinstance(branch, Inductor):
            # V = 0 at DC
            M[k, k] = 1.0

    return M, N, S


# Scale each row to a largest entry of 1 first, so rows with large
# resistances don't make a solvable system look singular.
def solve_tableau(tableau, rhs):
    scale = np.abs(tableau).max(axis=1)
    scale[scale == 0] = 1.0

    tableau = tableau / scale[:, None]
    rhs = rhs / scale

    try:
        # This line of code is essentially just a quick Gaussian elimination,
        # and the nonsingular matrix gives one solution. If it is nearly
        # singular we reject it. To go more in depth the library does it with
        # LU factorization, which saves us a lot of extra work
        # programming-wise.
        x = np.linalg.solve(tableau, rhs)
    except np.linalg.LinAlgError:
        raise CircuitError(NO_UNIQUE_SOLUTION) from None

    if (
        not np.all(np.isfinite(x))
        or np.linalg.cond(tableau) > MAX_CONDITION
    ):
        raise CircuitError(NO_UNIQUE_SOLUTION)

    return x


# Branch voltages are linked to node voltages by A^T x e = V using
# transposition. The code starts at the ground node and fills in each new node
# from one already known. This is essentially applying back-substitution in
# Gauss's method.
def node_voltages(branches, node_of, references, v, n_nodes):
    adjacency = {}

    for k, branch in enumerate(branches):
        node_a = node_of[branch.a]
        node_b = node_of[branch.b]

        # V(b) = V(a) - v
        adjacency.setdefault(node_a, []).append((node_b, -v[k]))
        adjacency.setdefault(node_b, []).append((node_a, +v[k]))

    voltages = np.zeros(n_nodes)

    for reference in references:
        seen = {reference}
        queue = deque([reference])

        while queue:
            node = queue.popleft()

            for other, step in adjacency.get(node, []):
                if other not in seen:
                    seen.add(other)
                    voltages[other] = voltages[node] + step
                    queue.append(other)

    return voltages


# Returns the same DCSolution as solve_dc.
def solve_2b(circuit):
    node_of = circuit.node_map()
    ground_terminal = circuit.ground_terminal()

    if ground_terminal is None:
        return DCSolution(node_of, np.zeros(0), {})

    n_nodes = len(set(node_of.values()))
    ground = node_of[ground_terminal]

    branches = get_branches(circuit)

    # Capacitors are open at DC.
    currents = {
        component: 0.0
        for component in circuit.components
        if isinstance(component, Capacitor)
    }

    if not branches:
        return DCSolution(node_of, np.zeros(n_nodes), currents)

    # Clear errors for circuits with no unique solution.
    ideal = [
        branch for branch in branches
        if isinstance(branch, Battery) and branch.is_ideal
    ]
    inductors = [
        branch for branch in branches
        if isinstance(branch, Inductor)
    ]

    check_ideal_batteries(ideal, node_of)
    check_ideal_inductors(ideal, inductors, node_of)
    check_current_sources(branches, node_of)

    nodes, references = reference_nodes(branches, node_of, ground)

    A = incidence_matrix(branches, node_of, nodes, references)
    B = loop_matrix(branches, node_of)
    M, N, S = branch_equations(branches)

    b = len(branches)
    n1 = A.shape[0]     # number of KCL equations (nodes - 1 per piece)
    l = B.shape[0]      # number of KVL equations (independent loops)

    # The Rank of A is n − 1, so via rank nullity the null space of A has
    # dimension b − (n − 1). The independent KCL and KVL equations add up to b
    # and with the b component equations we get 2b equations for 2b unknowns.
    # The assert in this code checks that count and square system is not
    # automatically solvable, we later check that in other parts of the code.
    assert n1 + l == b

    # The three sets of equations are stacked into one block matrix equation
    # T x x = rhs with x = [V; I] and rhs = [0; 0; S]. Basically this is just
    # the matrix equation Ax = b written in blocks.
    # Unknowns are [V1..Vb, I1..Ib]
    big = np.block([
        [np.zeros((n1, b)), A],              # KCL
        [B, np.zeros((l, b))],               # KVL
        [M, N],                              # constitutive rows
    ])
    rhs = np.concatenate([np.zeros(n1 + l), S])

    x = solve_tableau(big, rhs)

    V = x[:b]
    I = x[b:]

    for k, branch in enumerate(branches):
        currents[branch] = float(I[k])

    voltages = node_voltages(
        branches, node_of, references, V, n_nodes
    )

    return DCSolution(node_of, voltages, currents)
