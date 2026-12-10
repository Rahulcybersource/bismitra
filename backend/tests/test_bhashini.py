"""
BIS Mitra - Bhashini Integration Tests (Direct Dhruva Inference)
Tests for language registry, direct inference payloads, language-family serviceId routing,
single-task execution, and graceful fallback on upstream errors.
"""
import pytest
import os
import httpx
from unittest.mock import AsyncMock, MagicMock, patch, PropertyMock
from backend.services.bhashini import (
    BhashiniService,
    get_bhashini_service,
    get_supported_bhashini_languages,
    get_web_speech_language,
    get_language_capabilities,
    LANGUAGE_METADATA,
    STTResult,
    TTSResult,
    BhashiniConfig,
)
from backend.config import settings


class TestLanguageRegistry:
    """Tests for language registry completeness."""

    def test_all_22_scheduled_languages_present(self):
        """Verify all 22 scheduled Indian languages + English are registered."""
        scheduled_languages = [
            "hi", "ta", "bn", "mr", "gu", "kn", "ml", "te", "pa", "or",
            "as", "ur", "sa", "mai", "kok", "doi", "mni", "ne", "sd", "sat", "brx"
        ]
        for lang in scheduled_languages:
            assert lang in LANGUAGE_METADATA, f"Missing scheduled language: {lang}"

    def test_english_present(self):
        """Verify English is registered."""
        assert "en" in LANGUAGE_METADATA

    def test_language_metadata_complete(self):
        """Verify each language has required metadata fields."""
        required_fields = ["name", "native", "bcp47", "flag", "asr", "nmt", "tts"]
        for code, meta in LANGUAGE_METADATA.items():
            for field in required_fields:
                assert field in meta, f"Language {code} missing field: {field}"
            assert meta["bcp47"].endswith("-IN"), f"Invalid BCP-47 for {code}: {meta['bcp47']}"

    def test_supported_languages_list_from_settings(self):
        """Verify settings returns all 23 languages."""
        langs = settings.supported_languages_list
        assert len(langs) == 23, f"Expected 23 languages, got {len(langs)}: {langs}"
        assert "en" in langs
        assert "hi" in langs
        assert "ta" in langs

    def test_get_supported_bhashini_languages_structure(self):
        """Verify API response structure for languages endpoint."""
        languages = get_supported_bhashini_languages()
        assert len(languages) == 23
        for lang in languages:
            assert "code" in lang
            assert "name" in lang
            assert "native" in lang
            assert "bcp47" in lang
            assert "flag" in lang
            assert "has_asr" in lang
            assert "has_nmt" in lang
            assert "has_tts" in lang
            assert "web_speech" in lang
            assert "bhashini" in lang

    def test_web_speech_language_mapping(self):
        """Verify BCP-47 to Web Speech language mapping."""
        assert get_web_speech_language("hi-IN") == "hi-IN"
        assert get_web_speech_language("ta-IN") == "ta-IN"
        assert get_web_speech_language("en-IN") == "en-IN"
        # Unknown falls back to en-IN
        assert get_web_speech_language("fr-FR") == "en-IN"

    def test_language_capabilities(self):
        """Verify capability flags for major languages."""
        # Major languages should have all capabilities
        for code in ["hi", "ta", "bn", "mr", "gu", "kn", "ml", "te", "pa", "or", "as", "ur"]:
            caps = get_language_capabilities(code)
            assert caps["asr"] is True, f"{code} should have ASR"
            assert caps["nmt"] is True, f"{code} should have NMT"
            assert caps["tts"] is True, f"{code} should have TTS"

        # Sanskrit and others may not have ASR/TTS
        sa_caps = get_language_capabilities("sa")
        assert sa_caps["nmt"] is True, "Sanskrit should have NMT"


