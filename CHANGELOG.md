# 0.10.0 preview

Changes from the v9 Echo Guard prototype

- Esc clears local conversation state and invalidates pending speech and model results.
- New reusable client uses the loopback chat completions API. Recent turns replace server-side response IDs.
- Explicit speech model setup, bounded live segments and a recording cutoff.
- Speech synthesis receives text over stdin. Spoken output starts disabled.
- Scripted demo, Windows launchers, test fixtures and desktop smoke check.
