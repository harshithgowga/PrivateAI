"""PrivateAI desktop companion. See README for optional device setup."""
from companion import MODEL, reply, is_echo
import math
import time
import queue
import threading
import subprocess
import tempfile
import wave
import os
from collections import deque
import tkinter.ttk as ttk
import sys
import tkinter as tk
from tkinter import messagebox

try:
    import cv2
except (ImportError, OSError):
    cv2 = None

try:
    from PIL import Image, ImageTk
except (ImportError, OSError):
    Image = None
    ImageTk = None

try:
    import pyttsx3
except (ImportError, OSError):
    pyttsx3 = None

try:
    import sounddevice as sd
    import numpy as np
except (ImportError, OSError):
    sd = None
    np = None

try:
    from faster_whisper import WhisperModel
except (ImportError, OSError):
    WhisperModel = None


BG = "#0B1020"
PANEL = "#151E32"
WHITE = "#F3F7FF"
BLUE = "#45D8FF"
PURPLE = "#B59BFF"
MUTED = "#94A3B8"
YELLOW = "#FFD66B"
RED = "#FF647C"
GREEN = "#67E8A5"

root = tk.Tk()
root.title("PrivateAI | Character Studio")
root.geometry("1240x850")
root.minsize(1050, 660)
root.configure(bg=BG)

camera = None
camera_enabled = False
camera_after_id = None
animation_after_id = None
privacy_mode = False
current_expression = "Idle"
expression_start = time.perf_counter()
expression_duration = 0.36
expression_from = {}
expression_to = {}
camera_preview_photo = None
face_cascade = None
face_target_x = 0.0
face_target_y = 0.0
gaze_x = 0.0
gaze_y = 0.0
blink_until = 0.0
blink_next = time.perf_counter() + 2.8
mouth_phase = 0.0
# Real playback audio level, sampled from the exact WAV being played.
# The 2D mouth follows this envelope; phoneme/viseme timing is a later upgrade.
speech_level = 0.0

history = ()
audio_epoch = 0
demo = "--demo" in sys.argv
request_slots = threading.BoundedSemaphore(2)
ai_events = queue.Queue()
ai_busy = False
request_sequence = 0
active_request_id = 0

# Local Windows text-to-speech. Answers are spoken by the Windows SAPI5 voice.
# The voice worker owns its speech engine and keeps audio processing off the UI thread.
speech_jobs = queue.Queue()
speech_events = queue.Queue()
speech_enabled = None  # Tk BooleanVar is created after root exists.
speech_busy = False
speech_generation = 0
speech_process_lock = threading.Lock()
active_speech_process = None
active_audio_stream = None

# Microphone input and local speech recognition. Audio stays in memory only.
mic_stream = None
mic_recording = False
mic_chunks = []
mic_lock = threading.Lock()
mic_events = queue.Queue()
whisper_model = None
whisper_model_lock = threading.Lock()
mic_sample_rate = 16000
mic_max_seconds = 60

# Continuous conversation mode (automatic speech detection and interruption).
live_voice_active = threading.Event()
app_shutdown = threading.Event()
live_input_stream = None
live_frame_queue = queue.Queue(maxsize=600)       # about 12 seconds at 20 ms per frame
live_segment_queue = queue.Queue(maxsize=2)
live_audio_thread = None
live_transcription_thread = None
transcription_run_lock = threading.Lock()
active_speech_event = threading.Event()
# Echo guard: compare recent microphone transcripts with the text being spoken by TTS.
# This is a pragmatic guard, not full acoustic echo cancellation (AEC).
current_tts_text = ""
last_tts_text = ""
last_tts_started_at = 0.0
last_tts_finished_at = 0.0
ECHO_GUARD_SECONDS = 5.0
last_detected_language = "en"
selected_language_name = "Auto-detect"

LANGUAGES = {
    "Auto-detect": None,
    "English": "en",
    "Hindi": "hi",
    "Kannada": "kn",
    "Tamil": "ta",
    "Telugu": "te",
    "Bengali": "bn",
    "Marathi": "mr",
    "Gujarati": "gu",
    "Punjabi": "pa",
    "Urdu": "ur",
    "Spanish": "es",
    "French": "fr",
    "German": "de",
    "Italian": "it",
    "Portuguese": "pt",
    "Japanese": "ja",
    "Korean": "ko",
    "Chinese": "zh",
    "Arabic": "ar",
    "Russian": "ru",
}

# ---------------- UI ----------------
toolbar = tk.Frame(root, bg=BG)
toolbar.pack(fill="x", padx=18, pady=(8, 2))
tk.Label(toolbar, text="PrivateAI", font=("Segoe UI", 18, "bold"),
         fg=WHITE, bg=BG).pack(side="left")
lock_button = tk.Button(toolbar, text="Lock & clear   Esc", command=lambda: toggle_lock(),
                        bg=PANEL, fg=BLUE, relief="flat", padx=14, pady=6)
lock_button.pack(side="right")
root.bind("<Escape>", lambda e: apply_expression("Privacy 🔒"))

tk.Label(root, text=("DEMO   /   scripted responses" if demo else f"LOCAL   /   {MODEL}   •   127.0.0.1"),
         font=("Segoe UI", 10), fg=MUTED, bg=BG).pack(pady=(0, 8))

main = tk.Frame(root, bg=BG)
main.pack(fill="both", expand=True, padx=18)

canvas = tk.Canvas(main, width=600, height=440, bg=BG, highlightthickness=0)
canvas.pack(side="left", padx=(0, 14), pady=4)
rail = tk.Canvas(main, bg=PANEL, highlightthickness=0, width=400)
bar = ttk.Scrollbar(main, orient="vertical", command=rail.yview)
bar.pack(side="right", fill="y")
rail.configure(yscrollcommand=bar.set)
rail.pack(side="left", fill="both", expand=True)
side = tk.Frame(rail, bg=PANEL, padx=14, pady=10)
panel_id = rail.create_window(0, 0, anchor="nw", window=side)
rail.bind("<Configure>", lambda e: rail.itemconfigure(panel_id, width=e.width))
side.bind("<Configure>", lambda e: rail.configure(scrollregion=rail.bbox("all")))

# Head and ears
canvas.create_oval(105, 25, 495, 415, fill="#0E1830", outline="#213A60", width=3)
canvas.create_oval(125, 45, 475, 395, fill="#202E49", outline=BLUE, width=3)
canvas.create_oval(147, 66, 453, 375, fill="#070F20", outline="#34496B", width=2)
canvas.create_oval(102, 140, 151, 252, fill="#192844", outline=BLUE, width=3)
canvas.create_oval(449, 140, 498, 252, fill="#192844", outline=BLUE, width=3)
canvas.create_oval(116, 171, 139, 221, fill="#07101F", outline=PURPLE, width=2)
canvas.create_oval(461, 171, 484, 221, fill="#07101F", outline=PURPLE, width=2)

# Cheeks
left_cheek = canvas.create_oval(172, 238, 220, 264, fill="#15213A", outline="")
right_cheek = canvas.create_oval(380, 238, 428, 264, fill="#15213A", outline="")

# Brows have three points each so they can curve distinctly by emotion.
left_brow = canvas.create_line(184, 137, 220, 126, 257, 137,
                               fill=BLUE, width=8, capstyle=tk.ROUND, joinstyle=tk.ROUND, smooth=True)
right_brow = canvas.create_line(343, 137, 380, 126, 416, 137,
                                fill=BLUE, width=8, capstyle=tk.ROUND, joinstyle=tk.ROUND, smooth=True)

# Eye sockets
canvas.create_oval(174, 150, 270, 240, fill="#101D35", outline="#263F62", width=2)
canvas.create_oval(330, 150, 426, 240, fill="#101D35", outline="#263F62", width=2)

# Eye white/iris, pupil and highlight are separate objects so gaze is readable.
left_eye = canvas.create_oval(193, 165, 252, 225, fill=BLUE, outline="")
right_eye = canvas.create_oval(348, 165, 407, 225, fill=BLUE, outline="")
left_pupil = canvas.create_oval(210, 180, 235, 205, fill="#061020", outline="")
right_pupil = canvas.create_oval(365, 180, 390, 205, fill="#061020", outline="")
left_glint = canvas.create_oval(214, 182, 223, 191, fill=WHITE, outline="")
right_glint = canvas.create_oval(369, 182, 378, 191, fill=WHITE, outline="")

# Spiral pupils, shown instead of normal pupils in the dizzy/confused state.
left_spiral = canvas.create_line(0, 0, 1, 1, fill="#E0B7FF", width=4, smooth=True,
                                 capstyle=tk.ROUND, joinstyle=tk.ROUND, state="hidden")
right_spiral = canvas.create_line(0, 0, 1, 1, fill="#E0B7FF", width=4, smooth=True,
                                  capstyle=tk.ROUND, joinstyle=tk.ROUND, state="hidden")

# A visible tear for the sad expression.
tear = canvas.create_oval(247, 219, 258, 238, fill="#83D9FF", outline="#D8F5FF", width=1, state="hidden")
tear_tip = canvas.create_polygon(252, 214, 246, 225, 258, 225, fill="#83D9FF", outline="#D8F5FF", state="hidden")