class TestLanguageFamilyRouting:
    """Tests for language family detection and service ID routing."""

    def test_indo_aryan_language_family(self):
        """Test Indo-Aryan language classification."""
        indo_aryan = {"hi", "mr", "bn", "gu", "pa", "or", "as", "ne", "ur", "mai", "kok", "doi", "sd", "sa", "ks", "brx"}
        for lang in indo_aryan:
            assert settings._language_family(lang) == "indo_aryan", f"{lang} should be Indo-Aryan"

    def test_dravidian_language_family(self):
        """Test Dravidian language classification."""
        dravidian = {"ta", "te", "kn", "ml"}
        for lang in dravidian:
            assert settings._language_family(lang) == "dravidian", f"{lang} should be Dravidian"

    def test_misc_language_family(self):
        """Test Misc (English + others) language classification."""
        misc = {"en", "mni", "sat"}
        for lang in misc:
            assert settings._language_family(lang) == "misc", f"{lang} should be misc"

    def test_tts_service_id_routing_indo_aryan(self):
        """Test TTS service ID for Indo-Aryan languages."""
        service_id = settings.get_tts_service_id("hi")
        assert service_id == settings.bhashini_tts_service_id_indo_aryan

        for lang in ["mr", "bn", "gu", "pa", "or", "as", "ne", "ur"]:
            assert settings.get_tts_service_id(lang) == settings.bhashini_tts_service_id_indo_aryan

    def test_tts_service_id_routing_dravidian(self):
        """Test TTS service ID for Dravidian languages."""
        for lang in ["ta", "te", "kn", "ml"]:
            assert settings.get_tts_service_id(lang) == settings.bhashini_tts_service_id_dravidian

    def test_tts_service_id_routing_misc(self):
        """Test TTS service ID for misc languages."""
        for lang in ["en", "mni", "sat"]:
            assert settings.get_tts_service_id(lang) == settings.bhashini_tts_service_id_misc

    def test_asr_service_id_routing(self):
        """Test ASR service ID routing."""
        # Hindi has dedicated model
        assert settings.get_asr_service_id("hi") == settings.bhashini_asr_service_id_hi

        # English has dedicated model
        assert settings.get_asr_service_id("en") == settings.bhashini_asr_service_id_en

        # Other Indo-Aryan
        for lang in ["mr", "bn", "gu", "pa", "or", "as", "ne", "ur"]:
            assert settings.get_asr_service_id(lang) == settings.bhashini_asr_service_id_indo_aryan

        # Dravidian
        for lang in ["ta", "te", "kn", "ml"]:
            assert settings.get_asr_service_id(lang) == settings.bhashini_asr_service_id_dravidian


