from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional


def _root() -> Path:
    return Path(__file__).resolve().parents[2]


def _load_paths_json() -> dict:
    p = _root() / "runtime" / "paths.json"
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8-sig"))
    return {}


@dataclass(frozen=True)
class DatabaseConfig:
    mongo_uri: str = "mongodb://127.0.0.1:27017"
    mongo_db: str = "snoopychat"
    neo4j_uri: str = "bolt://127.0.0.1:7687"
    neo4j_user: str = "neo4j"
    neo4j_password: str = ""


@dataclass(frozen=True)
class ModelConfig:
    ollama_host: str = "http://127.0.0.1:11435"
    ollama_max_loaded: int = 2
    chat_models_dir: str = ""
    coding_models_dir: str = ""
    default_chat_model: str = ""
    default_coding_model: str = ""


@dataclass(frozen=True)
class AuthConfig:
    secret_key: str = ""
    cookie_name: str = "snoopy_session"
    cookie_max_age: int = 30 * 24 * 60 * 60  # 30 days
    max_wrong_tries: int = 5
    lockout_seconds: int = 30
    min_password_length: int = 6


@dataclass(frozen=True)
class ServerConfig:
    host: str = "127.0.0.1"
    port: int = 8000
    home_network: bool = False
    home_network_host: str = "0.0.0.0"
    connector_port: int = 8765
    allowed_origins: list[str] = field(default_factory=lambda: ["http://127.0.0.1:8000"])


@dataclass(frozen=True)
class LogConfig:
    level: str = "INFO"
    dir: str = ""
    max_file_size_mb: int = 50
    max_files: int = 10
    retention_days: int = 30


@dataclass
class AppConfig:
    root_dir: Path = field(default_factory=_root)
    database: DatabaseConfig = field(default_factory=DatabaseConfig)
    models: ModelConfig = field(default_factory=ModelConfig)
    auth: AuthConfig = field(default_factory=AuthConfig)
    server: ServerConfig = field(default_factory=ServerConfig)
    log: LogConfig = field(default_factory=LogConfig)

    @classmethod
    def load(cls) -> "AppConfig":
        root = _root()
        paths = _load_paths_json()

        neo4j_pw = ""
        secrets_env = root / "runtime" / "secrets.env"
        if secrets_env.exists():
            for line in secrets_env.read_text(encoding="utf-8").splitlines():
                if line.startswith("NEO4J_PASSWORD="):
                    neo4j_pw = line.split("=", 1)[1].strip()

        import secrets as _secrets
        secret_key_file = root / "runtime" / "secret_key"
        if secret_key_file.exists():
            secret_key = secret_key_file.read_text(encoding="utf-8").strip()
        else:
            secret_key = _secrets.token_hex(32)
            secret_key_file.parent.mkdir(parents=True, exist_ok=True)
            secret_key_file.write_text(secret_key, encoding="utf-8")

        ollama_host = os.environ.get(
            "OLLAMA_HOST",
            f"http://127.0.0.1:{paths.get('ollama_port', 11435)}"
        )
        if ollama_host and not ollama_host.startswith(("http://", "https://")):
            ollama_host = f"http://{ollama_host}"

        return cls(
            root_dir=root,
            database=DatabaseConfig(
                neo4j_password=neo4j_pw,
            ),
            models=ModelConfig(
                ollama_host=ollama_host,
                chat_models_dir=str(root / "models" / "chat"),
                coding_models_dir=str(root / "models" / "coding"),
            ),
            auth=AuthConfig(secret_key=secret_key),
            server=ServerConfig(),
            log=LogConfig(dir=str(root / "logs")),
        )
