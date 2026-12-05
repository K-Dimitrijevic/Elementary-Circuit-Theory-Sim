# Graphics for each component type.

from PySide6.QtCore import Qt, QPointF
from PySide6.QtGui import (
    QPen,
    QColor,
    QPainterPath,
    QBrush,
    QFont,
)
from PySide6.QtWidgets import (
    QGraphicsPathItem,
    QGraphicsItem,
    QGraphicsEllipseItem,
    QGraphicsSimpleTextItem,
)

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


# Connection point drawn on a component.
class TerminalItem(QGraphicsEllipseItem):
    def __init__(self, x, y, parent, terminal=None):
        super().__init__(-5, -5, 10, 10, parent)

        self.terminal = terminal
        self.setPos(x, y)

        self.setBrush(QBrush(QColor("#3983db")))
        self.setPen(QPen(QColor("white"), 1))
        self.setZValue(2)

        self.setAcceptHoverEvents(True)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setToolTip("Connection point")

    def hoverEnterEvent(self, event):
        self.setBrush(QBrush(QColor("#27ae60")))
        super().hoverEnterEvent(event)

    def hoverLeaveEvent(self, event):
        self.setBrush(QBrush(QColor("#3983db")))
        super().hoverLeaveEvent(event)

    def connection_position(self):
        return self.mapToScene(QPointF(0, 0))


class CircuitItem(QGraphicsPathItem):

    def __init__(self, component=None):
        super().__init__()

        self.component = component
        self.solution_visible = True

        pen = QPen(QColor("black"), 3)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)

        self.setPen(pen)

        self.setFlag(
            QGraphicsItem.GraphicsItemFlag.ItemIsMovable
        )

        self.setFlag(
            QGraphicsItem.GraphicsItemFlag.ItemIsSelectable
        )

        self.terminal_items = []

        self.value_label = QGraphicsSimpleTextItem("", self)

        self.value_label.setBrush(
            QBrush(QColor("#222222"))
        )

        font = QFont("Arial", 10)
        font.setBold(True)

        self.value_label.setFont(font)

        self.value_label.setAcceptedMouseButtons(
            Qt.MouseButton.NoButton
        )

    def add_terminals(self, reversed_order=False):

        terminal_a = None
        terminal_b = None

        if self.component is not None:
            terminal_a = self.component.a
            terminal_b = self.component.b

        if reversed_order:
            terminal_a, terminal_b = terminal_b, terminal_a

        self.left_terminal = TerminalItem(
            -60, 0, self, terminal_a
        )

        self.right_terminal = TerminalItem(
            60, 0, self, terminal_b
        )

        self.terminal_items = [
            self.left_terminal,
            self.right_terminal,
        ]

    # Values are only hidden while the solution is hidden.
    def should_hide_value(self, key):
        if self.solution_visible:
            return False

        if self.component is None:
            return False

        return self.component.is_value_hidden(key)

    def set_solution_visible(self, visible):
        self.solution_visible = bool(visible)
        self.update_label()

    def setRotation(self, angle):
        super().setRotation(angle)
        self.update_label()

    def update_label(self):
        component = self.component

        if isinstance(component, Voltmeter):
            text = "— V"

        elif isinstance(component, Ammeter):
            text = "— A"

        elif isinstance(component, Battery):
            if self.should_hide_value("source_voltage"):
                text = "? V"
            else:
                text = f"{component.voltage:g} V"

        elif isinstance(component, Resistor):
            if self.should_hide_value("resistance"):
                text = "? Ω"
            else:
                text = f"{component.resistance:g} Ω"

        elif isinstance(component, Wire):
            text = "0 Ω"

        elif isinstance(component, Capacitor):
            if self.should_hide_value("capacitance"):
                text = "? µF"
            else:
                capacitance_uf = component.capacitance * 1e6
                text = f"{capacitance_uf:g} µF"

        elif isinstance(component, CurrentSource):
            if self.should_hide_value("source_current"):
                text = "? A"
            else:
                text = f"{component.current:g} A"

        elif isinstance(component, Inductor):
            if self.should_hide_value("inductance"):
                text = "? mH"
            else:
                inductance_mh = component.inductance * 1000
                text = f"{inductance_mh:g} mH"

        else:
            text = ""

        self.value_label.setText(text)

        color = "#2872c7" if "?" in text else "#222222"

        self.value_label.setBrush(
            QBrush(QColor(color))
        )

        self.position_value_label()

    # Keep the label upright when the part is rotated.
    def position_value_label(self):
        width = self.value_label.boundingRect().width()
        height = self.value_label.boundingRect().height()
        angle = self.rotation()

        self.value_label.setRotation(-angle)

        if angle % 180 == 0:
            position = QPointF(-width / 2, 25)
        else:
            position = QPointF(30, -height / 2)

        center = self.mapToScene(QPointF(0, 0))

        self.value_label.setPos(
            self.mapFromScene(center + position)
        )


