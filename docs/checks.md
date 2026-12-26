# Preview acceptance checks

Use invented examples and note pass, fail or untested for each row.

| Setup | Action | Expected result |
| --- | --- | --- |
| Fresh Python with Tk | Open Demo.cmd, send text, press Esc, unlock | Scripted reply, blank chat, fresh input |
| Server stopped | Submit a question | Helpful error and responsive controls |
| LM Studio running | Say a made-up code word, then ask for it | Follow-up includes prior context |
| Slow model | Lock during generation, unlock immediately | Late answer never appears or plays |
| Push to Talk | Lock while recognition runs | No late submission after unlocking |
| Speakers | Enable speech, ask three questions in sequence | Each answer plays once |
| Headphones | Interrupt a long spoken answer with a distinct question | Old playback stops after transcription |
| Camera | Enable tracking then press Esc | Preview clears, camera released, lock remains |
| Kannada or Hindi | Choose language, try a short phrase | Inspect actual transcript and voice fallback |
| Local cache ready | Disconnect internet, keep LM Studio running | Text and cached recognition still work |

Current automated coverage includes a local HTTP fixture and mocked Tk and device tests. Neither substitutes for the checks above.
