"""
BIS Mitra - Bhashini Direct Dhruva Inference Adapter
Executes single-task ASR, NMT (translation), and TTS requests directly against
Bhashini's Dhruva inference endpoint using BHASHINI_INFERENCE_API_KEY.
"""
import os
from dataclasses import dataclass
from enum import Enum
from typing import Any, Dict, List, Optional

import httpx
from backend.config import settings
from backend.observability.logging import get_logger

logger = get_logger(__name__)

DEFAULT_INFERENCE_URL = "https://dhruva-api.bhashini.gov.in/services/inference/pipeline"
DEFAULT_NMT_SERVICE_ID = "ai4bharat/indictrans-v2-all-gpu--t4"
DEFAULT_TTS_INDO_ARYAN_SERVICE_ID = "ai4bharat/indic-tts-coqui-indo_aryan-gpu--t4"
DEFAULT_TTS_DRAVIDIAN_SERVICE_ID = "ai4bharat/indic-tts-coqui-dravidian-gpu--t4"
DEFAULT_TTS_MISC_SERVICE_ID = "ai4bharat/indic-tts-coqui-misc-gpu--t4"
DEFAULT_ASR_HI_SERVICE_ID = "ai4bharat/conformer-hi-gpu--t4"
DEFAULT_ASR_INDO_ARYAN_SERVICE_ID = "ai4bharat/conformer-multilingual-indo_aryan-gpu--t4"
DEFAULT_ASR_DRAVIDIAN_SERVICE_ID = "ai4bharat/conformer-multilingual-dravidian-gpu--t4"
DEFAULT_ASR_EN_SERVICE_ID = "ai4bharat/whisper-medium-en--gpu--t4"

INDO_ARYAN_LANGS = {
    "hi", "mr", "bn", "gu", "pa", "or", "as", "ne", "ur",
    "mai", "kok", "doi", "sd", "sa", "ks", "brx",
}
DRAVIDIAN_LANGS = {"ta", "te", "kn", "ml"}


class BhashiniTask(str, Enum):
    """Bhashini pipeline tasks."""
    ASR = "asr"
    TTS = "tts"
    TRANSLATION = "translation"
    NER = "ner"
    TRANSLITERATION = "transliteration"
    OCR = "ocr"
    TLD = "tld"


class BhashiniLanguage(str, Enum):
    """Supported Bhashini languages - All 22 scheduled Indian languages + English."""
    EN = "en"
    HI = "hi"
    TA = "ta"
    BN = "bn"
    MR = "mr"
    GU = "gu"
    KN = "kn"
    ML = "ml"
    TE = "te"
    PA = "pa"
    OR = "or"
    AS = "as"
    UR = "ur"
    KS = "ks"
    SA = "sa"
    MAI = "mai"
    KOK = "kok"
    DOI = "doi"
    MNI = "mni"
    NE = "ne"
    SD = "sd"
    SAT = "sat"
    BRX = "brx"


