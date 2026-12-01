import type {
  HealthStatus,
  ImageAnalysisResult,
  LivenessEvaluateResponse,
  LivenessStartResponse,
  ReportSummaryItem,
  VideoAnalysisResult,
  VoiceQueryResponse,
} from '../types/verification';

const API_BASE = (import.meta.env.VITE_API_URL || 'https://veritrust-ai-doyw.onrender.com') + '/api/v1';

async function parseJsonOrThrow<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const err = await res.json();
      if (err?.detail) {
        message = typeof err.detail === 'string' ? err.detail : JSON.stringify(err.detail);
      }
    } catch {
      // ignore parse failure
    }
    throw new Error(message);
  }
  return res.json() as Promise<T>;
}

export const api = {
  async getHealth(): Promise<HealthStatus> {
    const res = await fetch(`${API_BASE}/health`);
    return parseJsonOrThrow<HealthStatus>(res);
  },

  async analyzeImage(file: File, saveResult: boolean): Promise<ImageAnalysisResult> {
    const form = new FormData();
    form.append('file', file);
    form.append('save_result', String(saveResult));
    const res = await fetch(`${API_BASE}/image/analyze`, {
      method: 'POST',
      body: form,
    });
    return parseJsonOrThrow<ImageAnalysisResult>(res);
  },

  async analyzeVideo(file: File, saveResult: boolean): Promise<VideoAnalysisResult> {
    const form = new FormData();
    form.append('file', file);
    form.append('save_result', String(saveResult));
    const res = await fetch(`${API_BASE}/video/analyze`, {
      method: 'POST',
      body: form,
    });
    return parseJsonOrThrow<VideoAnalysisResult>(res);
  },

  async getVideoStatus(recordId: string): Promise<VideoAnalysisResult> {
    const res = await fetch(`${API_BASE}/video/${recordId}`);
    return parseJsonOrThrow<VideoAnalysisResult>(res);
  },

  async startLiveness(consentGranted: boolean, numChallenges = 3): Promise<LivenessStartResponse> {
    const res = await fetch(`${API_BASE}/liveness/start`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ consent_granted: consentGranted, num_challenges: numChallenges }),
    });
    return parseJsonOrThrow<LivenessStartResponse>(res);
  },

  async evaluateLivenessFrame(sessionId: string, frameBase64: string): Promise<LivenessEvaluateResponse> {
    const res = await fetch(`${API_BASE}/liveness/evaluate`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ session_id: sessionId, frame_base64: frameBase64 }),
    });
    return parseJsonOrThrow<LivenessEvaluateResponse>(res);
  },

  async queryVoice(
    text: string,
    language: 'auto' | 'en' | 'hi' = 'auto',
    latestReportId?: string | null,
    currentRoute?: string
  ): Promise<VoiceQueryResponse> {
    const res = await fetch(`${API_BASE}/voice/query`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        text,
        language,
        latest_report_id: latestReportId ?? null,
        current_route: currentRoute ?? null,
      }),
    });
    return parseJsonOrThrow<VoiceQueryResponse>(res);
  },

  async listReports(limit = 25): Promise<ReportSummaryItem[]> {
    const res = await fetch(`${API_BASE}/reports?limit=${limit}`);
    return parseJsonOrThrow<ReportSummaryItem[]>(res);
  },

  async getReportDetail(recordId: string): Promise<Record<string, unknown>> {
    const res = await fetch(`${API_BASE}/reports/${recordId}`);
    return parseJsonOrThrow<Record<string, unknown>>(res);
  },

  async deleteReport(recordId: string): Promise<void> {
    const res = await fetch(`${API_BASE}/reports/${recordId}`, { method: 'DELETE' });
    await parseJsonOrThrow<{ deleted: boolean }>(res);
  },

  getPdfDownloadUrl(recordId: string): string {
    return `${API_BASE}/reports/${recordId}/pdf`;
  },
};
