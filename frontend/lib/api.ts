import axios, { AxiosInstance, AxiosError } from "axios";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export interface ChatMessage {
  role: "user" | "assistant" | "system";
  content: string;
  citations?: Citation[];
  tool_calls?: ToolCall[];
}

export interface Citation {
  doc_title: string;
  is_code: string;
  clause_no: string;
  page_no: number;
  source_url: string;
  snippet: string;
  score: number;
}

export interface ToolCall {
  tool: string;
  args: Record<string, any>;
  result: any;
}

export type SupportedLanguageCode =
  | "en"
  | "hi"
  | "ta"
  | "bn"
  | "mr"
  | "gu"
  | "kn"
  | "ml"
  | "te"
  | "pa"
  | "or"
  | "as"
  | "ur"
  | "ks"
  | "sa"
  | "mai"
  | "kok"
  | "doi"
  | "mni"
  | "ne"
  | "sd"
  | "sat"
  | "brx";

export interface ChatRequest {
  query: string;
  persona: "msme" | "consumer" | "student";
  language: SupportedLanguageCode;
  session_id?: string;
  bypass_cache?: boolean;
}

export interface ChatResponse {
  response: string;
  citations: Citation[];
  tool_calls: ToolCall[];
  language: string;
}

export interface ComplianceRequest {
  product_description: string;
  persona: "msme" | "consumer" | "student";
  language: SupportedLanguageCode;
}

export interface ComplianceResponse {
  product_summary: string;
  applicable_standards: ApplicableStandard[];
  certification_scheme: string;
  mandatory_status: boolean;
  estimated_fees: FeeEstimate[];
  testing_labs: TestingLabSummary[];
  timeline_days: number;
  next_steps: string[];
  download_url?: string;
}

export interface ApplicableStandard {
  is_code: string;
  title: string;
  scheme: string;
  mandatory: boolean;
  clause_summary: string;
}

export interface FeeEstimate {
  fee_name: string;
  amount_inr: number;
  description: string;
}

export interface TestingLabSummary {
  lab_id: string;
  lab_name: string;
  city: string;
  state: string;
  is_codes_covered: string[];
  nabl_accredited: boolean;
  distance_km?: number;
}

export interface LabsRequest {
  is_codes: string[];
  city?: string;
  state?: string;
  nabl_only?: boolean;
  limit?: number;
}

export interface LabsResponse {
  labs: TestingLabSummary[];
  total: number;
}

// MANAS types
export interface LicenseVerifyRequest {
  code: string;
}

export interface LicenseVerifyResponse {
  code: string;
  code_type: string;
  is_valid_format: boolean;
  scheme_details?: {
    scheme_name: string;
    scheme_code: string;
    description: string;
    applicable_products: string[];
    marking_requirements: string[];
  };
  stop_marking_check?: string;
  portal_links: Record<string, string>;
  additional_info: Record<string, any>;
}

export interface MarkingFeeResponse {
  product_category: string;
  applicable_is_codes: string[];
  scheme: string;
  fee_breakdown: Array<{
    fee_name: string;
    amount_inr: number;
    description: string;
    fee_type?: string;
  }>;
  total_estimated_fees: number;
  msme_concessions: Array<{
    category: string;
    concession_percent: number;
    description: string;
  }>;
  notes: string[];
}

export interface PortalRouteStep {
  step: number;
  title: string;
  description: string;
  action_url?: string;
  documents_required: string[];
  estimated_days?: number;
}

export interface PortalRouteResponse {
  scheme: string;
  scheme_display: string;
  steps: PortalRouteStep[];
  total_estimated_days: number;
  key_portal_urls: Record<string, string>;
}

export interface MSMEPreAuditChecklistResponse {
  checklist: Array<{
    id: string;
    category: string;
    item: string;
    description: string;
    required: boolean;
    reference?: string;
  }>;
  total_items: number;
  categories: string[];
}

export interface HealthResponse {
  status: string;
  version: string;
  qdrant_connected: boolean;
  postgres_connected: boolean;
  redis_connected: boolean;
}

// Voice API types
export interface VoiceLanguage {
  code: string;
  name: string;
  native: string;
  bcp47: string;
  flag: string;
  has_asr: boolean;
  has_nmt: boolean;
  has_tts: boolean;
  web_speech: string;
  bhashini: string;
}

export interface SupportedLanguagesResponse {
  languages: VoiceLanguage[];
  bhashini_configured: boolean;
  browser_webspeech_available: boolean;
}

export interface VoiceProcessRequest {
  audio_base64: string;
  language: string;
  audio_format?: string;
  sample_rate?: number;
  task: "stt" | "tts" | "translate";
  translate_to_en?: boolean;
}

export interface VoiceProcessResponse {
  success: boolean;
  text?: string;
  audio_base64?: string;
  language: string;
  confidence?: number;
  is_final: boolean;
  fallback_used: boolean;
  error?: string;
}

export interface TTSRequest {
  text: string;
  language: string;
  speaker?: string;
  translate_from_en?: boolean;
  source_language?: string;
}

export interface TTSResponse {
  success: boolean;
  audio_base64?: string;
  audio_format: string;
  sample_rate: number;
  language: string;
  fallback_used: boolean;
  error?: string;
}

export interface TranslateRequest {
  text: string;
  source_language: string;
  target_language: string;
}

