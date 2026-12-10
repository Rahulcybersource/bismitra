"use client";

import { useState, useRef, useCallback, useEffect } from "react";
import { apiClient } from "@/lib/api";

export type SupportedVoiceLanguage =
  | "en-IN"
  | "hi-IN"
  | "ta-IN"
  | "bn-IN"
  | "mr-IN"
  | "gu-IN"
  | "kn-IN"
  | "ml-IN"
  | "te-IN"
  | "pa-IN"
  | "or-IN"
  | "as-IN"
  | "ur-IN"
  | "ks-IN"
  | "sa-IN"
  | "mai-IN"
  | "kok-IN"
  | "doi-IN"
  | "mni-IN"
  | "ne-IN"
  | "sd-IN"
  | "sat-IN"
  | "brx-IN";

const LANGUAGE_MAP: Record<string, SupportedVoiceLanguage> = {
  en: "en-IN",
  hi: "hi-IN",
  ta: "ta-IN",
  bn: "bn-IN",
  mr: "mr-IN",
  gu: "gu-IN",
  kn: "kn-IN",
  ml: "ml-IN",
  te: "te-IN",
  pa: "pa-IN",
  or: "or-IN",
  as: "as-IN",
  ur: "ur-IN",
  ks: "ks-IN",
  sa: "sa-IN",
  mai: "mai-IN",
  kok: "kok-IN",
  doi: "doi-IN",
  mni: "mni-IN",
  ne: "ne-IN",
  sd: "sd-IN",
  sat: "sat-IN",
  brx: "brx-IN",
};

const LANGUAGE_LABELS: Record<SupportedVoiceLanguage, string> = {
  "en-IN": "English (India)",
  "hi-IN": "हिंदी (भारत)",
  "ta-IN": "தமிழ் (இந்தியா)",
  "bn-IN": "বাংলা (ভারত)",
  "mr-IN": "मराठी (भारत)",
  "gu-IN": "ગુજરાતી (ભારત)",
  "kn-IN": "ಕನ್ನಡ (ಭಾರತ)",
  "ml-IN": "മലയാളം (ಭಾರತ)",
  "te-IN": "తెలుగు (భారత)",
  "pa-IN": "ਪੰਜਾਬੀ (ਭਾਰਤ)",
  "or-IN": "ଓଡ଼ିଆ (ଭାରତ)",
  "as-IN": "অসমীয়া (ভাৰত)",
  "ur-IN": "اردو (بھارت)",
  "ks-IN": "کٲشُر (بھارت)",
  "sa-IN": "संस्कृतम् (भारत)",
  "mai-IN": "मैथिली (भारत)",
  "kok-IN": "कोंकणी (भारत)",
  "doi-IN": "डोगरी (भारत)",
  "mni-IN": "মেইতেই (ভারত)",
  "ne-IN": "नेपाली (भारत)",
  "sd-IN": "سنڌي (بھارت)",
  "sat-IN": "ᱥᱟᱱᱛᱟᱲᱤ (ᱵᱟᱱᱛᱟᱲ)",
  "brx-IN": "बड़ो (भारत)",
};

// Bhashini language code mapping (short codes)
const BHASHINI_LANG_MAP: Record<string, string> = {
  "en-IN": "en",
  "hi-IN": "hi",
  "ta-IN": "ta",
  "bn-IN": "bn",
  "mr-IN": "mr",
  "gu-IN": "gu",
  "kn-IN": "kn",
  "ml-IN": "ml",
  "te-IN": "te",
  "pa-IN": "pa",
  "or-IN": "or",
  "as-IN": "as",
  "ur-IN": "ur",
  "ks-IN": "ks",
  "sa-IN": "sa",
  "mai-IN": "mai",
  "kok-IN": "kok",
  "doi-IN": "doi",
  "mni-IN": "mni",
  "ne-IN": "ne",
  "sd-IN": "sd",
  "sat-IN": "sat",
  "brx-IN": "brx",
};

interface UseVoiceAssistantOptions {
  language?: string; // Short code: en, hi, ta, etc.
  onTranscript?: (text: string, isFinal: boolean) => void;
  onError?: (error: string) => void;
  enableBhashini?: boolean; // Use Bhashini API for TTS/STT
}

