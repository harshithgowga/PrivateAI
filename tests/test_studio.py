"""Run real controller functions with inert Tk widgets and simulated devices."""
import importlib.util
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch


class Controls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location("controller", Path(__file__).resolve().parents[1] / "studio.py")
        cls.ui = importlib.util.module_from_spec(spec)
        tk = MagicMock()
        with patch.dict(sys.modules, {"tkinter": tk, "tkinter.ttk": tk.ttk,
                                      "faster_whisper": None, "sounddevice": None,
                                      "cv2": None, "pyttsx3": None, "PIL": None}):
            spec.loader.exec_module(cls.ui)

    def setUp(self):
        u = self.ui
        u.apply_expression("Privacy 🔒")
        u.toggle_lock()
        u.speech_enabled.get.return_value = False

    def test_lock(self):
        u = self.ui
        u.history = (("secret", "answer"),)
        u.mic_chunks.append(b"private")
        u.mic_recording = True
        mic = u.mic_stream = MagicMock()
        camera = u.camera = MagicMock()
        u.camera_enabled = True
        speaker = u.active_audio_stream = MagicMock()
        u.speech_jobs.put((1, "private", "en"))
        u.toggle_lock()
        mic.close.assert_called_once()
        camera.release.assert_called_once()
        speaker.abort.assert_called_once()
        u.active_audio_stream = None
        self.assertTrue(u.speech_jobs.empty())
        self.assertFalse(u.history or u.mic_chunks)
        u.apply_expression("Idle")
        self.assertTrue(u.privacy_mode)
        with patch.object(u.threading, "Thread") as worker:
            u.send_message()
            worker.assert_not_called()

    def test_stale_after_unlock(self):
        u = self.ui
        epoch = u.audio_epoch
        u.active_request_id = 77
        u.toggle_lock()
        u.toggle_lock()
        u.ai_events.put((77, "success", "secret", (("a","b"),), None))
        u.mic_events.put((epoch, "transcript", "secret", "en"))
        with patch.object(u, "send_message") as send, patch.object(u, "append_chat") as chat:
            u.poll_mic_events()
            u.poll_ai_events()
            send.assert_not_called()
            chat.assert_not_called()
        self.assertEqual(u.history, ())

    def test_live_stop(self):
        u = self.ui
        u.live_voice_active.set()
        stream = u.live_input_stream = MagicMock()
        u.live_segment_queue.put((b"data", "en", u.audio_epoch))
        u.stop_live_voice_mode()
        stream.close.assert_called_once()
        self.assertTrue(u.live_segment_queue.empty())

    def test_demo(self):
        u = self.ui
        u.active_request_id = 44
        u.request_slots.acquire()
        with patch.object(u, "demo", True), patch.object(u, "reply") as client:
            u.request_local_ai("hello", (), 44, "English")
            client.assert_not_called()
        self.assertIn("Scripted", u.ai_events.get_nowait()[2])

    def test_all_expressions(self):
        for name in self.ui.EXPR:
            self.ui.apply_expression(name)
            self.ui.draw_frame()
