import sqlite3
import unittest
from delegraft.usage import record_step, summary


class UsageTests(unittest.TestCase):
    def test_duplicates_missing_and_unverified_semantics(self):
        c = sqlite3.connect(':memory:')
        c.execute('CREATE TABLE usage_steps (task_id TEXT, attempt_id TEXT, event_key TEXT, identified INTEGER, usage TEXT, UNIQUE(task_id, event_key))')
        part = {'id': 'part1', 'tokens': {'input': 10, 'output': 2, 'cache': {'read': 4}}, 'cost': 0}
        record_step(c, 'task', 'first', part)
        record_step(c, 'task', 'second', part)
        record_step(c, 'task', 'second', {'id': 'part2', 'tokens': {'input': 20, 'output': 3}, 'cost': 0})
        report = summary(c, 'task')
        self.assertEqual(report['observed_steps'], 2)
        self.assertEqual(report['observed_step_sums']['input'], 30)
        self.assertIsNone(report['observed_step_sums']['cache_read'])
        self.assertFalse(report['complete'])
        record_step(c, 'task', 'second', {'tokens': {'input': 100}})
        self.assertIsNone(summary(c, 'task')['observed_step_sums']['input'])
