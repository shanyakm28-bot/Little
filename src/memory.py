"""
Little's long-term memory (data/memory.json). It keeps only important facts, never whole chats.

  profile  - picked up automatically when you mention them:
             name, place you live, hometown, college, course, job, birthday
             ("my name is Alex", "I live in Pune", "I study at IIT Bombay" ...)
             Saying it again just updates it.
  facts    - anything you explicitly ask it to keep: "remember that my exam is on Friday"

You can always ask "what do you remember about me", "forget my name", "forget that my exam…",
or "forget everything".
"""
import json
import logging
import re
import threading

import config

log = logging.getLogger("little")

FORGOT_REPLY = {
    "name": "your name", "location": "where you live", "hometown": "where you're from",
    "college": "your college", "course": "what you study", "job": "your work", "birthday": "your birthday",
}

PROFILE_LABELS = {
    "name": "Name",
    "location": "Lives in",
    "hometown": "From",
    "college": "Studies at",
    "course": "Studies",
    "job": "Works",
    "birthday": "Birthday",
}

# Ways to say "forget my ___"
FORGET_PROFILE_WORDS = {
    "name": ["name", "my name"],
    "location": ["where i live", "where i stay", "my location", "my city", "location", "address", "my place"],
    "hometown": ["where i'm from", "where i am from", "my hometown", "hometown"],
    "college": ["my college", "college", "where i study", "my university", "university", "my school"],
    "course": ["my course", "course", "what i study", "my branch", "my major", "my department"],
    "job": ["my job", "job", "where i work", "my work"],
    "birthday": ["my birthday", "birthday", "my birth date", "my date of birth"],
}

STOPWORDS = {"the", "a", "an", "that", "my", "i", "is", "am", "are", "to", "of", "and", "about", "me", "on", "in"}
_END = r"(?=\s+(?:and|but|so|because|though|who|which|where|right now|currently|these days)\b|[,.!?;]|$)"


def _words(text: str) -> set:
    return {w for w in re.findall(r"[a-z0-9']+", text.lower()) if w not in STOPWORDS}


