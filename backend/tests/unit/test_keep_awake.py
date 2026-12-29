"""Windows must not sleep while the app runs; other systems are untouched; never raises."""

import threading

from app import keep_awake as k


def test_starts_once_on_windows_and_asserts_the_flags():
    k._started.clear()
    seen = []
    done = threading.Event()

    def fake(flags):
        seen.append(flags)
        done.set()
        return 1

    assert k.start(set_state=fake, win=True) is True
    assert done.wait(2) and seen[0] == k.ES_CONTINUOUS | k.ES_SYSTEM_REQUIRED
    assert k.start(set_state=fake, win=True) is False  # already running
    k._started.clear()


def test_noop_off_windows_and_never_raises():
    k._started.clear()
    assert k.start(win=False) is False

    def boom(_):
        raise OSError("no api")

    assert k.start(set_state=boom, win=True) is True  # the thread swallows the error
    k._started.clear()