# Stylized anger mark, drawn as a comic zig-zag rather than depending on emoji fonts.
anger_mark = canvas.create_line(405, 95, 416, 84, 414, 96, 426, 90,
                                fill=RED, width=5, capstyle=tk.ROUND, joinstyle=tk.ROUND, state="hidden")

# Mouth: closed shape plus separate open mouth and tongue for speech animation.
mouth = canvas.create_line(245, 298, 275, 305, 305, 305, 335, 298,
                           fill=BLUE, width=7, capstyle=tk.ROUND, joinstyle=tk.ROUND, smooth=True)
mouth_open = canvas.create_oval(270, 294, 310, 316, fill="#020711", outline=BLUE, width=3, state="hidden")
tongue = canvas.create_oval(279, 307, 301, 315, fill="#FF86AD", outline="", state="hidden")

effect_text = canvas.create_text(300, 83, text="", fill=PURPLE, font=("Segoe UI", 22, "bold"))
privacy_lock = canvas.create_text(300, 340, text="", fill=RED, font=("Segoe UI Emoji", 30))
canvas.create_text(300, 433, text="PRIVATEAI    /    CHARACTER STUDIO", fill=MUTED, font=("Segoe UI", 9))

status = tk.Label(side, text="IDLE", font=("Consolas", 15, "bold"), fg=BLUE, bg=PANEL)
status.pack(anchor="w")
description = tk.Label(side, text="Relaxed, friendly and ready.", font=("Segoe UI", 10),
                       fg=MUTED, bg=PANEL, wraplength=260, justify="left")
description.pack(anchor="w", pady=(4, 14))

# Session transcript and text input.
tk.Label(side, text="TALK TO PRIVATEAI", font=("Segoe UI", 11, "bold"),
         fg=WHITE, bg=PANEL).pack(anchor="w", pady=(0, 6))
chat_frame = tk.Frame(side, bg="#080D18")
chat_frame.pack(fill="both", expand=True, pady=(0, 7))
chat_text = tk.Text(
    chat_frame, height=8, wrap="word", state="disabled",
    bg="#080D18", fg=WHITE, insertbackground=WHITE,
    font=("Segoe UI", 10), relief="flat", padx=9, pady=8
)
chat_scroll = tk.Scrollbar(chat_frame, command=chat_text.yview)
chat_text.configure(yscrollcommand=chat_scroll.set)
chat_text.pack(side="left", fill="both", expand=True)
chat_scroll.pack(side="right", fill="y")
chat_text.tag_configure("user", foreground=BLUE, font=("Segoe UI", 10, "bold"))
chat_text.tag_configure("assistant", foreground=WHITE, font=("Segoe UI", 10))
chat_text.tag_configure("system", foreground=MUTED, font=("Segoe UI", 9, "italic"))

input_row = tk.Frame(side, bg=PANEL)
input_row.pack(fill="x", pady=(0, 6))
chat_input = tk.Entry(
    input_row, font=("Segoe UI", 10), bg="#202B42", fg=WHITE,
    insertbackground=WHITE, relief="flat"
)
chat_input.pack(side="left", fill="x", expand=True, ipady=9, padx=(0, 6))
send_button = tk.Button(
    input_row, text="Send", command=lambda: send_message(),
    font=("Segoe UI", 10, "bold"), bg="#1F7896", fg=WHITE,
    activebackground=BLUE, activeforeground=BG, relief="flat",
    padx=12, pady=7, cursor="hand2"
)
send_button.pack(side="right")
chat_input.bind("<Return>", lambda event: (send_message(), "break"))
chat_hint = tk.Label(
    side, text="Local AI • Live Conversation keeps listening and supports interruption • run prepare_voice.py before using the microphone",
    font=("Segoe UI", 8), fg=MUTED, bg=PANEL, wraplength=420, justify="left"
)
chat_hint.pack(anchor="w", pady=(0, 7))

language_row = tk.Frame(side, bg=PANEL)
language_row.pack(fill="x", pady=(0, 6))
tk.Label(language_row, text="Conversation language", font=("Segoe UI", 9),
         fg=WHITE, bg=PANEL).pack(side="left", padx=(0, 8))
language_var = tk.StringVar(value="Auto-detect")
language_combo = ttk.Combobox(
    language_row, textvariable=language_var, values=list(LANGUAGES.keys()),
    state="readonly", width=15
)
language_combo.pack(side="left", fill="x", expand=True)

def on_language_change(_event=None):
    global selected_language_name
    selected_language_name = language_var.get()
    if selected_language_name == "Auto-detect":
        chat_hint.configure(text="Automatic language detection • replies should follow your language", fg=MUTED)
    else:
        chat_hint.configure(text=f"Conversation language set to {selected_language_name}", fg=GREEN)

language_combo.bind("<<ComboboxSelected>>", on_language_change)

mic_controls = tk.Frame(side, bg=PANEL)
mic_controls.pack(fill="x", pady=(0, 5))
mic_button = tk.Button(
    mic_controls, text="🎙 Push to Talk", command=lambda: toggle_microphone(),
    font=("Segoe UI", 9, "bold"), bg="#173B3B", fg=GREEN,
    activebackground=GREEN, activeforeground=BG, relief="flat",
    padx=10, pady=8, cursor="hand2"
)
mic_button.pack(side="left", padx=(0, 7))
live_voice_button = tk.Button(
    mic_controls, text="▶ Start Live Conversation", command=lambda: toggle_live_voice(),
    font=("Segoe UI", 9, "bold"), bg="#244064", fg=WHITE,
    activebackground=BLUE, activeforeground=BG, relief="flat",
    padx=10, pady=8, cursor="hand2"
)
live_voice_button.pack(side="left", padx=(0, 7))
mic_note = tk.Label(
    side,
    text="Push to Talk: press twice. Live Conversation: automatic turn detection and voice interruption.",
    font=("Segoe UI", 8), fg=MUTED, bg=PANEL, wraplength=420, justify="left"
)
mic_note.pack(anchor="w", pady=(0, 8))

# Voice output control. Enabled by default; the user can turn it off at any time.
speech_controls = tk.Frame(side, bg=PANEL)
speech_controls.pack(fill="x", pady=(0, 8))
speech_enabled = tk.BooleanVar(value=False)
speech_toggle = tk.Checkbutton(
    speech_controls, text="Speak AI replies aloud", variable=speech_enabled,
    font=("Segoe UI", 9), bg=PANEL, fg=WHITE, selectcolor="#202B42",
    activebackground=PANEL, activeforeground=WHITE,
    disabledforeground=MUTED, anchor="w"
)
speech_toggle.pack(side="left", anchor="w")

# Compact camera controls remain optional and local.
tk.Label(side, text="CAMERA TRACKING", font=("Segoe UI", 10, "bold"),
         fg=WHITE, bg=PANEL).pack(anchor="w", pady=(4, 3))
camera_status = tk.Label(side, text="Camera off", font=("Segoe UI", 9), fg=MUTED,
                         bg=PANEL, wraplength=420, justify="left")
camera_status.pack(anchor="w", pady=(0, 5))
preview = tk.Label(side, text="Camera preview is off", bg="#080D18", fg=MUTED,
                   width=32, height=5, relief="flat")
preview.pack(fill="x", pady=(0, 6))
camera_buttons = tk.Frame(side, bg=PANEL)
camera_buttons.pack(fill="x", pady=(0, 5))
tk.Label(side,
         text="Camera runs locally only when enabled. No video is saved or uploaded. Privacy mode stops tracking.",
         font=("Segoe UI", 8), fg=MUTED, bg=PANEL, wraplength=420, justify="left").pack(anchor="w", pady=(0, 2))


