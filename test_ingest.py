import unittest
from unittest.mock import MagicMock

from ingest import ingest


class BatchTests(unittest.TestCase):
    def setUp(self):
        self.conn = MagicMock()
        self.copy = self.conn.cursor.return_value.__enter__.return_value.copy
        self.writer = self.copy.return_value.__enter__.return_value.write_row
        self.event = {"type": "edit", "timestamp": 101, "wiki": "enwiki"}

    def test_deadline_flushes_accepted_rows_only(self):
        clock = iter([0, .1, .2, 1, 1, 1]).__next__
        count = ingest(self.conn, [self.event] * 3, seconds=1, flush=5, clock=clock)
        self.assertEqual(count, 2)
        self.assertEqual(self.writer.call_count, 2)
        self.copy.assert_called_once()

    def test_regular_and_final_copy_do_not_duplicate_rows(self):
        clock = iter([0, .1, 2, 2, 2.1, 3, 3]).__next__
        self.assertEqual(ingest(self.conn, [self.event] * 3, clock=clock), 3)
        self.assertEqual(self.copy.call_count, 2)
        self.assertEqual(self.writer.call_count, 3)

    def test_filtered_source_skips_empty_copy(self):
        self.assertEqual(ingest(self.conn, [{"type": "irrelevant"}]), 0)
        self.copy.assert_not_called()

    def test_copy_failure_propagates_without_retry(self):
        self.writer.side_effect = RuntimeError("copy failed")
        with self.assertRaisesRegex(RuntimeError, "copy failed"):
            ingest(self.conn, [self.event])
        self.copy.assert_called_once()