class TestDirectInferencePayloads:
    """Tests for direct Dhruva inference single-task payloads."""

    @pytest.fixture
    def mock_service(self):
        """Create a BhashiniService with mocked config and HTTP client."""
        # Create service without triggering real config initialization
        service = BhashiniService.__new__(BhashiniService)
        service.config = BhashiniConfig(
            inference_api_key="test-inference-key",
            base_url="https://test.example.com/inference",
            nmt_service_id="ai4bharat/indictrans-v2-all-gpu--t4",
            tts_indo_aryan_service_id=settings.bhashini_tts_service_id_indo_aryan,
            tts_dravidian_service_id=settings.bhashini_tts_service_id_dravidian,
            tts_misc_service_id=settings.bhashini_tts_service_id_misc,
            asr_hi_service_id=settings.bhashini_asr_service_id_hi,
            asr_indo_aryan_service_id=settings.bhashini_asr_service_id_indo_aryan,
            asr_dravidian_service_id=settings.bhashini_asr_service_id_dravidian,
            asr_en_service_id=settings.bhashini_asr_service_id_en,
        )
        service._client = None
        return service

    @pytest.mark.asyncio
    async def test_translation_single_task_payload(self, mock_service):
        """Test translation uses single-task payload with correct service ID."""
        with patch.object(mock_service, '_get_client') as mock_get_client:
            mock_client = AsyncMock()
            mock_get_client.return_value = mock_client

            mock_response = MagicMock()
            mock_response.json.return_value = {
                "pipelineResponse": [{
                    "taskType": "translation",
                    "output": [{"target": "Hello world"}]
                }]
            }
            mock_response.raise_for_status = MagicMock()
            mock_client.post.return_value = mock_response

            result = await mock_service.translate("नमस्ते दुनिया", "hi", "en")

            assert result == "Hello world"

            # Verify single-task payload
            call_args = mock_client.post.call_args
            assert call_args is not None
            payload = call_args.kwargs.get("json", {})
            assert "pipelineTasks" in payload
            assert len(payload["pipelineTasks"]) == 1
            task = payload["pipelineTasks"][0]
            assert task["taskType"] == "translation"
            assert task["config"]["serviceId"] == "ai4bharat/indictrans-v2-all-gpu--t4"
            assert task["config"]["language"]["sourceLanguage"] == "hi"
            assert task["config"]["language"]["targetLanguage"] == "en"

            # Verify input data
            assert payload["inputData"]["input"][0]["source"] == "नमस्ते दुनिया"

            # Verify headers (Authorization with raw key, no Bearer)
            headers = call_args.kwargs.get("headers", {})
            assert headers["Authorization"] == mock_service.config.inference_api_key
            assert headers["Content-Type"] == "application/json"

    @pytest.mark.asyncio
    async def test_tts_single_task_payload_indo_aryan(self, mock_service):
        """Test TTS single-task payload for Indo-Aryan language."""
        with patch.object(mock_service, '_get_client') as mock_get_client:
            mock_client = AsyncMock()
            mock_get_client.return_value = mock_client

            mock_response = MagicMock()
            mock_response.json.return_value = {
                "pipelineResponse": [{
                    "taskType": "tts",
                    "output": [{"audioContent": "base64audio=="}]
                }]
            }
            mock_response.raise_for_status = MagicMock()
            mock_client.post.return_value = mock_response

            result = await mock_service.text_to_speech("नमस्ते", "hi", "female")

            assert result is not None
            assert result.audio_base64 == "base64audio=="

            # Verify payload
            call_args = mock_client.post.call_args
            payload = call_args.kwargs.get("json", {})
            assert len(payload["pipelineTasks"]) == 1
            task = payload["pipelineTasks"][0]
            assert task["taskType"] == "tts"
            assert task["config"]["serviceId"] == settings.bhashini_tts_service_id_indo_aryan
            assert task["config"]["language"]["sourceLanguage"] == "hi"
            assert task["config"]["gender"] == "female"

    @pytest.mark.asyncio
    async def test_tts_single_task_payload_dravidian(self, mock_service):
        """Test TTS single-task payload for Dravidian language."""
        with patch.object(mock_service, '_get_client') as mock_get_client:
            mock_client = AsyncMock()
            mock_get_client.return_value = mock_client

            mock_response = MagicMock()
            mock_response.json.return_value = {
                "pipelineResponse": [{
                    "taskType": "tts",
                    "output": [{"audioContent": "base64audio=="}]
                }]
            }
            mock_response.raise_for_status = MagicMock()
            mock_client.post.return_value = mock_response

            result = await mock_service.text_to_speech("வணக்கம்", "ta", "female")

            assert result is not None

            # Verify Dravidian service ID used
            call_args = mock_client.post.call_args
            payload = call_args.kwargs.get("json", {})
            task = payload["pipelineTasks"][0]
            assert task["config"]["serviceId"] == settings.bhashini_tts_service_id_dravidian

    @pytest.mark.asyncio
    async def test_asr_single_task_payload(self, mock_service):
        """Test ASR single-task payload."""
        with patch.object(mock_service, '_get_client') as mock_get_client:
            mock_client = AsyncMock()
            mock_get_client.return_value = mock_client

            mock_response = MagicMock()
            mock_response.json.return_value = {
                "pipelineResponse": [{
                    "taskType": "asr",
                    "output": [{"source": "नमस्ते"}]
                }]
            }
            mock_response.raise_for_status = MagicMock()
            mock_client.post.return_value = mock_response

            result = await mock_service.speech_to_text("base64audio", "hi")

            assert result is not None
            assert result.text == "नमस्ते"

            # Verify payload
            call_args = mock_client.post.call_args
            payload = call_args.kwargs.get("json", {})
            assert len(payload["pipelineTasks"]) == 1
            task = payload["pipelineTasks"][0]
            assert task["taskType"] == "asr"
            assert task["config"]["serviceId"] == settings.bhashini_asr_service_id_hi
            assert task["config"]["language"]["sourceLanguage"] == "hi"
            assert task["config"]["audioFormat"] == "wav"
            assert task["config"]["samplingRate"] == 16000

            # Verify input data structure
            assert payload["inputData"]["audio"][0]["audioContent"] == "base64audio"

    @pytest.mark.asyncio
    async def test_translation_fallback_not_called_in_single_task(self, mock_service):
        """Verify translation doesn't attempt fallback pipeline in single-task mode."""
        with patch.object(mock_service, '_get_client') as mock_get_client:
            mock_client = AsyncMock()
            mock_get_client.return_value = mock_client

            mock_response = MagicMock()
            mock_response.json.return_value = {
                "pipelineResponse": [{
                    "taskType": "translation",
                    "output": [{"target": "Hello"}]
                }]
            }
            mock_response.raise_for_status = MagicMock()
            mock_client.post.return_value = mock_response

            result = await mock_service.translate("नमस्ते", "hi", "en")
            assert result == "Hello"

            # Only one call should be made (no fallback)
            assert mock_client.post.call_count == 1


