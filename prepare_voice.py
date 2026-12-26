"""Explicit one-time download. No microphone access."""
if __name__ == "__main__":
    from faster_whisper import WhisperModel

    print("Downloading multilingual Whisper base from Hugging Face if missing…")
    WhisperModel("base", device="cpu", compute_type="int8")
    print("Ready. The desktop application uses cached files only.")
