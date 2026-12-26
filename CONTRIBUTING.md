# Contributing

Start with a reproducible problem. Include OS, Python version, model identifier, steps, expected result and observed result. Use invented phrases and remove private information. For voice issues, state whether you used a headset and which language you selected. No recordings required.

Run the unit suite and the desktop smoke check described in the README. For changes to microphone, camera or speech, record the applicable manual checks in the pull request. Clearly mark anything you could not test.

Keep Tk work on the UI thread. Tag each recognition result with the audio generation from capture time. Never restore context from an interrupted request. Keep optional downloads explicit. Proposed regression tests for late speech, mixed Kannada/English interruptions and missing Windows voices are especially welcome.