interface UseVoiceAssistantReturn {
  // State
  isListening: boolean;
  isSpeaking: boolean;
  interimTranscript: string;
  finalTranscript: string;
  error: string | null;
  autoSpeak: boolean;
  browserSupport: boolean;
  bhashiniEnabled: boolean;
  bhashiniAvailable: boolean;

  // Actions
  startListening: () => void;
  stopListening: () => void;
  toggleListening: () => void;
  speak: (text: string) => void;
  speakWithBhashini: (text: string, targetLanguage?: string) => Promise<boolean>;
  stopSpeaking: () => void;
  setAutoSpeak: (enabled: boolean) => void;
  setLanguage: (lang: string) => void;
  clearTranscripts: () => void;
  checkBhashiniAvailability: () => Promise<void>;
}

export function useVoiceAssistant({
  language = "en",
  onTranscript,
  onError,
  enableBhashini = true,
}: UseVoiceAssistantOptions = {}): UseVoiceAssistantReturn {
  const [isListening, setIsListening] = useState(false);
  const [isSpeaking, setIsSpeaking] = useState(false);
  const [interimTranscript, setInterimTranscript] = useState("");
  const [finalTranscript, setFinalTranscript] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [autoSpeak, setAutoSpeak] = useState(false);
  const [browserSupport, setBrowserSupport] = useState(false);
  const [bhashiniEnabled, setBhashiniEnabled] = useState(enableBhashini);
  const [bhashiniAvailable, setBhashiniAvailable] = useState(false);

  const recognitionRef = useRef<SpeechRecognition | null>(null);
  const synthesisRef = useRef<SpeechSynthesis | null>(null);
  const currentUtteranceRef = useRef<SpeechSynthesisUtterance | null>(null);
  const languageRef = useRef(LANGUAGE_MAP[language] || "en-IN");
  const bhashiniLangRef = useRef(BHASHINI_LANG_MAP[LANGUAGE_MAP[language] || "en-IN"] || "en");

  // Check browser support
  useEffect(() => {
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    const speechSynthesis = window.speechSynthesis;
    setBrowserSupport(!!(SpeechRecognition && speechSynthesis));
  }, []);

  // Check Bhashini availability
  const checkBhashiniAvailability = useCallback(async () => {
    if (!enableBhashini) {
      setBhashiniAvailable(false);
      return;
    }
    try {
      const response = await fetch("/api/voice/health");
      if (response.ok) {
        const data = await response.json();
        setBhashiniAvailable(data.bhashini_configured);
      } else {
        setBhashiniAvailable(false);
      }
    } catch {
      setBhashiniAvailable(false);
    }
  }, [enableBhashini]);

  useEffect(() => {
    checkBhashiniAvailability();
  }, [checkBhashiniAvailability]);

  // Initialize Speech Recognition
  useEffect(() => {
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRecognition) return;

    const recognition = new SpeechRecognition();
    recognition.continuous = true;
    recognition.interimResults = true;
    recognition.lang = languageRef.current;
    recognition.maxAlternatives = 1;

    recognition.onstart = () => {
      setIsListening(true);
      setError(null);
    };

    recognition.onend = () => {
      setIsListening(false);
    };

    recognition.onerror = (event: SpeechRecognitionErrorEvent) => {
      const errorMsg = getSpeechRecognitionError(event.error);
      setError(errorMsg);
      onError?.(errorMsg);
      setIsListening(false);
    };

    recognition.onresult = (event: SpeechRecognitionEvent) => {
      let interim = "";
      let final = "";

      for (let i = event.resultIndex; i < event.results.length; i++) {
        const transcript = event.results[i][0].transcript;
        if (event.results[i].isFinal) {
          final += transcript + " ";
        } else {
          interim += transcript;
        }
      }

      if (interim) {
        setInterimTranscript(interim);
        onTranscript?.(interim, false);
      }
      if (final) {
        setFinalTranscript((prev) => prev + final);
        setInterimTranscript("");
        onTranscript?.(final.trim(), true);
      }
    };

    recognitionRef.current = recognition;

    return () => {
      recognition.stop();
    };
  }, [onTranscript, onError]);

  // Initialize Speech Synthesis
  useEffect(() => {
    if (window.speechSynthesis) {
      synthesisRef.current = window.speechSynthesis;
    }
  }, []);

  // Update language when it changes
  useEffect(() => {
    languageRef.current = LANGUAGE_MAP[language] || "en-IN";
    bhashiniLangRef.current = BHASHINI_LANG_MAP[languageRef.current] || "en";
    if (recognitionRef.current && isListening) {
      recognitionRef.current.lang = languageRef.current;
    }
  }, [language, isListening]);

  const startListening = useCallback(() => {
    if (recognitionRef.current && !isListening) {
      try {
        recognitionRef.current.lang = languageRef.current;
        recognitionRef.current.start();
        setError(null);
      } catch (err) {
        const msg = "Failed to start speech recognition. Please try again.";
        setError(msg);
        onError?.(msg);
      }
    }
  }, [isListening, onError]);

  const stopListening = useCallback(() => {
    if (recognitionRef.current && isListening) {
      recognitionRef.current.stop();
    }
  }, [isListening]);

  const toggleListening = useCallback(() => {
    if (isListening) {
      stopListening();
    } else {
      startListening();
    }
  }, [isListening, startListening, stopListening]);

  const stripMarkdownAndCitations = useCallback((text: string): string => {
    return text
      // Remove markdown formatting
      .replace(/\*\*(.*?)\*\*/g, "$1") // Bold
      .replace(/\*(.*?)\*/g, "$1") // Italic
      .replace(/`(.*?)`/g, "$1") // Inline code
      .replace(/```[\s\S]*?```/g, "") // Code blocks
      .replace(/#{1,6}\s/g, "") // Headers
      .replace(/\[.*?\]\(.*?\)/g, "") // Links
      // Remove citation brackets [IS 1234, Clause 4, Page 5]
      .replace(/\[IS\s+\d+(?:\s*\(Part\s+\d+\))?(?:\s*\(Sec\s+\d+\))?(?:,\s*Clause\s+[\w\d\.]+)?(?:,\s*Page\s+\d+)?\]/gi, "")
      // Remove source references
      .replace(/Sources:.*$/gi, "")
      .replace(/Source:.*$/gi, "")
      // Clean up extra whitespace
      .replace(/\s+/g, " ")
      .trim();
  }, []);

  // Browser Web Speech API TTS (fallback)
  const speak = useCallback((text: string) => {
    if (!synthesisRef.current) {
      const msg = "Speech synthesis not supported in this browser";
      setError(msg);
      onError?.(msg);
      return;
    }

    // Stop any current speech
    synthesisRef.current.cancel();

    const cleanText = stripMarkdownAndCitations(text);
    if (!cleanText) return;

    const utterance = new SpeechSynthesisUtterance(cleanText);
    utterance.lang = languageRef.current;
    utterance.rate = 1.0;
    utterance.pitch = 1.0;
    utterance.volume = 1.0;

    // Try to find a good voice for the language
    const voices = synthesisRef.current.getVoices();
    const preferredVoice = voices.find((v) => v.lang === languageRef.current) ||
                           voices.find((v) => v.lang.startsWith(languageRef.current.split("-")[0]));
    if (preferredVoice) {
      utterance.voice = preferredVoice;
    }

    utterance.onstart = () => {
      setIsSpeaking(true);
      currentUtteranceRef.current = utterance;
    };

    utterance.onend = () => {
      setIsSpeaking(false);
      currentUtteranceRef.current = null;
    };

    utterance.onerror = (event: SpeechSynthesisErrorEvent) => {
      if (event.error !== "interrupted") {
        const msg = `Speech synthesis error: ${event.error}`;
        setError(msg);
        onError?.(msg);
      }
      setIsSpeaking(false);
      currentUtteranceRef.current = null;
    };

    synthesisRef.current.speak(utterance);
  }, [stripMarkdownAndCitations, onError]);

  // Bhashini TTS (primary when enabled)
  const speakWithBhashini = useCallback(async (text: string, targetLanguage?: string): Promise<boolean> => {
    if (!bhashiniEnabled || !bhashiniAvailable) {
      return false;
    }

    const cleanText = stripMarkdownAndCitations(text);
    if (!cleanText) return false;

    const lang = targetLanguage || bhashiniLangRef.current;

    try {
      const response = await fetch("/api/voice/tts", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          text: cleanText,
          language: lang,
          speaker: "female",
        }),
      });

      if (!response.ok) {
        return false;
      }

      const data = await response.json();
      if (data.success && data.audio_base64) {
        // Play the base64 audio
        const audio = new Audio(`data:audio/wav;base64,${data.audio_base64}`);
        audio.onplay = () => setIsSpeaking(true);
        audio.onended = () => setIsSpeaking(false);
        audio.onerror = () => setIsSpeaking(false);
        await audio.play();
        return true;
      }
      return false;
    } catch (err) {
      console.error("Bhashini TTS failed:", err);
      return false;
    }
  }, [bhashiniEnabled, bhashiniAvailable, stripMarkdownAndCitations]);

  // Smart speak: tries Bhashini first, falls back to browser
  const smartSpeak = useCallback(async (text: string, targetLanguage?: string) => {
    if (bhashiniEnabled && bhashiniAvailable) {
      const success = await speakWithBhashini(text, targetLanguage);
      if (success) return;
    }
    // Fallback to browser
    speak(text);
  }, [bhashiniEnabled, bhashiniAvailable, speakWithBhashini, speak]);

  const stopSpeaking = useCallback(() => {
    if (synthesisRef.current) {
      synthesisRef.current.cancel();
      setIsSpeaking(false);
      currentUtteranceRef.current = null;
    }
  }, []);

  const setLanguageVoice = useCallback((lang: string) => {
    languageRef.current = LANGUAGE_MAP[lang] || "en-IN";
    bhashiniLangRef.current = BHASHINI_LANG_MAP[languageRef.current] || "en";
    if (recognitionRef.current && isListening) {
      recognitionRef.current.lang = languageRef.current;
    }
  }, [isListening]);

  const clearTranscripts = useCallback(() => {
    setInterimTranscript("");
    setFinalTranscript("");
  }, []);

  return {
    // State
    isListening,
    isSpeaking,
    interimTranscript,
    finalTranscript,
    error,
    autoSpeak,
    browserSupport,
    bhashiniEnabled,
    bhashiniAvailable,

    // Actions
    startListening,
    stopListening,
    toggleListening,
    speak: smartSpeak, // Use smart speak by default
    speakWithBhashini,
    stopSpeaking,
    setAutoSpeak,
    setLanguage: setLanguageVoice,
    clearTranscripts,
    checkBhashiniAvailability,
  };
}

