"""Plan 2 Task A4: the owner's master build must never auto-update to the client (design §10b)."""

from __future__ import annotations

from app.updater import Version, is_newer, load_version

NEWER = "2030-01-01T00:00:00Z"
OTHER_COMMIT = "b" * 40


def test_master_build_declines_client_release() -> None:
    master = Version(commit="a" * 40, built_at="2026-01-01T00:00:00Z", channel="master")
    assert is_newer(master, OTHER_COMMIT, NEWER) is False


def test_client_build_accepts_newer_release() -> None:
    client = Version(commit="a" * 40, built_at="2026-01-01T00:00:00Z", channel="client")
    assert is_newer(client, OTHER_COMMIT, NEWER) is True


def test_channel_defaults_empty_and_still_updates() -> None:
    legacy = Version(commit="a" * 40, built_at="2026-01-01T00:00:00Z")  # pre-channel builds behave as before
    assert legacy.channel == ""
    assert is_newer(legacy, OTHER_COMMIT, NEWER) is True


def test_load_version_reads_channel(tmp_path) -> None:  # type: ignore[no-untyped-def]
    f = tmp_path / "version.json"
    f.write_text('{"commit": "abc", "built_at": "2026-01-01T00:00:00Z", "channel": "master"}')
    assert load_version(f).channel == "master"
