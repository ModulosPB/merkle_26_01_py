"""Configuración de la aplicación (variables de entorno o fichero .env).

Equivale a application.properties de la versión Java:

    openai.api-key            -> OPENAI_API_KEY
    openai.model              -> OPENAI_MODEL
    openai.url                -> OPENAI_URL
    openai.intervalo-ms       -> OPENAI_INTERVALO_MS
    openai.max-reintentos     -> OPENAI_MAX_REINTENTOS
    openai.espera-reintento-ms-> OPENAI_ESPERA_REINTENTO_MS
    procesamiento.numero-hilos-> PROCESAMIENTO_NUMERO_TAREAS
    cors.allowed-origins      -> CORS_ALLOWED_ORIGINS
    app.security.admin.password -> ADMIN_PASSWORD
    app.security.user.password  -> USER_PASSWORD
"""
from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # --- Base de datos -----------------------------------------------------
    database_url: str

    # --- OpenAI ------------------------------------------------------------
    openai_api_key: str
    openai_model: str = "gpt-5.5"
    openai_url: str = "https://api.openai.com/v1/responses"
    # Separación mínima ENTRE ENVÍOS, compartida por todos los procesos.
    openai_intervalo_ms: int = 1000
    openai_max_reintentos: int = 3
    openai_espera_reintento_ms: int = 2000
    openai_timeout_segundos: float = 60.0

    # --- Procesamiento -----------------------------------------------------
    # Tareas asyncio que procesan un trabajo EN CADA PROCESO que lo ejecuta
    # (equivale a procesamiento.numero-hilos).
    procesamiento_numero_tareas: int = 4
    # Un prompt PROCESANDO más antiguo que esto se considera abandonado
    # (el proceso que lo tenía ha caído) y vuelve a poder reclamarse.
    prompt_lease_segundos: int = 600
    # Un trabajo PROCESANDO sin ningún prompt reclamado en este tiempo y con
    # trabajo pendiente se considera huérfano y lo adopta otro proceso.
    adopcion_inactividad_segundos: int = 120
    adopcion_intervalo_segundos: int = 30

    # --- Seguridad ---------------------------------------------------------
    admin_password: str
    user_password: str
    cors_allowed_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # --- Entornos de clase (todos opcionales; por defecto no cambian nada) ---
    # Máximo de preguntas por CSV importado (0 = sin límite). Acota el gasto en OpenAI.
    max_preguntas_csv: int = 0
    # Si la base de datos está vacía, carga trabajos de ejemplo en cada estado
    # (no llaman a OpenAI) para poder diseñar la interfaz sin procesar nada.
    cargar_datos_demo: bool = False
    # Vigilancia que adopta trabajos huérfanos. Desactívala en un único contenedor
    # de pruebas: un trabajo PROCESANDO de ejemplo no debe reanudarse solo.
    adopcion_activa: bool = True

    # --- Varios ------------------------------------------------------------
    db_pool_size: int = 5
    db_max_overflow: int = 5
    habilitar_docs: bool = False  # /docs de Swagger (sin autenticación)

    @field_validator("database_url")
    @classmethod
    def _normalizar_url(cls, v: str) -> str:
        # Aceptamos postgresql://... y lo pasamos al driver psycopg 3.
        if v.startswith("postgresql://"):
            return "postgresql+psycopg://" + v[len("postgresql://"):]
        if v.startswith("postgres://"):
            return "postgresql+psycopg://" + v[len("postgres://"):]
        return v

    @property
    def origenes(self) -> list[str]:
        return [o.strip() for o in self.cors_allowed_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
