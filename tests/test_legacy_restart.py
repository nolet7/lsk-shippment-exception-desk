import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import unittest
from uuid import uuid4

from deploy.gcloud.smoke import LegacyClient, check


class LegacyRestartTest(unittest.TestCase):
    def test_seed_write_restart_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = dict(os.environ, DB_PATH=str(Path(tmp) / "registers.db"), OPERATIONS_PASSWORD="test")
            with socket.socket() as sock:
                sock.bind(("127.0.0.1", 0))
                port = sock.getsockname()[1]
            client = LegacyClient(f"http://127.0.0.1:{port}", "test")
            case = f"GCLOUD-TEST-{uuid4().hex[:12]}"
            for verify_only in [False, True]:
                process = subprocess.Popen([sys.executable, "-m", "uvicorn", "src.operations.web:app",
                                            "--host", "127.0.0.1", "--port", str(port), "--log-level", "error"],
                                           env=env)
                try:
                    check(client, case, verify_only)
                finally:
                    process.terminate()
                    process.wait(timeout=15)
