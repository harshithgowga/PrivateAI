from unittest import TestCase
from unittest.mock import patch
from companion import reply


class LocalOnly(TestCase):
    def test_timeout(self):
        with patch("companion.http.client.HTTPConnection") as client:
            client.return_value.request.side_effect = TimeoutError()
            with self.assertRaisesRegex(RuntimeError, "LM Studio"):
                reply("test")
            client.assert_called_once_with("127.0.0.1", 1234, timeout=90)
            client.return_value.close.assert_called_once()

    def test_no_remote_details(self):
        with patch("companion.http.client.HTTPConnection") as client:
            response = client.return_value.getresponse.return_value
            response.status = 500
            with self.assertRaisesRegex(RuntimeError, "500"):
                reply("test")
            response.read.assert_not_called()
