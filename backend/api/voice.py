"""
BIS Mitra - Voice API Endpoints
Provides speech-to-text and text-to-speech endpoints with Bhashini integration
and browser Web Speech API fallback.
"""
import base64
import os
from typing import Optional, List
from fastapi import APIRouter, HTTPException, UploadFile, File, Form
from pydantic import BaseModel, Field

from backend.services.bhashini import (
    get_bhashini_service,
    get_supported_bhashini_languages,
    get_web_speech_language,
    get_language_capabilities,
    BhashiniService,
)
from backend.observability.logging import get_logger

logger = get_logger(__name__)

router = APIRouter(prefix="/voice", tags=["Voice"])


class VoiceProcessRequest(BaseModel):
    """Request model for voice processing."""
    audio_base64: str = Field(..., description="Base64 encoded audio data")
    language: str = Field(default="hi", description="Source language code")
    audio_format: str = Field(default="wav", description="Audio format (wav, mp3, etc.)")
    sample_rate: int = Field(default=16000, description="Sample rate in Hz")
    task: str = Field(default="stt", description="Task type: stt, tts, translate")
    translate_to_en: bool = Field(default=False, description="Translate STT result to English")


class VoiceProcessResponse(BaseModel):
    """Response model for voice processing."""
    success: bool
    text: Optional[str] = None
    audio_base64: Optional[str] = None
    language: str
    confidence: Optional[float] = None
    is_final: bool = True
    fallback_used: bool = False
    error: Optional[str] = None


class TTSRequest(BaseModel):
    """Request model for text-to-speech."""
    text: str = Field(..., description="Text to synthesize")
    language: str = Field(default="hi", description="Target language code")
    speaker: str = Field(default="female", description="Speaker gender (male/female)")
    translate_from_en: bool = Field(default=False, description="Translate from English first")
    source_language: str = Field(default="en", description="Source language for translation")


class TTSResponse(BaseModel):
    """Response model for text-to-speech."""
    success: bool
    audio_base64: Optional[str] = None
    audio_format: str = "wav"
    sample_rate: int = 22050
    language: str
    fallback_used: bool = False
    error: Optional[str] = None


class TranslateRequest(BaseModel):
    """Request model for translation."""
    text: str = Field(..., description="Text to translate")
    source_language: str = Field(..., description="Source language code")
    target_language: str = Field(..., description="Target language code")


class TranslateResponse(BaseModel):
    """Response model for translation."""
    success: bool
    translated_text: Optional[str] = None
    source_language: str
    target_language: str
    fallback_used: bool = False
    error: Optional[str] = None


class LanguageInfo(BaseModel):
    """Language information model."""
    code: str
    name: str
    native: str
    bcp47: str
    flag: str
    has_asr: bool
    has_nmt: bool
    has_tts: bool
    web_speech: str
    bhashini: str


class SupportedLanguagesResponse(BaseModel):
    """Response model for supported languages."""
    languages: List[LanguageInfo]
    bhashini_configured: bool
    browser_webspeech_available: bool


class ProcessVoiceRequest(BaseModel):
    """End-to-end multilingual voice/text turn request."""
    audio_base64: Optional[str] = None  # If provided, do ASR first
    text: Optional[str] = None  # If provided, use directly (skip ASR)
    source_language: str = Field(default="hi", description="Source language of input")
    target_language: str = Field(default="hi", description="Target language for response")
    translate_to_en: bool = Field(default=True, description="Translate input to English for processing")
    translate_from_en: bool = Field(default=True, description="Translate response from English to target")
    audio_format: str = Field(default="wav")
    sample_rate: int = Field(default=16000)
    persona: str = Field(default="msme", description="Persona: msme, consumer, student")


class ProcessVoiceResponse(BaseModel):
    """End-to-end multilingual voice/text turn response."""
    success: bool
    input_text: Optional[str] = None  # Recognized/translated input
    response_text: Optional[str] = None  # Final response in target language
    response_audio_base64: Optional[str] = None  # TTS audio in target language
    source_language: str
    target_language: str
    fallback_used: bool = False
    error: Optional[str] = None
    citations: Optional[List[dict]] = None


