import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from sts2_mcp import roundtrip_client


class ResponseLockTests(unittest.TestCase):
    def test_windows_response_lock_does_not_resubmit_the_request(self):
        request_id = "7" * 32
        reply = {"id": request_id, "ok": True}
        with TemporaryDirectory() as directory:
            response = Path(directory) / "responses" / f"{request_id}.json"
            response.parent.mkdir()
            response.write_text(json.dumps(reply), encoding="utf-8")
            read_text = Path.read_text
            reads = 0

            def read(path, **kwargs):
                nonlocal reads
                self.assertEqual(path, response)
                reads += 1
                if reads == 1:
                    raise PermissionError(13, "Response is temporarily locked", path)
                return read_text(path, **kwargs)

            replace = Mock(wraps=os.replace)
            with patch.object(roundtrip_client, "os", SimpleNamespace(name="nt", replace=replace)), \
                    patch.object(Path, "read_text", read):
                self.assertEqual(roundtrip_client.Client(directory).call("get_state", request_id=request_id), reply)
                replace.assert_called_once()
            self.assertEqual(reads, 2)
