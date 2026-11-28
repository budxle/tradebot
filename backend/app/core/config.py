import os

try:
    from pydantic_settings import BaseSettings, SettingsConfigDict

    class Settings(BaseSettings):
        model_config = SettingsConfigDict(env_file=".env", extra="ignore")

        PROJECT_NAME: str = "GoldTrader AI"
        VERSION: str = "2.1.0"
        API_V1_STR: str = "/api/v1"

        DEBUG: bool = True
        ENVIRONMENT: str = "development"

        DATABASE_URL: str = "sqlite:///./goldtrader.db"

        ANTHROPIC_API_KEY: str = ""
        GROQ_API_KEY: str = ""
        GROQ_API_KEYS: str = ""
        XAI_API_KEY: str = ""
        TECH_AGENT_API_KEY: str = ""

        MT5_LOGIN: int = 0
        MT5_PASSWORD: str = ""
        MT5_SERVER: str = ""
        MT5_PATH: str = ""

        # Live execution is deliberately opt-in.  Even when enabled, the
        # execution engine accepts demo accounts only.
        AUTOMATED_TRADING_ENABLED: bool = False
        AUTOMATED_TRADING_POLL_SECONDS: int = 5
        MAX_MARKET_DATA_AGE_SECONDS: int = 120

        ALPHA_VANTAGE_API_KEY: str = ""
        NEWS_API_KEY: str = ""
        FRED_API_KEY: str = ""

    settings = Settings()

except ImportError:
    # Manual .env reader when pydantic_settings is not installed
    def _load_env_file():
        env_dict = {}
        env_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))), ".env")
        if not os.path.exists(env_path):
            env_path = ".env"
        if os.path.exists(env_path):
            with open(env_path, "r") as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith("#") and "=" in line:
                        k, v = line.split("=", 1)
                        env_dict[k.strip()] = v.strip().strip("'").strip('"')
        return env_dict

    _loaded_env = _load_env_file()

    def _env_get(key: str, default: str = "") -> str:
        return os.getenv(key, _loaded_env.get(key, default))

    class Settings:
        PROJECT_NAME: str = _env_get("PROJECT_NAME", "GoldTrader AI")
        VERSION: str = _env_get("VERSION", "1.0.0")
        API_V1_STR: str = _env_get("API_V1_STR", "/api/v1")

        DEBUG: bool = _env_get("DEBUG", "True").lower() == "true"
        ENVIRONMENT: str = _env_get("ENVIRONMENT", "development")

        DATABASE_URL: str = _env_get("DATABASE_URL", "sqlite:///./goldtrader.db")

        ANTHROPIC_API_KEY: str = _env_get("ANTHROPIC_API_KEY", "")
        GROQ_API_KEY: str = _env_get("GROQ_API_KEY", "")
        GROQ_API_KEYS: str = _env_get("GROQ_API_KEYS", "")
        XAI_API_KEY: str = _env_get("XAI_API_KEY", "")
        TECH_AGENT_API_KEY: str = _env_get("TECH_AGENT_API_KEY", "")

        try:
            MT5_LOGIN: int = int(_env_get("MT5_LOGIN", "0"))
        except (ValueError, TypeError):
            MT5_LOGIN: int = 0
        MT5_PASSWORD: str = _env_get("MT5_PASSWORD", "")
        MT5_SERVER: str = _env_get("MT5_SERVER", "")
        MT5_PATH: str = _env_get("MT5_PATH", "")

        AUTOMATED_TRADING_ENABLED: bool = _env_get("AUTOMATED_TRADING_ENABLED", "False").lower() == "true"
        try:
            AUTOMATED_TRADING_POLL_SECONDS: int = max(1, int(_env_get("AUTOMATED_TRADING_POLL_SECONDS", "5")))
        except (ValueError, TypeError):
            AUTOMATED_TRADING_POLL_SECONDS: int = 5
        try:
            MAX_MARKET_DATA_AGE_SECONDS: int = max(1, int(_env_get("MAX_MARKET_DATA_AGE_SECONDS", "120")))
        except (ValueError, TypeError):
            MAX_MARKET_DATA_AGE_SECONDS: int = 120

        ALPHA_VANTAGE_API_KEY: str = _env_get("ALPHA_VANTAGE_API_KEY", "")
        NEWS_API_KEY: str = _env_get("NEWS_API_KEY", "")
        FRED_API_KEY: str = _env_get("FRED_API_KEY", "")

    settings = Settings()

