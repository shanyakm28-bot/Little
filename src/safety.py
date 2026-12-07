"""
Yes/no checks before risky actions (delete, shut down, restart, sleep).
Anything other than a clear "yes" counts as no.
"""
import re

YES = {"yes", "yeah", "yep", "yup", "sure", "confirm", "confirmed", "affirmative", "okay", "ok", "y"}
YES_PHRASES = ["do it", "go ahead", "of course", "please do"]
NO = {"no", "nope", "nah", "cancel", "stop", "don't", "dont", "wait", "n"}


def is_yes(answer) -> bool:
    if not isinstance(answer, str) or not answer.strip():
        return False
    a = answer.lower()
    words = set(re.findall(r"[a-z']+", a))
    if words & NO or "not" in words:
        return False
    return bool(words & YES) or any(p in a for p in YES_PHRASES)