LANGUAGE_METADATA: Dict[str, Dict[str, Any]] = {
    "en": {"name": "English", "native": "English", "bcp47": "en-IN", "flag": "🇮🇳", "asr": True, "nmt": True, "tts": True},
    "hi": {"name": "Hindi", "native": "हिन्दी", "bcp47": "hi-IN", "flag": "🇮🇳", "asr": True, "nmt": True, "tts": True},
    "ta": {"name": "Tamil", "native": "தமிழ்", "bcp47": "ta-IN", "flag": "🇮🇳", "asr": True, "nmt": True, "tts": True},
    "bn": {"name": "Bengali", "native": "বাংলা", "bcp47": "bn-IN", "flag": "🇮🇳", "asr": True, "nmt": True, "tts": True},
    "mr": {"name": "Marathi", "native": "मराठी", "bcp47": "mr-IN", "flag": "🇮🇳", "asr": True, "nmt": True, "tts": True},
    "gu": {"name": "Gujarati", "native": "ગુજરાતી", "bcp47": "gu-IN", "flag": "🇮🇳", "asr": True, "nmt": True, "tts": True},
    "kn": {"name": "Kannada", "native": "ಕನ್ನಡ", "bcp47": "kn-IN", "flag": "🇮🇳", "asr": True, "nmt": True, "tts": True},
    "ml": {"name": "Malayalam", "native": "മലയാളം", "bcp47": "ml-IN", "flag": "🇮🇳", "asr": True, "nmt": True, "tts": True},
    "te": {"name": "Telugu", "native": "తెలుగు", "bcp47": "te-IN", "flag": "🇮🇳", "asr": True, "nmt": True, "tts": True},
    "pa": {"name": "Punjabi", "native": "ਪੰਜਾਬੀ", "bcp47": "pa-IN", "flag": "🇮🇳", "asr": True, "nmt": True, "tts": True},
    "or": {"name": "Odia", "native": "ଓଡ଼ିଆ", "bcp47": "or-IN", "flag": "🇮🇳", "asr": True, "nmt": True, "tts": True},
    "as": {"name": "Assamese", "native": "অসমীয়া", "bcp47": "as-IN", "flag": "🇮🇳", "asr": True, "nmt": True, "tts": True},
    "ur": {"name": "Urdu", "native": "اردو", "bcp47": "ur-IN", "flag": "🇮🇳", "asr": True, "nmt": True, "tts": True},
    "ks": {"name": "Kashmiri", "native": "کٲشُر", "bcp47": "ks-IN", "flag": "🇮🇳", "asr": False, "nmt": True, "tts": False},
    "sa": {"name": "Sanskrit", "native": "संस्कृतम्", "bcp47": "sa-IN", "flag": "🇮🇳", "asr": False, "nmt": True, "tts": False},
    "mai": {"name": "Maithili", "native": "मैथिली", "bcp47": "mai-IN", "flag": "🇮🇳", "asr": False, "nmt": True, "tts": False},
    "kok": {"name": "Konkani", "native": "कोंकणी", "bcp47": "kok-IN", "flag": "🇮🇳", "asr": False, "nmt": True, "tts": False},
    "doi": {"name": "Dogri", "native": "डोगरी", "bcp47": "doi-IN", "flag": "🇮🇳", "asr": False, "nmt": True, "tts": False},
    "mni": {"name": "Manipuri", "native": "মৈতৈলোন্", "bcp47": "mni-IN", "flag": "🇮🇳", "asr": False, "nmt": True, "tts": False},
    "ne": {"name": "Nepali", "native": "नेपाली", "bcp47": "ne-IN", "flag": "🇮🇳", "asr": True, "nmt": True, "tts": True},
    "sd": {"name": "Sindhi", "native": "سنڌي", "bcp47": "sd-IN", "flag": "🇮🇳", "asr": False, "nmt": True, "tts": False},
    "sat": {"name": "Santali", "native": "ᱥᱟᱱᱛᱟᱲᱤ", "bcp47": "sat-IN", "flag": "🇮🇳", "asr": False, "nmt": True, "tts": False},
    "brx": {"name": "Bodo", "native": "बड़ो", "bcp47": "brx-IN", "flag": "🇮🇳", "asr": False, "nmt": True, "tts": False},
}


@dataclass
class BhashiniConfig:
    """Direct Dhruva inference configuration."""
    inference_api_key: str
    user_id: Optional[str] = None
    ulca_api_key: Optional[str] = None
    base_url: str = DEFAULT_INFERENCE_URL
    nmt_service_id: str = DEFAULT_NMT_SERVICE_ID
    tts_indo_aryan_service_id: str = DEFAULT_TTS_INDO_ARYAN_SERVICE_ID
    tts_dravidian_service_id: str = DEFAULT_TTS_DRAVIDIAN_SERVICE_ID
    tts_misc_service_id: str = DEFAULT_TTS_MISC_SERVICE_ID
    asr_hi_service_id: str = DEFAULT_ASR_HI_SERVICE_ID
    asr_indo_aryan_service_id: str = DEFAULT_ASR_INDO_ARYAN_SERVICE_ID
    asr_dravidian_service_id: str = DEFAULT_ASR_DRAVIDIAN_SERVICE_ID
    asr_en_service_id: str = DEFAULT_ASR_EN_SERVICE_ID

    @property
    def headers(self) -> Dict[str, str]:
        return {
            "Content-Type": "application/json",
            "Authorization": self.inference_api_key,
        }


@dataclass
class STTResult:
    """Speech-to-Text result."""
    text: str
    language: str
    confidence: float
    is_final: bool


@dataclass
class TTSResult:
    """Text-to-Speech result."""
    audio_base64: str
    audio_format: str = "wav"
    sample_rate: int = 16000


