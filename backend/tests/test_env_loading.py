from __future__ import annotations

from pathlib import Path

from app.services import AppConfig, DefaultServices


def test_app_config_reads_env_at_instantiation(monkeypatch):
    monkeypatch.setenv("FLASH_MODEL", "flash-from-env")

    config = AppConfig.from_env()

    assert config.flash_model == "flash-from-env"


def test_default_services_loads_values_from_env_file(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("POCKETBASE_URL", raising=False)
    env_file = tmp_path / ".env"
    env_file.write_text("POCKETBASE_URL=http://127.0.0.1:18090\n", encoding="utf-8")

    services = DefaultServices(env_files=[env_file])

    assert services.config.pocketbase_url == "http://127.0.0.1:18090"
