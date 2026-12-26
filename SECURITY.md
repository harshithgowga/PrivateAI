# Privacy boundaries

**Esc clears the local UI and conversation context.** It disables input, requests cancellation of playback, releases camera and microphone streams and invalidates old request IDs and audio generations. It is a session reset, not password protection. Anyone at the keyboard can unlock a fresh session.

A request already delivered to LM Studio may keep running. Clearing the screen does not erase server logs, memory, OS swap, clipboard contents or audio from an interrupted temporary-file cleanup. The app cannot verify what process owns port 1234. Use a trusted local model server, review logging and disable network sharing. Never send secrets.

Microphone frames are processed in memory. Whisper loads cached weights only. Setup requires internet for dependencies and weights. Spoken replies pass to a Windows child process via standard input and render to a temporary WAV. Clean up leftover privateai_tts_*.wav files in your temp folder after a crash once the app is closed.

Use GitHub private vulnerability reporting if the repository has it enabled. Otherwise request a private contact route without posting sensitive details. Do not attach personal transcripts, recordings, credentials or identifying screenshots.
