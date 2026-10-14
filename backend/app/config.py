from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import model_validator

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix='IA_', env_file='.env', extra='ignore')
    environment: str = 'development'
    database_url: str = 'sqlite:///./development.db'
    provider_mode: str = 'disabled'
    provider_urls: str = ''
    provider_key: str = ''
    provider_model: str = ''
    model_alias: str = 'chat-basic'
    timeout_seconds: float = 30
    request_price_microbrl: int = 10000
    max_input_bytes: int = 8192
    max_output_tokens: int = 512
    requests_per_minute: int = 20
    session_hours: int = 12
    @model_validator(mode='after')
    def validate_security(self):
        if self.provider_mode not in {'disabled', 'mock', 'compatible'}:
            raise ValueError('Invalid provider mode')
        if self.environment == 'production':
            if not self.database_url.startswith('postgresql+psycopg://'):
                raise ValueError('Production requires PostgreSQL')
            if self.provider_mode == 'mock':
                raise ValueError('Mock forbidden in production')
            if self.provider_mode == 'compatible' and not all(u.startswith('https://') for u in self.provider_urls.split(',') if u):
                raise ValueError('Production upstream requires HTTPS')
        if self.provider_mode == 'compatible' and not (self.provider_urls and self.provider_model):
            raise ValueError('Upstream configuration missing')
        if self.request_price_microbrl <= 0 or self.requests_per_minute <= 0:
            raise ValueError('Prices and limits must be positive')
        return self
