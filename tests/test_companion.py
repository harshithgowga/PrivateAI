import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest.mock import patch

from companion import reply, is_echo, LIMIT


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        self.server.payload = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        self.server.path = self.path
        self.send_response(self.server.status)
        self.send_header("Location", "/unexpected")
        self.end_headers()
        self.wfile.write(self.server.body)

    def log_message(self, *args):
        pass


class Transport(unittest.TestCase):
    def setUp(self):
        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        self.server.status = 200
        self.server.body = b'{"choices":[{"message":{"content":" hello "}}]}'
        self.port = self.server.server_port
        worker = threading.Thread(target=self.server.serve_forever, args=(.01,), daemon=True)
        worker.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def test_context(self):
        prior = tuple((str(i), "reply") for i in range(8))
        with patch.dict("os.environ", {"HTTP_PROXY": "http://127.0.0.1:1"}):
            result, history = reply("ನಮಸ್ಕಾರ", prior, "Kannada", port=self.port)
        self.assertEqual(self.server.path, "/v1/chat/completions")
        messages = self.server.payload["messages"]
        self.assertEqual(len(messages), 10)
        self.assertIn("Kannada", messages[0]["content"])
        self.assertEqual(messages[0]["role"], "system")
        self.assertEqual(messages[1]["content"], "4")
        self.assertEqual(history, prior[-3:] + (("ನಮಸ್ಕಾರ", "hello"),))
        self.assertEqual(result, "hello")

    def test_redirect_rejected(self):
        self.server.status = 307
        with self.assertRaisesRegex(RuntimeError, "307"):
            reply("private", port=self.port)

    def test_invalid_reply(self):
        for data in (b'bad', b'{}', b'{"choices":[]}', b'{"choices":[{"message":{"content":" "}}]}'):
            self.server.body = data
            with self.assertRaises(RuntimeError):
                reply("hello", port=self.port)

    def test_size(self):
        self.server.body = b"x" * (LIMIT + 1)
        with self.assertRaisesRegex(RuntimeError, "1 MiB"):
            reply("hello", port=self.port)

    def test_inputs(self):
        for question in ("  ", "x"*4001):
            with self.assertRaises(ValueError):
                reply(question, port=self.port)


class Echo(unittest.TestCase):
    def test_script(self):
        for text in ("ನೀವು ಹೇಗಿದ್ದೀರಿ", "आप कैसे हैं", "Hello, WORLD!"):
            self.assertTrue(is_echo(text, "Hi. " + text.lower()))

    def test_interrupt(self):
        for interruption in ("stop", "no", "", "stop that now", "he is"):
            self.assertFalse(is_echo(interruption, "She is talking, stop now"))

    def test_near_match(self):
        self.assertTrue(is_echo("your local server is runing", "Your local server is running."))

    def test_vowels(self):
        self.assertFalse(is_echo("ಕಲಿ ಕಲಿ", "ಕಾಲಿ ಕಾಲಿ"))

    def test_deliberate_correction(self):
        self.assertFalse(is_echo("please do not open the file", "please do open the file"))

    def test_numeric_corrections(self):
        for original, correction in [
            ("set a timer for 50 minutes", "set a timer for 15 minutes"),
            ("call me at 8", "call me at 7"),
            ("change volume to 80 percent", "change volume to 20 percent"),
            ("समय ५ मिनट है", "समय ७ मिनट है"),
            ("ಸಮಯ ೫ ನಿಮಿಷ", "ಸಮಯ ೭ ನಿಮಿಷ"),
            ("set timer for 10 minutes", "set timer for ten minutes"),
        ]:
            with self.subTest(correction=correction):
                self.assertFalse(is_echo(correction, original))
                self.assertTrue(is_echo(original, original))
