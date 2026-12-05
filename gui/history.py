# Undo and redo stacks of circuit snapshots.

from copy import deepcopy


class CircuitHistory:

    def __init__(self):
        self.undo_stack = []
        self.redo_stack = []
        self.current_state = None
        self.limit = 50

    def save(self, state):

        if state == self.current_state:
            return

        if self.current_state is not None:
            self.undo_stack.append(
                deepcopy(self.current_state)
            )

        if len(self.undo_stack) > self.limit:
            self.undo_stack.pop(0)

        self.current_state = deepcopy(state)
        self.redo_stack.clear()

    def undo(self):

        if not self.undo_stack:
            return None

        self.redo_stack.append(
            deepcopy(self.current_state)
        )

        self.current_state = self.undo_stack.pop()

        return deepcopy(self.current_state)

    def redo(self):

        if not self.redo_stack:
            return None

        self.undo_stack.append(
            deepcopy(self.current_state)
        )

        self.current_state = self.redo_stack.pop()

        return deepcopy(self.current_state)

    def can_undo(self):
        return len(self.undo_stack) > 0

    def can_redo(self):
        return len(self.redo_stack) > 0
