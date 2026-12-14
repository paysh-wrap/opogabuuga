"""Process settings from environment (.env). Rule numbers never live here (see config.py)."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="PAYTIENCE_", env_file=(REPO_ROOT / ".env", ".env"), extra="ignore")

    env: str = "dev"
    database_url: str = f"sqlite:///{REPO_ROOT / 'data' / 'paytience.db'}"
    redis_url: str = "redis://localhost:6379/0"
    rules_path: Path = REPO_ROOT / "config" / "rules" / "lucid_flex_25k.yaml"  # default plan; switch on Risk page
    master_key: SecretStr = Field(default=SecretStr(""), description="Fernet key for stored API keys")
    webhook_secret: SecretStr = SecretStr("")
    bind_host: str = "127.0.0.1"
    cookie_secure: bool = False  # True behind HTTPS
    session_hours: int = 12
    admin_user: str = ""
    admin_password: SecretStr = SecretStr("")  # only used once by `make create-admin`; never stored
    http_timeout_s: float = 10.0
    scheduler_enabled: bool = True  # in-process jobs (payouts, calendar); tests turn it off
    discord_alert_cooldown_s: float = 600.0  # same Discord alert title at most once per this many seconds
    ankh_gap_alert_s: float = 60.0  # alert when the AnkhReflect add-on is down longer than this...
    ankh_gap_window: str = "06:00-17:00"  # ...inside this weekday window...
    ankh_gap_tz: str = "America/New_York"  # ...in this time zone
    watchdog_interval_s: float = 5.0  # wall-clock flat-time / news / MLL watchdog (needs scheduler_enabled)
    ta_python: str = str(  # isolated TradingAgents venv (Windows keeps Python in Scripts\python.exe)
        REPO_ROOT / ".venv-ta" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    )
    vt_root: Path = (
        REPO_ROOT  # D53: Vibe-Trading CLI lives in <vt_root>/.venv-vt (isolated); runtime in data/vibe-trading
    )
    tr1_root: Path = REPO_ROOT  # D94: Trading-R1 in <tr1_root>/.venv-tr1, TR1_HOME <tr1_root>/data/tr1
    web_dist: Path = REPO_ROOT / "frontend" / "dist"
    tools_dir: Path = REPO_ROOT / "data" / "tools"  # D79: ngrok / cloudflared binaries (own folder)
    # Web server with its own domain (docs/DEPLOY.md, docker-compose.prod.yml): the public https:// address of this
    # server. Shown as the TradingView webhook base and is the (optional, D178) "public HTTPS URL" when no tunnel runs.
    public_url: str = ""
    tunnel_autostart: bool = False  # desktop app sets true: run ngrok (or the Cloudflare fallback) at start
    # Code-protection tier (design 2026-12-07): "full" = engine runs locally (owner master build);
    # "client" = thin build that gets decisions from the owner's server (customers). Enforcement lands in Plan 2.
    mode: Literal["full", "client"] = "full"
    # Ed25519 public key (base64) the CLIENT build uses to verify license tokens. The matching PRIVATE key
    # lives ONLY on the owner's server as PAYTIENCE_LICENSE_PRIVATE_KEY and is never shipped.
    license_public_key: str = ""
    # A5 (2026-12-07): require the developer password at the login screen for EVERY login — a stolen build
    # is useless without it. Server-enforced (no session is issued without it). Default ON.
    require_dev_login: bool = True


@lru_cache
def get_settings() -> Settings:
    return Settings()