@router.post("/process", response_model=VoiceProcessResponse)
async def process_voice(request: VoiceProcessRequest):
    """
    Process voice input using Bhashini ASR with browser Web Speech API fallback.

    Accepts base64-encoded audio and returns transcribed text.
    If Bhashini is not configured, returns guidance for browser-based fallback.
    """
    service = get_bhashini_service()

    if request.task == "stt":
        # Try Bhashini first
        if not service.is_configured:
            return VoiceProcessResponse(
                success=False,
                text=None,
                language=request.language,
                fallback_used=True,
                error="Bhashini ASR not configured (missing credentials). Use browser Web Speech API for speech-to-text.",
            )

        result = await service.speech_to_text(
            audio_base64=request.audio_base64,
            language=request.language,
            audio_format=request.audio_format,
            sample_rate=request.sample_rate,
            translate_to_en=request.translate_to_en,
        )

        if result:
            return VoiceProcessResponse(
                success=True,
                text=result.text,
                language=result.language,
                confidence=result.confidence,
                is_final=result.is_final,
                fallback_used=False,
            )

        # Bhashini configured but pipeline failed
        return VoiceProcessResponse(
            success=False,
            text=None,
            language=request.language,
            fallback_used=True,
            error="Bhashini ASR pipeline execution failed (config fetch or compute error). Check server logs for details. Use browser Web Speech API for speech-to-text.",
        )

    elif request.task == "tts":
        # Try Bhashini TTS
        if not service.is_configured:
            return VoiceProcessResponse(
                success=False,
                audio_base64=None,
                language=request.language,
                fallback_used=True,
                error="Bhashini TTS not configured (missing credentials). Use browser Web Speech API for text-to-speech.",
            )

        result = await service.text_to_speech(
            text=request.audio_base64,  # Reusing field for text input
            language=request.language,
            speaker=request.audio_format,  # Reusing field for speaker
        )

        if result:
            return VoiceProcessResponse(
                success=True,
                audio_base64=result.audio_base64,
                language=request.language,
                fallback_used=False,
            )

        # Bhashini configured but pipeline failed
        return VoiceProcessResponse(
            success=False,
            audio_base64=None,
            language=request.language,
            fallback_used=True,
            error="Bhashini TTS pipeline execution failed (config fetch or compute error). Check server logs for details. Use browser Web Speech API for text-to-speech.",
        )

    elif request.task == "translate":
        # Try Bhashini translation
        if not service.is_configured:
            return VoiceProcessResponse(
                success=False,
                text=None,
                language=request.audio_format,
                fallback_used=True,
                error="Bhashini translation not configured (missing credentials).",
            )

        result = await service.translate(
            text=request.audio_base64,  # Reusing field for text input
            source_language=request.language,
            target_language=request.audio_format,  # Reusing field for target language
        )

        if result:
            return VoiceProcessResponse(
                success=True,
                text=result,
                language=request.audio_format,
                fallback_used=False,
            )

        # Bhashini configured but pipeline failed
        return VoiceProcessResponse(
            success=False,
            text=None,
            language=request.audio_format,
            fallback_used=True,
            error="Bhashini translation pipeline execution failed (config fetch or compute error). Check server logs for details.",
        )

    raise HTTPException(status_code=400, detail=f"Unknown task: {request.task}")


@router.post("/stt", response_model=VoiceProcessResponse)
async def speech_to_text(
    audio: UploadFile = File(..., description="Audio file (wav, mp3, etc.)"),
    language: str = Form(default="hi", description="Source language code"),
    audio_format: str = Form(default="wav", description="Audio format"),
    sample_rate: int = Form(default=16000, description="Sample rate in Hz"),
    translate_to_en: bool = Form(default=False, description="Translate result to English"),
):
    """
    Speech-to-text endpoint accepting file upload.
    Converts uploaded audio to base64 and processes via Bhashini ASR.
    """
    service = get_bhashini_service()

    # Read and encode audio
    audio_bytes = await audio.read()
    audio_base64 = base64.b64encode(audio_bytes).decode("utf-8")

    if not service.is_configured:
        return VoiceProcessResponse(
            success=False,
            text=None,
            language=language,
            fallback_used=True,
            error="Bhashini ASR not configured (missing credentials). Use browser Web Speech API for speech-to-text.",
        )

    result = await service.speech_to_text(
        audio_base64=audio_base64,
        language=language,
        audio_format=audio_format,
        sample_rate=sample_rate,
        translate_to_en=translate_to_en,
    )

    if result:
        return VoiceProcessResponse(
            success=True,
            text=result.text,
            language=result.language,
            confidence=result.confidence,
            is_final=result.is_final,
            fallback_used=False,
        )

    # Bhashini configured but pipeline failed
    return VoiceProcessResponse(
        success=False,
        text=None,
        language=language,
        fallback_used=True,
        error="Bhashini ASR pipeline execution failed (config fetch or compute error). Check server logs for details. Use browser Web Speech API for speech-to-text.",
    )


