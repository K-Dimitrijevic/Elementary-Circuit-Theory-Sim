# Canvas for placing, wiring and solving components.

import math

from PySide6.QtCore import QLineF, QRectF, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QPainter,
    QPen,
    QBrush,
    QPainterPath,
)
from PySide6.QtWidgets import (
    QGraphicsScene,
    QGraphicsView,
    QGraphicsPathItem,
    QGraphicsItem,
)

from gui.items import (
    BatteryItem,
    ResistorItem,
    WireItem,
    CapacitorItem,
    VoltmeterItem,
    AmmeterItem,
    MeterItem,
    JunctionItem,
    GroundItem,
    CurrentSourceItem,
    InductorItem,
    CircuitItem,
    TerminalItem,
)

from model.circuit import Circuit

from model.components import (
    Battery,
    Resistor,
    Wire,
    Capacitor,
    Voltmeter,
    Ammeter,
    Junction,
    Ground,
    CurrentSource,
    Inductor,
)

from gui.history import CircuitHistory
from solver.mna import solve_dc, CircuitError
from solver.tableau import solve_2b


# Wire between two terminals.
class ConnectionWire(QGraphicsPathItem):
    def __init__(self, preview=False):
        super().__init__()

        self.preview = preview
        self.start = None
        self.end = None
        # How far the dragged bend sits from the midpoint, so it moves
        # with the components instead of staying at a fixed x.
        self.bend_offset = 0.0
        self.drag_offset = None

        self.setZValue(-1)

        if not preview:

            self.setFlag(
                QGraphicsItem.GraphicsItemFlag.ItemIsSelectable
            )

            self.setCursor(
                Qt.CursorShape.SizeHorCursor
            )

            self.setToolTip(
                "Drag to adjust wire. Double-click to reset. Delete to remove."
            )

        else:

            self.setAcceptedMouseButtons(
                Qt.MouseButton.NoButton
            )

        self.update_pen()

    def update_pen(self, selected=False):

        if self.preview:

            pen = QPen(QColor("#3983db"), 2)
            pen.setStyle(Qt.PenStyle.DashLine)

        elif selected:

            pen = QPen(QColor("#3983db"), 4)

        else:

            pen = QPen(QColor("black"), 3)

        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)

        self.setPen(pen)

    def itemChange(self, change, value):

        if change == (
            QGraphicsItem.GraphicsItemChange.ItemSelectedHasChanged
        ):

            self.update_pen(bool(value))

        return super().itemChange(change, value)

    # Right-angled path: across, down, across.
    def update_path(self, start, end):
        self.start = start
        self.end = end

        path = QPainterPath()
        path.moveTo(start)

        middle_x = (start.x() + end.x()) / 2 + self.bend_offset

        path.lineTo(middle_x, start.y())
        path.lineTo(middle_x, end.y())
        path.lineTo(end)

        self.setPath(path)

    def mousePressEvent(self, event):

        super().mousePressEvent(event)

        if not self.preview and event.button() == Qt.MouseButton.LeftButton:

            middle = (self.start.x() + self.end.x()) / 2 + self.bend_offset

            self.drag_offset = event.scenePos().x() - middle

            event.accept()

    def mouseMoveEvent(self, event):

        if self.drag_offset is not None:

            x = event.scenePos().x() - self.drag_offset

            self.bend_offset = (
                round(x / 20) * 20
                - (self.start.x() + self.end.x()) / 2
            )

            self.update_path(self.start, self.end)

            event.accept()

        else:

            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):

        self.drag_offset = None

        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event):

        if not self.preview and event.button() == Qt.MouseButton.LeftButton:

            self.bend_offset = 0.0
            self.drag_offset = None

            self.update_path(self.start, self.end)

            event.accept()

        else:

            super().mouseDoubleClickEvent(event)


