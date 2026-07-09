from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    secret_key: str = "change-me-in-production"
    data_dir: str = "/app/data"

    # Credenciais do sistema (login no frontend)
    admin_user: str = "admin"
    admin_password: str = "change-me"
    jwt_expire_hours: int = 8

    # CORS — defina com o domínio real em produção (ex: https://pgaudit.empresa.com)
    allowed_origin: str = "http://localhost:3000"

    pgstatindex_min_size_mb: int = 512
    pgstattuple_top_n: int = 50
    bloat_threshold_pct: int = 30
    dead_tuple_threshold: int = 10000
    unused_index_min_size_mb: int = 10
    top_n: int = 50

    class Config:
        env_file = ("../.env", ".env")  # raiz do projeto ou diretório atual


settings = Settings()
