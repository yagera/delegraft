import unittest
from delegraft.core import State, transition


class LifecycleTests(unittest.TestCase):
    def test_valid_transition(self):
        self.assertEqual(transition(State.CREATED, State.QUEUED), State.QUEUED)

    def test_cannot_accept_without_review(self):
        with self.assertRaises(ValueError):
            transition(State.RUNNING, State.ACCEPTED)

    def test_terminal_state_cannot_restart(self):
        with self.assertRaises(ValueError):
            transition(State.ACCEPTED, State.QUEUED)