class BatteryItem(CircuitItem):

    def __init__(self, component=None):
        super().__init__(component)

        path = QPainterPath()

        path.moveTo(-60, 0)
        path.lineTo(-18, 0)

        # Battery plates.
        for x, height in [
            (-18, 20),
            (-6, 10),
            (6, 20),
            (18, 10),
        ]:
            path.moveTo(x, -height)
            path.lineTo(x, height)

        path.moveTo(-6, 0)
        path.lineTo(6, 0)

        path.moveTo(18, 0)
        path.lineTo(60, 0)

        self.setPath(path)

        self.add_terminals(reversed_order=True)

        self.left_terminal.setToolTip(
            "Positive terminal (+)"
        )

        self.right_terminal.setToolTip(
            "Negative terminal (-)"
        )

        self.positive_label = QGraphicsSimpleTextItem(
            "+", self
        )

        self.negative_label = QGraphicsSimpleTextItem(
            "−", self
        )

        font = QFont("Arial", 12)
        font.setBold(True)

        self.positive_label.setFont(font)
        self.negative_label.setFont(font)

        self.positive_label.setBrush(
            QBrush(QColor("#222222"))
        )

        self.negative_label.setBrush(
            QBrush(QColor("#222222"))
        )

        self.positive_label.setPos(-45, -30)
        self.negative_label.setPos(35, -30)

        self.positive_label.setAcceptedMouseButtons(
            Qt.MouseButton.NoButton
        )

        self.negative_label.setAcceptedMouseButtons(
            Qt.MouseButton.NoButton
        )

        self.update_label()

    def update_label(self):
        super().update_label()

        angle = self.rotation()

        for label, x in [
            (self.positive_label, -40),
            (self.negative_label, 40),
        ]:
            label.setRotation(-angle)

            width = label.boundingRect().width()
            height = label.boundingRect().height()

            position = self.mapToScene(QPointF(x, 0))

            if angle % 180 == 0:
                position += QPointF(-width / 2, -30)
            else:
                position += QPointF(-30, -height / 2)

            label.setPos(self.mapFromScene(position))


class ResistorItem(CircuitItem):

    def __init__(self, component=None):
        super().__init__(component)

        path = QPainterPath()

        path.moveTo(-60, 0)
        path.lineTo(-36, 0)
        path.lineTo(-27, -15)
        path.lineTo(-18, 15)
        path.lineTo(-9, -15)
        path.lineTo(0, 15)
        path.lineTo(9, -15)
        path.lineTo(18, 15)
        path.lineTo(27, -15)
        path.lineTo(36, 0)
        path.lineTo(60, 0)

        self.setPath(path)

        self.add_terminals()
        self.update_label()


class WireItem(CircuitItem):

    def __init__(self, component=None):
        super().__init__(component)

        path = QPainterPath()

        path.moveTo(-60, 0)
        path.lineTo(60, 0)

        self.setPath(path)

        self.add_terminals()
        self.update_label()


class CapacitorItem(CircuitItem):

    def __init__(self, component=None):
        super().__init__(component)

        path = QPainterPath()

        path.moveTo(-60, 0)
        path.lineTo(-8, 0)

        # Capacitor plates.
        path.moveTo(-8, -20)
        path.lineTo(-8, 20)

        path.moveTo(8, -20)
        path.lineTo(8, 20)

        path.moveTo(8, 0)
        path.lineTo(60, 0)

        self.setPath(path)

        self.add_terminals()

        self.left_terminal.setToolTip(
            "Capacitor terminal A"
        )

        self.right_terminal.setToolTip(
            "Capacitor terminal B"
        )

        self.update_label()


