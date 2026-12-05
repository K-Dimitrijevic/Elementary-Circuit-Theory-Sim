# Main window: toolbox, canvas, properties panel and toolbar.

from PySide6.QtCore import Qt, QMimeData, QSize, QPoint
from PySide6.QtGui import (
    QDrag,
    QIcon,
    QPixmap,
    QPainter,
    QPen,
    QColor,
    QShortcut,
    QKeySequence,
    QFont,
    QBrush,
)
from PySide6.QtWidgets import (
    QDockWidget,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QAbstractItemView,
    QToolBar,
    QPushButton,
    QMessageBox,
    QScrollArea,
    QFrame,
    QComboBox,
    QLabel,
)

from gui.canvas import CircuitCanvas
from gui.items import CircuitItem
from gui.properties_panel import PropertiesPanel


# Shortcut as this system writes it: Cmd on a Mac, Ctrl elsewhere.
def shortcut_text(keys):
    return QKeySequence(keys).toString(
        QKeySequence.SequenceFormat.NativeText
    )


# Toolbox icon drawn from the component's shape.
def component_icon(name):
    component = CircuitCanvas.COMPONENTS[name]()

    pixmap = QPixmap(140, 60)
    pixmap.fill(QColor("#f4f7fb"))

    painter = QPainter(pixmap)

    painter.setRenderHint(
        QPainter.RenderHint.Antialiasing
    )

    painter.translate(70, 30)

    pen = QPen(QColor("black"), 3)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)

    painter.setPen(pen)

    if name == "Junction":

        painter.setBrush(
            QBrush(QColor("black"))
        )

    else:

        painter.setBrush(
            Qt.BrushStyle.NoBrush
        )

    # Center the ground symbol.
    if name == "Ground":

        painter.save()
        painter.translate(0, 7)
        painter.drawPath(component.path())
        painter.restore()

    else:

        painter.drawPath(component.path())

    if name in ("Voltmeter", "Ammeter"):

        letter = "V" if name == "Voltmeter" else "A"

        font = QFont("Arial", 15)
        font.setBold(True)

        painter.setFont(font)

        painter.drawText(
            -20, -20, 40, 40,
            Qt.AlignmentFlag.AlignCenter,
            letter,
        )

    painter.end()

    return pixmap


