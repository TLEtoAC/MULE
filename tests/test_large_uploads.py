from io import BytesIO, StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import pandas as pd

from backend import server
from detection.evaluation import account_transactions, transactions


class UploadLimitTests(unittest.TestCase):
    def test_file_limit_excludes_multipart_headers(self):
        client = server.app.test_client()
        limit = server.MIB
        with TemporaryDirectory() as tmp, patch.object(server, 'UPLOAD_DIR', tmp), \
                patch.dict(server.jobs, {}, clear=True), patch.object(server.threading, 'Thread') as worker, \
                patch.dict(server.app.config, MAX_CSV_BYTES=limit, MAX_CONTENT_LENGTH=limit + server.MIB):
            self.assertEqual(client.get('/health').json['maxUploadBytes'], limit)

            def upload(size):
                response = client.post('/upload', data={'file': (BytesIO(b'x' * size), 'large.csv')})
                response.request.input_stream.close()
                return response

            # Test both a file-only overrun and a request larger than Flask's cap.
            for size in (limit + 1, limit * 2 + 1):
                response = upload(size)
                self.assertEqual(response.status_code, 413)
                self.assertIn('1 MiB', response.json['error'])
            worker.assert_not_called()
            self.assertFalse(list(Path(tmp).iterdir()))
            response = upload(limit)
            self.assertEqual(response.status_code, 202)
            path = Path(tmp) / response.json['jobId'] / 'input' / 'large.csv'
            self.assertEqual(path.stat().st_size, limit)
            worker.return_value.start.assert_called_once()

    def test_ledger_keeps_both_sides_across_chunks(self):
        text = ('sender,receiver,direction,amount,timestamp,label,memo\n'
                '001,B,out,3,2025-01-02,1,note\n' +
                'C,D,out,1,2025-01-01,0,misc\n' * 50000 +
                'E,001,in,4,2025-01-01,0,memo\n')
        events, _ = transactions(StringIO(text))
        selected = events[events.account_id.eq('001') | events.counterparty.eq('001')]
        ledger = account_transactions(StringIO(text), '001')
        pd.testing.assert_frame_equal(ledger[selected.columns], selected.reset_index(drop=True))
        self.assertNotIn('memo', ledger)