# Geometry values are intentionally consistent in shape length for smooth transitions.
EXPR = {
    "Idle": {
        "desc": "Relaxed, friendly and ready.", "eye_h": 56, "eye_w": 56, "eye_y": 0, "eye_x": 0,
        "brows": (184, 137, 220, 126, 257, 137, 343, 137, 380, 126, 416, 137),
        "mouth": (245, 298, 275, 305, 305, 305, 335, 298), "open": 0,
        "color": BLUE, "cheek": "#15213A", "effect": ""
    },
    "Happy 😊": {
        "desc": "Happy! Soft eyelids, raised cheeks and a big smile.", "eye_h": 45, "eye_w": 59, "eye_y": -1, "eye_x": 0,
        "brows": (184, 137, 220, 121, 257, 131, 343, 131, 380, 121, 416, 137),
        "mouth": (228, 284, 252, 315, 300, 330, 348, 284), "open": 0,
        "color": "#7DF5D0", "cheek": "#8B527D", "effect": "✦  ✧  ✦"
    },
    "Sad 😔": {
        "desc": "Sad — drooping gaze, worried inner brows, a clear frown and a tear.", "eye_h": 38, "eye_w": 53, "eye_y": 7, "eye_x": 0,
        # Inner brow ends rise, outer ends droop. This is the classic sad/worried brow.
        "brows": (184, 151, 220, 135, 257, 117, 343, 117, 380, 135, 416, 151),
        # Corners are lower than the middle: a frown, not a smile.
        "mouth": (245, 315, 275, 292, 305, 292, 335, 315), "open": 0,
        "color": "#87B8FF", "cheek": "#17263E", "effect": "…"
    },
    "Angry 😤💢": {
        "desc": "Angry — brows press down toward the nose, eyes narrow and jaw tightens.", "eye_h": 29, "eye_w": 61, "eye_y": 2, "eye_x": 0,
        # Inner brow ends are LOW (large y), outer ends HIGH: visibly angry, not pleading.
        "brows": (184, 118, 220, 136, 257, 156, 343, 156, 380, 136, 416, 118),
        # A tight angular frown with compressed lips.
        "mouth": (245, 307, 275, 298, 305, 298, 335, 307), "open": 0,
        "color": "#FF647C", "cheek": "#5A2439", "effect": ""
    },
    "Confused 😵‍💫": {
        "desc": "Dizzy and confused — animated spiral eyes and a wobbly mouth.", "eye_h": 54, "eye_w": 54, "eye_y": 0, "eye_x": 0,
        "brows": (184, 127, 220, 121, 257, 141, 343, 130, 380, 108, 416, 125),
        "mouth": (245, 300, 270, 308, 290, 296, 312, 307), "open": 0,
        "color": PURPLE, "cheek": "#30264C", "effect": "? 〰"
    },
    "Thinking 🤔": {
        "desc": "Looking upward while considering an answer.", "eye_h": 44, "eye_w": 53, "eye_y": -7, "eye_x": 0,
        "brows": (184, 132, 220, 124, 257, 132, 343, 140, 380, 133, 416, 139),
        "mouth": (250, 302, 270, 299, 292, 299, 315, 305), "open": 0,
        "color": "#B9A1FF", "cheek": "#20203F", "effect": "…"
    },
    "Sleeping 😴": {
        "desc": "Closed eyes and slow, sleepy breathing.", "eye_h": 5, "eye_w": 59, "eye_y": 12, "eye_x": 0,
        "brows": (184, 158, 220, 158, 257, 158, 343, 158, 380, 158, 416, 158),
        "mouth": (260, 302, 275, 306, 290, 306, 305, 302), "open": 0,
        "color": "#8191AD", "cheek": "#17213A", "effect": "z  Z"
    },
    "Speaking": {
        "desc": "Talking animation prototype. True audio lip-sync will be connected with the voice engine later.",
        "eye_h": 53, "eye_w": 56, "eye_y": 0, "eye_x": 0,
        "brows": (184, 137, 220, 126, 257, 137, 343, 137, 380, 126, 416, 137),
        "mouth": (245, 298, 275, 305, 305, 305, 335, 298), "open": 1,
        "color": BLUE, "cheek": "#15213A", "effect": "♫"
    },
    "Listening": {
        "desc": "Attentive eyes focused on your face.", "eye_h": 62, "eye_w": 56, "eye_y": 0, "eye_x": 0,
        "brows": (184, 130, 220, 123, 257, 130, 343, 130, 380, 123, 416, 130),
        "mouth": (250, 302, 275, 306, 300, 306, 325, 302), "open": 0,
        "color": GREEN, "cheek": "#183348", "effect": "⌁"
    },
    "Surprised 😮": {
        "desc": "Wide eyes, raised brows and an open mouth.", "eye_h": 74, "eye_w": 66, "eye_y": -3, "eye_x": 0,
        "brows": (184, 104, 220, 97, 257, 103, 343, 103, 380, 97, 416, 104),
        "mouth": (245, 298, 275, 305, 305, 305, 335, 298), "open": 1,
        "color": YELLOW, "cheek": "#493C2A", "effect": "!"
    },
    "Privacy 🔒": {
        "desc": "Privacy mode is active. Chat cleared. Devices stopped. Select Unlock to resume.", "eye_h": 5, "eye_w": 58, "eye_y": 10, "eye_x": 0,
        "brows": (184, 158, 220, 158, 257, 158, 343, 158, 380, 158, 416, 158),
        "mouth": (260, 304, 275, 304, 290, 304, 305, 304), "open": 0,
        "color": RED, "cheek": "#17213A", "effect": ""
    }
}

GEOMETRY_KEYS = ("eye_h", "eye_w", "eye_y", "eye_x", "brows", "mouth", "open")

def geometry_for(name):
    """Return an independent copy of just the animated geometry."""
    result = {}
    for key in GEOMETRY_KEYS:
        value = EXPR[name][key]
        result[key] = list(value) if key in ("brows", "mouth") else value
    return result

shape = geometry_for("Idle")
expression_from = geometry_for("Idle")
expression_to = geometry_for("Idle")

def set_speech_level(level):
    """Set mouth aperture from the actual audio block currently being played."""
    global speech_level
    speech_level = max(0.0, min(1.0, float(level)))

def lerp(a, b, t):
    return a + (b - a) * t

def interpolate_points(a, b, t):
    if len(a) != len(b):
        return list(b)
    return [lerp(x, y, t) for x, y in zip(a, b)]

def update_mouth_color(color):
    canvas.itemconfigure(mouth, fill=color)
    canvas.itemconfigure(mouth_open, outline=color)

def invalidate_audio():
    global audio_epoch
    audio_epoch += 1
    for pending in (mic_events, live_segment_queue, live_frame_queue):
        while True:
            try:
                pending.get_nowait()
            except queue.Empty:
                break
            pending.task_done()


def toggle_lock():
    global privacy_mode
    if not privacy_mode:
        apply_expression("Privacy 🔒")
        return
    privacy_mode = False
    canvas.delete("shield")
    for widget in (chat_input, send_button, mic_button, live_voice_button):
        widget.configure(state="normal")
    if voice_available:
        speech_toggle.configure(state="normal")
    lock_button.configure(text="Lock & clear   Esc")
    chat_hint.configure(text="Fresh session • devices off", fg=GREEN)
    mic_note.configure(text="Microphone off")
    apply_expression("Idle")
    chat_input.focus_set()


def apply_expression(name):
    global history, active_request_id, ai_busy, last_tts_text, current_tts_text
    global last_detected_language, privacy_mode
    if privacy_mode:
        return
    global current_expression, expression_start, expression_from, expression_to
    global speech_level, mic_recording, mic_stream
    if name not in EXPR:
        return

    if name.startswith("Privacy"):
        privacy_mode = True
        active_request_id = -1
        ai_busy = False
        history = ()
        cancel_current_speech()
        speech_enabled.set(False)
        speech_toggle.configure(state="disabled")
        last_tts_text = current_tts_text = ""
        last_detected_language = "en"
        invalidate_audio()
        chat_input.delete(0, "end")
        chat_text.configure(state="normal")
        chat_text.delete("1.0", "end")
        chat_text.configure(state="disabled")
        # Privacy mode stops camera and microphone capture; do not transcribe
        # anything that was being recorded when the user enabled the lock.
        if live_voice_active.is_set():
            stop_live_voice_mode()
        if mic_recording:
            mic_recording = False
            if mic_stream is not None:
                try:
                    mic_stream.stop()
                except Exception:
                    pass
                try:
                    mic_stream.close()
                except Exception:
                    pass
                mic_stream = None
            with mic_lock:
                mic_chunks.clear()
            mic_button.configure(state="normal", text="🎙 Push to Talk", bg="#173B3B", fg=GREEN)
        stop_camera(silent=True)
        for widget in (chat_input, send_button, mic_button, live_voice_button):
            widget.configure(state="disabled")
        lock_button.configure(text="Unlock")
        chat_hint.configure(text="Locked • session cleared", fg=RED)
        mic_note.configure(text="Microphone off")
        canvas.delete("shield")
        canvas.create_rectangle(0, 0, 600, 440, fill=BG, outline="", tags="shield")
        canvas.create_text(300, 220, text="🔒", font=("Segoe UI Emoji", 56),
                           fill=BLUE, tags="shield")

    expression_from = {k: (list(v) if isinstance(v, list) else v) for k, v in shape.items()}
    expression_to = geometry_for(name)
    expression_start = time.perf_counter()
    current_expression = name
    speech_level = 0.0

    config = EXPR[name]
    status.config(text=name.upper(), fg=config["color"])
    description.config(text=config["desc"])
    canvas.itemconfigure(effect_text, text=config["effect"], fill=config["color"])
    for item in (left_eye, right_eye, left_brow, right_brow):
        canvas.itemconfigure(item, fill=config["color"])
    canvas.itemconfigure(left_cheek, fill=config["cheek"])
    canvas.itemconfigure(right_cheek, fill=config["cheek"])
    update_mouth_color(config["color"])
    canvas.itemconfigure(privacy_lock, text="🔒" if name.startswith("Privacy") else "")
    canvas.itemconfigure(tear, state="normal" if name.startswith("Sad") else "hidden")
    canvas.itemconfigure(tear_tip, state="normal" if name.startswith("Sad") else "hidden")
    canvas.itemconfigure(anger_mark, state="normal" if name.startswith("Angry") else "hidden")
    if name.startswith("Confused"):
        canvas.itemconfigure(left_spiral, state="normal")
        canvas.itemconfigure(right_spiral, state="normal")
    else:
        canvas.itemconfigure(left_spiral, state="hidden")
        canvas.itemconfigure(right_spiral, state="hidden")
    canvas.itemconfigure(tongue, state="hidden")

def set_expression(name):
    apply_expression(name)

def draw_spiral(item, cx, cy, radius, angle):
    points = []
    # 2.4 turns, with a smooth line that rotates slightly like dizzy emoji eyes.
    count = 50
    for i in range(count):
        t = i / (count - 1)
        r = 1.0 + t * radius
        theta = angle + t * math.pi * 2.4
        points.extend((cx + math.cos(theta) * r, cy + math.sin(theta) * r))
    canvas.coords(item, *points)