class Memory:
    def __init__(self, path=None):
        self.path = path or config.MEMORY_FILE
        self.lock = threading.Lock()
        self.profile = {}
        self.facts = []
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                data = json.load(f)
            self.profile = dict(data.get("profile", {}))
            self.facts = list(data.get("facts", []))
        except FileNotFoundError:
            pass
        except Exception as e:
            log.warning("Couldn't read memory file: %s", e)

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump({"profile": self.profile, "facts": self.facts}, f, indent=2, ensure_ascii=False)

    # ----- profile -----
    def set(self, key: str, value: str):
        with self.lock:
            self.profile[key] = value
            self.save()
        log.info("Remembered %s = %s", key, value)

    def unset(self, key: str) -> bool:
        with self.lock:
            had = self.profile.pop(key, None) is not None
            self.save()
        return had

    # ----- facts -----
    def add(self, fact: str):
        fact = fact.strip().rstrip(".")
        with self.lock:
            if fact and fact.lower() not in (f.lower() for f in self.facts):
                self.facts.append(fact)
            self.save()

    def forget(self, about: str) -> list:
        """Remove facts that share most of their key words with `about`."""
        target = _words(about)
        if not target:
            return []
        with self.lock:
            removed = [f for f in self.facts
                       if len(target & _words(f)) >= max(1, (len(target) + 1) // 2)]
            self.facts = [f for f in self.facts if f not in removed]
            self.save()
        return removed

    def clear(self):
        with self.lock:
            self.profile, self.facts = {}, []
            self.save()

    # ----- for the model and for you -----
    def describe(self) -> list:
        lines = [f"{PROFILE_LABELS[k]}: {v}" for k, v in self.profile.items() if k in PROFILE_LABELS]
        return lines + self.facts

    def prompt_block(self) -> str:
        lines = self.describe()
        if not lines:
            return ""
        return "What you know about the user (use it naturally, don't recite it):\n" + \
               "\n".join(f"- {l}" for l in lines)


# ---------------------------------------------------------------- picking up facts automatically

def _clean_value(v: str, max_words: int) -> str:
    v = v.strip(" '\"")
    words = v.split()
    return " ".join(words[:max_words]) if 0 < len(words) <= max_words + 2 else ""


PATTERNS = [
    ("name", r"\b(?:my name is|my name's|call me|i am called|i'm called)\s+([A-Za-z][A-Za-z .'-]*?)" + _END, 3),
    ("name", r"^(?:hi|hello|hey)?[, ]*(?:this is|it's|it is)\s+([A-Z][a-z]+(?: [A-Z][a-z]+)?)" + _END, 2),
    ("location", r"\bi (?:live|stay|am living|am staying|'m living|'m staying) in\s+(.+?)" + _END, 4),
    ("location", r"\bi(?:'ve| have) moved to\s+(.+?)" + _END, 4),
    ("hometown", r"\bi(?: am|'m) (?:originally )?from\s+(.+?)" + _END, 4),
    ("hometown", r"\bmy (?:hometown|home town) is\s+(.+?)" + _END, 4),
    ("college", r"\bi (?:study|am studying|'m studying) at\s+(.+?)" + _END, 5),
    ("college", r"\bi(?: am|'m) (?:a |an )?(?:\w+ )?(?:student|studying) (?:at|in|of)\s+(.+?)" + _END, 5),
    ("college", r"\bmy (?:college|university|uni|institute) is\s+(.+?)" + _END, 5),
    ("course", r"\bi(?: am|'m) (?:doing|pursuing|studying)\s+(?!at\b)(.+?)" + _END, 5),
    ("course", r"\bmy (?:branch|major|course|department) is\s+(.+?)" + _END, 5),
    ("job", r"\bi work (?:at|for)\s+(.+?)" + _END, 5),
    ("job", r"\bi work as\s+(.+?)" + _END, 5),
    ("birthday", r"\bmy birthday is (?:on )?\s*(.+?)" + _END, 4),
]


NOT_A_VALUE = {"not", "just", "really", "so", "very", "back", "here", "there", "fine", "good", "later", "when",
               "if", "maybe", "tomorrow", "today", "now", "home", "it", "this", "that", "nothing", "nowhere"}


def learn(original: str, memory: Memory) -> list:
    """Look for profile facts in what you said and save them. Returns [(key, value), ...]."""
    found = []
    for key, pat, max_words in PATTERNS:
        flags = 0 if (key == "name" and "this is" in pat) else re.IGNORECASE
        m = re.search(pat, original, flags)
        if not m or key in dict(found):
            continue
        value = _clean_value(m.group(1), max_words)
        if not value:
            continue
        first = value.split()[0].lower()
        if first in NOT_A_VALUE:
            continue
        if key == "hometown" and not value[0].isupper():
            continue                       # "I'm from the future" / "I'm from work" - not a place
        if key == "name":
            if value.lower() in {"little"}:
                continue
            value = " ".join(w.capitalize() if w.islower() else w for w in value.split())
        found.append((key, value))
    for key, value in found:
        if memory.profile.get(key) != value:
            memory.set(key, value)
    return found


# ---------------------------------------------------------------- spoken / typed memory commands

def handle(text: str, memory: Memory, confirm, original: str = None, clear_chat=None):
    """Returns a reply if `text` (already normalised) is a memory command, else None."""
    original = original or text
    t = text

    if re.search(r"^what (?:do|did) you (?:remember|know) about me$|^what do you remember$|"
                 r"^show (?:me )?(?:your )?memory$|^who am i$", t):
        lines = memory.describe()[: config.MAX_FACTS_SPOKEN]
        if not lines:
            return "Nothing yet. Tell me your name, where you live, or say 'remember that …'."
        return "Here's what I know: " + "; ".join(lines) + "."

    if re.search(r"^what(?:'s| is) my name$", t):
        n = memory.profile.get("name")
        return f"You're {n}." if n else "You haven't told me your name yet."

    if re.search(r"^forget everything(?: about me)?$|^clear (?:your )?memory$|^wipe (?:your )?memory$|^reset (?:your )?memory$", t):
        if confirm("Forget everything you've told me about yourself?"):
            memory.clear()
            if clear_chat:
                clear_chat()
            return "Done. I've forgotten everything about you."
        return "Okay, I'll keep remembering."

    if re.search(r"^(?:forget|clear|delete) (?:what we (?:talked|were talking) about|our (?:conversation|chat|talk)|"
                 r"(?:the )?(?:chat|conversation)(?: history)?|this conversation|the history|history)$", t):
        if clear_chat:
            clear_chat()
        return "Done, our conversation is cleared. I still know the important things about you."

    m = re.match(r"^forget (?:about |that )?(.+)$", t)
    if m:
        what = m.group(1).strip()
        for key, phrases in FORGET_PROFILE_WORDS.items():
            if what in phrases:
                return (f"Okay, I've forgotten {FORGOT_REPLY[key]}."
                        if memory.unset(key) else "I didn't have that saved.")
        removed = memory.forget(what)
        if removed:
            return "Okay, I forgot: " + "; ".join(removed) + "."
        return "I didn't have anything saved about that."

    m = re.match(r"^(?:remember|note|keep in mind|don't forget)(?: that)? (.+)$", t)
    if m:
        fact = m.group(1)
        mo = re.search(re.escape(fact), original, re.IGNORECASE)    # keep your capital letters
        if mo:
            fact = original[mo.start():mo.end()]
        if not learn(fact, memory):         # "remember that my name is X" -> goes into the profile
            memory.add(fact)
        return "Got it, I'll remember that."

    return None