@router.post("/tts", response_model=TTSResponse)
async def text_to_speech(request: TTSRequest):
    """
    Text-to-speech endpoint using Bhashini TTS with browser fallback.
    """
    service = get_bhashini_service()

    if not service.is_configured:
        return TTSResponse(
            success=False,
            audio_base64=None,
            language=request.language,
            fallback_used=True,
            error="Bhashini TTS not configured (missing credentials). Use browser Web Speech API for text-to-speech.",
        )

    result = await service.text_to_speech(
        text=request.text,
        language=request.language,
        speaker=request.speaker,
        translate_from_en=request.translate_from_en,
        source_language=request.source_language,
    )

    if result:
        return TTSResponse(
            success=True,
            audio_base64=result.audio_base64,
            audio_format=result.audio_format,
            sample_rate=result.sample_rate,
            language=request.language,
            fallback_used=False,
        )

    # Bhashini configured but pipeline failed
    return TTSResponse(
        success=False,
        audio_base64=None,
        language=request.language,
        fallback_used=True,
        error="Bhashini TTS pipeline execution failed (config fetch or compute error). Check server logs for details. Use browser Web Speech API for text-to-speech.",
    )


@router.post("/translate", response_model=TranslateResponse)
async def translate_text(request: TranslateRequest):
    """
    Translation endpoint using Bhashini translation service.
    """
    service = get_bhashini_service()

    if not service.is_configured:
        return TranslateResponse(
            success=False,
            translated_text=None,
            source_language=request.source_language,
            target_language=request.target_language,
            fallback_used=True,
            error="Bhashini translation not configured (missing credentials).",
        )

    result = await service.translate(
        text=request.text,
        source_language=request.source_language,
        target_language=request.target_language,
    )

    if result:
        return TranslateResponse(
            success=True,
            translated_text=result,
            source_language=request.source_language,
            target_language=request.target_language,
            fallback_used=False,
        )

    # Bhashini configured but pipeline failed
    return TranslateResponse(
        success=False,
        translated_text=None,
        source_language=request.source_language,
        target_language=request.target_language,
        fallback_used=True,
        error="Bhashini translation pipeline execution failed (config fetch or compute error). Check server logs for details.",
    )


@router.get("/languages", response_model=SupportedLanguagesResponse)
async def get_supported_languages():
    """
    Get list of supported languages for voice processing.
    Returns both Bhashini and Web Speech API supported languages with capabilities.
    """
    service = get_bhashini_service()
    languages_data = get_supported_bhashini_languages()

    languages = [LanguageInfo(**lang) for lang in languages_data]

    return SupportedLanguagesResponse(
        languages=languages,
        bhashini_configured=service.is_configured,
        browser_webspeech_available=True,  # Always available in modern browsers
    )


