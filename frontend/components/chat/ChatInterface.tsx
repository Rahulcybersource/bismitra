"use client";

import { useState, useRef, useEffect, useCallback } from "react";
import { Send, Loader2, Bot, User, Copy, Check, Mic, MicOff, Volume2, VolumeX, RefreshCw } from "lucide-react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { apiClient, ChatMessage, ChatRequest } from "@/lib/api";
import { cn, formatDate } from "@/lib/utils";
import { useVoiceAssistant } from "@/hooks/useVoiceAssistant";
import { SupportedLanguageCode } from "@/components/persona/LanguageSelector";

interface ChatInterfaceProps {
  persona: "msme" | "consumer" | "student";
  language: SupportedLanguageCode;
  onCitationsUpdate: (citations: any[]) => void;
}

const PERSONA_LABELS = {
  msme: "MSME / Manufacturer",
  consumer: "Consumer",
  student: "Student / Researcher",
};

const LANGUAGE_LABELS: Record<SupportedLanguageCode, string> = {
  en: "English",
  hi: "हिंदी",
  ta: "தமிழ்",
  bn: "বাংলা",
  mr: "मराठी",
  gu: "ગુજરાતી",
  kn: "ಕನ್ನಡ",
  ml: "മലയാളം",
  te: "తెలుగు",
  pa: "ਪੰਜਾਬੀ",
  or: "ଓଡ଼ିଆ",
  as: "অসমীয়া",
  ur: "اردو",
  ks: "کٲشُر",
  sa: "संस्कृतम्",
  mai: "मैथिली",
  kok: "कोंकणी",
  doi: "डोगरी",
  mni: "মেইতেই",
  ne: "नेपाली",
  sd: "سنڌي",
  sat: "ᱥᱟᱱᱛᱟᱲᱤ",
  brx: "बड़ो",
};

