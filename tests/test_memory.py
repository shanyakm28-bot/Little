import commands
import memory

YES = lambda q: True   # noqa: E731


def ask(m, text):
    return memory.handle(commands.normalize(text), m, YES, original=text)


def test_learns_profile_facts():
    m = memory.Memory()
    assert memory.learn("hello my name is Alex and I am a student of IIT Bombay", m) == \
        [("name", "Alex"), ("college", "IIT Bombay")]
    memory.learn("I live in Pune right now", m)
    memory.learn("I'm originally from Lucknow", m)
    assert m.profile == {"name": "Alex", "college": "IIT Bombay", "location": "Pune", "hometown": "Lucknow"}


def test_ignores_everyday_sentences():
    m = memory.Memory()
    for text in ["I am tired today", "my name is not important", "I'm from the future lol", "it's raining here"]:
        assert memory.learn(text, m) == [], text


def test_new_value_replaces_old():
    m = memory.Memory()
    memory.learn("my name is Alex", m)
    memory.learn("call me Al", m)
    assert m.profile["name"] == "Al"


def test_remember_and_forget():
    m = memory.Memory()
    memory.learn("my name is Alex", m)
    assert ask(m, "remember that my exam is on Friday") == "Got it, I'll remember that."
    assert "my exam is on Friday" in ask(m, "what do you remember about me")
    assert ask(m, "forget my name") == "Okay, I've forgotten your name."
    assert "Friday" in ask(m, "forget that my exam is on Friday")
    assert m.profile == {} and m.facts == []


def test_memory_survives_restart():
    m = memory.Memory()
    memory.learn("I live in Pune", m)
    assert memory.Memory().profile == {"location": "Pune"}


def test_forget_everything():
    m = memory.Memory()
    memory.learn("my name is Alex", m)
    ask(m, "remember that I like chess")
    ask(m, "forget everything")
    assert m.describe() == []
