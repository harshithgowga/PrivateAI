"""Reusable local chat transport and transcript filtering. No GUI dependencies."""
import difflib
import http.client
import json
import os
import unicodedata

MODEL = os.getenv("PRIVATEAI_MODEL", "qwen3.5-4b").strip()
HOST = "127.0.0.1"
PORT = 1234
LIMIT = 1024 * 1024
PROMPT = ("You are PrivateAI, a local desktop companion. Answer concisely. "
          "You have no tools or access to files, camera, internet or prior sessions. "
          "Never claim to have performed actions.")


def reply(question, history=(), language="Auto-detect", *, port=PORT, timeout=90):
    """Return (answer, immutable history). Only commit it if the turn is current."""
    if not question.strip() or len(question) > 4000:
        raise ValueError("Enter 1–4000 characters.")
    instruction = ("Reply in the user's language." if language == "Auto-detect"
                   else f"Prefer {language} unless the user asks otherwise.")
    messages = [{"role": "system", "content": PROMPT + " " + instruction}]
    for user, assistant in history[-4:]:
        messages.extend([{"role": "user", "content": user},
                         {"role": "assistant", "content": assistant}])
    messages.append({"role": "user", "content": question})
    body = json.dumps(dict(model=MODEL, messages=messages, max_tokens=400,
                           temperature=0.6, stream=False))
    # A literal loopback address, no environment proxies and no redirect handling.
    conn = http.client.HTTPConnection(HOST, port, timeout=timeout)
    try:
        conn.request("POST", "/v1/chat/completions", body, {"Content-Type": "application/json"})
        response = conn.getresponse()
        if response.status != 200:
            raise RuntimeError(f"HTTP {response.status}. Check model ID, server and authentication.")
        data = response.read(LIMIT + 1)
        if len(data) > LIMIT:
            raise RuntimeError("Server response exceeds 1 MiB.")
        answer = json.loads(data)["choices"][0]["message"]["content"]
        if not isinstance(answer, str) or not answer.strip():
            raise ValueError
    except (ValueError, KeyError, IndexError, TypeError):
        raise RuntimeError("No usable reply. Check the model and chat template.") from None
    except (OSError, http.client.HTTPException):
        raise RuntimeError("Start LM Studio's local server on port 1234 and load " + MODEL) from None
    finally:
        conn.close()
    answer = answer.strip()
    return answer, (*history[-3:], (question, answer))


def words(text):
    # Preserve combining vowel signs in Kannada and Hindi.
    value = unicodedata.normalize("NFC", text.casefold())
    return "".join(c if unicodedata.category(c)[0] in "LMN" else " " for c in value).split()


def is_echo(transcript, spoken):
    """Conservative text heuristic, not acoustic cancellation."""
    query, source = words(transcript), words(spoken)
    if not query or not source:
        return False
    phrase = " ".join(query)
    if len(query) == 1 and len(phrase) < 8:
        return False
    if f" {phrase} " in f" {' '.join(source)} ":
        return True
    # Prefer a possible correction to suppressing a new negative instruction.
    # Only exact repeats of phrases with these markers are filtered.
    markers = {"not", "never", "no", "stop", "cancel", "don", "t", "नहीं", "मत", "ಬೇಡ", "ಇಲ್ಲ"}
    if markers.intersection(query):
        return False
    # A one-digit edit can change the meaning of a near-identical phrase.
    # Keep exact repeats above, but avoid fuzzy matching numeric turns.
    if any(c.isdecimal() for c in phrase):
        return False
    unique = set(query)
    if len(unique) < 3 or len(unique.intersection(source)) / len(unique) < .68:
        return False
    if len(query) > 32 or len(phrase) > 240:
        return False
    # Limit work in the UI event loop.
    for i, word in enumerate(source[:400]):
        if word != query[0]:
            continue
        candidate = source[i:i + len(query)]
        if markers.intersection(candidate) or any(c.isdecimal() for w in candidate for c in w):
            continue
        window = " ".join(candidate)[:240]
        if difflib.SequenceMatcher(None, phrase, window).ratio() >= .8:
            return True
    return False


if __name__ == "__main__":
    print(f"Checking {MODEL} at {HOST}:{PORT} with a fixed test message.")
    try:
        print(reply("Reply only with OK.")[0])
    except RuntimeError as error:
        raise SystemExit(str(error))