# Shared drawing for voltmeters and ammeters.
class MeterItem(CircuitItem):
    def __init__(self, component=None, symbol="V", unit="V"):
        super().__init__(component)

        self.unit = unit
        self.reading = None

        path = QPainterPath()

        path.moveTo(-60, 0)
        path.lineTo(-23, 0)

        path.addEllipse(-23, -23, 46, 46)

        path.moveTo(23, 0)
        path.lineTo(60, 0)

        self.setPath(path)

        # Put the + terminal on the left.
        reversed_order = (
            component is not None
            and getattr(component, "plus", component.a)
            is component.b
        )

        self.add_terminals(
            reversed_order=reversed_order
        )

        self.left_terminal.setToolTip(
            "Positive terminal (+)"
        )

        self.right_terminal.setToolTip(
            "Negative terminal (-)"
        )

        self.symbol_label = QGraphicsSimpleTextItem(
            symbol, self
        )

        symbol_font = QFont("Arial", 18)
        symbol_font.setBold(True)

        self.symbol_label.setFont(symbol_font)

        self.symbol_label.setBrush(
            QBrush(QColor("#222222"))
        )

        self.symbol_label.setAcceptedMouseButtons(
            Qt.MouseButton.NoButton
        )

        self.positive_label = QGraphicsSimpleTextItem(
            "+", self
        )

        self.negative_label = QGraphicsSimpleTextItem(
            "−", self
        )

        polarity_font = QFont("Arial", 12)
        polarity_font.setBold(True)

        for label in [
            self.positive_label,
            self.negative_label,
        ]:

            label.setFont(polarity_font)

            label.setBrush(
                QBrush(QColor("#222222"))
            )

            label.setAcceptedMouseButtons(
                Qt.MouseButton.NoButton
            )

        self.update_label()

    def set_reading(self, reading):
        if reading is None:
            self.reading = None
        else:
            self.reading = float(reading)

        self.update_label()

    def update_label(self):
        key = "voltage" if self.unit == "V" else "current"

        hidden = self.should_hide_value(key)

        if hidden:
            text = f"? {self.unit}"

        elif self.reading is None:
            text = f"— {self.unit}"

        else:
            reading = self.reading

            # Avoid displaying negative zero.
            if abs(reading) < 1e-8:
                reading = 0.0

            text = f"{reading:.6g} {self.unit}"

        self.value_label.setText(text)

        if self.reading is None or hidden:

            self.value_label.setBrush(
                QBrush(QColor("#777777"))
            )

        else:

            self.value_label.setBrush(
                QBrush(QColor("#187b47"))
            )

        self.position_value_label()

        angle = self.rotation()

        # Keep the symbol and labels upright when rotated.
        self.symbol_label.setRotation(-angle)

        width = self.symbol_label.boundingRect().width()
        height = self.symbol_label.boundingRect().height()

        center = self.mapToScene(QPointF(0, 0))

        self.symbol_label.setPos(
            self.mapFromScene(
                center + QPointF(-width / 2, -height / 2)
            )
        )

        for label, x in [
            (self.positive_label, -40),
            (self.negative_label, 40),
        ]:

            label.setRotation(-angle)

            width = label.boundingRect().width()
            height = label.boundingRect().height()

            position = self.mapToScene(QPointF(x, 0))

            if angle % 180 == 0:
                position += QPointF(-width / 2, -30)
            else:
                position += QPointF(-30, -height / 2)

            label.setPos(
                self.mapFromScene(position)
            )


class VoltmeterItem(MeterItem):
    def __init__(self, component=None):

        super().__init__(
            component=component,
            symbol="V",
            unit="V",
        )

        self.setToolTip(
            "Voltmeter: connect in parallel to measure voltage."
        )


class AmmeterItem(MeterItem):
    def __init__(self, component=None):

        super().__init__(
            component=component,
            symbol="A",
            unit="A",
        )

        self.setToolTip(
            "Ammeter: connect in series to measure current."
        )