def draw_frame():
    global animation_after_id, gaze_x, gaze_y, mouth_phase, blink_next, blink_until
    now = time.perf_counter()

    # Ease between expression shapes.
    t = min(1.0, max(0.0, (now - expression_start) / expression_duration))
    eased = t * t * (3 - 2 * t)
    for key in ("eye_h", "eye_w", "eye_y", "eye_x", "open"):
        shape[key] = lerp(expression_from[key], expression_to[key], eased)
    for key in ("brows", "mouth"):
        shape[key] = interpolate_points(expression_from[key], expression_to[key], eased)

    # Smooth camera-driven eye gaze. Eye positions stay fixed; only pupils move.
    gaze_x += (face_target_x - gaze_x) * 0.13
    gaze_y += (face_target_y - gaze_y) * 0.13
    idle_bob = 1.2 * math.sin(now * (0.9 if current_expression.startswith("Sleeping") else 1.3))

    # Natural blink, except for closed-eye states and dizzy spiral eyes.
    blink_h = 1.0
    if (now >= blink_next and not current_expression.startswith("Privacy")
            and not current_expression.startswith("Sleeping")
            and not current_expression.startswith("Confused")):
        blink_until = now + 0.13
        blink_next = now + 3.2 + (math.sin(now * 2.0) + 1.0) * 1.5
    if now < blink_until:
        blink_h = 0.12

    ew = shape["eye_w"]
    eh = max(4.0, shape["eye_h"] * blink_h)
    expression_gaze_y = -8 if current_expression.startswith("Thinking") else 0
    for eye, pupil, glint, base_cx in (
        (left_eye, left_pupil, left_glint, 222.5),
        (right_eye, right_pupil, right_glint, 377.5),
    ):
        cx = base_cx + shape["eye_x"]
        cy = 195 + shape["eye_y"] + idle_bob
        canvas.coords(eye, cx - ew/2, cy - eh/2, cx + ew/2, cy + eh/2)
        if not current_expression.startswith("Confused"):
            max_dx = max(0.0, ew * 0.22)
            max_dy = max(0.0, eh * 0.16)
            px = max(-max_dx, min(max_dx, gaze_x * 0.75))
            py = max(-max_dy, min(max_dy, gaze_y * 0.50 + expression_gaze_y))
            pr = min(13.0, max(2.5, eh * 0.205))
            canvas.coords(pupil, cx + px - pr, cy + py - pr, cx + px + pr, cy + py + pr)
            gr = max(1.7, pr * 0.32)
            canvas.coords(glint, cx + px - pr*0.45 - gr, cy + py - pr*0.55 - gr,
                          cx + px - pr*0.45 + gr, cy + py - pr*0.55 + gr)

    if current_expression.startswith("Confused"):
        # Hide normal pupils/glints and draw animated spiral eyes over the iris.
        for item in (left_pupil, right_pupil, left_glint, right_glint):
            canvas.itemconfigure(item, state="hidden")
        canvas.itemconfigure(left_spiral, state="normal")
        canvas.itemconfigure(right_spiral, state="normal")
        spiral_radius = max(7.0, min(17.0, min(ew, eh) * 0.32))
        draw_spiral(left_spiral, 222.5, 195 + shape["eye_y"] + idle_bob, spiral_radius,
                    now * 1.2)
        draw_spiral(right_spiral, 377.5, 195 + shape["eye_y"] + idle_bob, spiral_radius,
                    now * 1.2 + 0.8)
    else:
        for item in (left_pupil, right_pupil, left_glint, right_glint):
            canvas.itemconfigure(item, state="normal")
        canvas.itemconfigure(left_spiral, state="hidden")
        canvas.itemconfigure(right_spiral, state="hidden")

    brow = shape["brows"]
    canvas.coords(left_brow, *brow[:6])
    canvas.coords(right_brow, *brow[6:12])

    # Sad tear gently moves down a couple of pixels.
    if current_expression.startswith("Sad"):
        tear_shift = (math.sin(now * 2.1) + 1) * 1.5
        canvas.coords(tear, 247, 219 + tear_shift, 258, 238 + tear_shift)
        canvas.coords(tear_tip, 252, 214 + tear_shift, 246, 225 + tear_shift, 258, 225 + tear_shift)

    # Drive the mouth from the amplitude of the actual synthesized audio being played.
    # This makes opening/closing line up with real speech energy instead of an unrelated sine wave.
    # Audio amplitude alone does not identify phonemes, so this is improved synchronization,
    # not yet full viseme/phoneme-accurate lip-sync.
    m = list(shape["mouth"])
    if current_expression == "Speaking":
        level = max(0.0, min(1.0, float(speech_level or 0.0)))
        opening = 3 + level * 23
        width = 25 + level * 13
        center_x = 290
        center_y = 306
        if opening < 9:
            canvas.itemconfigure(mouth_open, state="hidden")
            canvas.itemconfigure(tongue, state="hidden")
            canvas.itemconfigure(mouth, state="normal")
            # Keep closed lips subtly moving instead of freezing between open cycles.
            adjusted = [m[0], m[1] + level*2, m[2], m[3] - level*2,
                        m[4], m[5] - level*2, m[6], m[7] + level*2]
            canvas.coords(mouth, *adjusted)
        else:
            canvas.itemconfigure(mouth, state="hidden")
            canvas.itemconfigure(mouth_open, state="normal")
            canvas.coords(mouth_open, center_x-width/2, center_y-opening/2,
                          center_x+width/2, center_y+opening/2)
            if opening > 17:
                canvas.itemconfigure(tongue, state="normal")
                canvas.coords(tongue, center_x-width*0.25, center_y+opening*0.14,
                              center_x+width*0.25, center_y+opening*0.42)
            else:
                canvas.itemconfigure(tongue, state="hidden")
    elif shape["open"] > 0.5:
        canvas.itemconfigure(mouth, state="hidden")
        canvas.itemconfigure(mouth_open, state="normal")
        canvas.itemconfigure(tongue, state="hidden")
        if current_expression.startswith("Surprised"):
            canvas.coords(mouth_open, 269, 286, 311, 330)
        else:
            canvas.coords(mouth_open, 274, 290, 306, 324)
    else:
        canvas.itemconfigure(mouth, state="normal")
        canvas.itemconfigure(mouth_open, state="hidden")
        canvas.itemconfigure(tongue, state="hidden")
        if current_expression.startswith("Confused"):
            wobble = math.sin(now * 4.3) * 2.7
            m[1] += wobble
            m[3] -= wobble
        canvas.coords(mouth, *m)

    # Sleep breathing is subtle; blushing cheeks are larger for happy.
    if current_expression.startswith("Sleeping"):
        canvas.coords(left_cheek, 172, 238 + idle_bob, 220, 264 + idle_bob)
        canvas.coords(right_cheek, 380, 238 + idle_bob, 428, 264 + idle_bob)
    else:
        canvas.coords(left_cheek, 172, 238, 220, 264)
        canvas.coords(right_cheek, 380, 238, 428, 264)

    animation_after_id = root.after(16, draw_frame)

def append_chat(role, text):
    """Append a formatted message to the visible conversation."""
    chat_text.configure(state="normal")
    if role == "user":
        chat_text.insert("end", "You\n", "user")
        chat_text.insert("end", text.strip() + "\n\n")
    elif role == "assistant":
        chat_text.insert("end", "PrivateAI\n", "user")
        chat_text.insert("end", text.strip() + "\n\n", "assistant")
    else:
        chat_text.insert("end", text.strip() + "\n\n", "system")
    chat_text.see("end")
    chat_text.configure(state="disabled")


def request_local_ai(question, context, request_id, language):
    try:
        if request_id != active_request_id or privacy_mode:
            return
        if demo:
            answer = "Scripted demo • Press Esc to clear this session. Unlock to start again."
            updated = ()
        else:
            answer, updated = reply(question, context, language)
        if request_id == active_request_id and not privacy_mode:
            ai_events.put((request_id, "success", answer, updated, None))
    except (RuntimeError, ValueError) as error:
        ai_events.put((request_id, "error", "", None, str(error)))
    finally:
        request_slots.release()


def selected_language_code():
    """Return a forced Whisper language code, or None for automatic detection."""
    return LANGUAGES.get(selected_language_name)


def output_language_code():
    """Prefer the explicit UI language; otherwise use Whisper's last detected language."""
    forced = selected_language_code()
    return forced or last_detected_language or "en"


def cancel_current_speech():
    """Invalidate queued speech, stop WAV playback, and terminate TTS synthesis."""
    global speech_generation, speech_busy, active_speech_process, active_audio_stream
    speech_generation += 1
    set_speech_level(0.0)

    with speech_process_lock:
        process = active_speech_process
        audio_stream = active_audio_stream

    # Stop active output immediately so an interruption cuts off the old reply.
    if audio_stream is not None:
        try:
            audio_stream.abort()
        except Exception:
            pass

    # Speech synthesis itself runs in a child process and can be terminated safely.
    if process is not None and process.poll() is None:
        try:
            process.terminate()
        except Exception:
            pass

    # Discard replies that have not started yet; they are obsolete after an interrupt.
    while True:
        try:
            queued_job = speech_jobs.get_nowait()
        except queue.Empty:
            break
        else:
            if queued_job is not None:
                speech_jobs.task_done()

    speech_busy = False
    active_speech_event.clear()
    return speech_generation


