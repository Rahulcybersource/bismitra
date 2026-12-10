"""
BIS Mitra - Configuration Management
"""
import os
from functools import lru_cache
from typing import List, Optional, Dict
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Ensure localhost services (Qdrant, etc.) bypass any HTTP_PROXY/HTTPS_PROXY
_no_proxy = os.environ.get("NO_PROXY", "")
_local_hosts = ["localhost", "127.0.0.1"]
_existing = [h.strip() for h in _no_proxy.split(",") if h.strip()]
for _host in _local_hosts:
    if _host not in _existing:
        _existing.append(_host)
os.environ["NO_PROXY"] = ",".join(_existing)
os.environ["no_proxy"] = os.environ["NO_PROXY"]


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ===========================================
    # Application
    # ===========================================
    app_env: str = Field(default="development", alias="APP_ENV")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")
    api_host: str = Field(default="0.0.0.0", alias="API_HOST")
    api_port: int = Field(default=8000, alias="API_PORT")

    # ===========================================
    # LLM Provider (at least one required)
    # ===========================================
    gemini_api_key: Optional[str] = Field(default=None, alias="GEMINI_API_KEY")
    groq_api_key: Optional[str] = Field(default=None, alias="GROQ_API_KEY")
    openai_api_key: Optional[str] = Field(default=None, alias="OPENAI_API_KEY")

    # LLM Model Configuration (per-provider defaults)
    llm_provider: str = Field(default="groq", alias="LLM_PROVIDER")
    gemini_model: str = Field(default="gemini-3.5-flash-lite", alias="GEMINI_MODEL")
    groq_model: str = Field(default="openai/gpt-oss-120b", alias="GROQ_MODEL")
    openai_model: str = Field(default="gpt-4o-mini", alias="OPENAI_MODEL")
    llm_temperature: float = Field(default=0.1, alias="LLM_TEMPERATURE")
    llm_max_tokens: int = Field(default=4096, alias="LLM_MAX_TOKENS")

    # ===========================================
    # Vector Database (Qdrant)
    # ===========================================
    qdrant_url: str = Field(default="http://localhost:6333", alias="QDRANT_URL")
    qdrant_api_key: Optional[str] = Field(default=None, alias="QDRANT_API_KEY")
    qdrant_collection_standards: str = Field(
        default="bis_standards", alias="QDRANT_COLLECTION_STANDARDS"
    )
    qdrant_collection_cache: str = Field(
        default="bis_cache", alias="QDRANT_COLLECTION_CACHE"
    )

    # ===========================================
    # Structured Database
    # ===========================================
    database_url: str = Field(
        default="postgresql://bismitra:bismitra_dev@localhost:5432/bismitra",
        alias="DATABASE_URL",
    )

    # ===========================================
    # Cache (Redis)
    # ===========================================
    redis_url: str = Field(default="redis://localhost:6379/0", alias="REDIS_URL")

    # ===========================================
    # Embedding Model
    # ===========================================
    embedding_model: str = Field(
        default="sentence-transformers/all-MiniLM-L6-v2", alias="EMBEDDING_MODEL"
    )
    embedding_dim: int = Field(default=384, alias="EMBEDDING_DIM")
    reranker_model: str = Field(
        default="cross-encoder/ms-marco-MiniLM-L-6-v2", alias="RERANKER_MODEL"
    )

    # ===========================================
    # Multilingual / Translation (Bhashini)
    # ===========================================
    bhashini_user_id: Optional[str] = Field(default=None, alias="BHASHINI_USER_ID")
    bhashini_ulca_api_key: Optional[str] = Field(default=None, alias="BHASHINI_ULCA_API_KEY")
    bhashini_inference_api_key: Optional[str] = Field(default=None, alias="BHASHINI_INFERENCE_API_KEY")

    # Direct Dhruva inference URL (bypasses ULCA pipeline config discovery)
    bhashini_inference_url: str = Field(
        default="https://dhruva-api.bhashini.gov.in/services/inference/pipeline",
        alias="BHASHINI_INFERENCE_URL",
    )

    # NMT / Translation service ID (single model for all Indian languages + English)
    bhashini_nmt_service_id: str = Field(
        default="ai4bharat/indictrans-v2-all-gpu--t4",
        alias="BHASHINI_NMT_SERVICE_ID",
    )

    # TTS service IDs by language family
    bhashini_tts_service_id_indo_aryan: str = Field(
        default="ai4bharat/indic-tts-coqui-indo_aryan-gpu--t4",
        alias="BHASHINI_TTS_SERVICE_ID_INDO_ARYAN",
    )
    bhashini_tts_service_id_dravidian: str = Field(
        default="ai4bharat/indic-tts-coqui-dravidian-gpu--t4",
        alias="BHASHINI_TTS_SERVICE_ID_DRAVIDIAN",
    )
    bhashini_tts_service_id_misc: str = Field(
        default="ai4bharat/indic-tts-coqui-misc-gpu--t4",
        alias="BHASHINI_TTS_SERVICE_ID_MISC",
    )

    # ASR service IDs by language
    bhashini_asr_service_id_hi: str = Field(
        default="ai4bharat/conformer-hi-gpu--t4",
        alias="BHASHINI_ASR_SERVICE_ID_HI",
    )
    bhashini_asr_service_id_indo_aryan: str = Field(
        default="ai4bharat/conformer-multilingual-indo_aryan-gpu--t4",
        alias="BHASHINI_ASR_SERVICE_ID_INDO_ARYAN",
    )
    bhashini_asr_service_id_dravidian: str = Field(
        default="ai4bharat/conformer-multilingual-dravidian-gpu--t4",
        alias="BHASHINI_ASR_SERVICE_ID_DRAVIDIAN",
    )
    bhashini_asr_service_id_en: str = Field(
        default="ai4bharat/whisper-medium-en--gpu--t4",
        alias="BHASHINI_ASR_SERVICE_ID_EN",
    )

    # Legacy pipeline config (kept for backward compatibility)
    bhashini_pipeline_config_url: str = Field(
        default="https://meity-auth.ulcacontrib.org/ulca/apis/v0/model/getModelsPipeline",
        alias="BHASHINI_PIPELINE_CONFIG_URL",
    )
    translation_provider: str = Field(default="llm", alias="TRANSLATION_PROVIDER")

    # Supported languages (all 22 scheduled Indian languages + English)
    supported_languages: str = Field(
        default="en,hi,ta,bn,mr,gu,kn,ml,te,pa,or,as,ur,sa,mai,kok,doi,mni,ne,sd,sat,brx",
        alias="SUPPORTED_LANGUAGES",
    )

    @property
    def supported_languages_list(self) -> List[str]:
        return [lang.strip() for lang in self.supported_languages.split(",")]

    # ===========================================
    # Retrieval Settings
    # ===========================================
    top_k_dense: int = Field(default=20, alias="TOP_K_DENSE")
    top_k_sparse: int = Field(default=20, alias="TOP_K_SPARSE")
    top_k_hybrid: int = Field(default=30, alias="TOP_K_HYBRID")
    rerank_top_k: int = Field(default=15, alias="RERANK_TOP_K")
    retrieval_confidence_threshold: float = Field(
        default=0.3, alias="RETRIEVAL_CONFIDENCE_THRESHOLD"
    )

    # ===========================================
    # Semantic Cache Settings
    # ===========================================
    cache_similarity_threshold: float = Field(
        default=0.94, alias="CACHE_SIMILARITY_THRESHOLD"
    )
    cache_ttl_seconds: int = Field(default=86400, alias="CACHE_TTL_SECONDS")

    # ===========================================
    # BIS Portal URLs
    # ===========================================
    bis_standards_base_url: str = Field(
        default="https://www.bis.gov.in", alias="BIS_STANDARDS_BASE_URL"
    )
    bis_manakonline_url: str = Field(
        default="https://manakonline.bis.gov.in", alias="BIS_MANONLINE_URL"
    )
    bis_care_url: str = Field(
        default="https://www.biscare.gov.in", alias="BIS_CARE_URL"
    )
    bis_labs_search_url: str = Field(
        default="https://www.bis.gov.in/lab-recognized", alias="BIS_LABS_SEARCH_URL"
    )

    # ===========================================
    # Frontend
    # ===========================================
    frontend_url: str = Field(default="http://localhost:3000", alias="FRONTEND_URL")
    allowed_origins: str = Field(default="http://localhost:3000", alias="ALLOWED_ORIGINS")

    @property
    def allowed_origins_list(self) -> List[str]:
        """Parse comma-separated ALLOWED_ORIGINS into a list."""
        return [origin.strip() for origin in self.allowed_origins.split(",") if origin.strip()]

    # ===========================================
    # Computed Properties
    # ===========================================
    @property
    def is_development(self) -> bool:
        return self.app_env.lower() == "development"

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() == "production"

    @property
    def has_llm_key(self) -> bool:
        return bool(
            self.gemini_api_key or self.groq_api_key or self.openai_api_key
        )

    @property
    def primary_llm_provider(self) -> str:
        """Determine primary LLM provider based on available keys."""
        if self.gemini_api_key:
            return "gemini"
        elif self.groq_api_key:
            return "groq"
        elif self.openai_api_key:
            return "openai"
        return "none"

    @property
    def bhashini_configured(self) -> bool:
        """Check if Bhashini credentials are available for direct Dhruva inference."""
        return bool(self.bhashini_inference_api_key)

    @property
    def bhashini_pipeline_ids(self) -> Dict[str, str]:
        """Return task-specific pipeline IDs (legacy)."""
        return {
            "asr": self.bhashini_pipeline_id_asr,
            "tts": self.bhashini_pipeline_id_tts,
            "translation": self.bhashini_pipeline_id_nmt_primary,
            "translation_fallback": self.bhashini_pipeline_id_nmt_fallback,
        }

    # Language family classification for service ID routing
    _INDO_ARYAN = {"hi", "mr", "bn", "gu", "pa", "or", "as", "ne", "ur", "mai", "kok", "doi", "sd", "sa", "ks", "brx"}
    _DRAVIDIAN = {"ta", "te", "kn", "ml"}
    _MISC = {"en", "mni", "sat"}

    def _language_family(self, lang: str) -> str:
        """Determine language family for service ID routing."""
        if lang in self._INDO_ARYAN:
            return "indo_aryan"
        if lang in self._DRAVIDIAN:
            return "dravidian"
        return "misc"

    @property
    def bhashini_tts_service_ids(self) -> Dict[str, str]:
        """Return TTS service IDs by language family."""
        return {
            "indo_aryan": self.bhashini_tts_service_id_indo_aryan,
            "dravidian": self.bhashini_tts_service_id_dravidian,
            "misc": self.bhashini_tts_service_id_misc,
        }

    @property
    def bhashini_asr_service_ids(self) -> Dict[str, str]:
        """Return ASR service IDs by language/family."""
        return {
            "hi": self.bhashini_asr_service_id_hi,
            "indo_aryan": self.bhashini_asr_service_id_indo_aryan,
            "dravidian": self.bhashini_asr_service_id_dravidian,
            "en": self.bhashini_asr_service_id_en,
        }

    def get_tts_service_id(self, lang: str) -> str:
        """Get TTS service ID for a language."""
        family = self._language_family(lang)
        return self.bhashini_tts_service_ids.get(family, self.bhashini_tts_service_id_misc)

    def get_asr_service_id(self, lang: str) -> str:
        """Get ASR service ID for a language."""
        if lang == "hi":
            return self.bhashini_asr_service_id_hi
        if lang == "en":
            return self.bhashini_asr_service_id_en
        family = self._language_family(lang)
        return self.bhashini_asr_service_ids.get(family, self.bhashini_asr_service_id_indo_aryan)


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()


# Export commonly used settings
settings = get_settings()