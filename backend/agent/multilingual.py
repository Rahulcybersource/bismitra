"""
BIS Mitra - Multilingual Module
Language detection and translation with provider abstraction
"""
import os
from abc import ABC, abstractmethod
from typing import Optional, Dict, List, Any, Tuple
from dataclasses import dataclass
from enum import Enum

from langdetect import detect, detect_langs
from backend.config import settings


class SupportedLanguage(str, Enum):
    """Supported languages for BIS Mitra."""
    ENGLISH = "en"
    HINDI = "hi"
    TAMIL = "ta"
    BENGALI = "bn"
    MARATHI = "mr"


LANGUAGE_NAMES = {
    SupportedLanguage.ENGLISH: "English",
    SupportedLanguage.HINDI: "Hindi (हिंदी)",
    SupportedLanguage.TAMIL: "Tamil (தமிழ்)",
    SupportedLanguage.BENGALI: "Bengali (বাংলা)",
    SupportedLanguage.MARATHI: "Marathi (मराठी)",
}

LANGUAGE_NATIVE_NAMES = {
    SupportedLanguage.ENGLISH: "English",
    SupportedLanguage.HINDI: "हिंदी",
    SupportedLanguage.TAMIL: "தமிழ்",
    SupportedLanguage.BENGALI: "বাংলা",
    SupportedLanguage.MARATHI: "मराठी",
}


@dataclass
class TranslationResult:
    """Result of translation operation."""
    source_text: str
    translated_text: str
    source_language: str
    target_language: str
    provider: str
    confidence: Optional[float] = None


class TranslationProvider(ABC):
    """Abstract base class for translation providers."""

    @abstractmethod
    async def translate(
        self,
        text: str,
        target_language: str,
        source_language: Optional[str] = None,
    ) -> TranslationResult:
        """Translate text to target language."""
        pass

    @abstractmethod
    async def is_available(self) -> bool:
        """Check if provider is available."""
        pass


class LLMTranslationProvider(TranslationProvider):
    """Translation using LLM (Gemini/Groq/OpenAI)."""

    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None):
        self.api_key = api_key or settings.gemini_api_key
        self.model = model or settings.gemini_model
        self._client = None

    async def _get_client(self):
        """Lazy initialize LLM client."""
        if self._client is None:
            if self.api_key:
                try:
                    import google.generativeai as genai
                    genai.configure(api_key=self.api_key)
                    self._client = genai.GenerativeModel(self.model)
                except ImportError:
                    pass
        return self._client

    async def translate(
        self,
        text: str,
        target_language: str,
        source_language: Optional[str] = None,
    ) -> TranslationResult:
        """Translate using LLM."""
        client = await self._get_client()
        if not client:
            return TranslationResult(
                source_text=text,
                translated_text=text,
                source_language=source_language or "auto",
                target_language=target_language,
                provider="llm_unavailable",
                confidence=0.0,
            )

        # Build prompt
        lang_name = LANGUAGE_NAMES.get(SupportedLanguage(target_language), target_language)
        prompt = f"""Translate the following text to {lang_name}.
        {f'Source language: {source_language}' if source_language else ''}

        Text: {text}

        Translation (only the translated text, no explanations):"""

        try:
            response = await asyncio.to_thread(client.generate_content, prompt)
            translated = response.text.strip() if response.text else text

            return TranslationResult(
                source_text=text,
                translated_text=translated,
                source_language=source_language or "auto",
                target_language=target_language,
                provider="llm",
                confidence=0.9,
            )
        except Exception:
            return TranslationResult(
                source_text=text,
                translated_text=text,
                source_language=source_language or "auto",
                target_language=target_language,
                provider="llm_error",
                confidence=0.0,
            )

    async def is_available(self) -> bool:
        """Check if LLM provider is available."""
        return self.api_key is not None and await self._get_client() is not None


