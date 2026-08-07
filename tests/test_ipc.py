import os
from pathlib import Path
import stat
import tempfile
import threading
import unittest
from unittest.mock import patch

import app


class IpcTests(unittest.TestCase):
    def test_command_delivery_and_private_socket(self):
        received = []
        delivered = threading.Event()

        def callback(command, value):
            received.append((command, value))
            delivered.set()

        with tempfile.TemporaryDirectory() as directory:
            with patch.dict(os.environ, {"XDG_RUNTIME_DIR": directory}):
                server = app.IpcServer(callback)
                try:
                    server.start()
                    self.assertTrue(app.send_to_running("set", 73))
                    self.assertTrue(delivered.wait(1))
                    self.assertEqual(received, [("set", 73)])
                    mode = stat.S_IMODE(Path(app.runtime_socket()).stat().st_mode)
                    self.assertEqual(mode, 0o600)
                finally:
                    server.close()


if __name__ == "__main__":
    unittest.main()