class BhashiniService:
    """Direct Dhruva inference client with fallback to browser Web Speech API."""

    def __init__(self):
        self.config: Optional[BhashiniConfig] = None
        self._client: Optional[httpx.AsyncClient] = None
        self._initialize_config()

    def _initialize_config(self) -> None:
        """Initialize direct inference config from settings/environment."""
        inference_api_key = (
            getattr(settings, "bhashini_inference_api_key", None)
            or os.getenv("BHASHINI_INFERENCE_API_KEY")
        )
        user_id = getattr(settings, "bhashini_user_id", None) or os.getenv("BHASHINI_USER_ID")
        ulca_api_key = getattr(settings, "bhashini_ulca_api_key", None) or os.getenv("BHASHINI_ULCA_API_KEY")
        base_url = (
            getattr(settings, "bhashini_inference_url", None)
            or os.getenv("BHASHINI_INFERENCE_URL")
            or DEFAULT_INFERENCE_URL
        )

        if inference_api_key:
            self.config = BhashiniConfig(
                inference_api_key=inference_api_key,
                user_id=user_id,
                ulca_api_key=ulca_api_key,
                base_url=base_url,
                nmt_service_id=os.getenv("BHASHINI_NMT_SERVICE_ID", DEFAULT_NMT_SERVICE_ID),
                tts_indo_aryan_service_id=os.getenv("BHASHINI_TTS_INDO_ARYAN_SERVICE_ID", DEFAULT_TTS_INDO_ARYAN_SERVICE_ID),
                tts_dravidian_service_id=os.getenv("BHASHINI_TTS_DRAVIDIAN_SERVICE_ID", DEFAULT_TTS_DRAVIDIAN_SERVICE_ID),
                tts_misc_service_id=os.getenv("BHASHINI_TTS_MISC_SERVICE_ID", DEFAULT_TTS_MISC_SERVICE_ID),
                asr_hi_service_id=os.getenv("BHASHINI_ASR_HI_SERVICE_ID", DEFAULT_ASR_HI_SERVICE_ID),
                asr_indo_aryan_service_id=os.getenv("BHASHINI_ASR_INDO_ARYAN_SERVICE_ID", DEFAULT_ASR_INDO_ARYAN_SERVICE_ID),
                asr_dravidian_service_id=os.getenv("BHASHINI_ASR_DRAVIDIAN_SERVICE_ID", DEFAULT_ASR_DRAVIDIAN_SERVICE_ID),
                asr_en_service_id=os.getenv("BHASHINI_ASR_EN_SERVICE_ID", DEFAULT_ASR_EN_SERVICE_ID),
            )
            logger.info("Bhashini service configured for direct Dhruva inference")
        else:
            logger.info("BHASHINI_INFERENCE_API_KEY not configured - will use browser Web Speech API fallback")

    @property
    def is_configured(self) -> bool:
        return self.config is not None

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=60.0)
        return self._client

    async def close(self) -> None:
        if self._client:
            await self._client.aclose()
            self._client = None

    def _resolve_tts_service_id(self, language: str) -> str:
        assert self.config is not None
        lang = language.lower().split("-")[0]
        if lang in INDO_ARYAN_LANGS:
            return self.config.tts_indo_aryan_service_id
        if lang in DRAVIDIAN_LANGS:
            return self.config.tts_dravidian_service_id
        return self.config.tts_misc_service_id

    def _resolve_asr_service_id(self, language: str) -> str:
        assert self.config is not None
        lang = language.lower().split("-")[0]
        if lang == "en":
            return self.config.asr_en_service_id
        if lang == "hi":
            return self.config.asr_hi_service_id
        if lang in INDO_ARYAN_LANGS:
            return self.config.asr_indo_aryan_service_id
        if lang in DRAVIDIAN_LANGS:
            return self.config.asr_dravidian_service_id
        return self.config.asr_en_service_id

    async def _run_single_task(
        self,
        task_type: str,
        task_config: Dict[str, Any],
        input_data: Dict[str, Any],
    ) -> Optional[Dict[str, Any]]:
        """Execute a single task against Dhruva inference pipeline."""
        if not self.config:
            return None

        try:
            client = await self._get_client()
            payload = {
                "pipelineTasks": [
                    {
                        "taskType": task_type,
                        "config": task_config,
                    }
                ],
                "inputData": input_data,
            }
            response = await client.post(
                self.config.base_url,
                headers=self.config.headers,
                json=payload,
            )
            response.raise_for_status()
            return response.json()
        except Exception as exc:
            logger.warning(f"Bhashini direct {task_type} call failed: {exc}")
            return None

    async def translate(
        self,
        text: str,
        source_language: str,
        target_language: str,
    ) -> Optional[str]:
        """Translate text using single-task Dhruva NMT inference."""
        if not self.is_configured or not text.strip():
            return None

        if source_language == target_language:
            return text

        assert self.config is not None
        data = await self._run_single_task(
            task_type="translation",
            task_config={
                "language": {
                    "sourceLanguage": source_language,
                    "targetLanguage": target_language,
                },
                "serviceId": self.config.nmt_service_id,
            },
            input_data={"input": [{"source": text}]},
        )
        if not data:
            return None

        for task_resp in data.get("pipelineResponse", []):
            if task_resp.get("taskType") == "translation":
                for item in task_resp.get("output", []):
                    target = item.get("target", "")
                    if target:
                        return target

        return None

    async def text_to_speech(
        self,
        text: str,
        language: str = "hi",
        speaker: str = "female",
        translate_from_en: bool = False,
        source_language: str = "en",
    ) -> Optional[TTSResult]:
        """Convert text to speech using single-task Dhruva TTS inference."""
        if not self.is_configured or not text.strip():
            return None

        assert self.config is not None
        spoken_text = text

        if translate_from_en and source_language != language:
            translated = await self.translate(text, source_language, language)
            if not translated:
                return None
            spoken_text = translated

        service_id = self._resolve_tts_service_id(language)
        data = await self._run_single_task(
            task_type="tts",
            task_config={
                "language": {"sourceLanguage": language},
                "serviceId": service_id,
                "gender": speaker,
            },
            input_data={"input": [{"source": spoken_text}]},
        )
        if not data:
            return None

        for task_resp in data.get("pipelineResponse", []):
            if task_resp.get("taskType") == "tts":
                for audio_item in task_resp.get("audio", []):
                    audio_content = audio_item.get("audioContent", "")
                    if audio_content:
                        return TTSResult(
                            audio_base64=audio_content,
                            audio_format="wav",
                            sample_rate=16000,
                        )
                for out_item in task_resp.get("output", []):
                    audio_content = out_item.get("audioContent", "")
                    if audio_content:
                        return TTSResult(
                            audio_base64=audio_content,
                            audio_format="wav",
                            sample_rate=16000,
                        )

        return None

    async def speech_to_text(
        self,
        audio_base64: str,
        language: str = "hi",
        audio_format: str = "wav",
        sample_rate: int = 16000,
        translate_to_en: bool = False,
    ) -> Optional[STTResult]:
        """Convert speech to text using single-task Dhruva ASR inference."""
        if not self.is_configured or not audio_base64.strip():
            return None

        assert self.config is not None
        service_id = self._resolve_asr_service_id(language)
        data = await self._run_single_task(
            task_type="asr",
            task_config={
                "language": {"sourceLanguage": language},
                "serviceId": service_id,
                "audioFormat": audio_format,
                "samplingRate": sample_rate,
            },
            input_data={"audio": [{"audioContent": audio_base64}]},
        )
        if not data:
            return None

        transcript = ""
        for task_resp in data.get("pipelineResponse", []):
            if task_resp.get("taskType") == "asr":
                for out_item in task_resp.get("output", []):
                    src = out_item.get("source", "")
                    if src:
                        transcript = src
                        break

        if not transcript:
            return None

        final_text = transcript
        final_lang = language
        if translate_to_en and language != "en":
            en_text = await self.translate(transcript, language, "en")
            if en_text:
                final_text = en_text
                final_lang = "en"

        return STTResult(
            text=final_text,
            language=final_lang,
            confidence=0.9,
            is_final=True,
        )