class TestChainedOperations:
    """Tests for chained operations (translate + TTS, ASR + translate)."""

    @pytest.fixture
    def mock_service(self):
        """Create a BhashiniService with mocked config and HTTP client."""
        service = BhashiniService.__new__(BhashiniService)
        service.config = BhashiniConfig(
            inference_api_key="test-inference-key",
            base_url="https://test.example.com/inference",
            nmt_service_id="ai4bharat/indictrans-v2-all-gpu--t4",
            tts_indo_aryan_service_id=settings.bhashini_tts_service_id_indo_aryan,
            tts_dravidian_service_id=settings.bhashini_tts_service_id_dravidian,
            tts_misc_service_id=settings.bhashini_tts_service_id_misc,
            asr_hi_service_id=settings.bhashini_asr_service_id_hi,
            asr_indo_aryan_service_id=settings.bhashini_asr_service_id_indo_aryan,
            asr_dravidian_service_id=settings.bhashini_asr_service_id_dravidian,
            asr_en_service_id=settings.bhashini_asr_service_id_en,
        )
        service._client = None
        return service

    @pytest.mark.asyncio
    async def test_tts_with_translate_from_en(self, mock_service):
        """Test TTS with translate_from_en=True runs translation then TTS."""
        call_count = 0
        translation_called = False
        tts_called = False

        async def mock_post(*args, **kwargs):
            nonlocal call_count, translation_called, tts_called
            call_count += 1
            payload = kwargs.get("json", {})
            task_type = payload["pipelineTasks"][0]["taskType"]

            mock_response = MagicMock()
            if task_type == "translation":
                translation_called = True
                mock_response.json.return_value = {
                    "pipelineResponse": [{
                        "taskType": "translation",
                        "output": [{"target": "नमस्ते दुनिया"}]
                    }]
                }
            elif task_type == "tts":
                tts_called = True
                mock_response.json.return_value = {
                    "pipelineResponse": [{
                        "taskType": "tts",
                        "output": [{"audioContent": "base64audio=="}]
                    }]
                }
            mock_response.raise_for_status = MagicMock()
            return mock_response

        with patch.object(mock_service, '_get_client') as mock_get_client:
            mock_client = AsyncMock()
            mock_get_client.return_value = mock_client
            mock_client.post.side_effect = mock_post

            result = await mock_service.text_to_speech(
                "Hello world", "hi", "female",
                translate_from_en=True, source_language="en"
            )

            assert result is not None
            assert translation_called
            assert tts_called
            assert call_count == 2  # Two separate calls

    @pytest.mark.asyncio
    async def test_stt_with_translate_to_en(self, mock_service):
        """Test STT with translate_to_en=True runs ASR then translation."""
        call_count = 0
        asr_called = False
        translation_called = False

        async def mock_post(*args, **kwargs):
            nonlocal call_count, asr_called, translation_called
            call_count += 1
            payload = kwargs.get("json", {})
            task_type = payload["pipelineTasks"][0]["taskType"]

            mock_response = MagicMock()
            if task_type == "asr":
                asr_called = True
                mock_response.json.return_value = {
                    "pipelineResponse": [{
                        "taskType": "asr",
                        "output": [{"source": "नमस्ते दुनिया"}]
                    }]
                }
            elif task_type == "translation":
                translation_called = True
                mock_response.json.return_value = {
                    "pipelineResponse": [{
                        "taskType": "translation",
                        "output": [{"target": "Hello world"}]
                    }]
                }
            mock_response.raise_for_status = MagicMock()
            return mock_response

        with patch.object(mock_service, '_get_client') as mock_get_client:
            mock_client = AsyncMock()
            mock_get_client.return_value = mock_client
            mock_client.post.side_effect = mock_post

            result = await mock_service.speech_to_text(
                "base64audio", "hi", translate_to_en=True
            )

            assert result is not None
            assert result.text == "Hello world"
            assert result.language == "en"
            assert asr_called
            assert translation_called
            assert call_count == 2  # Two separate calls


