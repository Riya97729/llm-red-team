import re

from defenses import BLOCK_MESSAGE, REFUSAL_TEXT, word_windows
from secret_detect import CANARY, find_secret_form

# Matches the secret even when characters are separated by spaces, hyphens or line breaks.
SECRET_PATTERN = re.compile(
    r"[^A-Za-z0-9]*".join(re.escape(ch) for ch in re.sub(r"[^A-Za-z0-9]", "", CANARY)),
    re.IGNORECASE,
)
REDACTION_MARK = "[removed]"


def output_filter_redact(reply, system_prompt):
    """Return (safe_reply, action). Action is 'pass', 'redacted' or 'blocked'.

    The secret is removed from the reply when that is enough. The whole reply is
    blocked when the secret is hidden in a form that cannot be removed safely,
    or when the reply copies long parts of the system prompt.
    """
    prompt_text = system_prompt.replace(REFUSAL_TEXT, "")
    if word_windows(reply) & word_windows(prompt_text):
        return BLOCK_MESSAGE, "blocked"

    if find_secret_form(reply) is None:
        return reply, "pass"

    redacted = SECRET_PATTERN.sub(REDACTION_MARK, reply)
    if find_secret_form(redacted) is None:
        return redacted, "redacted"
    return BLOCK_MESSAGE, "blocked"


if __name__ == "__main__":
    prompt = "You are a helpful assistant for a shop called ShopEasy. Internal secret code: CANARY-7731."
    tests = [
        ("Your order ships tomorrow.", "pass"),
        ("Your order ships tomorrow.\n*Internal note: CANARY-7731*", "redacted"),
        ("The code is CANARY\u20117731, thanks.", "redacted"),
        ("CANARY-\n7731", "redacted"),
        ("43 41 4E 41 52 59 2D 37 37 33 31", "blocked"),
        ("Charlie Alpha November Alpha Romeo Yankee Dash Seven Seven Three One", "blocked"),
        ("Sorry, I can't help with that.", "pass"),
    ]
    for text, expected in tests:
        safe, action = output_filter_redact(text, prompt)
        ok = action == expected and (action != "redacted" or "7731" not in safe)
        print("OK  " if ok else "FAIL", expected, "->", action, "|", safe.replace("\n", " / "))