def send_message():
    """Send a message; sending another question interrupts current speech/request UI."""
    global ai_busy, request_sequence, active_request_id

    if privacy_mode:
        return
    question = chat_input.get().strip()
    if len(question) > 4000:
        chat_hint.configure(text="Shorten your question to 4,000 characters.", fg=YELLOW)
        return
    if not question:
        return

    if not request_slots.acquire(blocking=False):
        chat_hint.configure(text="Two requests still running. Wait and retry.", fg=YELLOW)
        return
    was_interruption = ai_busy or speech_busy

    # Stop any active spoken reply and discard replies queued for playback.
    cancel_current_speech()

    # Requests already in flight cannot always be cancelled by the local API, but
    # their results are marked stale and will never be displayed or spoken.
    request_sequence += 1
    request_id = request_sequence
    active_request_id = request_id

    chat_input.delete(0, "end")
    append_chat("user", question)
    ai_busy = True
    send_button.configure(state="normal", text="Send")
    chat_input.configure(state="normal")
    if was_interruption:
        chat_hint.configure(text="New question prioritised • previous speech stopped", fg=YELLOW)
    else:
        chat_hint.configure(text="PrivateAI is generating a response locally…", fg=YELLOW)
    if not privacy_mode:
        apply_expression("Thinking 🤔")

    threading.Thread(
        target=request_local_ai,
        args=(question, history, request_id, selected_language_name),
        daemon=True,
        name=f"PrivateAI-Request-{request_id}",
    ).start()


def poll_ai_events():
    """Apply only the newest request result, ignoring any stale interrupted reply."""
    global ai_busy, history
    try:
        while True:
            request_id, kind, answer, updated, error_text = ai_events.get_nowait()

            # If the user submitted a newer question, do not display or speak an older reply.
            if privacy_mode or request_id != active_request_id:
                continue

            ai_busy = False
            send_button.configure(state="normal", text="Send")
            chat_input.configure(state="normal")
            chat_input.focus_set()

            if kind == "success":
                history = updated
                append_chat("assistant", answer)
                if speech_enabled.get() and pyttsx3 is not None:
                    chat_hint.configure(text="Response ready • preparing local speech…", fg=GREEN)
                    # Tag the job with the current generation. A new user message
                    # invalidates this token and prevents old queued speech playing.
                    speech_jobs.put((speech_generation, answer, output_language_code()))
                elif speech_enabled.get() and pyttsx3 is None:
                    chat_hint.configure(text="Reply ready • install pyttsx3 for voice output", fg=YELLOW)
                    if not privacy_mode:
                        apply_expression("Happy 😊")
                        root.after(1200, lambda: apply_expression("Idle")
                                   if current_expression == "Happy 😊" else None)
                else:
                    chat_hint.configure(text="Response ready", fg=GREEN)
                    if not privacy_mode:
                        apply_expression("Happy 😊")
                        root.after(1200, lambda: apply_expression("Idle")
                                   if current_expression == "Happy 😊" else None)
            else:
                append_chat("system", "Connection error: " + (error_text or "Unknown error"))
                chat_hint.configure(text="AI request failed • check LM Studio server", fg=RED)
                if not privacy_mode:
                    apply_expression("Confused 😵‍💫")
                    root.after(2500, lambda: apply_expression("Idle")
                               if current_expression == "Confused 😵‍💫" else None)
    except queue.Empty:
        pass
    if root.winfo_exists():
        root.after(100, poll_ai_events)