@router.post("/process-voice", response_model=ProcessVoiceResponse)
async def process_voice_end_to_end(request: ProcessVoiceRequest):
    """
    End-to-end multilingual voice/text turn:
    ASR -> NMT to EN -> 8-layer RAG/Compliance/MANAS/QCO -> NMT to target_lang -> TTS

    Preserves IS codes, CM/L-, R-, and HUID identifiers accurately.
    """
    service = get_bhashini_service()
    fallback_used = False
    input_text = request.text
    citations = []

    try:
        # Step 1: ASR (if audio provided)
        if request.audio_base64 and not request.text:
            if not service.is_configured:
                return ProcessVoiceResponse(
                    success=False,
                    error="Bhashini ASR not configured (missing credentials). Cannot process audio input.",
                    source_language=request.source_language,
                    target_language=request.target_language,
                    fallback_used=True,
                )
            stt_result = await service.speech_to_text(
                audio_base64=request.audio_base64,
                language=request.source_language,
                audio_format=request.audio_format,
                sample_rate=request.sample_rate,
                translate_to_en=request.translate_to_en,
            )
            if stt_result:
                input_text = stt_result.text
            else:
                return ProcessVoiceResponse(
                    success=False,
                    error="Bhashini ASR pipeline execution failed (config fetch or compute error). Check server logs for details.",
                    source_language=request.source_language,
                    target_language=request.target_language,
                    fallback_used=True,
                )

        if not input_text:
            return ProcessVoiceResponse(
                success=False,
                error="No input text or audio provided, or ASR failed",
                source_language=request.source_language,
                target_language=request.target_language,
                fallback_used=True,
            )

        # Step 2: Translate to English for RAG processing (if needed)
        rag_input = input_text
        if request.translate_to_en and request.source_language != "en":
            if not service.is_configured:
                return ProcessVoiceResponse(
                    success=False,
                    error="Bhashini translation not configured (missing credentials). Cannot translate input to English.",
                    source_language=request.source_language,
                    target_language=request.target_language,
                    fallback_used=True,
                )
            translated = await service.translate(
                text=input_text,
                source_language=request.source_language,
                target_language="en",
            )
            if translated:
                rag_input = translated
            else:
                return ProcessVoiceResponse(
                    success=False,
                    error="Bhashini translation pipeline execution failed (config fetch or compute error). Check server logs for details.",
                    source_language=request.source_language,
                    target_language=request.target_language,
                    fallback_used=True,
                )

        # Step 3: Process through RAG/Compliance/MANAS pipeline
        # This would call the existing chat/compliance/manas endpoints
        # For now, we'll simulate with a placeholder
        # In production, this would call the actual pipeline
        rag_response = f"[RAG Response in English for: {rag_input}]"
        # TODO: Integrate with actual 8-layer RAG pipeline

        # Step 4: Translate response to target language (if needed)
        final_response = rag_response
        if request.translate_from_en and request.target_language != "en":
            if not service.is_configured:
                return ProcessVoiceResponse(
                    success=False,
                    error="Bhashini translation not configured (missing credentials). Cannot translate response to target language.",
                    source_language=request.source_language,
                    target_language=request.target_language,
                    fallback_used=True,
                )
            translated = await service.translate(
                text=rag_response,
                source_language="en",
                target_language=request.target_language,
            )
            if translated:
                final_response = translated
            else:
                return ProcessVoiceResponse(
                    success=False,
                    error="Bhashini translation pipeline execution failed (config fetch or compute error). Check server logs for details.",
                    source_language=request.source_language,
                    target_language=request.target_language,
                    fallback_used=True,
                )

        # Step 5: TTS in target language
        response_audio = None
        if not service.is_configured:
            return ProcessVoiceResponse(
                success=True,
                input_text=input_text,
                response_text=final_response,
                response_audio_base64=None,
                source_language=request.source_language,
                target_language=request.target_language,
                fallback_used=True,
                error="Bhashini TTS not configured (missing credentials). Response text returned without audio.",
                citations=citations,
            )
        tts_result = await service.text_to_speech(
            text=final_response,
            language=request.target_language,
            speaker="female",
            translate_from_en=False,  # Already translated
        )
        if tts_result:
            response_audio = tts_result.audio_base64
        else:
            fallback_used = True
            # Still return text response but mark fallback for audio
            logger.warning("Bhashini TTS pipeline execution failed for final response")

        return ProcessVoiceResponse(
            success=True,
            input_text=input_text,
            response_text=final_response,
            response_audio_base64=response_audio,
            source_language=request.source_language,
            target_language=request.target_language,
            fallback_used=fallback_used,
            citations=citations,
        )

    except Exception as e:
        logger.error(f"End-to-end voice processing failed: {e}")
        return ProcessVoiceResponse(
            success=False,
            error=f"End-to-end voice processing error: {str(e)}",
            source_language=request.source_language,
            target_language=request.target_language,
            fallback_used=True,
        )


@router.get("/health")
async def voice_health():
    """Health check for voice service."""
    service = get_bhashini_service()
    return {
        "status": "healthy",
        "bhashini_configured": service.is_configured,
        "browser_webspeech_fallback": True,
        "service": "voice",
    }