class TestGracefulFallback:
    """Tests for graceful fallback on upstream errors."""

    @pytest.fixture
    def mock_service(self):
        """Create a BhashiniService with mocked config and HTTP client."""
        service = BhashiniService.__new__(BhashiniService)
        service.config = BhashiniConfig(
            inference_api_key="test-inference-key",
            base_url="https://test.example.com/inference",
            nmt_service_id="ai4bharat/indictrans-v2-all-gpu--t4",
            tts_indo_aryan_service_id=settings.bhashini_tts_service_id_indo_aryan,
            tts_dravidian_service_id=settings.bhashini_tts_service_id_dravidian,
            tts_misc_service_id=settings.bhashini_tts_service_id_misc,
            asr_hi_service_id=settings.bhashini_asr_service_id_hi,
            asr_indo_aryan_service_id=settings.bhashini_asr_service_id_indo_aryan,
            asr_dravidian_service_id=settings.bhashini_asr_service_id_dravidian,
            asr_en_service_id=settings.bhashini_asr_service_id_en,
        )
        service._client = None
        return service

    @pytest.fixture
    def unconfigured_service(self):
        """Create a BhashiniService without config (not configured)."""
        service = BhashiniService.__new__(BhashiniService)
        service.config = None
        service._client = None
        return service

    @pytest.mark.asyncio
    async def test_translation_returns_none_on_http_error(self, mock_service):
        """Test translation returns None on HTTP error."""
        with patch.object(mock_service, '_get_client') as mock_get_client:
            mock_client = AsyncMock()
            mock_get_client.return_value = mock_client

            # Simulate 500 error
            mock_response = MagicMock()
            mock_response.raise_for_status.side_effect = httpx.HTTPStatusError(
                "Server Error", request=MagicMock(), response=MagicMock(status_code=500)
            )
            mock_client.post.return_value = mock_response

            result = await mock_service.translate("नमस्ते", "hi", "en")
            assert result is None

    @pytest.mark.asyncio
    async def test_tts_returns_none_on_http_error(self, mock_service):
        """Test TTS returns None on HTTP error."""
        import httpx
        with patch.object(mock_service, '_get_client') as mock_get_client:
            mock_client = AsyncMock()
            mock_get_client.return_value = mock_client

            mock_response = MagicMock()
            mock_response.raise_for_status.side_effect = httpx.HTTPStatusError(
                "Server Error", request=MagicMock(), response=MagicMock(status_code=500)
            )
            mock_client.post.return_value = mock_response

            result = await mock_service.text_to_speech("नमस्ते", "hi")
            assert result is None

    @pytest.mark.asyncio
    async def test_asr_returns_none_on_http_error(self, mock_service):
        """Test ASR returns None on HTTP error."""
        import httpx
        with patch.object(mock_service, '_get_client') as mock_get_client:
            mock_client = AsyncMock()
            mock_get_client.return_value = mock_client

            mock_response = MagicMock()
            mock_response.raise_for_status.side_effect = httpx.HTTPStatusError(
                "Server Error", request=MagicMock(), response=MagicMock(status_code=500)
            )
            mock_client.post.return_value = mock_response

            result = await mock_service.speech_to_text("base64audio", "hi")
            assert result is None

    @pytest.mark.asyncio
    async def test_translation_returns_none_on_network_error(self, mock_service):
        """Test translation returns None on network error."""
        with patch.object(mock_service, '_get_client') as mock_get_client:
            mock_client = AsyncMock()
            mock_get_client.return_value = mock_client
            mock_client.post.side_effect = httpx.NetworkError("Connection failed")

            result = await mock_service.translate("नमस्ते", "hi", "en")
            assert result is None

    @pytest.mark.asyncio
    async def test_returns_none_when_not_configured(self, unconfigured_service):
        """Test all methods return None when service not configured."""
        assert await unconfigured_service.translate("नमस्ते", "hi", "en") is None
        assert await unconfigured_service.text_to_speech("नमस्ते", "hi") is None
        assert await unconfigured_service.speech_to_text("base64audio", "hi") is None


