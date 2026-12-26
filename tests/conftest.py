import pytest

from ss2vid import voice
from ss2vid.voice.silent import SilentEngine


@pytest.fixture(autouse=True)
def temp_cache(tmp_path_factory, monkeypatch):
    """Keep tests away from the user's real voice cache."""
    folder = tmp_path_factory.mktemp("cache")
    monkeypatch.setenv("SS2VID_CACHE", str(folder))
    return folder


@pytest.fixture
def counting(monkeypatch):
    """The silent engine under the name "counting", recording each text it is given."""

    class CountingEngine(SilentEngine):
        def __init__(self):
            self.texts = []

        def synthesize(self, text, name, speed, out):
            self.texts.append(text)
            super().synthesize(text, name, speed, out)

    engine = CountingEngine()
    monkeypatch.setitem(voice.ENGINES, "counting", lambda: engine)
    return engine
