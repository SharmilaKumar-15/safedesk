"""All settings in one place. Every value can be set as an environment variable."""

from pydantic_settings import BaseSettings, SettingsConfigDict

DEMO_SECRET_KEY = "demo-only-secret-change-me"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://safedesk:safedesk@localhost:5433/safedesk"
    rabbitmq_url: str = "amqp://safedesk:safedesk@localhost:5673/%2F"

    # Demo mode adds three sample businesses and one-click sign in.
    demo_mode: bool = True
    # Encrypts the API credentials that businesses save for their actions.
    secret_key: str = DEMO_SECRET_KEY

    # "demo" needs no API key. "claude" calls the real model.
    llm_provider: str = "demo"
    llm_model: str = "claude-opus-5-6"
    anthropic_api_key: str = ""

    # Actions may only call these hosts. This stops an action from reaching internal services.
    action_allowed_hosts: str = "localhost,api"
    # Where the sample business APIs live, as seen from the worker.
    demo_business_url: str = "http://localhost:8000/demo-business"

    # Safety limits for one run.
    max_llm_calls: int = 8
    max_run_attempts: int = 3
    action_timeout_seconds: float = 10
    action_attempts: int = 3
    stale_run_seconds: int = 300
    approval_expiry_hours: int = 24

    @property
    def allowed_hosts(self) -> set[str]:
        return {host.strip().lower() for host in self.action_allowed_hosts.split(",") if host.strip()}

    def check(self) -> None:
        """Refuse to start with unsafe production settings."""
        if not self.demo_mode and self.secret_key == DEMO_SECRET_KEY:
            raise RuntimeError("Set SECRET_KEY before running with DEMO_MODE=false")


settings = Settings()