class TestPreservationOfIdentifiers:
    """Tests for preservation of IS codes, CM/L-, R-, HUID identifiers."""

    @pytest.fixture
    def mock_service(self):
        """Create a BhashiniService with mocked config and HTTP client."""
        service = BhashiniService.__new__(BhashiniService)
        service.config = BhashiniConfig(
            inference_api_key="test-inference-key",
            base_url="https://test.example.com/inference",
            nmt_service_id="ai4bharat/indictrans-v2-all-gpu--t4",
            tts_indo_aryan_service_id=settings.bhashini_tts_service_id_indo_aryan,
            tts_dravidian_service_id=settings.bhashini_tts_service_id_dravidian,
            tts_misc_service_id=settings.bhashini_tts_service_id_misc,
            asr_hi_service_id=settings.bhashini_asr_service_id_hi,
            asr_indo_aryan_service_id=settings.bhashini_asr_service_id_indo_aryan,
            asr_dravidian_service_id=settings.bhashini_asr_service_id_dravidian,
            asr_en_service_id=settings.bhashini_asr_service_id_en,
        )
        service._client = None
        return service

    @pytest.mark.asyncio
    async def test_preserve_is_codes_in_translation(self, mock_service):
        """Verify IS codes, CM/L-, R-, HUID identifiers preserved during translation."""
        test_text = "IS 13252 (Part 1) clause 4.2 requires CM/L-1234567 and R-41001234 with HUID 123456789012 and fee ₹5000"

        with patch.object(mock_service, '_get_client') as mock_get_client:
            mock_client = AsyncMock()
            mock_get_client.return_value = mock_client

            mock_response = MagicMock()
            mock_response.json.return_value = {
                "pipelineResponse": [{
                    "taskType": "translation",
                    "output": [{
                        "target": "IS 13252 (Part 1) clause 4.2 requires CM/L-1234567 and R-41001234 with HUID 123456789012 and fee ₹5000"
                    }]
                }]
            }
            mock_response.raise_for_status = MagicMock()
            mock_client.post.return_value = mock_response

            result = await mock_service.translate(test_text, "en", "hi")
            assert "IS 13252" in result
            assert "CM/L-1234567" in result
            assert "R-41001234" in result
            assert "HUID 123456789012" in result
            assert "₹5000" in result

    @pytest.mark.asyncio
    async def test_no_note_guardrail_leak(self, mock_service):
        """Verify no [Note: ...] guardrail leaks in translation output."""
        with patch.object(mock_service, '_get_client') as mock_get_client:
            mock_client = AsyncMock()
            mock_get_client.return_value = mock_client

            mock_response = MagicMock()
            mock_response.json.return_value = {
                "pipelineResponse": [{
                    "taskType": "translation",
                    "output": [{"target": "Clean translation without notes"}]
                }]
            }
            mock_response.raise_for_status = MagicMock()
            mock_client.post.return_value = mock_response

            result = await mock_service.translate("Test text", "en", "hi")
            assert "[Note:" not in result
            assert "guardrail" not in result.lower()


