from functools import lru_cache
from typing import Literal

from dotenv import find_dotenv, load_dotenv

load_dotenv(find_dotenv())
from pydantic import BaseModel, Field, Secret
from pydantic_settings import BaseSettings, SettingsConfigDict


class ServerConfig(BaseModel):
    env: Literal['dev', 'prod'] = 'dev'
    port: int = 8000
    host: str = 'localhost'
    debug: bool = False
    ssl_certfile: str | None = None
    ssl_keyfile: str | None = None
    allowed_hosts: str = '*'
    behind_proxy: bool = False

    @property
    def is_dev(self) -> bool:
        return self.env == 'dev'

    @property
    def is_prod(self) -> bool:
        return self.env == 'prod'

    @property
    def https(self) -> bool:
        return self.ssl_certfile is not None and self.ssl_keyfile is not None

    @property
    def scheme(self) -> Literal['http', 'https']:
        return 'https' if self.https else 'http'

    @property
    def base_url(self) -> str:
        return f'{self.scheme}://{self.host}:{self.port}'


class CORSConfig(BaseModel):
    allow_origins: str = '*'
    allow_methods: str = '*'
    allow_headers: str = '*'
    expose_headers: str = 'X-Request-ID'


class DatabaseConfig(BaseModel):
    url: Secret[str] = Secret('sqlite+aiosqlite:///./.test.db')


class AuthConfig(BaseModel):
    secret_key: Secret[str] = Secret('')
    access_token_expire_minutes: int = Field(default=60, ge=1, le=1440)


class GmailConfig(BaseModel):
    sender_name: str = Field(
        default='Bộ phận tuyển dụng',
        min_length=1,
        max_length=100,
        pattern=r'^[^\r\n]+$',
    )
    outbound_enabled: bool = True
    outbound_interval_seconds: int = Field(default=5, ge=2, le=300)
    auto_sync_enabled: bool = True
    sync_interval_seconds: int = Field(default=86400, ge=60, le=86400)
    sync_batch_size: int = Field(default=10, ge=1, le=20)
    sync_max_backoff_seconds: int = Field(default=3600, ge=60, le=86400)
    client_id: str = ''
    client_secret: Secret[str] = Secret('')
    redirect_uri: str = 'http://localhost:8000/api/v1/email-cv/oauth/callback'
    mailbox: str = ''
    token_encryption_key: Secret[str] = Secret('')


class S3Config(BaseModel):
    bucket: str = ''
    region: str = 'ap-southeast-1'
    prefix: str = 'cv/email'


class LogConfig(BaseModel):
    path: str | None = None
    access_log_excluded_path_prefixes: str = 'openapi.json,docs,redoc,health,admin'


class RateLimitConfig(BaseModel):
    storage_uri: Secret[str] = Secret('memory://')
    root_limit: str = '5/second'


class QueryConfig(BaseModel):
    max_records_per_page: int = 100


class UploadConfig(BaseModel):
    upload_dir: str = './uploads'
    max_file_size_mb: int = 10

    @property
    def max_file_size_bytes(self) -> int:
        return self.max_file_size_mb * 1024 * 1024


class OcrConfig(BaseModel):
    enabled: bool = True
    model_dir: str = '.cache/ocr/candidates/SenOCR-Vi'
    cpu_threads: int = Field(default=8, ge=1, le=32)
    max_pages: int = Field(default=20, ge=1, le=100)
    max_image_pixels: int = Field(default=16_000_000, ge=1_000_000, le=50_000_000)
    max_side: int = Field(default=3000, ge=1000, le=4000)
    pdf_dpi: int = Field(default=144, ge=72, le=300)
    max_new_tokens: int = Field(default=2048, ge=128, le=4096)
    region_timeout_seconds: float = Field(default=120, gt=0, le=300)
    document_timeout_seconds: float = Field(default=600, gt=0, le=1800)
    queue_wait_seconds: float = Field(default=30, gt=0, le=300)


class ExtractionConfig(BaseModel):
    worker_enabled: bool = True
    worker_interval_seconds: int = Field(default=5, ge=1, le=300)
    # Files stuck in PROCESSING (no worker claim) or PENDING (manual upload
    # whose background run never started) older than this are failed by the
    # worker so no CV is left in a permanent in-progress state.
    stale_processing_minutes: int = Field(default=30, ge=5, le=1440)
    api_key: Secret[str] = Secret('')
    model: str = Field(default='gemini-2.5-flash', pattern=r'^[a-zA-Z0-9._-]+$')
    # Zero disables the corresponding timeout for manual extraction runs.
    timeout_seconds: float = Field(default=0, ge=0)
    total_timeout_seconds: float = Field(default=0, ge=0)
    max_attempts: int = Field(default=3, ge=1, le=3)
    max_concurrent_requests: int = Field(default=2, ge=1, le=20)
    max_text_chars: int = Field(default=100_000, gt=0)
    max_output_tokens: int = Field(default=8192, ge=256, le=65_536)
    # Giá USD / 1M token (Google AI pricing); để 0 thì API không ước lượng chi phí.
    input_token_usd_per_million: float = Field(default=0, ge=0)
    output_token_usd_per_million: float = Field(default=0, ge=0)


class InvestigationConfig(BaseModel):
    api_key: Secret[str] = Secret('')
    model: str = Field(default='gemini-3.5-flash-lite', pattern=r'^[a-zA-Z0-9._-]+$')


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=find_dotenv(),
        env_file_encoding='utf-8',
        case_sensitive=False,
        env_nested_delimiter='__',
        env_nested_max_split=1,
        extra='ignore',
    )

    server: ServerConfig = ServerConfig()
    cors: CORSConfig = CORSConfig()
    database: DatabaseConfig = DatabaseConfig()
    auth: AuthConfig = AuthConfig()
    gmail: GmailConfig = GmailConfig()
    s3: S3Config = S3Config()
    log: LogConfig = LogConfig()
    rate_limit: RateLimitConfig = RateLimitConfig()
    query: QueryConfig = QueryConfig()
    upload: UploadConfig = UploadConfig()
    extraction: ExtractionConfig = ExtractionConfig()
    investigation: InvestigationConfig = InvestigationConfig()
    ocr: OcrConfig = OcrConfig()

    @property
    def swagger_url(self) -> str:
        return f'{self.server.base_url}/docs'

    @property
    def redoc_url(self) -> str:
        return f'{self.server.base_url}/redoc'

    @property
    def startup_msg(self) -> str:
        return (
            f'App started in {self.server.env} mode.'
            f' Listening on port {self.server.port}.'
            f' Docs available at {self.swagger_url} and {self.redoc_url}.'
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