export interface TranslateResponse {
  success: boolean;
  translated_text?: string;
  source_language: string;
  target_language: string;
  fallback_used: boolean;
  error?: string;
}

export interface ProcessVoiceRequest {
  audio_base64?: string;
  text?: string;
  source_language: string;
  target_language: string;
  translate_to_en?: boolean;
  translate_from_en?: boolean;
  audio_format?: string;
  sample_rate?: number;
  persona?: string;
}

export interface ProcessVoiceResponse {
  success: boolean;
  input_text?: string;
  response_text?: string;
  response_audio_base64?: string;
  source_language: string;
  target_language: string;
  fallback_used: boolean;
  error?: string;
  citations?: any[];
}

export interface VoiceHealthResponse {
  status: string;
  bhashini_configured: boolean;
  browser_webspeech_fallback: boolean;
  service: string;
}

class ApiClient {
  private client: AxiosInstance;

  constructor() {
    this.client = axios.create({
      baseURL: API_BASE_URL,
      timeout: 60000,
      headers: {
        "Content-Type": "application/json",
      },
    });

    this.client.interceptors.response.use(
      (response) => response,
      (error: AxiosError) => {
        console.error("API Error:", error.response?.data || error.message);
        return Promise.reject(error);
      }
    );
  }

  async healthCheck(): Promise<HealthResponse> {
    const response = await this.client.get("/api/health");
    return response.data;
  }

  async chat(request: ChatRequest): Promise<ChatResponse> {
    const response = await this.client.post("/api/chat", request);
    return response.data;
  }

  async *chatStream(request: ChatRequest): AsyncGenerator<ChatResponse> {
    const response = await this.client.post("/api/chat/stream", request, {
      responseType: "stream",
    });

    const reader = response.data.getReader();
    const decoder = new TextDecoder();
    let buffer = "";

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split("\n");
      buffer = lines.pop() || "";

      for (const line of lines) {
        if (line.startsWith("data: ")) {
          try {
            const data = JSON.parse(line.slice(6));
            if (data.error) {
              throw new Error(data.error);
            }
            yield data;
          } catch (e) {
            console.warn("Failed to parse SSE data:", line);
          }
        }
      }
    }
  }

  async complianceCheck(request: ComplianceRequest): Promise<ComplianceResponse> {
    const response = await this.client.post("/api/compliance-check", request);
    return response.data;
  }

  async findLabs(request: LabsRequest): Promise<LabsResponse> {
    const response = await this.client.post("/api/labs", request);
    return response.data;
  }

  // MANAS endpoints
  async verifyLicence(request: LicenseVerifyRequest): Promise<LicenseVerifyResponse> {
    const response = await this.client.post("/api/manas/verify-licence", request);
    return response.data;
  }

  async getMarkingFee(productDescription: string, hsnCode?: string): Promise<MarkingFeeResponse> {
    const params = new URLSearchParams();
    params.append("product_description", productDescription);
    if (hsnCode) params.append("hsn_code", hsnCode);
    const response = await this.client.post(`/api/manas/marking-fee?${params.toString()}`);
    return response.data;
  }

  async getPortalRoutes(scheme?: string): Promise<PortalRouteResponse[]> {
    const params = new URLSearchParams();
    if (scheme) params.append("scheme", scheme);
    const response = await this.client.get(`/api/manas/portal-routes?${params.toString()}`);
    return response.data;
  }

  async getMSMEPreAuditChecklist(scheme?: string): Promise<MSMEPreAuditChecklistResponse> {
    const params = new URLSearchParams();
    if (scheme) params.append("scheme", scheme);
    const response = await this.client.get(`/api/manas/msme-pre-audit-checklist?${params.toString()}`);
    return response.data;
  }

  // Voice API endpoints
  async getSupportedLanguages(): Promise<SupportedLanguagesResponse> {
    const response = await this.client.get("/api/voice/languages");
    return response.data;
  }

  async voiceProcess(request: VoiceProcessRequest): Promise<VoiceProcessResponse> {
    const response = await this.client.post("/api/voice/process", request);
    return response.data;
  }

  async speechToText(audio: File, language: string, audioFormat: string = "wav", sampleRate: number = 16000, translateToEn: boolean = false): Promise<VoiceProcessResponse> {
    const formData = new FormData();
    formData.append("audio", audio);
    formData.append("language", language);
    formData.append("audio_format", audioFormat);
    formData.append("sample_rate", sampleRate.toString());
    formData.append("translate_to_en", translateToEn.toString());

    const response = await this.client.post("/api/voice/stt", formData, {
      headers: { "Content-Type": "multipart/form-data" },
    });
    return response.data;
  }

  async textToSpeech(request: TTSRequest): Promise<TTSResponse> {
    const response = await this.client.post("/api/voice/tts", request);
    return response.data;
  }

  async translateText(request: TranslateRequest): Promise<TranslateResponse> {
    const response = await this.client.post("/api/voice/translate", request);
    return response.data;
  }

  async processVoiceEndToEnd(request: ProcessVoiceRequest): Promise<ProcessVoiceResponse> {
    const response = await this.client.post("/api/voice/process-voice", request);
    return response.data;
  }

  async voiceHealth(): Promise<VoiceHealthResponse> {
    const response = await this.client.get("/api/voice/health");
    return response.data;
  }
}

export const apiClient = new ApiClient();