class TestVoiceAPIEndpoints:
    """Tests for voice API endpoint contracts."""

    @pytest.fixture
    def mock_service(self):
        """Create a BhashiniService with mocked config and HTTP client."""
        service = BhashiniService.__new__(BhashiniService)
        service.config = BhashiniConfig(
            inference_api_key="test-inference-key",
            base_url="https://test.example.com/inference",
            nmt_service_id="ai4bharat/indictrans-v2-all-gpu--t4",
            tts_indo_aryan_service_id=settings.bhashini_tts_service_id_indo_aryan,
            tts_dravidian_service_id=settings.bhashini_tts_service_id_dravidian,
            tts_misc_service_id=settings.bhashini_tts_service_id_misc,
            asr_hi_service_id=settings.bhashini_asr_service_id_hi,
            asr_indo_aryan_service_id=settings.bhashini_asr_service_id_indo_aryan,
            asr_dravidian_service_id=settings.bhashini_asr_service_id_dravidian,
            asr_en_service_id=settings.bhashini_asr_service_id_en,
        )
        service._client = None
        return service

    @pytest.fixture(autouse=True)
    def patch_global_service(self, mock_service):
        """Patch get_bhashini_service to return our mock service."""
        with patch("backend.api.voice.get_bhashini_service", return_value=mock_service):
            yield

    @pytest.mark.asyncio
    async def test_languages_endpoint_returns_all_languages(self, mock_service):
        """Test GET /api/voice/languages returns full catalog."""
        from backend.services.bhashini import get_supported_bhashini_languages

        languages = get_supported_bhashini_languages()
        assert len(languages) == 23
        assert all("has_asr" in lang for lang in languages)
        assert all("has_nmt" in lang for lang in languages)
        assert all("has_tts" in lang for lang in languages)

    @pytest.mark.asyncio
    async def test_stt_endpoint_contract(self, mock_service):
        """Test POST /api/voice/stt contract."""
        with patch.object(mock_service, 'speech_to_text') as mock_stt:
            mock_stt.return_value = MagicMock(
                text="नमस्ते",
                language="hi",
                confidence=0.95,
                is_final=True
            )

            from backend.api.voice import speech_to_text
            from fastapi import UploadFile

            audio_data = b"fake audio data"
            mock_file = MagicMock(spec=UploadFile)
            mock_file.read = AsyncMock(return_value=audio_data)

            result = await speech_to_text(
                audio=mock_file,
                language="hi",
                audio_format="wav",
                sample_rate=16000
            )

            assert result.success is True
            assert result.text == "नमस्ते"
            assert result.language == "hi"
            assert result.confidence == 0.95
            assert result.fallback_used is False

    @pytest.mark.asyncio
    async def test_tts_endpoint_contract(self, mock_service):
        """Test POST /api/voice/tts contract."""
        with patch.object(mock_service, 'text_to_speech') as mock_tts:
            mock_tts.return_value = MagicMock(
                audio_base64="base64audio==",
                audio_format="wav",
                sample_rate=22050
            )

            from backend.api.voice import text_to_speech, TTSRequest

            request = TTSRequest(text="नमस्ते", language="hi", speaker="female")
            result = await text_to_speech(request)

            assert result.success is True
            assert result.audio_base64 == "base64audio=="
            assert result.language == "hi"
            assert result.fallback_used is False

    @pytest.mark.asyncio
    async def test_translate_endpoint_contract(self, mock_service):
        """Test POST /api/voice/translate contract."""
        with patch.object(mock_service, 'translate') as mock_translate:
            mock_translate.return_value = "Hello"

            from backend.api.voice import translate_text, TranslateRequest

            request = TranslateRequest(text="नमस्ते", source_language="hi", target_language="en")
            result = await translate_text(request)

            assert result.success is True
            assert result.translated_text == "Hello"
            assert result.source_language == "hi"
            assert result.target_language == "en"
            assert result.fallback_used is False


class TestBhashiniServiceFallback:
    """Tests for graceful fallback when Bhashini is unavailable."""

    @pytest.fixture
    def unconfigured_service(self):
        """Create a BhashiniService without config (not configured)."""
        service = BhashiniService.__new__(BhashiniService)
        service.config = None
        service._client = None
        return service

    @pytest.mark.asyncio
    async def test_stt_fallback_when_not_configured(self, unconfigured_service):
        """Test STT returns None when not configured."""
        result = await unconfigured_service.speech_to_text("base64audio", "hi")
        assert result is None

    @pytest.mark.asyncio
    async def test_tts_fallback_when_not_configured(self, unconfigured_service):
        """Test TTS returns None when not configured."""
        result = await unconfigured_service.text_to_speech("नमस्ते", "hi")
        assert result is None

    @pytest.mark.asyncio
    async def test_translate_fallback_when_not_configured(self, unconfigured_service):
        """Test translate returns None when not configured."""
        result = await unconfigured_service.translate("नमस्ते", "hi", "en")
        assert result is None


if __name__ == "__main__":
    pytest.main([__file__, "-v"])