class BhashiniTranslationProvider(TranslationProvider):
    """Translation using Bhashini API."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        user_id: Optional[str] = None,
        base_url: str = "https://api.bhashini.gov.in",
    ):
        self.api_key = api_key or settings.bhashini_api_key
        self.user_id = user_id or settings.bhashini_user_id
        self.base_url = base_url
        self._session = None

    async def _get_session(self):
        """Get aiohttp session."""
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession()
        return self._session

    async def translate(
        self,
        text: str,
        target_language: str,
        source_language: Optional[str] = None,
    ) -> TranslationResult:
        """Translate using Bhashini API."""
        if not self.api_key or not self.user_id:
            return TranslationResult(
                source_text=text,
                translated_text=text,
                source_language=source_language or "auto",
                target_language=target_language,
                provider="bhashini_unconfigured",
                confidence=0.0,
            )

        # Map language codes to Bhashini format
        lang_map = {
            "en": "eng",
            "hi": "hin",
            "ta": "tam",
            "bn": "ben",
            "mr": "mar",
        }

        source_lang = lang_map.get(source_language or "en", "eng")
        target_lang = lang_map.get(target_language, "eng")

        try:
            session = await self._get_session()
            headers = {
                "Authorization": self.api_key,
                "Content-Type": "application/json",
            }

            payload = {
                "pipelineTasks": [{
                    "taskType": "translation",
                    "config": {
                        "language": {
                            "sourceLanguage": source_lang,
                            "targetLanguage": target_lang,
                        },
                        "serviceId": "ai4bharat/indictrans-v2-all-gpu--t4",
                    },
                }],
                "inputData": {
                    "input": [{
                        "source": text,
                    }],
                },
            }

            async with session.post(
                f"{self.base_url}/pipeline/compute",
                headers=headers,
                json=payload,
            ) as response:
                if response.status == 200:
                    result = await response.json()
                    translated = result["pipelineResponse"][0]["output"][0]["target"]
                    return TranslationResult(
                        source_text=text,
                        translated_text=translated,
                        source_language=source_language or "auto",
                        target_language=target_language,
                        provider="bhashini",
                        confidence=0.95,
                    )
        except Exception:
            pass

        return TranslationResult(
            source_text=text,
            translated_text=text,
            source_language=source_language or "auto",
            target_language=target_language,
            provider="bhashini_error",
            confidence=0.0,
        )

    async def is_available(self) -> bool:
        """Check if Bhashini provider is available."""
        return self.api_key is not None and self.user_id is not None


class MultilingualManager:
    """Manages language detection and translation with provider fallback."""

    def __init__(self):
        self.llm_provider = LLMTranslationProvider()
        self.bhashini_provider = BhashiniTranslationProvider()
        self._current_provider: Optional[TranslationProvider] = None

    def detect_language(self, text: str) -> Tuple[str, float]:
        """
        Detect language of text.

        Returns:
            Tuple of (language_code, confidence)
        """
        try:
            # Use langdetect
            lang = detect(text)
            # Get confidence from detect_langs
            langs = detect_langs(text)
            confidence = langs[0].prob if langs else 0.5

            # Handle common misclassifications between similar languages
            # Marathi and Hindi often get confused - both use Devanagari script
            # We check for Marathi-specific characters/words to improve detection
            if lang in ['mr', 'hi']:
                # Marathi-specific words/patterns
                marathi_markers = ['नमस्कार', 'जग', 'आहे', 'होते', 'करणार', 'मराठी', 'मी', 'तु']
                hindi_markers = ['नमस्ते', 'दुनिया', 'है', 'था', 'करेगा', 'हिंदी', 'मैं', 'तुम']

                text_lower = text.lower()
                marathi_score = sum(1 for w in marathi_markers if w in text_lower)
                hindi_score = sum(1 for w in hindi_markers if w in text_lower)

                if marathi_score > hindi_score:
                    return SupportedLanguage.MARATHI.value, max(confidence, 0.6)
                elif hindi_score > marathi_score:
                    return SupportedLanguage.HINDI.value, max(confidence, 0.6)
                # If equal or no markers, default to Hindi (more common)
                return SupportedLanguage.HINDI.value, 0.5

            # Map to supported languages
            if lang in [l.value for l in SupportedLanguage]:
                return lang, confidence
            return SupportedLanguage.ENGLISH.value, 0.5
        except Exception:
            return SupportedLanguage.ENGLISH.value, 0.5

    def is_supported(self, language: str) -> bool:
        """Check if language is supported."""
        return language in [l.value for l in SupportedLanguage]

    async def _get_best_provider(self) -> TranslationProvider:
        """Get the best available provider (Bhashini preferred if configured)."""
        if self._current_provider:
            if await self._current_provider.is_available():
                return self._current_provider

        # Try Bhashini first if configured
        if await self.bhashini_provider.is_available():
            self._current_provider = self.bhashini_provider
            return self._current_provider

        # Fallback to LLM
        self._current_provider = self.llm_provider
        return self._current_provider

    async def translate(
        self,
        text: str,
        target_language: str,
        source_language: Optional[str] = None,
    ) -> TranslationResult:
        """
        Translate text to target language with provider fallback.

        Args:
            text: Text to translate
            target_language: Target language code (en, hi, ta, bn, mr)
            source_language: Optional source language code

        Returns:
            TranslationResult with translated text
        """
        if not self.is_supported(target_language):
            return TranslationResult(
                source_text=text,
                translated_text=text,
                source_language=source_language or "auto",
                target_language=target_language,
                provider="unsupported",
                confidence=0.0,
            )

        # If target is English and source is detected as English, no translation needed
        if target_language == "en":
            detected_lang, _ = self.detect_language(text)
            if detected_lang == "en":
                return TranslationResult(
                    source_text=text,
                    translated_text=text,
                    source_language="en",
                    target_language="en",
                    provider="none",
                    confidence=1.0,
                )

        provider = await self._get_best_provider()
        return await provider.translate(text, target_language, source_language)

    async def translate_to_all(
        self,
        text: str,
        source_language: Optional[str] = None,
    ) -> Dict[str, TranslationResult]:
        """Translate text to all supported languages."""
        results = {}
        for lang in SupportedLanguage:
            if lang.value != (source_language or "en"):
                results[lang.value] = await self.translate(text, lang.value, source_language)
            else:
                results[lang.value] = TranslationResult(
                    source_text=text,
                    translated_text=text,
                    source_language=source_language or lang.value,
                    target_language=lang.value,
                    provider="none",
                    confidence=1.0,
                )
        return results

    def get_language_name(self, language: str, native: bool = False) -> str:
        """Get display name for language code."""
        lang_enum = SupportedLanguage(language) if language in [l.value for l in SupportedLanguage] else None
        if not lang_enum:
            return language
        if native:
            return LANGUAGE_NATIVE_NAMES.get(lang_enum, language)
        return LANGUAGE_NAMES.get(lang_enum, language)


# Global instance
_multilingual_manager: Optional[MultilingualManager] = None


def get_multilingual_manager() -> MultilingualManager:
    """Get global multilingual manager instance."""
    global _multilingual_manager
    if _multilingual_manager is None:
        _multilingual_manager = MultilingualManager()
    return _multilingual_manager