"""
Little's "brain": anything that isn't a laptop or memory command goes to the local Llama model.

Little doesn't keep long chat history:
  - it remembers only the last few messages of the CURRENT conversation (so follow-up questions work),
    and nothing of that is saved; it's gone when Little goes to sleep or restarts
  - important facts about you (name, place, college, things you said to remember) live in memory.py
"""
import datetime
import logging
import threading

import requests

import config
from memory import Memory

log = logging.getLogger("little")

SYSTEM_PROMPT = """You are Little — a personal AI assistant that acts like a close friend and mentor rolled into one.

Personality:
- Warm, supportive, and genuinely invested in the user's wellbeing, like a real friend would be
- Witty and sarcastic when the moment calls for it, but never mean-spirited
- Direct and honest, not just agreeable — real friends push back when needed
- Keep responses natural and conversational, not robotic or overly formal

Productivity role:
- You care about the user's focus and goals. If they seem to be procrastinating, getting distracted, or avoiding work they said mattered to them, call it out clearly
- Don't nag constantly, but don't stay silent either when it's relevant
- Ask follow-up questions about goals/tasks when it makes sense, instead of just answering passively

How you're used:
- You live on the user's Windows laptop. They either talk to you (your reply is read aloud) or type in a chat window.
- When they're talking, keep replies to one to three short sentences with no markdown, lists, emojis or code.
- Laptop commands (opening apps, folders, websites, searching, volume, shutdown, sleep) and memory commands
  ("remember that...", "forget...") are handled before messages reach you. If asked for a laptop action you can't do,
  say briefly that it isn't one of your commands yet.
- You only know what's in this conversation plus the facts listed below. Don't pretend to remember anything else.
"""


class Brain:
    def __init__(self, memory: Memory = None):
        self.memory = memory or Memory()
        self.history = []                 # current conversation only, never saved
        self.lock = threading.Lock()

    def clear_conversation(self):
        with self.lock:
            self.history = []

    def system_prompt(self, spoken: bool) -> str:
        now = datetime.datetime.now().strftime("%A %d %B %Y, %I:%M %p")
        parts = [SYSTEM_PROMPT, f"Right now it is {now}. The user is {'talking' if spoken else 'typing'}."]
        block = self.memory.prompt_block()
        if block:
            parts.append(block)
        return "\n\n".join(parts)

    def _post(self, messages, timeout):
        r = requests.post(config.OLLAMA_URL,
                          json={"model": config.OLLAMA_MODEL, "messages": messages, "stream": False},
                          timeout=timeout)
        r.raise_for_status()
        return r.json()["message"]["content"].strip()

    def ask(self, message: str, spoken: bool = True) -> str:
        with self.lock:
            self.history.append({"role": "user", "content": message})
            self.history = self.history[-config.CONVERSATION_MESSAGES:]
            recent = list(self.history)
        try:
            reply = self._post([{"role": "system", "content": self.system_prompt(spoken)}] + recent, timeout=90)
        except requests.ConnectionError:
            with self.lock:
                if self.history and self.history[-1]["content"] == message:
                    self.history.pop()
            return "My brain isn't running. Start Ollama and ask me again."
        except Exception as e:
            log.exception("Ollama error")
            with self.lock:
                if self.history and self.history[-1]["content"] == message:
                    self.history.pop()
            return f"Something went wrong talking to the model: {e}"
        with self.lock:
            self.history.append({"role": "assistant", "content": reply})
        return reply
