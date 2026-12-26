# 0.10.2 preview

- Preserve numeric voice corrections such as “15 minutes” after “50 minutes”. Exact repeats are still filtered. Some noisy numeric echoes may get through.
- Add six synthetic regression examples, including Hindi and Kannada digits.
- Add a direct ZIP link and a structured Windows feedback form.

# 0.10.1 preview

- Preserve unsent drafts during voice input and report dropped turns accurately.
- Isolate queued model responses across lock boundaries.
- Reduce false echo matches for spoken corrections.
- Add four regression tests. See [QA notes](docs/feedback.md).

# 0.10.0 preview

Changes from the v9 Echo Guard prototype

- Esc clears local conversation state and invalidates pending speech and model results.
- New reusable client uses the loopback chat completions API. Recent turns replace server-side response IDs.
- Explicit speech model setup, bounded live segments and a recording cutoff.
- Speech synthesis receives text over stdin. Spoken output starts disabled.
- Scripted demo, Windows launchers, test fixtures and desktop smoke check.