# Global service instance
_bhashini_service: Optional[BhashiniService] = None


def get_bhashini_service() -> BhashiniService:
    """Get or create Bhashini service instance."""
    global _bhashini_service
    if _bhashini_service is None:
        _bhashini_service = BhashiniService()
    return _bhashini_service


def get_supported_bhashini_languages() -> List[Dict[str, Any]]:
    """Get list of supported languages for Bhashini/Web Speech."""
    supported = settings.supported_languages_list
    result = []

    for code in supported:
        meta = LANGUAGE_METADATA.get(code, {})
        if meta:
            result.append({
                "code": code,
                "name": meta.get("name", code),
                "native": meta.get("native", code),
                "bcp47": meta.get("bcp47", f"{code}-IN"),
                "flag": meta.get("flag", "🇮🇳"),
                "has_asr": meta.get("asr", False),
                "has_nmt": meta.get("nmt", False),
                "has_tts": meta.get("tts", False),
                "web_speech": meta.get("bcp47", f"{code}-IN"),
                "bhashini": code,
            })

    return result


def get_web_speech_language(bcp47_code: str) -> str:
    """Convert BCP-47 code to Web Speech API language code."""
    for _, meta in LANGUAGE_METADATA.items():
        if meta.get("bcp47", "").lower() == bcp47_code.lower():
            return meta["bcp47"]
    return "en-IN"


def get_language_capabilities(language_code: str) -> Dict[str, bool]:
    """Get capabilities for a specific language."""
    meta = LANGUAGE_METADATA.get(language_code, {})
    return {
        "asr": meta.get("asr", False),
        "nmt": meta.get("nmt", False),
        "tts": meta.get("tts", False),
    }
