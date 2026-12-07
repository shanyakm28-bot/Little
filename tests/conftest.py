"""Shared test setup: point Little at a temporary data folder and stub out Windows-only actions."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import config  # noqa: E402


@pytest.fixture(autouse=True)
def temp_data(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "MEMORY_FILE", tmp_path / "memory.json")
    return tmp_path


@pytest.fixture
def actions(monkeypatch, tmp_path):
    """Record what commands *would* do instead of touching the real laptop."""
    import commands

    calls = []
    for name in ("desktop", "documents", "downloads"):
        (tmp_path / name).mkdir()
        monkeypatch.setitem(config.KNOWN_FOLDERS, name, tmp_path / name)
    monkeypatch.setattr(config, "SEARCH_ROOTS", [tmp_path / n for n in ("desktop", "documents", "downloads")])
    monkeypatch.setattr(commands, "launch", lambda app: calls.append(("launch", app["start"])) or True)
    monkeypatch.setattr(commands, "kill", lambda p: calls.append(("kill", p)))
    monkeypatch.setattr(commands, "open_path", lambda p: calls.append(("open", Path(p).name)))
    monkeypatch.setattr(commands, "recycle", lambda p: calls.append(("recycle", Path(p).name)))
    monkeypatch.setattr(commands, "system", lambda c: calls.append(("system", c[0])))
    monkeypatch.setattr(commands, "press_media_key", lambda k, n=1: calls.append(("key", k)))
    monkeypatch.setattr(commands.webbrowser, "open", lambda u: calls.append(("web", u)))
    return calls
