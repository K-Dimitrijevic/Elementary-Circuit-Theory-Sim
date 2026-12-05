# Circuit model: components, connections, and nodes found with union-find.

from model.components import (
    Battery,
    Wire,
    Ground,
)


# Groups connected terminals into nodes.
class UnionFind:
    def __init__(self, items=()):
        self.parent = {}
        self.size = {}

        for item in items:
            self.find(item)

    def find(self, x):

        if x not in self.parent:
            self.parent[x] = x
            self.size[x] = 1
            return x

        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]

        return x

    def union(self, x, y):
        root_x = self.find(x)
        root_y = self.find(y)

        if root_x == root_y:
            return False

        if self.size[root_x] < self.size[root_y]:
            root_x, root_y = root_y, root_x

        self.parent[root_y] = root_x
        self.size[root_x] += self.size[root_y]

        return True


class Circuit:
    def __init__(self):

        self.components = []
        self.connections = []

        # None: pick the ground automatically.
        self.ground = None

    def add(self, component):

        if component in self.components:
            raise ValueError(
                component.label + " is already in the circuit"
            )

        self.components.append(component)

        return component

    # Also removes the component's connections.
    def remove(self, component):
        self.components.remove(component)

        kept = []

        for t1, t2 in self.connections:

            if (
                t1.component is not component
                and t2.component is not component
            ):
                kept.append((t1, t2))

        self.connections = kept

        if (
            self.ground is not None
            and self.ground.component is component
        ):
            self.ground = None

    def connect(self, t1, t2):
        for terminal in (t1, t2):

            if terminal.component not in self.components:
                raise ValueError(
                    str(terminal)
                    + " belongs to a component that is not in this circuit"
                )

        self.connections.append((t1, t2))

    def disconnect(self, t1, t2):
        self.connections = [
            (a, b)
            for a, b in self.connections
            if not (
                (a == t1 and b == t2)
                or
                (a == t2 and b == t1)
            )
        ]

    # Map every terminal to a node number.
    def node_map(self):
        terminals = []

        for component in self.components:

            for terminal in component.terminals:
                terminals.append(terminal)

        uf = UnionFind(terminals)

        for t1, t2 in self.connections:
            uf.union(t1, t2)

        # Ideal wires have the same voltage at both ends.
        for component in self.components:

            if isinstance(component, Wire):
                uf.union(component.a, component.b)

        # All ground parts are one node.
        ground_components = [
            component
            for component in self.components
            if isinstance(component, Ground)
        ]

        if ground_components:

            reference = ground_components[0].terminal

            for component in ground_components[1:]:
                uf.union(reference, component.terminal)

            if self.ground is not None:
                uf.union(reference, self.ground)

        node_number = {}
        result = {}

        for terminal in terminals:

            root = uf.find(terminal)

            if root not in node_number:
                node_number[root] = len(node_number)

            result[terminal] = node_number[root]

        return result

    # Ground part, else the first battery's minus, else the first terminal.
    def ground_terminal(self):
        if self.ground is not None:
            return self.ground

        for component in self.components:

            if isinstance(component, Ground):
                return component.terminal

        for component in self.components:

            if isinstance(component, Battery):
                return component.minus

        if self.components:
            return self.components[0].a

        return None

    # Node numbers shown to the user, with ground as N0.
    def display_node_numbers(self):
        node_map = self.node_map()
        ground_node = node_map.get(self.ground_terminal())

        display = {}

        if ground_node is not None:
            display[ground_node] = 0

        next_number = 1

        for node in sorted(set(node_map.values())):

            if node not in display:
                display[node] = next_number
                next_number += 1

        return display

    def get_grounds(self):
        return [
            component
            for component in self.components
            if isinstance(component, Ground)
        ]

    def connection_count(self, terminal):
        return sum(
            1
            for t1, t2 in self.connections
            if t1 == terminal or t2 == terminal
        )