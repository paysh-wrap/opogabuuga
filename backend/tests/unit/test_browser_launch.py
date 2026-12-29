"""The app opens in Chrome / DuckDuckGo instead of the system default; it never raises."""

from app import browser_launch as b


def test_order_override_then_chrome_then_duckduckgo(tmp_path):
    chrome = tmp_path / "chrome.exe"
    ddg = tmp_path / "DuckDuckGo.exe"
    mine = tmp_path / "mine.exe"
    for f in (chrome, ddg, mine):
        f.write_text("x")
    env = {
        "PAYTIENCE_BROWSER": str(mine),
        "PROGRAMFILES": str(tmp_path),
        "LOCALAPPDATA": str(tmp_path),
    }
    (tmp_path / "Google/Chrome/Application").mkdir(parents=True)
    (tmp_path / "Google/Chrome/Application/chrome.exe").write_text("x")
    (tmp_path / "DuckDuckGo").mkdir()
    (tmp_path / "DuckDuckGo/DuckDuckGo.exe").write_text("x")
    names = [n for n, _ in b.candidates(env, win=True)]
    assert names == ["PAYTIENCE_BROWSER", "Chrome", "DuckDuckGo"]


def test_open_url_uses_first_that_starts_and_falls_through():
    calls = []

    def spawn(argv):
        calls.append(argv)
        if argv[0] == "bad":
            raise OSError("cannot start")

    used = b.open_url("http://x", spawn=spawn, options=[("Chrome", "bad"), ("DuckDuckGo", "ddg")], fallback=print)
    assert used == "DuckDuckGo" and calls[-1] == ["ddg", "http://x"]


def test_open_url_falls_back_to_default_and_never_raises():
    seen = []

    def boom(_):
        raise OSError

    assert b.open_url("http://x", spawn=boom, options=[("Chrome", "c")], fallback=seen.append) == "default"
    assert seen == ["http://x"]

    def bad_fallback(_):
        raise RuntimeError("no browser")

    assert b.open_url("http://x", spawn=boom, options=[], fallback=bad_fallback) == "default"
