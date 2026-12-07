import commands

YES = lambda q: True   # noqa: E731
NO = lambda q: False   # noqa: E731


def test_open_and_close_apps(actions):
    assert commands.handle("Open Chrome", YES) == "Opening chrome."
    assert commands.handle("hey little can you open VS Code please", YES) == "Opening vs code."
    assert commands.handle("Close Chrome.", YES) == "Closing chrome."
    assert actions == [("launch", "chrome"), ("launch", "code"), ("kill", "chrome.exe")]


def test_never_kills_explorer(actions):
    assert "won't close" in commands.handle("close explorer", YES)
    assert actions == []


def test_websites_and_known_folders(actions):
    commands.handle("open youtube", YES)
    commands.handle("open downloads", YES)
    assert actions == [("web", "https://www.youtube.com"), ("open", "downloads")]


def test_finds_nested_folder(actions, tmp_path):
    (tmp_path / "documents" / "College" / "Sem 5" / "Econometrics").mkdir(parents=True)
    assert commands.handle("open the econometrics folder", YES) == "Opening Econometrics."
    assert commands.handle("open folder college", YES) == "Opening College."


def test_create_folder_keeps_capitals(actions, tmp_path):
    commands.handle("create a folder named Projects", YES)
    commands.handle("make a new folder called internship prep in documents", YES)
    assert (tmp_path / "desktop" / "Projects").is_dir()
    assert (tmp_path / "documents" / "internship prep").is_dir()


def test_delete_asks_first(actions, tmp_path):
    (tmp_path / "desktop" / "old stuff").mkdir()
    (tmp_path / "desktop" / "notes.txt").write_text("x")
    assert commands.handle("delete file notes dot txt", NO) == "Okay, cancelled."
    assert commands.handle("delete folder old stuff", YES) == "Moved old stuff to the Recycle Bin."
    assert actions == [("recycle", "old stuff")]


def test_power_commands_need_confirmation(actions):
    assert commands.handle("shut down the laptop", NO) == "Okay, cancelled."
    assert commands.handle("put the laptop to sleep", YES) == "Good night."
    assert actions == [("system", "rundll32.exe")]


def test_search(actions):
    commands.handle("search youtube for lofi music", YES)
    commands.handle("google internship deadlines", YES)
    assert actions[0][1].endswith("search_query=lofi+music")
    assert actions[1][1].endswith("q=internship+deadlines")


def test_everyday_sentences_are_not_commands(actions):
    for text in ["I couldn't sleep last night", "help me stop procrastinating",
                 "what is the stop loss in trading", "I want to search for internships but feel lazy"]:
        assert commands.handle(text, YES) is None, text
    assert actions == []