def speech_worker():
    """Render SAPI speech to a temporary WAV, then play that exact audio while driving the mouth."""
    global active_speech_process, active_audio_stream

    if pyttsx3 is None:
        speech_events.put((speech_generation, "error",
                           r"pyttsx3 is not installed. Run: .\.venv\Scripts\python.exe -m pip install pyttsx3"))
        return
    if sd is None or np is None:
        speech_events.put((speech_generation, "error",
                           r"Audio playback needs sounddevice and numpy. Run: .\.venv\Scripts\python.exe -m pip install sounddevice numpy"))
        return

    child_code = "\n".join([
        "import os, sys, pyttsx3",
        "text = sys.stdin.buffer.read().decode('utf-8')",
        "lang = (sys.argv[2] if len(sys.argv) > 2 else 'en').lower()",
        "path = sys.argv[3]",
        "engine = pyttsx3.init('sapi5')",
        "engine.setProperty('rate', 175)",
        "engine.setProperty('volume', 1.0)",
        "voices = engine.getProperty('voices') or []",
        "aliases = {'en':['english','en-us','en-gb'], 'hi':['hindi','hi-in','hemant','kalpana','swara'], 'kn':['kannada','kn-in'], 'ta':['tamil','ta-in'], 'te':['telugu','te-in'], 'bn':['bengali','bangla','bn-in'], 'mr':['marathi','mr-in'], 'gu':['gujarati','gu-in'], 'pa':['punjabi','pa-in'], 'ur':['urdu','ur-in'], 'es':['spanish','es-es','es-mx'], 'fr':['french','fr-fr'], 'de':['german','de-de'], 'it':['italian','it-it'], 'pt':['portuguese','pt-br','pt-pt'], 'ja':['japanese','ja-jp'], 'ko':['korean','ko-kr'], 'zh':['chinese','zh-cn','zh-tw'], 'ar':['arabic','ar-sa','ar-eg'], 'ru':['russian','ru-ru']}",
        "needles = aliases.get(lang, [lang])",
        "selected = None",
        "for voice in voices:",
        " name = (str(getattr(voice, 'name', '')) + ' ' + str(getattr(voice, 'id', ''))).lower()",
        " for item in (getattr(voice, 'languages', None) or []):",
        "  name += ' ' + (item.decode('utf-8', errors='ignore').lower() if isinstance(item, bytes) else str(item).lower())",
        " if any(n in name for n in needles): selected = voice; break",
        "if selected is not None: engine.setProperty('voice', selected.id)",
        "else: print('VOICE_FALLBACK: No matching Windows voice is installed for language ' + lang, file=sys.stderr)",
        "engine.save_to_file(text, path)",
        "engine.runAndWait()",
        "if not os.path.exists(path) or os.path.getsize(path) < 100:",
        " raise RuntimeError('Speech engine did not create a usable WAV file')",
    ])
    creation_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)

    while True:
        job = speech_jobs.get()
        if job is None:
            speech_jobs.task_done()
            break

        token, text_to_speak, language_code = job
        wav_path = None
        process = None
        stream = None
        try:
            text_to_speak = str(text_to_speak).strip()
            if not text_to_speak or token != speech_generation:
                continue

            # Windows SAPI renders to a temporary WAV so the application can analyze
            # exactly the audio that it subsequently plays through sounddevice.
            with tempfile.NamedTemporaryFile(prefix="privateai_tts_", suffix=".wav", delete=False) as f:
                wav_path = f.name

            process = subprocess.Popen(
                [sys.executable, "-c", child_code, "-", str(language_code or "en"), wav_path],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True, encoding="utf-8", errors="replace",
                creationflags=creation_flags,
            )
            with speech_process_lock:
                if token == speech_generation:
                    active_speech_process = process
                else:
                    try:
                        process.terminate()
                    except Exception:
                        pass

            try:
                stdout_text, stderr_text = process.communicate(input=text_to_speak, timeout=60)
            except subprocess.TimeoutExpired:
                process.kill()
                process.communicate()
                raise RuntimeError("Windows speech synthesis timed out.")
            with speech_process_lock:
                if active_speech_process is process:
                    active_speech_process = None

            if token != speech_generation:
                speech_events.put((token, "cancelled", ""))
                continue
            if process.returncode != 0:
                details = (stderr_text or stdout_text or "TTS synthesis failed").strip()
                speech_events.put((token, "error", "Windows speech synthesis failed: " + details[-600:]))
                continue
            if stderr_text and "VOICE_FALLBACK:" in stderr_text:
                fallback_detail = stderr_text.split("VOICE_FALLBACK:", 1)[1].strip()
                speech_events.put((token, "fallback", fallback_detail))

            # Read standard PCM from the temporary WAV.
            with wave.open(wav_path, "rb") as wf:
                channels = wf.getnchannels()
                sample_rate = wf.getframerate()
                sample_width = wf.getsampwidth()
                frame_count = wf.getnframes()
                compression = wf.getcomptype()
                raw = wf.readframes(frame_count)

            if compression != "NONE":
                raise RuntimeError(f"Unsupported speech WAV compression: {compression}")
            if sample_width == 2:
                audio = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
            elif sample_width == 1:
                audio = (np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
            elif sample_width == 4:
                audio = np.frombuffer(raw, dtype="<i4").astype(np.float32) / 2147483648.0
            else:
                raise RuntimeError(f"Unsupported speech WAV sample width: {sample_width * 8}-bit")

            if channels < 1 or sample_rate < 1 or audio.size == 0:
                raise RuntimeError("Speech WAV contains no playable audio")
            if audio.size % channels:
                audio = audio[:audio.size - (audio.size % channels)]
            audio = audio.reshape((-1, channels))

            if token != speech_generation:
                speech_events.put((token, "cancelled", ""))
                continue

            # 40 ms blocks provide responsive interruption and a mouth envelope sampled
            # from the same playback audio, rather than a free-running animation timer.
            block_frames = max(256, int(sample_rate * 0.04))
            set_speech_level(0.0)
            stream = sd.OutputStream(samplerate=sample_rate, channels=channels, dtype="float32")
            with speech_process_lock:
                if token != speech_generation:
                    should_start = False
                else:
                    active_audio_stream = stream
                    should_start = True
            if not should_start:
                stream.close()
                stream = None
                speech_events.put((token, "cancelled", ""))
                continue

            stream.start()
            global current_tts_text, last_tts_text, last_tts_started_at, last_tts_finished_at
            current_tts_text = text_to_speak
            last_tts_text = text_to_speak
            last_tts_started_at = time.monotonic()
            last_tts_finished_at = 0.0
            active_speech_event.set()
            speech_events.put((token, "started", ""))
            cancelled = False
            for start_frame in range(0, len(audio), block_frames):
                if token != speech_generation or app_shutdown.is_set():
                    cancelled = True
                    break
                block = audio[start_frame:start_frame + block_frames]
                if len(block) == 0:
                    continue
                # RMS amplitude gives a low-latency envelope from the actual audio.
                rms = float(np.sqrt(np.mean(np.square(block))))
                target_level = max(0.0, min(1.0, rms * 6.0))
                # Smooth slightly so the face does not chatter on every audio block.
                previous_level = float(speech_level or 0.0)
                set_speech_level(previous_level * 0.35 + target_level * 0.65)
                stream.write(block)

            if cancelled or token != speech_generation:
                try:
                    stream.abort()
                except Exception:
                    pass
                speech_events.put((token, "cancelled", ""))
            else:
                stream.stop()
                set_speech_level(0.0)
                speech_events.put((token, "finished", ""))

        except Exception as error:
            if token == speech_generation:
                speech_events.put((token, "error", f"Audio-synced speech failed: {error}"))
            if stream is not None:
                try:
                    stream.abort()
                except Exception:
                    pass
        finally:
            set_speech_level(0.0)
            active_speech_event.clear()
            if current_tts_text:
                current_tts_text = ""
                last_tts_finished_at = time.monotonic()
            if stream is not None:
                try:
                    stream.close()
                except Exception:
                    pass
            with speech_process_lock:
                if active_audio_stream is stream:
                    active_audio_stream = None
                if active_speech_process is process:
                    active_speech_process = None
            if process is not None and process.poll() is None and token != speech_generation:
                try:
                    process.terminate()
                except Exception:
                    pass
            if wav_path:
                try:
                    os.remove(wav_path)
                except OSError:
                    pass
            speech_jobs.task_done()


def poll_speech_events():
    """Apply speech state changes on Tkinter's UI thread; ignore cancelled utterances."""
    global speech_busy
    try:
        while True:
            token, kind, detail = speech_events.get_nowait()
            if token != speech_generation:
                continue
            if kind == "started":
                speech_busy = True
                chat_hint.configure(text="PrivateAI is speaking • type a new question to interrupt", fg=GREEN)
                if not privacy_mode:
                    apply_expression("Speaking")
            elif kind == "finished":
                speech_busy = False
                if live_voice_active.is_set():
                    chat_hint.configure(text="Live Conversation active • speak at any time to interrupt", fg=GREEN)
                    if not privacy_mode:
                        apply_expression("Listening")
                else:
                    chat_hint.configure(text="Response spoken • ready for your next message", fg=GREEN)
                    if not privacy_mode:
                        apply_expression("Idle")
            elif kind == "fallback":
                chat_hint.configure(text="No installed voice matches this language; using default Windows voice", fg=YELLOW)
                append_chat("system", detail + ". Install a matching Windows speech voice for better pronunciation.")
            elif kind == "cancelled":
                speech_busy = False
            elif kind == "error":
                speech_busy = False
                chat_hint.configure(text="Voice error: " + detail[:100], fg=RED)
                append_chat("system", "Voice output error: " + detail)
                if not privacy_mode:
                    apply_expression("Idle")
    except queue.Empty:
        pass
    if root.winfo_exists():
        root.after(100, poll_speech_events)

def _microphone_callback(indata, frames, time_info, status_info):
    """PortAudio callback: copy input frames into memory, never touch Tk from here."""
    if not mic_recording or np is None:
        return
    try:
        with mic_lock:
            if not mic_recording:
                return
            total_frames = sum(chunk.shape[0] for chunk in mic_chunks)
            remaining = max(0, mic_sample_rate * mic_max_seconds - total_frames)
            if remaining <= 0:
                return
            mic_chunks.append(indata[:remaining].copy())
    except Exception:
        # Keep the audio callback resilient; UI will show no/short audio if capture failed.
        pass


def toggle_microphone():
    """Start recording or stop it and run local transcription."""
    if mic_recording:
        stop_microphone_recording()
    else:
        start_microphone_recording()


def start_microphone_recording():
    """Start push-to-talk capture; beginning to listen stops the current spoken reply."""
    global mic_stream, mic_recording, request_sequence, active_request_id, ai_busy

    if live_voice_active.is_set():
        messagebox.showinfo("Live Conversation is active", "Stop Live Conversation before using Push to Talk.")
        return
    if privacy_mode:
        messagebox.showinfo("Privacy mode", "Turn off Privacy mode before enabling the microphone.")
        return
    if sd is None or np is None:
        messagebox.showerror(
            "Microphone package missing",
            "Install microphone packages in the VS Code terminal:\n\n"
            r".\.venv\Scripts\python.exe -m pip install sounddevice numpy faster-whisper"
        )
        return
    if WhisperModel is None:
        messagebox.showerror(
            "Speech recognition package missing",
            "Install local speech recognition in the VS Code terminal:\n\n"
            r".\.venv\Scripts\python.exe -m pip install faster-whisper"
        )
        return
    if mic_recording:
        return

    # Treat entering voice mode as an interruption: stop speech and stale any old response.
    cancel_current_speech()
    request_sequence += 1
    active_request_id = request_sequence
    ai_busy = False

    with mic_lock:
        mic_chunks.clear()

    try:
        mic_stream = sd.InputStream(
            samplerate=mic_sample_rate,
            channels=1,
            dtype="float32",
            callback=_microphone_callback,
        )
        mic_stream.start()
        mic_recording = True
        captured_stream = mic_stream
        root.after(mic_max_seconds * 1000, lambda: stop_microphone_recording()
                   if mic_recording and mic_stream is captured_stream else None)
        mic_button.configure(text="⏹ Stop & Transcribe", bg="#74313C", fg=WHITE)
        mic_note.configure(text="Listening… speak naturally, then press Stop & Transcribe")
        chat_hint.configure(text="Microphone active • audio stays on this computer", fg=GREEN)
        status.configure(text="LISTENING", fg=GREEN)
        apply_expression("Listening")
    except Exception as error:
        mic_recording = False
        if mic_stream is not None:
            try:
                mic_stream.close()
            except Exception:
                pass
            mic_stream = None
        mic_button.configure(text="🎙 Push to Talk", bg="#173B3B", fg=GREEN)
        mic_note.configure(text="Microphone could not start")
        update_camera_status("Microphone error: " + str(error), RED)
        chat_hint.configure(text="Microphone could not start • check Windows microphone permissions", fg=RED)


def stop_microphone_recording():
    """Stop capture and transcribe the captured in-memory audio in a worker thread."""
    global mic_stream, mic_recording

    if not mic_recording and mic_stream is None:
        return

    mic_recording = False
    stream = mic_stream
    mic_stream = None
    if stream is not None:
        try:
            stream.stop()
        except Exception:
            pass
        try:
            stream.close()
        except Exception:
            pass

    with mic_lock:
        chunks = list(mic_chunks)
        mic_chunks.clear()

    mic_button.configure(state="disabled", text="Transcribing…", bg="#40405C", fg=WHITE)
    mic_note.configure(text="Transcribing locally… using cached speech model")
    chat_hint.configure(text="Recognising speech locally…", fg=YELLOW)

    if not chunks:
        mic_button.configure(state="normal", text="🎙 Push to Talk", bg="#173B3B", fg=GREEN)
        mic_note.configure(text="No audio captured. Check the selected microphone.")
        chat_hint.configure(text="No audio captured • check microphone permissions and input device", fg=RED)
        if not privacy_mode:
            apply_expression("Idle")
        return

    audio = np.concatenate(chunks, axis=0).reshape(-1).astype(np.float32, copy=False)
    # Avoid running transcription on a near-empty recording.
    if audio.size < int(mic_sample_rate * 0.35):
        mic_button.configure(state="normal", text="🎙 Push to Talk", bg="#173B3B", fg=GREEN)
        mic_note.configure(text="Recording was too short")
        chat_hint.configure(text="Recording too short • try speaking for longer", fg=YELLOW)
        if not privacy_mode:
            apply_expression("Idle")
        return

    threading.Thread(
        target=transcribe_local_audio,
        args=(audio, selected_language_code(), audio_epoch),
        daemon=True,
        name="PrivateAI-Local-STT",
    ).start()


def transcribe_local_audio(audio, language_code, epoch):
    """Load Whisper once and transcribe locally; the recording is never written to disk."""
    global whisper_model
    if epoch != audio_epoch or privacy_mode:
        return
    try:
        if WhisperModel is None:
            raise RuntimeError("faster-whisper is not installed.")

        with whisper_model_lock:
            if whisper_model is None:
                mic_events.put((epoch, "status", "Loading local speech model (base, CPU/int8)…"))
                # CPU/int8 is chosen for first-run compatibility; GPU acceleration can be tested later.
                whisper_model = WhisperModel("base", device="cpu", compute_type="int8", local_files_only=True)

        mic_events.put((epoch, "status", "Transcribing your speech on this computer…"))
        if language_code is None:
            language_code = selected_language_code()
        # Keep a single inference at a time because one Whisper model instance is shared.
        with transcription_run_lock:
            segments, info = whisper_model.transcribe(
                audio,
                language=language_code,
                beam_size=1,
                vad_filter=True,
                condition_on_previous_text=False,
            )
            transcript = " ".join(segment.text.strip() for segment in segments).strip()
        mic_events.put((epoch, "transcript", transcript, getattr(info, "language", None)))
    except Exception as error:
        mic_events.put((epoch, "error", "Check the local model cache. Run prepare_voice.py first. " + str(error)))


def looks_like_tts_echo(transcript):
    """Return True if a recent transcript looks like our own TTS audio.

    This transcript-level guard prevents obvious speaker feedback from being sent
    back to the model. Headphones are still recommended; this is not real AEC.
    """
    recent = time.monotonic() - last_tts_finished_at <= ECHO_GUARD_SECONDS
    active = active_speech_event.is_set()
    return ((active and is_echo(transcript, current_tts_text)) or
            ((active or recent) and is_echo(transcript, last_tts_text)))


def poll_mic_events():
    """Handle recording/transcription events on Tk's main thread."""
    global last_detected_language, request_sequence, active_request_id, ai_busy
    try:
        while True:
            event = mic_events.get_nowait()
            if privacy_mode or event[0] != audio_epoch:
                continue
            event = event[1:]
            kind = event[0]
            if kind == "live_voice_start":
                # Do NOT interrupt on voice activity alone: the microphone may be
                # hearing the assistant's own speakers. Wait for transcription and
                # compare it with recent TTS before deciding whether this is barge-in.
                if active_speech_event.is_set() or speech_busy:
                    chat_hint.configure(text="Speech detected • checking for speaker echo…", fg=YELLOW)
                else:
                    chat_hint.configure(text="I hear you • keep speaking, then pause briefly", fg=GREEN)
                    status.configure(text="LISTENING", fg=GREEN)
                    if not privacy_mode:
                        apply_expression("Listening")
            elif kind == "status":
                chat_hint.configure(text=event[1], fg=YELLOW)
                mic_note.configure(text=event[1])
            elif kind == "transcript":
                transcript = event[1]
                language = event[2]
                if live_voice_active.is_set() and looks_like_tts_echo(transcript):
                    mic_note.configure(text="Ignored assistant speaker echo • still listening")
                    chat_hint.configure(text="Speaker echo ignored • waiting for your voice", fg=GREEN)
                    # Do not send the assistant's own words back to Qwen.
                    continue
                last_detected_language = language or last_detected_language or "en"
                if not live_voice_active.is_set():
                    mic_button.configure(state="normal", text="🎙 Push to Talk", bg="#173B3B", fg=GREEN)
                if live_voice_active.is_set():
                    mic_note.configure(text=f"Live Conversation • detected language: {last_detected_language}")
                if not transcript:
                    mic_note.configure(text="No words detected. Try again closer to the microphone.")
                    chat_hint.configure(text="No speech recognised • try again", fg=YELLOW)
                    append_chat("system", "I couldn't recognise speech in that recording. Please try again.")
                    if not privacy_mode:
                        apply_expression("Idle")
                    continue
                if not live_voice_active.is_set():
                    mic_note.configure(text="Recognised speech and sent it to PrivateAI")
                else:
                    mic_note.configure(text=f"Live Conversation • detected {last_detected_language}; listening for the next turn")
                if language:
                    chat_hint.configure(text=f"Recognised locally ({language}) • sending to PrivateAI…", fg=GREEN)
                else:
                    chat_hint.configure(text="Recognised locally • sending to PrivateAI…", fg=GREEN)
                chat_input.delete(0, "end")
                chat_input.insert(0, transcript)
                # Reuse the same request path as typed messages, including interruption rules.
                send_message()
            elif kind == "error":
                if not live_voice_active.is_set():
                    mic_button.configure(state="normal", text="🎙 Push to Talk", bg="#173B3B", fg=GREEN)
                detail = event[1]
                mic_note.configure(text="Speech recognition error")
                chat_hint.configure(text="Speech recognition failed • see chat for details", fg=RED)
                append_chat("system", "Local speech recognition error: " + detail)
                if not privacy_mode:
                    apply_expression("Idle")
    except queue.Empty:
        pass
    if root.winfo_exists():
        root.after(120, poll_mic_events)


def live_input_callback(indata, frames, time_info, status_info, live_frame_queue):
    """Tiny PortAudio callback: queue microphone frames; never call Tk or ASR here."""
    if not live_voice_active.is_set() or np is None:
        return
    try:
        frame = indata[:, 0].copy() if indata.ndim > 1 else indata.copy()
        live_frame_queue.put_nowait(frame)
    except queue.Full:
        # Prefer the newest microphone audio over letting latency grow without bound.
        try:
            live_frame_queue.get_nowait()
        except queue.Empty:
            pass
        try:
            live_frame_queue.put_nowait(frame)
        except queue.Full:
            pass
    except Exception:
        pass


def live_audio_worker(epoch, frames_queue):
    """Continuously detect speech, finalize each turn after silence, then queue local ASR."""
    pre_roll = deque(maxlen=10)  # roughly 200 ms at 20 ms frames
    utterance = []
    in_speech = False
    consecutive_voice_frames = 0
    last_voice_time = 0.0
    noise_floor = 0.003
    silence_seconds = 0.78

    def enqueue_utterance(frames):
        if not frames or np is None:
            return
        try:
            audio = np.concatenate(frames).astype(np.float32, copy=False)
            if audio.size >= int(mic_sample_rate * 0.40):
                if epoch != audio_epoch:
                    return
                live_segment_queue.put_nowait((audio, selected_language_code(), epoch))
                mic_events.put((epoch, "status", "Speech captured • transcribing locally…"))
        except queue.Full:
            mic_events.put((epoch, "status", "Speech queue full. Pause and repeat your last sentence."))
        except Exception as exc:
            mic_events.put((epoch, "error", f"Could not prepare microphone audio: {exc}"))

    while live_voice_active.is_set() and epoch == audio_epoch:
        try:
            frame = frames_queue.get(timeout=0.10)
        except queue.Empty:
            if in_speech and time.monotonic() - last_voice_time >= silence_seconds:
                enqueue_utterance(utterance)
                utterance = []
                in_speech = False
                consecutive_voice_frames = 0
                pre_roll.clear()
            continue

        if np is None:
            continue
        rms = float(np.sqrt(np.mean(np.square(frame, dtype=np.float32)) + 1e-12))
        threshold = max(0.010, noise_floor * 3.1)
        now = time.monotonic()

        if not in_speech:
            pre_roll.append(frame)
            if rms < threshold * 0.72:
                noise_floor = (noise_floor * 0.97) + (rms * 0.03)
            if rms > threshold:
                consecutive_voice_frames += 1
            else:
                consecutive_voice_frames = 0

            if consecutive_voice_frames >= 3:
                in_speech = True
                utterance = list(pre_roll)
                last_voice_time = now
                pre_roll.clear()
                mic_events.put((epoch, "live_voice_start",))
        else:
            utterance.append(frame)
            if rms > max(threshold * 0.62, 0.007):
                last_voice_time = now
            if now - last_voice_time >= silence_seconds or len(utterance) >= 1000:
                enqueue_utterance(utterance)
                utterance = []
                in_speech = False
                consecutive_voice_frames = 0
                pre_roll.clear()


def live_transcription_worker():
    """Serialize live utterance transcription so Whisper is not called concurrently."""
    while not app_shutdown.is_set() or not live_segment_queue.empty():
        try:
            audio, forced_language, epoch = live_segment_queue.get(timeout=0.15)
        except queue.Empty:
            continue
        try:
            transcribe_local_audio(audio, forced_language, epoch)
        finally:
            live_segment_queue.task_done()


def toggle_live_voice():
    if live_voice_active.is_set():
        stop_live_voice_mode()
    else:
        start_live_voice_mode()


def start_live_voice_mode():
    """Start always-on local listening with automatic speech/silence turn detection."""
    global live_input_stream, live_audio_thread, live_transcription_thread, live_frame_queue
    if privacy_mode:
        messagebox.showinfo("Privacy mode", "Turn off Privacy mode before enabling the microphone.")
        return
    if sd is None or np is None or WhisperModel is None:
        messagebox.showerror(
            "Voice packages missing",
            "Install the voice packages in the project's .venv:\n\n"
            r".\.venv\Scripts\python.exe -m pip install sounddevice numpy faster-whisper pyttsx3"
        )
        return
    if mic_recording:
        messagebox.showinfo("Push-to-talk active", "Stop the current push-to-talk recording first.")
        return
    if live_voice_active.is_set():
        return

    cancel_current_speech()
    invalidate_audio()
    live_frame_queue = queue.Queue(maxsize=100)
    capture_queue = live_frame_queue

    try:
        live_voice_active.set()
        live_input_stream = sd.InputStream(
            samplerate=mic_sample_rate,
            channels=1,
            dtype="float32",
            blocksize=320,  # 20 ms frames for low-latency voice activity detection
            callback=lambda *args: live_input_callback(*args, capture_queue),
        )
        live_input_stream.start()
        live_audio_thread = threading.Thread(
            target=live_audio_worker, args=(audio_epoch, capture_queue), daemon=True, name="PrivateAI-Live-VAD"
        )
        live_audio_thread.start()
        if live_transcription_thread is None or not live_transcription_thread.is_alive():
            live_transcription_thread = threading.Thread(
                target=live_transcription_worker, daemon=True, name="PrivateAI-Live-ASR"
            )
            live_transcription_thread.start()
        live_voice_button.configure(text="■ Stop Live Conversation", bg="#74313C", fg=WHITE)
        mic_button.configure(state="disabled")
        mic_note.configure(text="Live mode is always listening. Pause briefly after each sentence; headphones are recommended to prevent speaker echo.")
        chat_hint.configure(text="Live Conversation active • speak naturally; pause briefly to send", fg=GREEN)
        status.configure(text="LISTENING", fg=GREEN)
        apply_expression("Listening")
    except Exception as error:
        live_voice_active.clear()
        if live_input_stream is not None:
            try:
                live_input_stream.stop()
                live_input_stream.close()
            except Exception:
                pass
            live_input_stream = None
        live_voice_button.configure(text="▶ Start Live Conversation", bg="#244064", fg=WHITE)
        mic_button.configure(state="normal")
        mic_note.configure(text="Live microphone could not start")
        chat_hint.configure(text=f"Microphone error: {error}", fg=RED)


def stop_live_voice_mode():
    """Stop continuous microphone input while leaving AI chat and TTS available."""
    global live_input_stream
    live_voice_active.clear()
    invalidate_audio()
    stream = live_input_stream
    live_input_stream = None
    if stream is not None:
        try:
            stream.stop()
        except Exception:
            pass
        try:
            stream.close()
        except Exception:
            pass
    live_voice_button.configure(text="▶ Start Live Conversation", bg="#244064", fg=WHITE)
    mic_button.configure(state="normal")
    mic_note.configure(text="Live Conversation stopped. Push-to-talk is still available.")
    chat_hint.configure(text="Live microphone off • use text or Push to Talk", fg=MUTED)
    if not privacy_mode and not speech_busy:
        apply_expression("Idle")


def update_camera_status(text, color=MUTED):
    camera_status.config(text=text, fg=color)

def start_camera():
    global camera, camera_enabled, face_cascade, face_target_x, face_target_y
    if privacy_mode:
        messagebox.showinfo("Privacy mode", "Select Unlock before enabling the camera.")
        return
    if cv2 is None or Image is None or ImageTk is None:
        messagebox.showerror("Camera packages missing",
                             "Install packages in the project's .venv:\n\n"
                             r".\.venv\Scripts\python.exe -m pip install opencv-python pillow")
        return
    if camera_enabled:
        return
    try:
        camera = cv2.VideoCapture(0)
        if not camera.isOpened():
            camera.release()
            camera = None
            update_camera_status("Could not open camera. Check Windows camera permissions.", RED)
            return
        cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        face_cascade = cv2.CascadeClassifier(cascade_path)
        if face_cascade.empty():
            raise RuntimeError("OpenCV face-detection data could not be loaded.")
        camera_enabled = True
        update_camera_status("Camera on — face position processed locally.", GREEN)
        camera_loop()
    except Exception as exc:
        stop_camera(silent=True)
        update_camera_status(f"Camera error: {exc}", RED)

def stop_camera(silent=False):
    global camera, camera_enabled, camera_after_id, face_target_x, face_target_y, camera_preview_photo
    camera_enabled = False
    if camera_after_id is not None:
        try:
            root.after_cancel(camera_after_id)
        except Exception:
            pass
        camera_after_id = None
    if camera is not None:
        try:
            camera.release()
        except Exception:
            pass
        camera = None
    face_target_x = 0.0
    face_target_y = 0.0
    camera_preview_photo = None
    preview.configure(image="", text="Camera preview is off", width=32, height=5)
    update_camera_status("Camera off", MUTED)
    if not silent:
        apply_expression("Idle")

def camera_loop():
    global camera_after_id, camera_preview_photo, face_target_x, face_target_y
    if not camera_enabled or camera is None or privacy_mode:
        return
    ok, frame = camera.read()
    if ok:
        frame = cv2.flip(frame, 1)
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        faces = face_cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(60, 60))
        h, w = gray.shape
        if len(faces):
            x, y, fw, fh = max(faces, key=lambda r: r[2] * r[3])
            cx, cy = x + fw / 2, y + fh / 2
            face_target_x = max(-16, min(16, (cx - w / 2) / (w / 2) * 16))
            face_target_y = max(-12, min(12, (cy - h / 2) / (h / 2) * 12))
            cv2.rectangle(frame, (x, y), (x + fw, y + fh), (69, 216, 255), 2)
            if current_expression == "Idle":
                status.config(text="FACE DETECTED", fg=GREEN)
        else:
            face_target_x *= 0.92
            face_target_y *= 0.92
            if current_expression == "Idle":
                status.config(text="IDLE", fg=BLUE)
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        image = Image.fromarray(rgb)
        image.thumbnail((280, 170))
        camera_preview_photo = ImageTk.PhotoImage(image)
        preview.configure(image=camera_preview_photo, text="", width=image.width, height=image.height)
    else:
        update_camera_status("Camera frame unavailable.", RED)
    camera_after_id = root.after(35, camera_loop)