class CircuitCanvas(QGraphicsView):
    history_changed = Signal()
    measurements_changed = Signal()

    GRID = 20

    BACKGROUND = QColor("#f4f7fb")
    GRID_COLOR = QColor("#dde3ea")

    COMPONENTS = {
        "Battery": BatteryItem,
        "Resistor": ResistorItem,
        "Wire": WireItem,
        "Capacitor": CapacitorItem,
        "Voltmeter": VoltmeterItem,
        "Ammeter": AmmeterItem,
        "Junction": JunctionItem,
        "Ground": GroundItem,
        "CurrentSource": CurrentSourceItem,
        "Inductor": InductorItem,
    }

    # The first solver is the default.
    SOLVERS = {
        "2b Method": solve_2b,
        "Nodal Analysis (MNA)": solve_dc,
    }

    def __init__(self, parent=None):

        super().__init__(parent)

        self.setScene(
            QGraphicsScene(
                QRectF(-2000, -2000, 4000, 4000), self
            )
        )

        self.setRenderHint(
            QPainter.RenderHint.Antialiasing
        )

        self.setAcceptDrops(True)
        self.viewport().setAcceptDrops(True)

        self.setFocusPolicy(
            Qt.FocusPolicy.StrongFocus
        )

        self.setTransformationAnchor(
            QGraphicsView.ViewportAnchor.AnchorUnderMouse
        )

        self.circuit = Circuit()

        self.solution = None
        self.simulation_error = None

        self.solution_visible = True
        self.last_saved_state = None

        self.connections = []
        self.pending_terminal = None

        self.preview_wire = None

        self.setMouseTracking(True)
        self.viewport().setMouseTracking(True)

        self.solver_name = next(iter(self.SOLVERS))

        self.history = CircuitHistory()

        self.save_history()

    def set_solution_visible(self, visible):
        self.solution_visible = bool(visible)

        for item in self.scene().items():

            if isinstance(item, CircuitItem):

                item.set_solution_visible(
                    self.solution_visible
                )

        self.update_simulation()

    def set_solver(self, name):
        if name not in self.SOLVERS:
            raise ValueError(f"Unknown solver: {name}")

        self.solver_name = name

        self.update_simulation()

    # Solve the circuit and refresh every label.
    def update_simulation(self):
        self.solution = None
        self.simulation_error = None

        grounds = self.circuit.get_grounds()

        self.circuit.ground = (
            grounds[0].a if grounds else None
        )

        if self.circuit.components:

            try:

                solve = self.SOLVERS[self.solver_name]

                self.solution = solve(self.circuit)

            except CircuitError as error:

                self.simulation_error = str(error)

        for item in self.scene().items():

            if isinstance(item, CircuitItem):

                item.set_solution_visible(
                    self.solution_visible
                )

        self.update_meter_readings()

        # Node numbers for junction labels (ground is N0).
        node_of = self.circuit.node_map()
        display_numbers = self.circuit.display_node_numbers()

        for item in self.scene().items():

            if isinstance(item, GroundItem):

                item.update_label()

            elif isinstance(item, JunctionItem):

                component = item.component
                voltage = None

                if (
                    self.solution is not None
                    and component.a in self.solution.node_of
                ):

                    voltage = self.solution.voltage(
                        component.a
                    )

                    if abs(voltage) < 1e-9:
                        voltage = 0.0

                # The item decides whether to hide it.
                item.set_reading(
                    voltage,
                    display_numbers.get(
                        node_of.get(component.a)
                    ),
                )

        self.measurements_changed.emit()

    def meter_is_connected(self, component):
        connected_terminals = set()

        for first, second in self.circuit.connections:

            connected_terminals.add(first)
            connected_terminals.add(second)

        return (
            component.a in connected_terminals
            and component.b in connected_terminals
        )

    def update_meter_readings(self):
        for item in self.scene().items():

            if not isinstance(item, MeterItem):

                continue

            component = item.component

            if self.solution is None:

                item.set_reading(None)

                continue

            if component not in self.circuit.components:

                item.set_reading(None)

                continue

            # Disconnected meters show no reading.
            if not self.meter_is_connected(component):

                item.set_reading(None)

                continue

            if isinstance(component, Voltmeter):

                item.set_reading(
                    self.solution.voltmeter_reading(component)
                )

            elif isinstance(component, Ammeter):

                if component not in self.solution.currents:

                    item.set_reading(None)

                    continue

                # Positive current enters the + terminal.
                item.set_reading(
                    self.solution.ammeter_reading(component)
                )

    # Snapshot of the circuit, used by undo and redo.
    def get_state(self):
        components = []
        connections = []
        items = {}

        for item in self.scene().items():

            if isinstance(item, CircuitItem):

                items[item.component] = item

        for component in self.circuit.components:

            item = items[component]

            data = {
                "type": type(component).__name__,
                "name": component.name,
                "uid": component.uid,
                "x": item.x(),
                "y": item.y(),
                "rotation": item.rotation(),
                "hidden_values": sorted(
                    component.get_hidden_values()
                ),
            }

            if isinstance(component, Battery):

                data["voltage"] = component.voltage

                data["internal_resistance"] = (
                    component.internal_resistance
                )

            elif isinstance(component, Resistor):

                data["resistance"] = component.resistance

            elif isinstance(component, Capacitor):

                data["capacitance"] = component.capacitance

            elif isinstance(component, CurrentSource):

                data["current"] = component.current

            elif isinstance(component, Inductor):

                data["inductance"] = component.inductance

            elif isinstance(component, (Voltmeter, Ammeter)):

                data["resistance"] = component.resistance

            components.append(data)

        for first, second, line in self.connections:

            connections.append({

                "first": self.circuit.components.index(
                    first.terminal.component
                ),

                "first_terminal": first.terminal.index,

                "second": self.circuit.components.index(
                    second.terminal.component
                ),

                "second_terminal": second.terminal.index,

                "bend_offset": line.bend_offset,

            })

        return {
            "components": components,
            "connections": connections,
        }

    def save_history(self):

        self.update_simulation()

        state = self.get_state()

        if state != self.last_saved_state:

            self.history.save(state)

            self.last_saved_state = state

            self.history_changed.emit()

    def restore_state(self, state):
        self.clear_canvas(record_history=False)

        items = []

        for data in state["components"]:

            name = data["type"]

            if name == "Battery":

                component = Battery(
                    data["voltage"],
                    data["internal_resistance"],
                    name=data["name"],
                )

            elif name == "Resistor":

                component = Resistor(
                    data["resistance"],
                    name=data["name"],
                )

            elif name == "Capacitor":

                component = Capacitor(
                    data["capacitance"],
                    name=data["name"],
                )

            elif name == "CurrentSource":

                component = CurrentSource(
                    data["current"],
                    name=data["name"],
                )

            elif name == "Inductor":

                component = Inductor(
                    data["inductance"],
                    name=data["name"],
                )

            elif name == "Voltmeter":

                component = Voltmeter(
                    resistance=data.get(
                        "resistance", 10_000_000.0
                    ),
                    name=data["name"],
                )

            elif name == "Ammeter":

                component = Ammeter(
                    resistance=data.get(
                        "resistance", 0.001
                    ),
                    name=data["name"],
                )

            elif name == "Wire":

                component = Wire(
                    name=data["name"]
                )

            elif name == "Junction":

                component = Junction(
                    name=data["name"]
                )

            elif name == "Ground":

                component = Ground(
                    name=data["name"]
                )

            else:

                raise ValueError(
                    f"Unknown component type: {name}"
                )

            # Keep the old number so labels like "Resistor #3" survive undo.
            component.uid = data.get("uid", component.uid)

            component.restore_hidden_values(
                data.get("hidden_values", [])
            )

            self.circuit.add(component)

            item = self.COMPONENTS[name](component)

            item.set_solution_visible(
                self.solution_visible
            )

            item.setPos(
                data["x"],
                data["y"],
            )

            item.setRotation(
                data["rotation"]
            )

            item.update_label()

            self.scene().addItem(item)

            items.append(item)

        for data in state["connections"]:

            first_item = items[data["first"]]
            second_item = items[data["second"]]

            first = None
            second = None

            for terminal in first_item.terminal_items:

                if terminal.terminal.index == data["first_terminal"]:

                    first = terminal

            for terminal in second_item.terminal_items:

                if terminal.terminal.index == data["second_terminal"]:

                    second = terminal

            line = ConnectionWire()

            line.bend_offset = data["bend_offset"]

            line.update_path(
                first.connection_position(),
                second.connection_position(),
            )

            self.scene().addItem(line)

            self.connections.append(
                (first, second, line)
            )

            self.circuit.connect(
                first.terminal,
                second.terminal,
            )

        self.update_connections()

        self.update_simulation()

        self.last_saved_state = self.get_state()

    def undo(self):

        self.cancel_connection()

        state = self.history.undo()

        if state is not None:

            self.restore_state(state)

        self.history_changed.emit()

        self.setFocus()

    def redo(self):

        self.cancel_connection()

        state = self.history.redo()

        if state is not None:

            self.restore_state(state)

        self.history_changed.emit()

        self.setFocus()

    # Scroll to zoom.
    def wheelEvent(self, event):
        delta = event.angleDelta().y()

        if delta == 0:

            event.ignore()

            return

        current_zoom = self.transform().m11()

        # One mouse-wheel notch (120) zooms 15%; a trackpad sends many small
        # steps, so zoom in proportion instead of 15% per event.
        factor = 1.15 ** (delta / 120)

        new_zoom = current_zoom * factor

        new_zoom = max(
            0.25,
            min(2.5, new_zoom),
        )

        factor = new_zoom / current_zoom

        self.scale(factor, factor)

        event.accept()

    # Grid background.
    def drawBackground(self, painter, rect):
        painter.fillRect(rect, self.BACKGROUND)

        g = self.GRID

        left = math.floor(rect.left() / g) * g
        top = math.floor(rect.top() / g) * g

        lines = [
            QLineF(x, rect.top(), x, rect.bottom())
            for x in range(left, int(rect.right()) + 1, g)
        ]

        lines += [
            QLineF(rect.left(), y, rect.right(), y)
            for y in range(top, int(rect.bottom()) + 1, g)
        ]

        painter.setPen(
            QPen(self.GRID_COLOR, 0)
        )

        painter.drawLines(lines)

    def dragEnterEvent(self, event):

        if event.mimeData().text() in self.COMPONENTS:

            event.acceptProposedAction()

        else:

            event.ignore()

    def dragMoveEvent(self, event):

        if event.mimeData().text() in self.COMPONENTS:

            event.acceptProposedAction()

        else:

            event.ignore()

    # Create the dropped component, snapped to the grid.
    def dropEvent(self, event):
        name = event.mimeData().text()

        if name not in self.COMPONENTS:

            event.ignore()

            return

        position = self.mapToScene(
            event.position().toPoint()
        )

        x = round(position.x() / self.GRID) * self.GRID
        y = round(position.y() / self.GRID) * self.GRID

        model_component = None

        if name == "Battery":

            model_component = Battery(9.0)

        elif name == "Resistor":

            model_component = Resistor(100.0)

        elif name == "Wire":

            model_component = Wire()

        elif name == "Capacitor":

            model_component = Capacitor(10e-6)

        elif name == "CurrentSource":

            model_component = CurrentSource(1.0)

        elif name == "Inductor":

            model_component = Inductor(0.01)

        elif name == "Voltmeter":

            model_component = Voltmeter()

        elif name == "Ammeter":

            model_component = Ammeter()

        elif name == "Junction":

            model_component = Junction()

        elif name == "Ground":

            # Only one ground part.
            if self.circuit.get_grounds():

                event.ignore()

                return

            model_component = Ground()

        if model_component is not None:

            self.circuit.add(model_component)

        component = self.COMPONENTS[name](model_component)

        component.set_solution_visible(
            self.solution_visible
        )

        component.setPos(x, y)

        self.scene().clearSelection()
        self.scene().addItem(component)

        component.setSelected(True)

        self.setFocus()

        self.save_history()

        event.acceptProposedAction()

    # Clicking a terminal starts or finishes a wire.
    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:

            position = event.position().toPoint()

            item = self.itemAt(position)

            if isinstance(item, TerminalItem):

                parent = item.parentItem()

                # Shift-click selects a junction or ground instead of wiring it.
                selecting_node = (
                    event.modifiers()
                    & Qt.KeyboardModifier.ShiftModifier
                    and isinstance(
                        parent, (JunctionItem, GroundItem)
                    )
                )

                if not selecting_node:

                    self.handle_terminal_click(item)

                    event.accept()

                    return

            if self.pending_terminal is not None:

                self.cancel_connection()

        super().mousePressEvent(event)

    def handle_terminal_click(self, terminal):
        if self.pending_terminal is None:

            self.pending_terminal = terminal

            terminal.setBrush(
                QBrush(QColor("#27ae60"))
            )

            position = terminal.connection_position()

            self.preview_wire = ConnectionWire(
                preview=True
            )

            self.preview_wire.update_path(
                position,
                position,
            )

            self.scene().addItem(self.preview_wire)

            return

        first = self.pending_terminal

        if first is terminal:

            self.cancel_connection()

            return

        # Skip duplicate wires.
        for start, end, line in self.connections:

            if (
                (start is first and end is terminal)
                or
                (start is terminal and end is first)
            ):

                self.cancel_connection()

                return

        line = ConnectionWire()

        line.update_path(
            first.connection_position(),
            terminal.connection_position(),
        )

        self.scene().addItem(line)

        self.connections.append(
            (first, terminal, line)
        )

        if (
            first.terminal is not None
            and terminal.terminal is not None
        ):

            self.circuit.connect(
                first.terminal,
                terminal.terminal,
            )

        self.cancel_connection()

        self.save_history()

    def cancel_connection(self):
        if self.pending_terminal is not None:

            self.pending_terminal.setBrush(
                QBrush(QColor("#3983db"))
            )

        if self.preview_wire is not None:

            self.scene().removeItem(self.preview_wire)

        self.pending_terminal = None
        self.preview_wire = None

    # Keep wires attached when components move.
    def update_connections(self):
        for first, second, line in self.connections:

            line.update_path(
                first.connection_position(),
                second.connection_position(),
            )

    def mouseMoveEvent(self, event):

        super().mouseMoveEvent(event)

        if self.preview_wire is not None:

            position = self.mapToScene(
                event.position().toPoint()
            )

            self.preview_wire.update_path(
                self.pending_terminal.connection_position(),
                position,
            )

        self.update_connections()

    # Snap moved components to the grid.
    def mouseReleaseEvent(self, event):
        super().mouseReleaseEvent(event)

        for item in self.scene().selectedItems():

            if isinstance(item, CircuitItem):

                x = round(item.x() / self.GRID) * self.GRID
                y = round(item.y() / self.GRID) * self.GRID

                item.setPos(x, y)

        self.update_connections()

        self.save_history()

    def mouseDoubleClickEvent(self, event):

        super().mouseDoubleClickEvent(event)

        self.save_history()

    def clear_canvas(self, record_history=True):
        self.cancel_connection()

        self.scene().clearSelection()

        self.connections.clear()
        self.circuit.components.clear()
        self.circuit.connections.clear()

        self.circuit.ground = None

        self.solution = None
        self.simulation_error = None

        self.scene().clear()

        if record_history:

            self.save_history()

    def remove_connection(self, wire):
        for first, second, line in self.connections[:]:

            if line is wire:

                terminal_a = first.terminal
                terminal_b = second.terminal

                if (
                    terminal_a is not None
                    and terminal_b is not None
                ):

                    self.circuit.disconnect(
                        terminal_a,
                        terminal_b,
                    )

                self.connections.remove(
                    (first, second, line)
                )

                self.scene().removeItem(line)

                break

    def remove_component(self, item):
        self.cancel_connection()

        for first, second, line in self.connections[:]:

            if (
                first.parentItem() is item
                or second.parentItem() is item
            ):

                self.remove_connection(line)

        if item.component is not None:

            self.circuit.remove(item.component)

        self.scene().removeItem(item)

    # R rotates, Delete removes, Esc cancels a wire, 0 resets zoom.
    def keyPressEvent(self, event):
        # The Mac "delete" key sends Backspace.
        if event.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):

            self.cancel_connection()

            selected = list(
                self.scene().selectedItems()
            )

            # Wires first, then components.
            for item in selected:

                if isinstance(item, ConnectionWire):

                    self.remove_connection(item)

            for item in selected:

                if isinstance(item, CircuitItem):

                    self.remove_component(item)

            self.save_history()

            event.accept()

        elif event.key() == Qt.Key.Key_R:

            for item in self.scene().selectedItems():

                if isinstance(item, CircuitItem):

                    item.setRotation(
                        (item.rotation() + 90) % 360
                    )

            self.update_connections()

            self.save_history()

            event.accept()

        elif event.key() == Qt.Key.Key_Escape:

            self.cancel_connection()

            event.accept()

        elif event.key() == Qt.Key.Key_0:

            self.resetTransform()

            event.accept()

        else:

            super().keyPressEvent(event)