class JunctionItem(CircuitItem):
    def __init__(self, component=None):
        super().__init__(component)

        self.reading = None
        self.node_number = None

        path = QPainterPath()
        path.addEllipse(-7, -7, 14, 14)

        self.setPath(path)
        self.setBrush(QBrush(QColor("black")))

        terminal = None

        if component is not None:
            terminal = component.terminal

        # One terminal for every wire.
        self.center_terminal = TerminalItem(
            0, 0, self, terminal
        )

        self.center_terminal.setToolTip(
            "Junction: click to connect another wire."
        )

        self.terminal_items = [
            self.center_terminal,
        ]

        self.setToolTip(
            "Electrical junction connecting multiple wires."
        )

        self.update_label()

    def set_reading(self, reading, node_number=None):
        self.reading = reading
        self.node_number = node_number

        self.update_label()

    def update_label(self):

        if self.node_number is None:
            name = "Node"
        else:
            name = f"N{self.node_number}"

        if self.should_hide_value("voltage"):

            text = f"{name}: ? V"

            self.value_label.setBrush(
                QBrush(QColor("#777777"))
            )

        elif self.reading is None:

            text = f"{name}: — V"

            self.value_label.setBrush(
                QBrush(QColor("#777777"))
            )

        else:

            voltage = self.reading

            if abs(voltage) < 1e-9:
                voltage = 0.0

            text = f"{name}: {voltage:.6g} V"

            self.value_label.setBrush(
                QBrush(QColor("#187b47"))
            )

        self.value_label.setText(text)

        self.position_value_label()

    def position_value_label(self):
        angle = self.rotation()

        self.value_label.setRotation(-angle)

        width = self.value_label.boundingRect().width()

        center = self.mapToScene(QPointF(0, 0))

        position = center + QPointF(
            -width / 2, -28
        )

        self.value_label.setPos(
            self.mapFromScene(position)
        )


class GroundItem(CircuitItem):
    def __init__(self, component=None):
        super().__init__(component)

        path = QPainterPath()

        path.moveTo(0, -30)
        path.lineTo(0, 0)

        path.moveTo(-20, 0)
        path.lineTo(20, 0)

        path.moveTo(-13, 8)
        path.lineTo(13, 8)

        path.moveTo(-6, 16)
        path.lineTo(6, 16)

        self.setPath(path)

        terminal = None

        if component is not None:
            terminal = component.terminal

        self.ground_terminal = TerminalItem(
            0, -30, self, terminal
        )

        self.ground_terminal.setToolTip(
            "Ground connection: 0 V reference."
        )

        self.terminal_items = [
            self.ground_terminal,
        ]

        self.setToolTip(
            "Ground: reference point for node voltages."
        )

        self.update_label()

    def update_label(self):

        self.value_label.setText("0 V")

        self.value_label.setBrush(
            QBrush(QColor("#187b47"))
        )

        self.position_value_label()


class CurrentSourceItem(CircuitItem):
    def __init__(self, component=None):
        super().__init__(component)

        self.add_terminals()

        self.setToolTip(
            "Independent current source: supplies a specified current."
        )

        self.update_label()

    def update_label(self):
        path = QPainterPath()

        path.moveTo(-60, 0)
        path.lineTo(-23, 0)

        path.addEllipse(-23, -23, 46, 46)

        path.moveTo(23, 0)
        path.lineTo(60, 0)

        # The arrow always points from A to B; a negative value flows the
        # other way, so the sign on the label is the only direction marker.
        path.moveTo(-14, 0)
        path.lineTo(14, 0)

        path.moveTo(5, -8)
        path.lineTo(14, 0)
        path.lineTo(5, 8)

        self.setPath(path)

        self.left_terminal.setToolTip(
            "Terminal A: positive current enters here."
        )

        self.right_terminal.setToolTip(
            "Terminal B: positive current exits here."
        )

        super().update_label()


class InductorItem(CircuitItem):
    def __init__(self, component=None):
        super().__init__(component)

        path = QPainterPath()

        path.moveTo(-60, 0)
        path.lineTo(-40, 0)

        # Four coil loops.
        for x in range(-40, 40, 20):

            path.arcTo(
                x,
                -12,
                20,
                24,
                180,
                -180,
            )

        path.lineTo(60, 0)

        self.setPath(path)

        self.add_terminals()

        self.left_terminal.setToolTip(
            "Inductor terminal A"
        )

        self.right_terminal.setToolTip(
            "Inductor terminal B"
        )

        self.setToolTip(
            "Inductor: stores magnetic energy. "
            "Acts as an ideal short circuit at DC steady state."
        )

        self.update_label()