function getSpeechRecognitionError(code: string): string {
  switch (code) {
    case "no-speech":
      return "No speech detected. Please try again.";
    case "aborted":
      return "Speech recognition was aborted.";
    case "audio-capture":
      return "Microphone not accessible. Please check permissions.";
    case "network":
      return "Network error occurred. Please check your connection.";
    case "not-allowed":
      return "Microphone permission denied. Please allow microphone access.";
    case "service-not-allowed":
      return "Speech recognition service not allowed.";
    case "bad-grammar":
      return "Grammar error in recognition.";
    case "language-not-supported":
      return "Language not supported for speech recognition.";
    default:
      return `Speech recognition error: ${code}`;
  }
}

// Helper to get available voices for a language
export function getAvailableVoices(lang: SupportedVoiceLanguage): SpeechSynthesisVoice[] {
  if (!window.speechSynthesis) return [];
  return window.speechSynthesis.getVoices().filter((v) =>
    v.lang === lang || v.lang.startsWith(lang.split("-")[0])
  );
}

// Get all supported voice languages
export function getSupportedVoiceLanguages(): { code: SupportedVoiceLanguage; label: string }[] {
  return Object.entries(LANGUAGE_LABELS).map(([code, label]) => ({
    code: code as SupportedVoiceLanguage,
    label,
  }));
}

// Get Bhashini language code from BCP-47
export function getBhashiniLanguageCode(bcp47Code: string): string {
  return BHASHINI_LANG_MAP[bcp47Code] || "en";
}