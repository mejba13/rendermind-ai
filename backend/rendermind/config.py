from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL

ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="RENDERMIND_", env_file=ROOT / ".env", extra="ignore")

    data_dir: Path = ROOT / "data"
    blender_path: Path = Path("/Applications/Blender.app/Contents/MacOS/Blender")
    voice: str = "af_heart"
    voice_speed: float = 0.95
    # Who teaches on screen. Leave the name empty for a lesson without a host.
    host_name: str = ""
    host_role: str = ""
    host_spoken: str = ""  # how the voice should say the name, when it differs
    render_samples: int = 16
    render_timeout_s: int = 3600
    agent_timeout_s: int = 300
    min_free_gb: float = 15.0
    render_workers: int = 2
    # Approve work with no blocking problem without asking. Off unless the owner turns it on.
    auto_approve: bool = False
    db_password: SecretStr = SecretStr("")
    db_host: str = "127.0.0.1"
    db_port: int = 55432
    db_name: str = "rendermind"
    api_token: SecretStr = SecretStr("")
    # Set with: python -m rendermind.admin. Without them only the token opens the studio.
    admin_user: str = ""
    admin_password_hash: SecretStr = SecretStr("")
    temporal_address: str = "127.0.0.1:57233"
    task_queue: str = "rendermind"

    @property
    def database_url(self) -> URL:
        return URL.create(
            "postgresql+asyncpg",
            "rendermind",
            self.db_password.get_secret_value(),
            self.db_host,
            self.db_port,
            self.db_name,
        )

    @property
    def model_dir(self) -> Path:
        return self.data_dir / "models" / "kokoro"


settings = Settings()
