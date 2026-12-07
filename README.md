# Little 🎙️

**An always-on personal assistant for Windows that you can talk to or type to.** It runs a local LLM through Ollama,
controls your laptop by voice, and remembers what matters about you.

Little starts when you log in and waits quietly in the background. Press a hotkey (or say *"Hey Little"*) and talk:
open apps and folders, search the web, change the volume, lock or shut down the laptop, or just chat with an assistant
that acts like a witty friend who keeps you on track.

<!-- Add a demo GIF here: ![Little demo](docs/demo.gif) -->

## Features

- **Always on, never in the way.** Starts at login with no window. Wakes on **Ctrl + Alt + L** or an offline
  *"Hey Little"* wake word, and goes back to sleep when you say "stop".
- **Talk or type.** **Ctrl + Alt + K** opens a chat window. Switch between voice and typing at any moment.
- **Stop it mid-sentence** by saying *"stop"*, *"Little stop"* or *"wait"*. Background noise and other people talking
  are ignored.
- **Laptop control.** Open and close apps, open folders by name, open websites, create and delete folders
  (deletes go to the Recycle Bin), search Google or YouTube, volume, lock, sleep, restart and shut down.
  Risky actions always ask yes or no first.
- **Remembers what matters, not everything.** Picks up facts like your name, city and college when you mention them,
  keeps anything you say to "remember", and forgets on request. Conversations themselves aren't stored.
- **Local and private brain.** Replies come from `llama3.2:3b` running on your own machine through Ollama.
  The wake word runs offline too.
- **Personality.** Warm, honest and a little sarcastic. It calls out procrastination when you've said something matters.

## How it works

```
 hotkey / "Hey Little"          ┌──────────────┐
 ─────────────────────────────► │  assistant   │  asleep ⇄ voice ⇄ typing
 mic ──► voice.Mic (VAD) ──────► │  state loop  │
          Google STT             └──────┬───────┘
                                        │ text
               ┌────────────────────────┼────────────────────────┐
               ▼                        ▼                        ▼
        memory commands          laptop commands             chat (Ollama,
        ("remember…")            (open, search, power)       llama3.2:3b)
               │                        │                        │
               └──────────── reply ─────┴──► Windows voice / chat window
                                              (say "stop" to cut it off)
```

| File | What it does |
|---|---|
| `src/main.py` | Starts everything: hotkeys, chat window, assistant thread |
| `src/assistant.py` | Asleep / voice / typing states and what happens in each |
| `src/voice.py` | Microphone and voice activity detection, stop-word interrupts, speech recognition, voice output |
| `src/commands.py` | Laptop commands (apps, folders, websites, search, power, volume) |
| `src/memory.py` | Important facts about the user: picking them up, remembering, forgetting |
| `src/chat.py` | Talks to the local LLM (current conversation only) |
| `src/ui.py` | The Tkinter chat window |
| `src/wake.py` | Waits for hotkeys or the offline wake word while asleep |
| `src/safety.py` | Yes / no confirmation |
| `src/config.py` | Every setting in one place |
| `install_startup.py` | Adds Little to (or removes it from) Windows startup |
| `mic_test.py` | Measures your room noise against your voice and suggests settings |

## Requirements

- Windows 10 or 11
- Python 3.10+
- [Ollama](https://ollama.com) with `llama3.2:3b`
- A microphone (earphones with a mic work best)
- Internet for speech recognition while Little is listening (Google's free speech service)

## Setup

```bat
git clone https://github.com/shanyakm28-bot/Little.git
cd Little
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
ollama pull llama3.2:3b
```

1. Allow microphone access: Settings → Privacy & security → Microphone → turn on access for desktop apps.
2. Try it: double-click `start_little.bat`, press **Ctrl + Alt + L** and say "open Chrome".
3. Make it start at login: `venv\Scripts\python install_startup.py`
   (remove with `--remove`).
4. *Optional:* for the offline "Hey Little" wake word and instant "stop", download
   [vosk-model-small-en-us-0.15](https://alphacephei.com/vosk/models) and unzip it to
   `models\vosk-model-small-en-us-0.15`.

## Using it

| You want to… | Do this |
|---|---|
| Talk | **Ctrl + Alt + L** (or "Hey Little" with the wake-word model) |
| Type | **Ctrl + Alt + K**, or say "switch to typing" |
| Back to voice | 🎤 in the window, or type "switch to voice" |
| Stop Little mid-sentence | Say "stop", "Little stop" or "wait" |
| Send it to sleep | Say "stop" or "that's all", or stay quiet for about 40 seconds |
| Turn it off | Say or type "quit Little" |

Example commands:

| What | Examples |
|---|---|
| Apps | "open Chrome", "open VS Code", "close Spotify", "open task manager" |
| Folders | "open downloads", "open the Econometrics folder", "create a folder named Projects" |
| Web | "open YouTube", "search for internship deadlines", "play lofi on YouTube" |
| Laptop | "volume up", "mute", "lock the laptop", "put the laptop to sleep", "shut down the laptop" |
| Info | "what time is it", "what's the date", "what can you do" |
| Memory | "my name is Alex", "I live in Pune", "remember that my exam is on Friday", "what do you remember about me" |
| Forgetting | "forget my name", "forget that my exam is on Friday", "forget everything" |

## Privacy

- Facts about you are stored only in `data/memory.json` on your machine. `data/` is git-ignored.
- Conversations aren't saved. Little only follows the current conversation, then forgets it.
- The LLM and the wake word run locally. While Little is **awake**, your speech is sent to Google's speech
  recognition service to turn it into text.

## Tuning

All settings live in `src/config.py`. If it doesn't hear you well, run `venv\Scripts\python mic_test.py`,
which measures your room and suggests values.

| Problem | Setting |
|---|---|
| Doesn't hear quiet speech | `MIC_SENSITIVITY` up (for example `1.5`) |
| Reacts to fan or keyboard noise | `MIC_SENSITIVITY` down (for example `0.7`) |
| Cuts you off mid-sentence | `PAUSE_SECONDS` up |
| Gets your words wrong | `SPEECH_LANGUAGE`: `"en-IN"` (default), `"en-US"`, `"hi-IN"` |
| Stop on any voice, not only "stop" | `INTERRUPT_MODE = "any_voice"` |
| Different hotkeys, apps or websites | `WAKE_HOTKEY`, `TEXT_HOTKEY`, `APPS`, `WEBSITES` |

Logs go to `data/little.log`.

## Tests

The logic (commands, memory, voice activity and stop-word detection) is tested with a simulated microphone,
so the tests run on any OS:

```bash
pip install -r requirements-dev.txt
pytest
```

## Roadmap

- [ ] Let the LLM choose actions through tool calling, so any phrasing works
- [ ] Offline speech recognition (faster-whisper or Vosk) for a fully private setup
- [ ] Tray icon showing asleep / listening
- [ ] Measure command accuracy and response time

## License

[MIT](LICENSE)
