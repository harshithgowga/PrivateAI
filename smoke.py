"""Desktop smoke test. Requires a real Tk display, no device access."""
import sys
import time

sys.argv.append("--demo")
import studio as ui

errors = []
ui.root.report_callback_exception = lambda kind, error, trace: errors.append(error)
try:
    ui.root.update()
    for name in ui.EXPR:
        if not name.startswith("Privacy"):
            ui.apply_expression(name)
            ui.root.update()
    ui.chat_input.insert(0, "hello")
    ui.send_button.invoke()
    deadline = time.monotonic() + 4
    while ui.ai_busy and time.monotonic() < deadline:
        ui.root.update()
        time.sleep(.01)
    assert "Scripted demo" in ui.chat_text.get("1.0", "end")
    ui.lock_button.invoke()
    ui.root.update()
    assert not ui.chat_text.get("1.0", "end").strip()
    assert ui.chat_input.cget("state") == "disabled"
    ui.lock_button.invoke()
    assert ui.chat_input.cget("state") == "normal"
    assert not errors, errors
    print("Demo, expressions, lock and unlock passed.")
finally:
    ui.on_close()
