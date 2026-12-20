"""Revision and maintenance regressions in isolated fictional workspaces."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import unittest
from unittest.mock import patch

import maintenance
import memory_review as review
from tests import test_memory_review
import worklog


class CycleTests(unittest.TestCase):
    setUp = test_memory_review.ReviewTest.setUp
    save = test_memory_review.ReviewTest.save
    claim = test_memory_review.ReviewTest.claim
    decide = test_memory_review.ReviewTest.decide

    def status(self):
        return review.summary(self.root, "Demo", versions=True)

    def test_revision_history(self):
        path = self.root / self.source
        original = hashlib.sha256(path.read_bytes()).hexdigest()
        self.decide(self.claim())
        self.assertTrue(self.status()["recent_approvals"][0]["current_verified"])
        path.write_bytes(path.read_bytes() + b"\nThe port changed.")
        self.assertFalse(self.status()["recent_approvals"][0]["current_verified"])

        def enqueue(_):
            return review.enqueue(self.root, "Demo", self.other, self.source)

        with ThreadPoolExecutor(2) as pool:
            first, second = pool.map(enqueue, range(2))
        self.assertEqual(first, second)
        self.assertNotEqual(first, self.item)
        state = self.status()
        self.assertEqual((state["pending"], state["approved"], state["historical_approved"]), (1, 0, 1))
        self.assertEqual(state["recent_approvals"], [
            dict(id=self.item, digest=original, current_verified=False, archived=True)])
        self.item = first
        self.assertEqual(self.claim(self.other)["status"], "empty")
        self.decide(self.claim())
        state = self.status()
        self.assertEqual(state["remaining"], 1)
        self.assertTrue(state["recent_approvals"][0]["current_verified"])
        worklog.privacy(self.home, "Demo", self.other, True)
        self.assertEqual(len(self.status()["recent_approvals"]), 1)
        self.assertIsNone(enqueue(None))

    def test_changed_claim(self):
        lease = self.claim()
        path = self.root / self.source
        path.write_bytes(path.read_bytes() + b"\nA second revision.")
        new = review.enqueue(self.root, "Demo", self.author, self.source)
        self.assertNotEqual(new, self.item)
        self.assertRaises(ValueError, self.decide, lease)
        self.assertEqual(self.status()["claimed"], 0)
        self.assertEqual(self.status()["remaining"], 2)

    def test_deferred_and_recovered(self):
        with patch.object(maintenance, "period", return_value="day-1") as period:
            success = maintenance.due(self.root, "Demo")
            for size, reason in ((601, "600"), (5001, "5000")):
                period.return_value = str(size)
                with patch.object(maintenance.recall, "eligible_notes", return_value=[None]*size) as scan:
                    pending = maintenance.due(self.root, "Demo", hook=True)
                    self.assertEqual(maintenance.due(self.root, "Demo", hook=True), pending)
                    scan.assert_called_once()
                    self.assertIn(reason, pending["reason"])
                    self.assertIn("nightly --now", pending["recovery"])
                    self.assertEqual(pending["pending_cycle"], str(size))
                    self.assertEqual(pending["last_success"], success)
                    self.assertEqual(maintenance.last(self.home, "Demo"), pending)
                success = maintenance.due(self.root, "Demo")
                self.assertEqual(success["cycle"], str(size))
                with patch.object(maintenance.recall, "eligible_notes") as scan:
                    self.assertEqual(maintenance.due(self.root, "Demo"), success)
                    scan.assert_not_called()

    def test_time_limits(self):
        success = maintenance.due(self.root, "Demo")
        for i, stage in enumerate(("reading", "indexing", "linking")):
            with patch.object(maintenance, "period", return_value=str(i)), patch.object(
                    maintenance.time, "monotonic", side_effect=[0]*(i+1)+[2]):
                state = maintenance.due(self.root, "Demo", hook=True)
                self.assertEqual(state["last_success"], success)
                self.assertIn(stage, state["reason"])
                self.assertEqual(maintenance.last(self.home, "Demo"), state)