# Drag items from here onto the canvas.
class ComponentToolbox(QListWidget):
    def __init__(self):
        super().__init__()

        self.setDragEnabled(True)

        self.setDragDropMode(
            QAbstractItemView.DragDropMode.DragOnly
        )

        self.setIconSize(QSize(140, 60))
        self.setSpacing(5)

        self.setVerticalScrollMode(
            QAbstractItemView.ScrollMode.ScrollPerPixel
        )

        for name in CircuitCanvas.COMPONENTS:

            display_name = (
                "Current Source"
                if name == "CurrentSource"
                else name
            )

            item = QListWidgetItem(display_name)

            item.setData(
                Qt.ItemDataRole.UserRole,
                name,
            )

            item.setIcon(
                QIcon(component_icon(name))
            )

            item.setSizeHint(QSize(220, 70))

            if name == "Voltmeter":

                item.setToolTip(
                    "Measures voltage. Connect in parallel."
                )

            elif name == "Ammeter":

                item.setToolTip(
                    "Measures current. Connect in series."
                )

            elif name == "Junction":

                item.setToolTip(
                    "Connect multiple wires at a shared electrical node."
                )

            elif name == "Ground":

                item.setToolTip(
                    "Establish the zero-volt reference for the circuit."
                )

            elif name == "CurrentSource":

                item.setToolTip(
                    "Independent current source. "
                    "Supplies a specified current in the arrow direction."
                )

            elif name == "Inductor":

                item.setToolTip(
                    "Stores magnetic energy. "
                    "Acts as an ideal short circuit at DC steady state."
                )

            else:

                item.setToolTip(
                    f"Drag {name} onto the grid"
                )

            item.setFlags(
                Qt.ItemFlag.ItemIsEnabled
                | Qt.ItemFlag.ItemIsSelectable
                | Qt.ItemFlag.ItemIsDragEnabled
            )

            self.addItem(item)

    def startDrag(self, supportedActions):

        item = self.currentItem()

        if item is None:
            return

        name = item.data(
            Qt.ItemDataRole.UserRole
        )

        if name not in CircuitCanvas.COMPONENTS:
            return

        mime_data = QMimeData()
        mime_data.setText(name)

        drag = QDrag(self)

        drag.setMimeData(mime_data)
        drag.setPixmap(component_icon(name))
        drag.setHotSpot(QPoint(70, 30))

        drag.exec(Qt.DropAction.CopyAction)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()

        self.setWindowTitle("Circuit Construction Kit")
        self.resize(1200, 750)

        self.canvas = CircuitCanvas(self)
        self.setCentralWidget(self.canvas)

        self.problem_solving_mode = False
        self.solution_visible = True

        self.toolbox = self._build_toolbox()

        self.properties_panel = (
            self._build_properties_panel()
        )

        self._build_toolbar()
        self._build_shortcuts()

        self.canvas.scene().selectionChanged.connect(
            self.update_properties
        )

        # Edits in the panel go into undo history.
        self.properties_panel.values_changed.connect(
            self.canvas.save_history
        )

        self.canvas.measurements_changed.connect(
            self.refresh_simulation
        )

        self.canvas.history_changed.connect(
            self.on_circuit_changed
        )

        self.statusBar().showMessage(
            "Drag components onto the grid. "
            "Click terminals to connect. "
            "Use junctions to connect multiple wires. "
            "Shift-click a junction to select it. "
            "Press R to rotate or Delete to remove. "
            "Scroll to zoom or press 0 to reset zoom. "
            f"{shortcut_text('Ctrl+Z')} to undo, "
            f"{shortcut_text('Ctrl+Y')} to redo."
        )

        self.refresh_simulation()
        self.update_history_buttons()

    def _build_toolbar(self):

        toolbar = QToolBar("Circuit Tools", self)
        toolbar.setMovable(False)

        self.addToolBar(toolbar)

        self.undo_button = QPushButton("Undo")
        self.undo_button.setMinimumHeight(30)

        self.undo_button.setToolTip(
            f"Undo the previous change ({shortcut_text('Ctrl+Z')})"
        )

        self.undo_button.clicked.connect(
            self.undo_action
        )

        toolbar.addWidget(self.undo_button)

        self.redo_button = QPushButton("Redo")
        self.redo_button.setMinimumHeight(30)

        self.redo_button.setToolTip(
            f"Redo the previous change ({shortcut_text('Ctrl+Y')})"
        )

        self.redo_button.clicked.connect(
            self.redo_action
        )

        toolbar.addWidget(self.redo_button)

        toolbar.addSeparator()

        self.clear_button = QPushButton("Clear Canvas")
        self.clear_button.setMinimumHeight(30)

        self.clear_button.setToolTip(
            "Remove all components and connections"
        )

        self.clear_button.clicked.connect(
            self.clear_canvas
        )

        toolbar.addWidget(self.clear_button)

        toolbar.addSeparator()

        mode_label = QLabel("  Simulation Mode:  ")

        toolbar.addWidget(mode_label)

        self.mode_selector = QComboBox()

        self.mode_selector.addItems([
            "Live Simulation",
            "Problem Solving Mode",
        ])

        self.mode_selector.setMinimumHeight(30)
        self.mode_selector.setMinimumWidth(170)

        self.mode_selector.setToolTip(
            "Choose between automatic live readings "
            "and problem solving mode."
        )

        self.mode_selector.currentIndexChanged.connect(
            self.change_simulation_mode
        )

        toolbar.addWidget(self.mode_selector)

        toolbar.addSeparator()

        toolbar.addWidget(QLabel("  Solver:  "))

        self.solver_selector = QComboBox()

        self.solver_selector.addItems(
            list(self.canvas.SOLVERS)
        )

        self.solver_selector.setCurrentText(
            self.canvas.solver_name
        )

        self.solver_selector.setMinimumHeight(30)
        self.solver_selector.setMinimumWidth(170)

        self.solver_selector.setToolTip(
            "Choose how the circuit equations are solved: "
            "the 2b (tableau) method or Modified Nodal Analysis."
        )

        self.solver_selector.currentTextChanged.connect(
            self.change_solver
        )

        toolbar.addWidget(self.solver_selector)

        toolbar.addSeparator()

        self.solve_button = QPushButton("Solve Circuit")

        self.solve_button.setMinimumHeight(30)

        self.solve_button.setToolTip(
            "Calculate and reveal the unknown circuit readings."
        )

        self.solve_button.setStyleSheet(
            """
            QPushButton {
                background-color: #347dcc;
                color: white;
                border-radius: 4px;
                padding: 5px 12px;
            }

            QPushButton:hover {
                background-color: #2868ad;
            }

            QPushButton:disabled {
                background-color: #555555;
                color: #aaaaaa;
            }
            """
        )

        self.solve_button.clicked.connect(
            self.solve_circuit
        )

        toolbar.addWidget(self.solve_button)

        self.hide_solution_button = QPushButton(
            "Hide Solution"
        )

        self.hide_solution_button.setMinimumHeight(30)

        self.hide_solution_button.setToolTip(
            "Hide calculated readings so the circuit "
            "can be solved manually."
        )

        self.hide_solution_button.clicked.connect(
            self.hide_solution
        )

        toolbar.addWidget(
            self.hide_solution_button
        )

        # Live Simulation is the default mode.
        self.solve_button.setEnabled(False)
        self.hide_solution_button.setEnabled(False)

    def change_simulation_mode(self, index):
        self.problem_solving_mode = index == 1

        if self.problem_solving_mode:

            self.solution_visible = False

            self.solve_button.setEnabled(True)
            self.hide_solution_button.setEnabled(False)

            self.statusBar().showMessage(
                "Problem Solving Mode: "
                "Build a circuit and click Solve Circuit "
                "to reveal calculated readings."
            )

        else:

            self.solution_visible = True

            self.solve_button.setEnabled(False)
            self.hide_solution_button.setEnabled(False)

            self.statusBar().showMessage(
                "Live Simulation: "
                "Electrical readings update automatically."
            )

        self.apply_solution_visibility()

        self.refresh_simulation()

        self.canvas.setFocus()

    def change_solver(self, name):
        self.canvas.set_solver(name)

        if self.canvas.simulation_error:

            self.statusBar().showMessage(
                f"Solver: {name}. "
                f"{self.canvas.simulation_error}",
                8000,
            )

        else:

            self.statusBar().showMessage(
                f"Solver: {name}.", 5000
            )

        self.canvas.setFocus()

    def apply_solution_visibility(self):
        self.canvas.set_solution_visible(
            self.solution_visible
        )

        self.properties_panel.set_solution_visible(
            self.solution_visible
        )

    def solve_circuit(self):
        if not self.canvas.circuit.components:

            self.statusBar().showMessage(
                "Add components before solving the circuit.",
                3000,
            )

            return

        self.solution_visible = True

        self.apply_solution_visibility()

        self.canvas.update_simulation()

        self.refresh_simulation()

        self.hide_solution_button.setEnabled(
            self.problem_solving_mode
        )

        if self.canvas.simulation_error:

            self.statusBar().showMessage(
                str(self.canvas.simulation_error)
            )

        else:

            self.statusBar().showMessage(
                "Circuit solved. Electrical readings are visible."
            )

        self.canvas.setFocus()

    def hide_solution(self):
        if not self.problem_solving_mode:
            return

        self.solution_visible = False

        self.apply_solution_visibility()

        self.refresh_simulation()

        self.hide_solution_button.setEnabled(False)

        self.statusBar().showMessage(
            "Solution hidden. Click Solve Circuit "
            "to reveal the answers."
        )

        self.canvas.setFocus()

    def update_history_buttons(self):
        self.undo_button.setEnabled(
            self.canvas.history.can_undo()
        )

        self.redo_button.setEnabled(
            self.canvas.history.can_redo()
        )

    # Hide old answers when the circuit changes.
    def on_circuit_changed(self):
        self.update_history_buttons()

        if self.problem_solving_mode:

            self.solution_visible = False

            self.hide_solution_button.setEnabled(False)

            self.apply_solution_visibility()

        self.refresh_simulation()

    def _build_shortcuts(self):
        self.undo_shortcut = QShortcut(
            QKeySequence("Ctrl+Z"),
            self.canvas,
        )

        self.undo_shortcut.setContext(
            Qt.ShortcutContext.WidgetWithChildrenShortcut
        )

        self.undo_shortcut.activated.connect(
            self.undo_action
        )

        self.redo_shortcut = QShortcut(
            QKeySequence("Ctrl+Y"),
            self.canvas,
        )

        self.redo_shortcut.setContext(
            Qt.ShortcutContext.WidgetWithChildrenShortcut
        )

        self.redo_shortcut.activated.connect(
            self.redo_action
        )

        self.alternate_redo_shortcut = QShortcut(
            QKeySequence("Ctrl+Shift+Z"),
            self.canvas,
        )

        self.alternate_redo_shortcut.setContext(
            Qt.ShortcutContext.WidgetWithChildrenShortcut
        )

        self.alternate_redo_shortcut.activated.connect(
            self.redo_action
        )

    def undo_action(self):
        self.canvas.undo()
        self.update_properties()
        self.canvas.setFocus()

    def redo_action(self):
        self.canvas.redo()
        self.update_properties()
        self.canvas.setFocus()

    def clear_canvas(self):
        if not self.canvas.circuit.components:
            return

        answer = QMessageBox.question(
            self,
            "Clear Canvas",
            "Are you sure you want to remove all components and connections?",
            QMessageBox.StandardButton.Yes
            | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )

        if answer == QMessageBox.StandardButton.Yes:

            self.canvas.clear_canvas()

            self.properties_panel.set_component(None)

            self.canvas.setFocus()

            self.statusBar().showMessage(
                "Canvas cleared.", 3000
            )

    def _build_toolbox(self):
        toolbox = ComponentToolbox()

        dock = QDockWidget("Toolbox", self)

        dock.setWidget(toolbox)
        dock.setMinimumWidth(250)

        dock.setFeatures(
            QDockWidget.DockWidgetFeature.DockWidgetMovable
        )

        self.addDockWidget(
            Qt.DockWidgetArea.LeftDockWidgetArea,
            dock,
        )

        return toolbox

    def _build_properties_panel(self):
        panel = PropertiesPanel()

        scroll_area = QScrollArea()

        scroll_area.setWidgetResizable(True)

        scroll_area.setFrameShape(
            QFrame.Shape.NoFrame
        )

        scroll_area.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )

        scroll_area.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )

        scroll_area.setWidget(panel)

        dock = QDockWidget("Properties", self)

        dock.setWidget(scroll_area)
        dock.setMinimumWidth(270)

        dock.setFeatures(
            QDockWidget.DockWidgetFeature.DockWidgetMovable
        )

        self.addDockWidget(
            Qt.DockWidgetArea.RightDockWidgetArea,
            dock,
        )

        return panel

    # The panel reads the solution from the canvas.
    def refresh_simulation(self):
        self.update_properties()

    def update_properties(self):
        selected = self.canvas.scene().selectedItems()

        if (
            len(selected) == 1
            and isinstance(selected[0], CircuitItem)
        ):

            self.properties_panel.set_component(
                selected[0]
            )

        else:

            self.properties_panel.set_component(None)