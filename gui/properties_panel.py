# Side panel: edit values and show readings.

from PySide6.QtCore import Qt, Signal, QLocale
from PySide6.QtGui import (
    QPixmap,
    QPainter,
    QPen,
    QColor,
    QBrush,
    QFont,
)
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QLabel,
    QDoubleSpinBox,
    QPushButton,
    QFrame,
    QCheckBox,
    QHBoxLayout,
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


# Numbers without trailing zeros, written with the same decimal point the
# box reads back (a comma in some languages), so 8.5 can't turn into 85.
class ValueInput(QDoubleSpinBox):

    def textFromValue(self, value):
        locale = self.locale()
        locale.setNumberOptions(QLocale.NumberOption.OmitGroupSeparator)

        text = locale.toString(value, "f", self.decimals())
        point = locale.decimalPoint()

        if point in text:
            text = text.rstrip("0").rstrip(point)

        return text


class PropertiesPanel(QWidget):

    values_changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)

        self.selected_item = None
        self.solution = None
        self.solution_error = None
        self.solution_visible = True

        layout = QVBoxLayout(self)
        layout.setContentsMargins(15, 15, 15, 15)
        layout.setSpacing(12)

        self.title = QLabel("Component Properties")
        self.title.setStyleSheet(
            "font-size: 16px; font-weight: bold;"
        )

        separator = QFrame()
        separator.setFrameShape(QFrame.Shape.HLine)

        self.preview = QLabel()
        self.preview.setFixedHeight(80)
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview.setStyleSheet(
            "background-color: #f4f7fb;"
            "color: #555555;"
            "border: 1px solid #dde3ea;"
            "border-radius: 6px;"
        )

        self.description = QLabel("Select a component")
        self.description.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )
        self.description.setWordWrap(True)
        self.description.setStyleSheet(
            "font-size: 15px; font-weight: bold;"
        )

        self.value_label = QLabel("Value")

        self.value_input = ValueInput()
        self.value_input.setDecimals(6)
        self.value_input.setRange(0, 1000000000)
        self.value_input.setMinimumHeight(32)

        self.internal_resistance_label = QLabel(
            "Internal Resistance"
        )

        self.internal_resistance_input = ValueInput()
        self.internal_resistance_input.setDecimals(6)
        self.internal_resistance_input.setRange(
            0, 1000000000
        )
        self.internal_resistance_input.setSuffix(" Ω")
        self.internal_resistance_input.setMinimumHeight(32)
        self.internal_resistance_input.setValue(0)

        self.internal_resistance_input.setToolTip(
            "Use 0 Ω for an ideal battery or a positive "
            "resistance for a non-ideal battery."
        )

        self.apply_button = QPushButton("Apply Changes")
        self.apply_button.clicked.connect(self.apply_changes)
        self.apply_button.setMinimumHeight(36)

        self.apply_button.setStyleSheet("""
            QPushButton {
                background-color: #3983db;
                color: white;
                border: none;
                border-radius: 5px;
                padding: 8px;
            }

            QPushButton:hover {
                background-color: #2872c7;
            }

            QPushButton:pressed {
                background-color: #205da3;
            }

            QPushButton:disabled {
                background-color: #dce1e7;
                color: #888888;
            }
        """)

        self.help_text = QLabel(
            "Select a component on the canvas to edit its properties."
        )

        self.help_text.setWordWrap(True)
        self.help_text.setStyleSheet(
            "color: #777777; font-size: 12px;"
        )

        readings_separator = QFrame()
        readings_separator.setFrameShape(QFrame.Shape.HLine)

        self.readings_title = QLabel(
            "Live Electrical Readings"
        )

        self.readings_title.setStyleSheet(
            "font-size: 15px; font-weight: bold;"
        )

        self.voltage_reading = QLabel("Voltage: — V")
        self.current_reading = QLabel("Current: — A")
        self.power_reading = QLabel("Power: — W")

        self.charge_reading = QLabel("Charge: — C")
        self.energy_reading = QLabel("Stored Energy: — J")

        self.node_reading = QLabel("Electrical Node: —")
        self.connections_reading = QLabel(
            "Connected Wires: —"
        )

        for reading in (
            self.voltage_reading,
            self.current_reading,
            self.power_reading,
            self.charge_reading,
            self.energy_reading,
            self.node_reading,
            self.connections_reading,
        ):

            reading.setMinimumHeight(35)
            reading.setWordWrap(True)

            reading.setStyleSheet("""
                QLabel {
                    background-color: #f4f7fb;
                    color: #222222;
                    border: 1px solid #dde3ea;
                    border-radius: 5px;
                    padding: 8px;
                    font-size: 13px;
                    font-weight: bold;
                }
            """)

        self.simulation_status = QLabel(
            "Select a component to view its readings."
        )

        self.simulation_status.setWordWrap(True)
        self.simulation_status.setStyleSheet(
            "color: #777777; font-size: 12px;"
        )

        self.visibility_box = QWidget()

        visibility_layout = QVBoxLayout(
            self.visibility_box
        )

        visibility_layout.setContentsMargins(
            0, 0, 0, 0
        )

        visibility_title = QLabel(
            "Choose Values to Hide"
        )

        visibility_title.setStyleSheet(
            "font-size: 15px; font-weight: bold;"
        )

        visibility_layout.addWidget(
            visibility_title
        )

        self.checkbox_container = QWidget()

        self.checkbox_layout = QVBoxLayout(
            self.checkbox_container
        )

        self.checkbox_layout.setContentsMargins(
            0, 0, 0, 0
        )

        visibility_layout.addWidget(
            self.checkbox_container
        )

        buttons = QHBoxLayout()

        self.hide_all_button = QPushButton(
            "Hide All"
        )

        self.show_all_button = QPushButton(
            "Show All"
        )

        self.hide_all_button.clicked.connect(
            self.hide_all_selected_values
        )

        self.show_all_button.clicked.connect(
            self.show_all_selected_values
        )

        buttons.addWidget(self.hide_all_button)
        buttons.addWidget(self.show_all_button)

        visibility_layout.addLayout(buttons)

        self.visibility_box.hide()

        layout.addWidget(self.title)
        layout.addWidget(separator)
        layout.addWidget(self.preview)
        layout.addWidget(self.description)
        layout.addSpacing(5)

        layout.addWidget(self.value_label)
        layout.addWidget(self.value_input)

        layout.addWidget(self.internal_resistance_label)
        layout.addWidget(self.internal_resistance_input)

        layout.addWidget(self.apply_button)
        layout.addWidget(self.help_text)
        layout.addWidget(self.visibility_box)

        layout.addSpacing(10)
        layout.addWidget(readings_separator)
        layout.addWidget(self.readings_title)

        layout.addWidget(self.node_reading)
        layout.addWidget(self.connections_reading)

        layout.addWidget(self.voltage_reading)
        layout.addWidget(self.current_reading)
        layout.addWidget(self.power_reading)
        layout.addWidget(self.charge_reading)
        layout.addWidget(self.energy_reading)

        layout.addWidget(self.simulation_status)

        layout.addStretch()

        self.preview.setText("No component selected")
        self.value_input.setEnabled(False)
        self.apply_button.setEnabled(False)

        self.internal_resistance_label.hide()
        self.internal_resistance_input.hide()
        self.internal_resistance_input.setEnabled(False)

        self.node_reading.hide()
        self.connections_reading.hide()
        self.charge_reading.hide()
        self.energy_reading.hide()

    def get_canvas(self):
        if self.selected_item is None:
            return None

        scene = self.selected_item.scene()

        if scene is None:
            return None

        for view in scene.views():

            if hasattr(view, "circuit"):
                return view

        return None

    def update_preview(self, item):
        if item is None:

            self.preview.clear()
            self.preview.setText("No component selected")

            return

        component = item.component

        pixmap = QPixmap(160, 70)
        pixmap.fill(QColor("#f4f7fb"))

        painter = QPainter(pixmap)

        painter.setRenderHint(
            QPainter.RenderHint.Antialiasing
        )

        painter.translate(80, 35)

        pen = QPen(QColor("black"), 3)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)

        painter.setPen(pen)

        if isinstance(component, Junction) and not isinstance(
            component, Ground
        ):

            painter.setBrush(
                QBrush(QColor("black"))
            )

        else:

            painter.setBrush(
                Qt.BrushStyle.NoBrush
            )

        # Center the ground symbol.
        if isinstance(component, Ground):
            painter.translate(0, 7)

        painter.drawPath(item.path())

        if isinstance(component, (Voltmeter, Ammeter)):

            letter = (
                "V" if isinstance(component, Voltmeter)
                else "A"
            )

            font = QFont("Arial", 15)
            font.setBold(True)

            painter.setFont(font)

            painter.drawText(
                -20, -20, 40, 40,
                Qt.AlignmentFlag.AlignCenter,
                letter,
            )

        painter.setPen(QPen(QColor("white"), 1))

        painter.setBrush(
            QBrush(QColor("#3983db"))
        )

        for terminal in item.terminal_items:

            x = terminal.x()
            y = terminal.y()

            painter.drawEllipse(
                int(x - 5),
                int(y - 5),
                10,
                10,
            )

        painter.end()

        self.preview.setPixmap(pixmap)

    def hide_editable_values(self):
        self.value_label.hide()
        self.value_input.hide()
        self.apply_button.hide()

        self.internal_resistance_label.hide()
        self.internal_resistance_input.hide()

    def set_component(self, item):
        # A refresh of the same item keeps values typed but not applied yet.
        same_item = item is not None and item is self.selected_item
        typed = (
            self.value_input.value(),
            self.internal_resistance_input.value(),
        )

        self.selected_item = item
        self.update_preview(item)
        self.refresh_visibility_controls()

        self.value_input.setEnabled(False)
        self.apply_button.setEnabled(False)

        self.value_label.show()
        self.value_input.show()
        self.apply_button.show()

        self.voltage_reading.show()
        self.current_reading.show()
        self.power_reading.show()

        self.charge_reading.hide()
        self.energy_reading.hide()

        self.node_reading.hide()
        self.connections_reading.hide()

        # Only batteries show internal resistance.
        self.internal_resistance_label.hide()
        self.internal_resistance_input.hide()
        self.internal_resistance_input.setEnabled(False)

        if item is None:

            self.description.setText("Select a component")
            self.value_label.setText("Value")
            self.value_input.setSuffix("")
            self.value_input.setRange(0, 1000000000)
            self.value_input.setValue(0)

            self.help_text.setText(
                "Select a component on the canvas to edit its properties."
            )

            self.update_readings()

            return

        component = item.component

        # Ground first: it inherits from Junction.
        if isinstance(component, Ground):

            self.description.setText("Ground Reference")

            self.hide_editable_values()

            self.node_reading.show()
            self.connections_reading.show()

            self.current_reading.hide()
            self.power_reading.hide()

            self.help_text.setText(
                "Ground establishes the zero-volt reference "
                "for the circuit. All node voltages are "
                "measured relative to this point."
            )

        elif isinstance(component, Junction):

            self.description.setText("Junction Node")

            self.hide_editable_values()

            self.node_reading.show()
            self.connections_reading.show()

            self.current_reading.hide()
            self.power_reading.hide()

            self.help_text.setText(
                "Connect multiple wires to this junction. "
                "All connected terminals share the same "
                "electrical potential. "
                "Shift-click the junction to select it."
            )

        elif isinstance(component, Voltmeter):

            self.description.setText("Voltmeter")

            self.hide_editable_values()

            self.help_text.setText(
                "Connect the voltmeter in parallel across "
                "a component to measure its voltage difference."
            )

        elif isinstance(component, Ammeter):

            self.description.setText("Ammeter")

            self.hide_editable_values()

            self.help_text.setText(
                "Connect the ammeter in series with a component "
                "to measure the current flowing through the circuit."
            )

        elif isinstance(component, Battery):

            self.description.setText("Battery")
            self.value_label.setText("Voltage")
            self.value_input.setDecimals(6)
            self.value_input.setRange(-1000000, 1000000)
            self.value_input.setSuffix(" V")
            self.value_input.setValue(component.voltage)

            self.internal_resistance_label.show()
            self.internal_resistance_input.show()
            self.internal_resistance_input.setEnabled(True)

            self.internal_resistance_input.setValue(
                component.internal_resistance
            )

            self.help_text.setText(
                "Enter the battery voltage and internal resistance. "
                "Use 0 Ω for an ideal battery or a positive "
                "resistance for a non-ideal battery."
            )

            self.value_input.setEnabled(True)
            self.apply_button.setEnabled(True)

        elif isinstance(component, Resistor):

            self.description.setText("Resistor")
            self.value_label.setText("Resistance")
            self.value_input.setDecimals(6)
            self.value_input.setRange(
                0.000001, 1000000000
            )
            self.value_input.setSuffix(" Ω")
            self.value_input.setValue(component.resistance)

            self.help_text.setText(
                "Enter the resistance in ohms."
            )

            self.value_input.setEnabled(True)
            self.apply_button.setEnabled(True)

        elif isinstance(component, CurrentSource):

            self.description.setText("Current Source")
            self.value_label.setText("Source Current")

            self.value_input.setDecimals(6)
            self.value_input.setRange(-1000000, 1000000)
            self.value_input.setSuffix(" A")
            self.value_input.setValue(component.current)

            self.help_text.setText(
                "Enter the current supplied by the source. "
                "Positive current flows in the arrow direction. "
                "Negative current reverses the direction."
            )

            self.value_input.setEnabled(True)
            self.apply_button.setEnabled(True)

        elif isinstance(component, Inductor):

            self.description.setText("Inductor")
            self.value_label.setText("Inductance")

            self.value_input.setDecimals(6)
            self.value_input.setRange(0.000001, 1000000000)
            self.value_input.setSuffix(" mH")

            self.value_input.setValue(
                component.inductance * 1000
            )

            self.energy_reading.show()

            self.help_text.setText(
                "Enter the inductance in millihenries. "
                "An ideal inductor acts as a short circuit "
                "at DC steady state."
            )

            self.value_input.setEnabled(True)
            self.apply_button.setEnabled(True)

        elif isinstance(component, Capacitor):

            self.description.setText("Capacitor")

            self.charge_reading.show()
            self.energy_reading.show()
            self.value_label.setText("Capacitance")
            self.value_input.setDecimals(3)
            self.value_input.setRange(
                0.001, 1000000000
            )
            self.value_input.setSuffix(" µF")

            self.value_input.setValue(
                component.capacitance * 1e6
            )

            self.help_text.setText(
                "Enter the capacitance in microfarads."
            )

            self.value_input.setEnabled(True)
            self.apply_button.setEnabled(True)

        elif isinstance(component, Wire):

            self.description.setText("Wire")
            self.value_label.setText("Resistance")
            self.value_input.setDecimals(0)
            self.value_input.setRange(0, 1000000000)
            self.value_input.setSuffix(" Ω")
            self.value_input.setValue(0)

            self.help_text.setText(
                "An ideal wire has zero resistance."
            )

        else:

            self.description.setText("Unknown component")
            self.value_label.setText("Value unavailable")
            self.value_input.setSuffix("")
            self.value_input.setRange(0, 1000000000)
            self.value_input.setValue(0)

            self.help_text.setText(
                "No editable properties available."
            )

        if same_item:
            self.value_input.setValue(typed[0])
            self.internal_resistance_input.setValue(typed[1])

        self.update_readings()

    def apply_changes(self):
        if self.selected_item is None:
            return

        component = self.selected_item.component
        value = self.value_input.value()

        if isinstance(component, Battery):

            component.voltage = value

            component.internal_resistance = (
                self.internal_resistance_input.value()
            )

        elif isinstance(component, Resistor):

            component.resistance = value

        elif isinstance(component, CurrentSource):

            component.current = value

        elif isinstance(component, Inductor):

            component.inductance = value / 1000

        elif isinstance(component, Capacitor):

            component.capacitance = value / 1e6

        else:

            return

        if hasattr(self.selected_item, "update_label"):
            self.selected_item.update_label()

        self.selected_item.update()

        self.values_changed.emit()

    def set_solution_visible(self, visible):
        self.solution_visible = bool(visible)

        self.refresh_visibility_controls()

        self.readings_title.setText(
            "Live Electrical Readings"
            if self.solution_visible
            else "Problem Electrical Readings"
        )

        self.update_readings()

    def in_problem_mode(self):

        window = self.window()

        return getattr(
            window,
            "problem_solving_mode",
            False,
        )

    def refresh_visibility_controls(self):

        while self.checkbox_layout.count():

            entry = self.checkbox_layout.takeAt(0)
            widget = entry.widget()

            if widget is not None:
                widget.hide()
                widget.deleteLater()

        if (
            self.selected_item is None
            or not self.in_problem_mode()
        ):
            self.visibility_box.hide()
            return

        component = self.selected_item.component

        values = component.get_hideable_values()

        if not values:
            self.visibility_box.hide()
            return

        for key, name in values.items():

            checkbox = QCheckBox(
                f"Hide {name}"
            )

            checkbox.setChecked(
                component.is_value_hidden(key)
            )

            checkbox.toggled.connect(
                lambda checked, value_key=key:
                    self.change_value_visibility(
                        value_key, checked
                    )
            )

            self.checkbox_layout.addWidget(
                checkbox
            )

        self.visibility_box.show()

    def change_value_visibility(self, key, checked):

        if self.selected_item is None:
            return

        component = self.selected_item.component

        component.set_value_hidden(
            key, checked
        )

        self.visibility_changed()

    def hide_all_selected_values(self):

        if self.selected_item is None:
            return

        self.selected_item.component.hide_all_values()

        self.visibility_changed()

    def show_all_selected_values(self):

        if self.selected_item is None:
            return

        self.selected_item.component.show_all_values()

        self.visibility_changed()

    def visibility_changed(self):

        if self.selected_item is None:
            return

        window = self.window()

        if self.in_problem_mode():
            window.hide_solution()

        self.refresh_visibility_controls()

        self.selected_item.update_label()
        self.selected_item.update()

        self.update_readings()

        self.values_changed.emit()

    def should_hide_value(self, component, key):

        if not self.in_problem_mode():
            return False

        if self.solution_visible:
            return False

        if component.is_value_hidden(key):
            return True

        # Don't reveal a hidden source value through an equal reading.
        if isinstance(component, Battery):

            if component.is_ideal and key == "voltage":
                return component.is_value_hidden(
                    "source_voltage"
                )

        if isinstance(component, CurrentSource):

            if key == "current":
                return component.is_value_hidden(
                    "source_current"
                )

        return False

    def apply_selective_visibility(self):

        if self.selected_item is None:
            return

        component = self.selected_item.component

        readings = {
            "voltage": (
                self.voltage_reading,
                "Voltage: ? V",
            ),
            "current": (
                self.current_reading,
                "Current: ? A",
            ),
            "power": (
                self.power_reading,
                "Power: ? W",
            ),
            "charge": (
                self.charge_reading,
                "Charge: ? C",
            ),
            "energy": (
                self.energy_reading,
                "Stored Energy: ? J",
            ),
        }

        if isinstance(component, Junction):

            readings["voltage"] = (
                self.voltage_reading,
                "Node Voltage: ? V",
            )

        for key, (widget, text) in readings.items():

            if self.should_hide_value(
                component, key
            ):
                widget.setText(text)

        input_key = None

        if isinstance(component, Battery):
            input_key = "source_voltage"

        elif isinstance(component, Resistor):
            input_key = "resistance"

        elif isinstance(component, Capacitor):
            input_key = "capacitance"

        elif isinstance(component, Inductor):
            input_key = "inductance"

        elif isinstance(component, CurrentSource):
            input_key = "source_current"

        # Hide inputs that would reveal a hidden value.
        if input_key is not None:

            hidden = self.should_hide_value(
                component, input_key
            )

            self.value_input.setVisible(
                not hidden
            )

            if hidden:

                self.value_label.setText(
                    component.get_hideable_values()[
                        input_key
                    ] + ": ?"
                )

            else:

                self.value_label.setText(
                    component.get_hideable_values()[
                        input_key
                    ]
                )

            internal_hidden = (
                isinstance(component, Battery)
                and self.should_hide_value(
                    component,
                    "internal_resistance",
                )
            )

            self.apply_button.setEnabled(
                not hidden and not internal_hidden
            )

        if isinstance(component, Battery):

            hidden = self.should_hide_value(
                component,
                "internal_resistance",
            )

            self.internal_resistance_input.setVisible(
                not hidden
            )

            self.internal_resistance_label.setText(
                "Internal Resistance: ? Ω"
                if hidden
                else "Internal Resistance"
            )

        if (
            self.in_problem_mode()
            and not self.solution_visible
            and component.get_hidden_values()
            and self.solution_error is None
        ):

            self.set_status(
                "Selected values are hidden. "
                "Click Solve Circuit to reveal them.",
                "#3983db",
            )

    def clear_readings(self):
        self.voltage_reading.setText("Voltage: — V")
        self.current_reading.setText("Current: — A")
        self.power_reading.setText("Power: — W")
        self.charge_reading.setText("Charge: — C")
        self.energy_reading.setText("Stored Energy: — J")

        self.node_reading.setText(
            "Electrical Node: —"
        )

        self.connections_reading.setText(
            "Connected Wires: —"
        )

    # Plain decimals without trailing zeros.
    def format_reading(self, value):
        if abs(value) < 1e-9:
            return "0"

        # 6 significant digits, written as a plain decimal.
        rounded = float(f"{value:.6g}")

        return f"{rounded:.15f}".rstrip("0").rstrip(".")

    def set_status(self, message, color="#777777"):
        self.simulation_status.setText(message)

        self.simulation_status.setStyleSheet(
            f"color: {color}; font-size: 12px;"
        )

    # Ground is shown as N0.
    def get_display_node_number(self, component):
        canvas = self.get_canvas()

        if canvas is None:
            return None

        node = canvas.circuit.node_map().get(component.a)

        if node is None:
            return None

        # Same numbering as the junction labels on the canvas.
        return canvas.circuit.display_node_numbers().get(node)

    def update_node_readings(self, component):
        canvas = self.get_canvas()

        connected_wires = None

        if canvas is not None:

            connected_wires = (
                canvas.circuit.connection_count(
                    component.a
                )
            )

            self.connections_reading.setText(
                f"Connected Wires: {connected_wires}"
            )

            node_number = self.get_display_node_number(
                component
            )

            if node_number is not None:

                self.node_reading.setText(
                    f"Electrical Node: N{node_number}"
                )

        if self.solution_error is not None:

            self.set_status(
                str(self.solution_error),
                "#e57373",
            )

            return

        if connected_wires == 0:

            self.set_status(
                "This node is not connected to the circuit."
            )

            return

        if self.solution is None:

            self.set_status(
                "Waiting for circuit solution."
            )

            return

        if component.a not in self.solution.node_of:

            self.set_status(
                "Waiting for updated circuit solution."
            )

            return

        voltage = self.solution.voltage(component.a)

        self.voltage_reading.setText(
            f"Node Voltage: {self.format_reading(voltage)} V"
        )

        if isinstance(component, Ground):

            self.set_status(
                "Ground reference established. "
                "All circuit node voltages are measured "
                "relative to this reference.",
                "#27ae60",
            )

        else:

            self.set_status(
                "DC node voltage calculated successfully. "
                "All wires connected to this junction "
                "share the same electrical potential.",
                "#27ae60",
            )

    def update_readings(self):

        canvas = self.get_canvas()

        if canvas is not None:

            self.solution = canvas.solution
            self.solution_error = canvas.simulation_error

        self.update_actual_readings()

        self.apply_selective_visibility()

    def update_actual_readings(self):
        self.clear_readings()

        if self.selected_item is not None:

            component = self.selected_item.component

            if isinstance(component, Junction):

                self.update_node_readings(component)

                return

        if self.solution_error is not None:

            self.set_status(
                str(self.solution_error),
                "#e57373",
            )

            return

        if self.selected_item is None:

            self.set_status(
                "Select a component to view its readings."
            )

            return

        if self.solution is None:

            self.set_status(
                "Waiting for circuit solution."
            )

            return

        component = self.selected_item.component

        # The solution may be from before an undo or redo.
        if (
            component.a not in self.solution.node_of
            or component.b not in self.solution.node_of
        ):

            self.set_status(
                "Waiting for updated circuit solution."
            )

            return

        # Do not report readings for disconnected meters.
        if isinstance(component, (Voltmeter, Ammeter)):

            canvas = self.get_canvas()

            if (
                canvas is not None
                and not canvas.meter_is_connected(component)
            ):

                self.set_status(
                    "Connect both meter terminals "
                    "to obtain a reading."
                )

                return

        voltage_ab = self.solution.voltage_between(
            component.a,
            component.b,
        )

        current = self.solution.currents.get(component)

        if isinstance(component, Voltmeter):

            self.voltage_reading.setText(
                f"Voltage: {self.format_reading(voltage_ab)} V"
            )

            if current is not None:

                self.current_reading.setText(
                    f"Current: {self.format_reading(current)} A"
                )

                self.power_reading.setText(
                    f"Power: "
                    f"{self.format_reading(voltage_ab * current)} W"
                )

            self.set_status(
                "DC voltage measured from terminal A to terminal B. "
                "Connect both terminals in parallel for a valid reading.",
                "#27ae60",
            )

            return

        if isinstance(component, Ammeter):

            self.voltage_reading.setText(
                f"Voltage: {self.format_reading(voltage_ab)} V"
            )

            if current is None:

                self.set_status(
                    "Ammeter current reading unavailable."
                )

                return

            self.current_reading.setText(
                f"Current: {self.format_reading(current)} A"
            )

            self.power_reading.setText(
                f"Power: "
                f"{self.format_reading(voltage_ab * current)} W"
            )

            self.set_status(
                "DC current measured from terminal A to terminal B. "
                "Connect the ammeter in series.",
                "#27ae60",
            )

            return

        if isinstance(component, CurrentSource):

            self.voltage_reading.setText(
                f"Voltage: {self.format_reading(voltage_ab)} V"
            )

            if current is None:

                self.set_status(
                    "Current source reading unavailable."
                )

                return

            self.current_reading.setText(
                f"Current: {self.format_reading(current)} A"
            )

            power = self.solution.power(component)

            direction = (
                "supplied" if power < -1e-9
                else "absorbed"
            )

            self.power_reading.setText(
                f"Power: {self.format_reading(abs(power))} "
                f"W {direction}"
            )

            self.set_status(
                "Independent DC current source. "
                "Current flows from terminal A to terminal B "
                "when the source value is positive.",
                "#27ae60",
            )

            return

        if isinstance(component, Inductor):

            self.voltage_reading.setText(
                f"Voltage: {self.format_reading(voltage_ab)} V"
            )

            if current is None:

                self.set_status(
                    "Inductor current reading unavailable."
                )

                return

            self.current_reading.setText(
                f"Current: {self.format_reading(current)} A"
            )

            power = self.solution.power(component)

            self.power_reading.setText(
                f"Power: {self.format_reading(power)} W"
            )

            energy = self.solution.inductor_energy(
                component
            )

            self.energy_reading.setText(
                f"Stored Energy: {self.format_reading(energy)} J"
            )

            self.set_status(
                "DC steady state. The ideal inductor has "
                "zero voltage drop and stores magnetic energy. "
                "Transient behavior is not simulated.",
                "#27ae60",
            )

            return

        # Resistors, batteries, capacitors and wires.
        voltage = abs(voltage_ab)

        self.voltage_reading.setText(
            f"Voltage: {self.format_reading(voltage)} V"
        )

        if isinstance(component, Capacitor):

            self.current_reading.setText("Current: 0 A")
            self.power_reading.setText("Power: 0 W")

            charge = self.solution.capacitor_charge(
                component
            )

            energy = self.solution.capacitor_energy(
                component
            )

            self.charge_reading.setText(
                f"Charge: {self.format_reading(charge)} C"
            )

            self.energy_reading.setText(
                f"Stored Energy: {self.format_reading(energy)} J"
            )

            self.set_status(
                "DC steady state. Charging and discharging "
                "are not simulated."
            )

            return

        if isinstance(component, Wire):

            self.current_reading.setText("Current: N/A")
            self.power_reading.setText("Power: 0 W")

            self.set_status(
                "Ideal wire. Individual wire current "
                "is not calculated by the DC solver."
            )

            return

        if current is None:

            self.set_status(
                "Current reading unavailable."
            )

            return

        # Positive power is absorbed; negative power is supplied.
        power = voltage_ab * current

        self.current_reading.setText(
            f"Current: {self.format_reading(abs(current))} A"
        )

        if power < -1e-9:

            self.power_reading.setText(
                f"Power: {self.format_reading(abs(power))} W supplied"
            )

        else:

            self.power_reading.setText(
                f"Power: {self.format_reading(abs(power))} W absorbed"
            )

        if isinstance(component, Battery):

            if component.is_ideal:

                self.set_status(
                    "DC solution calculated successfully. "
                    "Ideal battery.",
                    "#27ae60",
                )

            else:

                internal_loss = (
                    current ** 2
                    * component.internal_resistance
                )

                self.set_status(
                    "DC solution calculated successfully.\n"
                    f"Internal power loss: "
                    f"{self.format_reading(internal_loss)} W",
                    "#27ae60",
                )

        else:

            self.set_status(
                "DC solution calculated successfully.",
                "#27ae60",
            )