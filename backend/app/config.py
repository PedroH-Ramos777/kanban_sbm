"""
================================================================================
config.py — Configurações Centrais da Aplicação (Leitura do .env)
================================================================================
Responsabilidade:
    Carregar e validar as variáveis de ambiente (.env) usadas no backend.

Onde alterar parâmetros comuns:
    - Para mudar limites de PDF, dias de atenção ou banco de dados, edite o
      arquivo `.env` na raiz do projeto (não precisa alterar este código).
    - Caso queira mudar valores padrão caso não exista `.env`, ajuste os
      atributos da classe `Settings` abaixo.
================================================================================
"""

from pathlib import Path
from zoneinfo import ZoneInfo
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Caminho absoluto da raiz do backend (pasta `backend/`) e da raiz do repositório
BASE_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = BASE_DIR.parent


class Settings(BaseSettings):
    """Configurações tipadas carregadas do ambiente e do arquivo .env."""

    # String de conexão do SQLAlchemy.
    # No Docker Compose aponta para o serviço "db" (PostgreSQL).
    # Em desenvolvimento local sem Docker, altere no .env para @localhost:5432
    # ou use sqlite:///./kanban_local.db apenas para testes rápidos.
    DATABASE_URL: str = (
        "postgresql+psycopg://sbm_admin:troque_esta_senha_local@localhost:5432/sbm_kanban"
    )

    # Fuso horário oficial da fábrica (Conde - PB).
    # Essencial para definir corretamente o que é "hoje" no semáforo de entrega.
    TZ: str = "America/Fortaleza"

    # Pasta onde os arquivos PDF dos desenhos técnicos serão armazenados.
    # No Docker, equivale ao volume mapeado em /app/storage/pdfs.
    # Se usar caminho relativo fora do Docker, será resolvido a partir da raiz do projeto.
    STORAGE_PDF_DIR: str = str(REPO_ROOT / "storage" / "pdfs")

    # Pasta onde as logomarcas/nomenclaturas dos clientes serão armazenadas.
    STORAGE_LOGO_DIR: str = str(REPO_ROOT / "storage" / "logos")

    # Limite máximo permitido por arquivo PDF enviado (em Megabytes).
    # Lembre-se de manter este número igual ao `client_max_body_size` do Nginx.
    MAX_PDF_SIZE_MB: int = 25

    # Limite máximo da logomarca do cliente antes da otimização (em Megabytes)
    MAX_LOGO_SIZE_MB: int = 5
    LOGO_MAX_DIM: int = 400

    # Limiar de dias úteis para o semáforo ficar Amarelo ("Em Atenção").
    # Exemplo: com valor 3:
    #   > 3 dias úteis = Verde (Em Dia)
    #   1 a 3 dias úteis = Amarelo (Em Atenção)
    #   0 dias úteis = Laranja (Entrega Hoje)
    #   < 0 dias úteis = Vermelho (Atrasado)
    DIAS_UTEIS_ATENCAO: int = 3

    # Origens permitidas no CORS (separadas por vírgula) durante desenvolvimento local.
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"
    # URL oficial do frontend em produção (ex.: https://sbm-kanban.vercel.app)
    FRONTEND_URL: str = ""

    # --- Armazenamento de Arquivos em Nuvem (Supabase - Etapa 4 / AWS S3 - Etapa 6A) ---
    # STORAGE_PROVIDER pode ser "local", "supabase" ou "s3".
    # Se vazio, detecta automaticamente: "s3" se AWS_BUCKET_NAME estiver definido,
    # "supabase" se SUPABASE_URL/KEY estiverem definidos, ou "local" (Docker On-Premise).
    STORAGE_PROVIDER: str = ""

    SUPABASE_URL: str = ""
    SUPABASE_SERVICE_KEY: str = ""
    SUPABASE_BUCKET_PDFS: str = "desenhos-op"
    SUPABASE_BUCKET_LOGOS: str = "logos-nomenclatura"

    AWS_REGION: str = "sa-east-1"
    AWS_ACCESS_KEY_ID: str = ""
    AWS_SECRET_ACCESS_KEY: str = ""
    AWS_BUCKET_NAME: str = ""
    S3_ENDPOINT_URL: str = ""

    # --- Autenticação JWT e RBAC (Etapa 1) ---
    JWT_SECRET_KEY: str = "dev-secret-change-in-production-sbm-kanban-2026"
    JWT_EXPIRE_MINUTES: int = 720  # 12 horas (turno completo)
    ADMIN_USER: str = "admin@sbmfundicao.com.br"
    ADMIN_PASSWORD: str = "admin123"
    INITIAL_ADMIN_LOGIN: str = ""
    INITIAL_ADMIN_PASSWORD: str = ""
    # Token fixo de leitura apenas para o Painel TV (/tv?k=<TV_READ_TOKEN>)
    TV_READ_TOKEN: str = "sbm_fabrica_2026"

    # Procura o arquivo .env tanto na pasta atual quanto na raiz do repositório.
    model_config = SettingsConfigDict(
        env_file=(str(REPO_ROOT / ".env"), ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def normalizar_driver_postgres(cls, valor: str) -> str:
        """
        Provedores de nuvem (Railway, Render) entregam a URL como `postgres://`
        ou `postgresql://`. Como o backend usa `psycopg` v3 (e não psycopg2),
        garantimos o prefixo `postgresql+psycopg://` automaticamente.
        """
        if not isinstance(valor, str):
            return valor
        if valor.startswith("postgres://"):
            return "postgresql+psycopg://" + valor[len("postgres://"):]
        if valor.startswith("postgresql://"):
            return "postgresql+psycopg://" + valor[len("postgresql://"):]
        return valor

    @property
    def timezone(self) -> ZoneInfo:
        """Retorna o objeto ZoneInfo correspondente ao fuso configurado."""
        return ZoneInfo(self.TZ)

    @property
    def max_pdf_size_bytes(self) -> int:
        """Converte o limite de MB para bytes para validação de upload."""
        return self.MAX_PDF_SIZE_MB * 1024 * 1024

    @property
    def max_logo_size_bytes(self) -> int:
        """Converte o limite de MB para bytes para validação de logomarca."""
        return self.MAX_LOGO_SIZE_MB * 1024 * 1024

    @property
    def pdf_storage_path(self) -> Path:
        """
        Retorna o Path absoluto da pasta de PDFs e garante que ela exista no disco.
        Se STORAGE_PDF_DIR for relativo, resolve a partir da raiz do repositório.
        """
        caminho = Path(self.STORAGE_PDF_DIR)
        if not caminho.is_absolute():
            caminho = (REPO_ROOT / caminho).resolve()
        caminho.mkdir(parents=True, exist_ok=True)
        return caminho

    @property
    def logo_storage_path(self) -> Path:
        """Retorna o Path absoluto da pasta de logomarcas e garante que ela exista."""
        caminho = Path(self.STORAGE_LOGO_DIR)
        if not caminho.is_absolute():
            caminho = (REPO_ROOT / caminho).resolve()
        caminho.mkdir(parents=True, exist_ok=True)
        return caminho

    @property
    def cors_origins_list(self) -> list[str]:
        """Combina CORS_ORIGINS com FRONTEND_URL (Vercel) sem duplicidades."""
        origens = [item.strip().rstrip("/") for item in self.CORS_ORIGINS.split(",") if item.strip()]
        if self.FRONTEND_URL and self.FRONTEND_URL.strip():
            url_prod = self.FRONTEND_URL.strip().rstrip("/")
            if url_prod not in origens:
                origens.append(url_prod)
        return origens

    @property
    def provedor_storage_ativo(self) -> str:
        """Retorna o provedor de armazenamento ativo: 'local', 'supabase' ou 's3'."""
        explicito = self.STORAGE_PROVIDER.strip().lower()
        if explicito in {"local", "supabase", "s3"}:
            return explicito
        if self.AWS_BUCKET_NAME.strip():
            return "s3"
        if self.SUPABASE_URL.strip() and self.SUPABASE_SERVICE_KEY.strip():
            return "supabase"
        return "local"

    @property
    def usar_supabase_storage(self) -> bool:
        """Retorna True quando o projeto estiver usando Supabase Storage."""
        return self.provedor_storage_ativo == "supabase" and bool(
            self.SUPABASE_URL.strip() and self.SUPABASE_SERVICE_KEY.strip()
        )

    @property
    def usar_s3_storage(self) -> bool:
        """Retorna True quando o projeto estiver usando AWS S3 ou Lightsail Object Storage."""
        return self.provedor_storage_ativo == "s3" and bool(self.AWS_BUCKET_NAME.strip())

    @property
    def usar_storage_nuvem(self) -> bool:
        """Retorna True quando arquivos devem ir para nuvem (S3/Lightsail ou Supabase)."""
        return self.usar_s3_storage or self.usar_supabase_storage

    @property
    def admin_login_inicial(self) -> str:
        """Aceita INITIAL_ADMIN_LOGIN ou fallback para ADMIN_USER."""
        return (self.INITIAL_ADMIN_LOGIN or self.ADMIN_USER).strip().lower()

    @property
    def admin_senha_inicial(self) -> str:
        """Aceita INITIAL_ADMIN_PASSWORD ou fallback para ADMIN_PASSWORD."""
        return self.INITIAL_ADMIN_PASSWORD or self.ADMIN_PASSWORD


# Instância única compartilhada por todo o backend
settings = Settings()
