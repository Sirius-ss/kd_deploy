import unittest
from unittest.mock import patch

import remote


def fake(path, payload):
    if path == "/embed":
        texts = payload["texts"]
        return {"dense": [[x] for x in texts], "sparse": [{"3": x} for x in texts]}
    return [{"index": i, "score": x} for i, x in enumerate(payload["documents"])]


class TestRemote(unittest.TestCase):
    @patch("remote.call", fake)
    def test_batches(self):
        data = list(range(70))
        vectors = remote.get_bge_m3_embedding(data)
        self.assertEqual(vectors["dense"], [[x] for x in data])
        self.assertEqual(vectors["sparse"], [{3: x} for x in data])
        self.assertEqual(remote.text_rerank("q", data, 1), [{"index": 69, "score": 69}])
        self.assertEqual(remote.text_rerank("q", []), [])
