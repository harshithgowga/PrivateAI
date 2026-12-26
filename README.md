# PrivateAI

A Windows desktop companion for local language models. Talk to an animated face, interrupt a spoken reply, or press **Esc** to end the session. Text chat works with standard Python and a local LM Studio server. Voice and face tracking are optional.

**Preview 0.10.2** · Windows first · Python 3.12 recommended · No cloud API key required

[Download the 15-second character preview](https://github.com/harshithgowga/PrivateAI/raw/refs/heads/main/docs/preview.mp4) · [Read the QA report](docs/feedback.md)

The silent preview renders the character from the app’s drawing commands with scripted poses and simulated speech levels. It is not a Windows screen recording.

[Download the current Windows source ZIP](https://github.com/harshithgowga/PrivateAI/archive/refs/heads/main.zip)

**Help test the preview.** No coding experience needed. Try the steps below, then [report what happened](https://github.com/harshithgowga/PrivateAI/issues/new?template=test-report.yml). Include Windows and Python versions, expected behaviour and actual results. Please leave out personal conversations, recordings and credentials.

## Try it in a minute

Extract the ZIP first. Use the Windows Python installer with Tcl/Tk and the Python launcher. Open **Demo.cmd** or run `py -3 studio.py --demo`. No model is needed for the scripted text demo.

1. Try **Happy**, **Confused** and **Sleeping**. These buttons preview the character poses.
2. Type a message and press Enter. The demo uses a fixed response.
3. Press **Esc**. The transcript should disappear, the character should be covered by a lock and Send should be disabled.
4. Click **Unlock**. The previous conversation stays cleared. Devices stay off.

## Use a real model

Load a chat model in [LM Studio](https://lmstudio.ai/), then start the developer server locally on port 1234. Keep network sharing off. The client targets the OpenAI-compatible chat completions endpoint and expects a trusted server without authentication. It does not follow redirects or use system HTTP proxies.

Open **Start.cmd**. The default model identifier is `qwen3.5-4b`. If your identifier differs, open PowerShell in this folder and run the following, substituting the identifier shown by LM Studio.

```powershell
$env:PRIVATEAI_MODEL = "qwen3.5-4b"
py -3 companion.py
.\Start.cmd
```

The check sends one fixed test message to your local server. A connection error usually means the server is stopped. For an HTTP error check the identifier, server authentication and chat template. If reasoning consumes the output budget, disable thinking in your model settings. No models are included.

## Voice and camera

Use **SetupVoice.cmd** once with Python 3.12 x64 installed. It creates a local virtual environment and downloads optional packages and the multilingual Whisper base model. A newer system Python can coexist with 3.12. Start the app with **Start.cmd** afterwards.

- **Push to Talk** records until you stop or 60 seconds elapse. Transcribed words are submitted automatically.
- **Live Conversation** listens continuously until stopped. Use headphones. A transcript filter reduces speaker feedback but cannot cancel room audio. Interruptions take effect after transcription.
- **Speak AI replies aloud** uses installed Windows SAPI voices. The mouth follows playback amplitude. Voice availability and recognition quality vary by language.
- **Enable camera** uses the largest detected face to steer the eyes. It does not verify identity. Scroll the right panel for camera controls on smaller displays.

## What stays on your computer?

The app sends the current question and up to four completed exchanges to 127.0.0.1. It keeps the visible chat in memory until lock or exit. It does not write chat history, microphone recordings or video to a database. Playback briefly uses a temporary WAV. The server, installed packages and operating system have their own data practices. See [privacy boundaries](SECURITY.md).

## For developers

`companion.py` is reusable without Tk, a GPU or voice packages.

```python
from companion import reply, is_echo

answer, context = reply("What is a queue?")
followup, context = reply("Give a Python example.", context)
print(is_echo("a Python example", followup))
```

Use `python -m unittest discover -s tests -v` for device-free tests. Run `python smoke.py` on a desktop for a Tk demo check. See [contributing](CONTRIBUTING.md) and the [manual test plan](docs/checks.md). The current preview needs Windows hardware verification.

## Licence

[MIT](LICENSE). Dependencies, voices and model weights have separate terms.