export function ChatInterface({ persona, language, onCitationsUpdate }: ChatInterfaceProps) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [lastAssistantMessage, setLastAssistantMessage] = useState<string>("");
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  // Voice Assistant
  const {
    isListening,
    isSpeaking,
    interimTranscript,
    finalTranscript,
    error: voiceError,
    autoSpeak,
    browserSupport,
    startListening,
    stopListening,
    toggleListening,
    speak,
    stopSpeaking,
    setAutoSpeak,
    clearTranscripts,
  } = useVoiceAssistant({
    language,
    onTranscript: (text, isFinal) => {
      if (isFinal) {
        setInput((prev) => (prev + " " + text).trim());
      } else {
        // Show interim in placeholder or as temporary input
      }
    },
    onError: (err) => setError(err),
  });

  // Auto-speak new assistant messages
  useEffect(() => {
    if (autoSpeak && lastAssistantMessage && !isSpeaking) {
      speak(lastAssistantMessage);
    }
  }, [autoSpeak, lastAssistantMessage, isSpeaking, speak]);

  const scrollToBottom = useCallback(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, []);

  useEffect(() => {
    scrollToBottom();
  }, [messages, scrollToBottom]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim() || isLoading) return;

    const userMessage: ChatMessage = {
      role: "user",
      content: input.trim(),
    };

    setMessages((prev) => [...prev, userMessage]);
    setInput("");
    setIsLoading(true);
    setError(null);

    const request: ChatRequest = {
      query: input.trim(),
      persona,
      language,
    };

    try {
      // Use streaming response
      let fullResponse = "";
      let citations: any[] = [];
      let toolCalls: any[] = [];

      for await (const chunk of apiClient.chatStream(request)) {
        if (chunk.response) {
          fullResponse = chunk.response;
          setMessages((prev) => {
            const newMessages = [...prev];
            const lastIndex = newMessages.length - 1;
            if (lastIndex >= 0 && newMessages[lastIndex].role === "assistant") {
              newMessages[lastIndex] = { ...newMessages[lastIndex], content: fullResponse };
            } else {
              newMessages.push({
                role: "assistant",
                content: fullResponse,
                citations: chunk.citations,
                tool_calls: chunk.tool_calls,
              });
            }
            return newMessages;
          });
        }

        if (chunk.citations) {
          citations = chunk.citations;
        }
        if (chunk.tool_calls) {
          toolCalls = chunk.tool_calls;
        }
      }

      // Update citations drawer
      onCitationsUpdate(citations);

      // Final update with complete message
      setMessages((prev) => {
        const newMessages = [...prev];
        const lastIndex = newMessages.length - 1;
        if (lastIndex >= 0 && newMessages[lastIndex].role === "assistant") {
          newMessages[lastIndex] = {
            ...newMessages[lastIndex],
            content: fullResponse,
            citations,
            tool_calls: toolCalls,
          };
        }
        return newMessages;
      });

      // Store for auto-speak
      setLastAssistantMessage(fullResponse);
    } catch (err: any) {
      const errorMessage = err.response?.data?.detail || err.message || "Failed to send message. Please try again.";
      setError(errorMessage);
      console.error("Chat error:", err);
    } finally {
      setIsLoading(false);
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSubmit(e);
    }
  };

  return (
    <div className="flex flex-col h-full bg-background">
      {/* Welcome Message */}
      {messages.length === 0 && (
        <div className="flex-1 flex items-center justify-center p-8">
          <div className="text-center max-w-md">
            <Bot className="w-16 h-16 text-primary mx-auto mb-4 opacity-50" />
            <h2 className="text-2xl font-bold mb-2">Welcome to BIS Mitra</h2>
            <p className="text-muted-foreground mb-6">
              Ask me about Indian Standards, BIS certification, testing labs, hallmarking, or consumer rights.
            </p>
            <div className="grid grid-cols-2 gap-2 text-sm">
              <button
                className="p-3 border rounded-lg hover:bg-accent text-left transition-colors"
                onClick={() => setInput("What are the mandatory standards for a smart ceiling fan?")}
              >
                📋 Smart Ceiling Fan Standards
              </button>
              <button
                className="p-3 border rounded-lg hover:bg-accent text-left transition-colors"
                onClick={() => setInput("How to get ISI mark for steel pipes?")}
              >
                🏭 ISI Mark for Steel Pipes
              </button>
              <button
                className="p-3 border rounded-lg hover:bg-accent text-left transition-colors"
                onClick={() => setInput("Find testing labs for IS 13252 in Delhi")}
              >
                🔬 Testing Labs for IS 13252
              </button>
              <button
                className="p-3 border rounded-lg hover:bg-accent text-left transition-colors"
                onClick={() => setInput("How to verify gold hallmark HUID?")}
              >
                💍 Verify Gold HUID
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Messages */}
      <div className="flex-1 overflow-y-auto p-4 space-y-6" role="log" aria-live="polite">
        {messages.map((message, index) => (
          <div
            key={index}
            className={cn(
              "flex gap-3",
              message.role === "user" ? "justify-end" : "justify-start"
            )}
          >
            <div
              className={cn(
                "max-w-[75%] rounded-2xl px-4 py-3",
                message.role === "user"
                  ? "bg-primary text-primary-foreground rounded-br-none"
                  : "bg-muted rounded-bl-none"
              )}
            >
              {message.role === "assistant" && (
                <div className="flex items-start gap-2 mb-2">
                  <Bot className="w-5 h-5 text-muted-foreground shrink-0 mt-0.5" />
                  <span className="text-xs font-medium text-muted-foreground">BIS Mitra</span>
                </div>
              )}
              <ReactMarkdown
                remarkPlugins={[remarkGfm]}
                className="prose prose-sm max-w-none"
                components={{
                  code: ({ children, ...props }) => (
                    <code
                      {...props}
                      className={cn(
                        "bg-muted/50 px-1.5 py-0.5 rounded text-xs font-mono",
                        props.className
                      )}
                    >
                      {children}
                    </code>
                  ),
                  pre: ({ children, ...props }) => (
                    <pre
                      {...props}
                      className={cn(
                        "bg-muted p-3 rounded-lg overflow-x-auto text-xs",
                        props.className
                      )}
                    >
                      {children}
                    </pre>
                  ),
                }}
              >
                {message.content}
              </ReactMarkdown>

              {/* Citations inline */}
              {message.citations && message.citations.length > 0 && (
                <div className="mt-3 pt-3 border-t border-border/50">
                  <div className="flex flex-wrap gap-1.5">
                    {message.citations.slice(0, 3).map((citation, i) => (
                      <CitationBadge
                        key={i}
                        citation={citation}
                        index={i + 1}
                      />
                    ))}
                    {message.citations.length > 3 && (
                      <span className="text-xs text-muted-foreground px-2 py-1">
                        +{message.citations.length - 3} more
                      </span>
                    )}
                  </div>
                </div>
              )}

              {/* Tool calls indicator */}
              {message.tool_calls && message.tool_calls.length > 0 && (
                <div className="mt-2 pt-2 border-t border-border/50">
                  <div className="flex items-center gap-1 text-xs text-muted-foreground">
                    <span>Tools used:</span>
                    {message.tool_calls.map((tc, i) => (
                      <span
                        key={i}
                        className="px-2 py-0.5 bg-muted rounded text-[10px] font-mono"
                      >
                        {tc.tool}
                      </span>
                    ))}
                  </div>
                </div>
              )}

              <div className="mt-2 flex items-center gap-2">
                <span className="text-[10px] text-muted-foreground">
                  {formatDate(new Date())}
                </span>
                <button
                  className="opacity-0 hover:opacity-100 transition-opacity p-1"
                  onClick={() => navigator.clipboard.writeText(message.content)}
                  aria-label="Copy message"
                >
                  <Copy className="w-4 h-4" />
                </button>
              </div>
            </div>
          </div>
        ))}

        {/* Typing indicator */}
        {isLoading && (
          <div className="flex justify-start">
            <div className="flex gap-3">
              <div className="w-8 h-8 rounded-full bg-primary flex items-center justify-center">
                <Bot className="w-5 h-5 text-primary-foreground" />
              </div>
              <div className="bg-muted rounded-2xl rounded-bl-none px-4 py-3">
                <div className="flex gap-1">
                  <span className="w-2 h-2 bg-muted-foreground/50 rounded-full animate-bounce" style={{ animationDelay: "0ms" }} />
                  <span className="w-2 h-2 bg-muted-foreground/50 rounded-full animate-bounce" style={{ animationDelay: "150ms" }} />
                  <span className="w-2 h-2 bg-muted-foreground/50 rounded-full animate-bounce" style={{ animationDelay: "300ms" }} />
                </div>
              </div>
            </div>
          </div>
        )}

        <div ref={messagesEndRef} />
      </div>

      {/* Error Banner */}
      {error && (
        <div className="border border-destructive bg-destructive/10 text-destructive p-3 mx-4 mb-2 rounded-lg flex items-center justify-between">
          <span className="text-sm">{error}</span>
          <button onClick={() => setError(null)} className="text-destructive hover:underline">
            Dismiss
          </button>
        </div>
      )}

      {/* Voice Assistant Controls */}
      {browserSupport && (
        <div className="border-t p-3 bg-card/50">
          <div className="max-w-4xl mx-auto space-y-2">
            {/* Interim transcript display */}
            {interimTranscript && (
              <div className="flex items-center gap-2 text-sm text-muted-foreground bg-muted/50 rounded-lg p-2 animate-pulse">
                <Mic className="w-4 h-4 text-primary animate-pulse" />
                <span className="italic">&ldquo;{interimTranscript}&rdquo;</span>
              </div>
            )}

            {/* Voice controls row */}
            <div className="flex items-center gap-3 flex-wrap">
              {/* Mic button */}
              <button
                type="button"
                onClick={toggleListening}
                disabled={isLoading}
                className={cn(
                  "flex items-center gap-2 px-4 py-2 rounded-lg font-medium transition-all",
                  isListening
                    ? "bg-destructive/10 text-destructive border border-destructive/30 shadow-[0_0_12px_rgba(239,68,68,0.3)]"
                    : "bg-primary/10 text-primary border border-primary/20 hover:bg-primary/20"
                )}
                aria-label={isListening ? "Stop listening" : "Start voice input"}
              >
                {isListening ? (
                  <MicOff className="w-5 h-5" />
                ) : (
                  <Mic className="w-5 h-5" />
                )}
                <span className="text-sm">
                  {isListening ? "Listening..." : "Voice Input"}
                </span>
              </button>

              {/* Listen to last response */}
              {lastAssistantMessage && (
                <button
                  type="button"
                  onClick={() => isSpeaking ? stopSpeaking() : speak(lastAssistantMessage)}
                  disabled={isLoading}
                  className={cn(
                    "flex items-center gap-2 px-3 py-2 rounded-lg text-sm font-medium transition-colors",
                    isSpeaking
                      ? "bg-primary text-primary-foreground shadow-tactile"
                      : "bg-muted text-muted-foreground hover:bg-muted/80"
                  )}
                  aria-label={isSpeaking ? "Stop playback" : "Listen to response"}
                >
                  {isSpeaking ? (
                    <VolumeX className="w-4 h-4" />
                  ) : (
                    <Volume2 className="w-4 h-4" />
                  )}
                  <span>{isSpeaking ? "Stop" : "Listen"}</span>
                </button>
              )}

              {/* Auto-speak toggle */}
              <label className="flex items-center gap-2 px-3 py-2 rounded-lg text-sm font-medium cursor-pointer transition-colors hover:bg-muted/50">
                <input
                  type="checkbox"
                  checked={autoSpeak}
                  onChange={(e) => setAutoSpeak(e.target.checked)}
                  className="w-4 h-4 text-primary border-border/50 rounded focus:ring-primary"
                />
                <span className="text-muted-foreground">Auto-Speak</span>
              </label>

              {/* Clear transcripts */}
              {(interimTranscript || finalTranscript) && (
                <button
                  type="button"
                  onClick={clearTranscripts}
                  className="px-3 py-2 rounded-lg text-sm text-muted-foreground hover:bg-muted/50 transition-colors"
                  aria-label="Clear voice transcript"
                >
                  <RefreshCw className="w-4 h-4" />
                </button>
              )}

              <div className="flex-1" />

              {/* Voice status indicator */}
              <div className="flex items-center gap-1 text-xs text-muted-foreground">
                {isListening && <span className="w-2 h-2 rounded-full bg-destructive animate-pulse" />}
                {isSpeaking && <span className="w-2 h-2 rounded-full bg-primary animate-pulse" />}
                <span>
                  {isListening ? "Recording" : isSpeaking ? "Speaking" : "Ready"}
                </span>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Input Form */}
      <form onSubmit={handleSubmit} className="border-t p-4 bg-card">
        <div className="flex items-end gap-2 max-w-4xl mx-auto">
          <textarea
            ref={textareaRef}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder={`Ask about BIS standards, certification, labs, hallmarking... (${LANGUAGE_LABELS[language]})`}
            className="flex-1 min-h-[44px] max-h-32 p-3 border rounded-lg bg-background resize-none focus:outline-none focus:ring-2 focus:ring-primary"
            disabled={isLoading}
            rows={1}
            style={{ height: "auto" }}
          />
          <button
            type="submit"
            disabled={!input.trim() || isLoading}
            className={cn(
              "p-3 rounded-lg bg-primary text-primary-foreground transition-colors disabled:opacity-50 disabled:cursor-not-allowed",
              isLoading ? "bg-muted" : "hover:bg-primary/90"
            )}
            aria-label="Send message"
          >
            {isLoading ? (
              <Loader2 className="w-5 h-5 animate-spin" />
            ) : (
              <Send className="w-5 h-5" />
            )}
          </button>
        </div>
        <p className="text-xs text-muted-foreground text-center mt-2">
          Persona: <strong>{PERSONA_LABELS[persona]}</strong> | Language: <strong>{LANGUAGE_LABELS[language]}</strong>
          | Press Enter to send, Shift+Enter for new line
        </p>
      </form>
    </div>
  );
}

function CitationBadge({ citation, index }: { citation: any; index: number }) {
  return (
    <button
      className="inline-flex items-center gap-1 px-2 py-1 bg-primary/10 text-primary text-xs rounded border border-primary/20 hover:bg-primary/20 transition-colors"
      title={`${citation.doc_title} - Clause ${citation.clause_no}, Page ${citation.page_no}`}
    >
      <span className="font-mono">[{index}]</span>
      <span className="truncate max-w-[120px]">{citation.is_code}</span>
    </button>
  );
}