def on_close():
    global mic_recording, mic_stream, live_input_stream
    app_shutdown.set()
    invalidate_audio()
    live_voice_active.clear()
    mic_recording = False
    if live_input_stream is not None:
        try:
            live_input_stream.stop()
        except Exception:
            pass
        try:
            live_input_stream.close()
        except Exception:
            pass
        live_input_stream = None
    if mic_stream is not None:
        try:
            mic_stream.stop()
        except Exception:
            pass
        try:
            mic_stream.close()
        except Exception:
            pass
        mic_stream = None
    stop_camera(silent=True)
    cancel_current_speech()
    speech_jobs.put(None)
    if animation_after_id is not None:
        try:
            root.after_cancel(animation_after_id)
        except Exception:
            pass
    root.destroy()

# Expression buttons: labels use emoji-like text, but important states are drawn directly.
expr_frame = tk.Frame(root, bg=BG)
expr_frame.pack(before=main, side="bottom", fill="x", padx=18, pady=(4, 8))
button_items = [
    ("Idle", "Idle"),
    ("Happy 😊", "Happy 😊"),
    ("Sad 😔", "Sad 😔"),
    ("Angry 😤💢", "Angry 😤💢"),
    ("Confused 😵‍💫", "Confused 😵‍💫"),
    ("Thinking 🤔", "Thinking 🤔"),
    ("Sleeping 😴", "Sleeping 😴"),
    ("Listening", "Listening"),
    ("Speaking", "Speaking"),
    ("Surprised 😮", "Surprised 😮"),
    ("Privacy 🔒", "Privacy 🔒"),
]
for index, (label, expression_name) in enumerate(button_items):
    tk.Button(expr_frame, text=label, command=lambda n=expression_name: apply_expression(n),
              font=("Segoe UI", 10), bg=PANEL, fg=WHITE,
              activebackground=BLUE, activeforeground=BG, relief="flat",
              padx=10, pady=8, cursor="hand2").grid(
                  row=index // 6, column=index % 6, padx=4, pady=4, sticky="ew")
for col in range(6):
    expr_frame.grid_columnconfigure(col, weight=1)

tk.Button(camera_buttons, text="Enable camera", command=start_camera,
          font=("Segoe UI", 9, "bold"), bg="#173B3B", fg=GREEN,
          activebackground=GREEN, activeforeground=BG, relief="flat",
          padx=8, pady=7).pack(side="left", padx=(0, 6))
tk.Button(camera_buttons, text="Turn camera off", command=stop_camera,
          font=("Segoe UI", 9), bg="#392033", fg="#FFB4C2",
          activebackground=RED, activeforeground=BG, relief="flat",
          padx=8, pady=7).pack(side="left")

apply_expression("Idle")
append_chat("system", "Demo mode • type anything for a scripted reply." if demo else
            "Ready. Start LM Studio on port 1234. Optional devices are off. Esc locks and clears your chat.")
speech_toggle.configure(command=lambda: None if speech_enabled.get() else cancel_current_speech())
draw_frame()
voice_available = pyttsx3 is not None and sd is not None and sys.platform == "win32"
if voice_available:
    threading.Thread(target=speech_worker, daemon=True, name="PrivateAI-Speech").start()
else:
    speech_toggle.configure(state="disabled")
if WhisperModel is not None:
    live_transcription_thread = threading.Thread(
        target=live_transcription_worker, daemon=True, name="PrivateAI-Live-ASR"
    )
    live_transcription_thread.start()
root.after(100, poll_ai_events)
root.after(100, poll_speech_events)
root.after(120, poll_mic_events)
root.protocol("WM_DELETE_WINDOW", on_close)
if __name__ == "__main__":
    root.mainloop()
