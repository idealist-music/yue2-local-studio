"""Run the same queue and library lifecycle checks on both operating systems."""
import sys
import tempfile
import time
import unittest
from pathlib import Path

from studio.config import Config, PIPELINE_DEFAULTS
from studio.queue import Queue


class PlatformSupportTests(unittest.TestCase):
    def test_shutdown_stops_active_worker_and_releases_library_lock(self):
        with tempfile.TemporaryDirectory(prefix="音楽 Studio ") as temporary:
            config = Config(sys.executable, "test", "test", "cpu", PIPELINE_DEFAULTS,
                            Path(temporary), engine="test")
            queue = Queue(config)
            queue.start()
            try:
                self.assertTrue(queue.ready.wait(5))
                with self.assertRaisesRegex(RuntimeError, "既に起動"):
                    Queue(config).start()
                spec = {"title": "日本語", "style": "__TEST_SLOW__", "lyrics": "test", "cot": "full"}
                rows, _ = queue.store.submit("shutdown-test", "test", spec, config.runtime(), [42])
                queue.wake.set()
                until = time.monotonic() + 8
                while time.monotonic() < until:
                    proc = queue.process
                    if proc and queue.worker_state == "generating":
                        break
                    time.sleep(.02)
                else:
                    self.fail("Test worker did not start")
            finally:
                queue.close()
            self.assertIsNotNone(proc.poll())
            self.assertFalse(queue.thread.is_alive())
            self.assertEqual(queue.store.get(rows[0]["id"])["status"], "interrupted")
            restarted = Queue(config)
            restarted.start()
            try:
                self.assertTrue(restarted.ready.wait(5))
                self.assertEqual(restarted.store.get(rows[0]["id"])["title"], "日本語")
            finally:
                restarted.close()
