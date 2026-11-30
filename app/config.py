from pydantic_settings import BaseSettings, SettingsConfigDict
class Settings(BaseSettings):
    database_url: str
    jwt_secret: str
    jwt_expire_minutes: int = 60
    bootstrap_admin_id: str = ''
    bootstrap_admin_password: str = ''
    model_config = SettingsConfigDict(env_file='.env', extra='ignore')
settings = Settings()
