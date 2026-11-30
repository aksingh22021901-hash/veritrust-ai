import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { api } from '../services/api';

export interface VoiceMessage {
  id: string;
  sender: 'user' | 'assistant';
  text: string;
  language: 'en' | 'hi';
  timestamp: string;
}

interface VoiceContextValue {
  messages: VoiceMessage[];
  listening: boolean;
  speaking: boolean;
  ttsEnabled: boolean;
  setTtsEnabled: (v: boolean) => void;
  language: 'auto' | 'en' | 'hi';
  setLanguage: (lang: 'auto' | 'en' | 'hi') => void;
  latestReportId: string | null;
  setLatestReportId: (id: string | null) => void;
  speechSupported: boolean;
  startListening: () => void;
  stopListening: () => void;
  sendQuery: (text: string) => Promise<void>;
  speakText: (text: string, langCode?: 'en-IN' | 'hi-IN') => void;
  stopSpeaking: () => void;
  analyzeTriggerNonce: number;
}

const VoiceContext = createContext<VoiceContextValue | null>(null);

interface SpeechRecognitionLike {
  lang: string;
  interimResults: boolean;
  maxAlternatives: number;
  onresult: ((event: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null;
  onerror: ((event: { error: string }) => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
}

export const VoiceProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const navigate = useNavigate();
  const location = useLocation();

  const [messages, setMessages] = useState<VoiceMessage[]>([
    {
      id: 'welcome',
      sender: 'assistant',
      text: "Hello! I'm the VeriTrust AI Assistant (English & हिंदी). Ask me to check a photo, analyze a video, start human liveness verification, or explain any report.",
      language: 'en',
      timestamp: new Date().toLocaleTimeString(),
    },
  ]);
  const [listening, setListening] = useState(false);
  const [speaking, setSpeaking] = useState(false);
  const [ttsEnabled, setTtsEnabled] = useState(true);
  const [language, setLanguage] = useState<'auto' | 'en' | 'hi'>('auto');
  const [latestReportId, setLatestReportId] = useState<string | null>(null);
  const [analyzeTriggerNonce, setAnalyzeTriggerNonce] = useState(0);

  const recognitionRef = useRef<SpeechRecognitionLike | null>(null);

  const getSpeechRecognitionCtor = () => {
    const win = window as unknown as Record<string, unknown>;
    return (win.SpeechRecognition || win.webkitSpeechRecognition) as
      | (new () => SpeechRecognitionLike)
      | undefined;
  };

  const speechSupported = typeof window !== 'undefined' && Boolean(getSpeechRecognitionCtor());

  const stopSpeaking = useCallback(() => {
    if ('speechSynthesis' in window) {
      window.speechSynthesis.cancel();
    }
    setSpeaking(false);
  }, []);

  const speakText = useCallback(
    (text: string, langCode: 'en-IN' | 'hi-IN' = 'en-IN') => {
      if (!ttsEnabled || !('speechSynthesis' in window)) return;
      window.speechSynthesis.cancel();
      const utterance = new SpeechSynthesisUtterance(text);
      utterance.lang = langCode;
      utterance.rate = 0.98;
      utterance.pitch = 1.0;

      const voices = window.speechSynthesis.getVoices();
      const matched =
        voices.find((v) => v.lang.toLowerCase() === langCode.toLowerCase()) ||
        voices.find((v) => v.lang.toLowerCase().startsWith(langCode.slice(0, 2).toLowerCase()));
      if (matched) utterance.voice = matched;

      utterance.onstart = () => setSpeaking(true);
      utterance.onend = () => setSpeaking(false);
      utterance.onerror = () => setSpeaking(false);
      window.speechSynthesis.speak(utterance);
    },
    [ttsEnabled]
  );

  const sendQuery = useCallback(
    async (text: string) => {
      const trimmed = text.trim();
      if (!trimmed) return;

      const userMsg: VoiceMessage = {
        id: `u_${Date.now()}`,
        sender: 'user',
        text: trimmed,
        language: language === 'hi' ? 'hi' : 'en',
        timestamp: new Date().toLocaleTimeString(),
      };
      setMessages((prev) => [...prev, userMsg]);

      try {
        const res = await api.queryVoice(trimmed, language, latestReportId, location.pathname);
        const botMsg: VoiceMessage = {
          id: `a_${Date.now()}`,
          sender: 'assistant',
          text: res.reply_text,
          language: res.language,
          timestamp: new Date().toLocaleTimeString(),
        };
        setMessages((prev) => [...prev, botMsg]);
        speakText(res.reply_text, res.speech_lang_code);

        if (res.target_route && res.target_route !== location.pathname) {
          navigate(res.target_route);
        }
        if (res.action === 'trigger_analyze') {
          setAnalyzeTriggerNonce((n) => n + 1);
        }
      } catch (err) {
        const fallback = err instanceof Error ? err.message : 'Voice assistant request failed.';
        setMessages((prev) => [
          ...prev,
          {
            id: `e_${Date.now()}`,
            sender: 'assistant',
            text: `Error: ${fallback}`,
            language: 'en',
            timestamp: new Date().toLocaleTimeString(),
          },
        ]);
      }
    },
    [language, latestReportId, location.pathname, navigate, speakText]
  );

  const startListening = useCallback(() => {
    const Ctor = getSpeechRecognitionCtor();
    if (!Ctor) return;
    stopSpeaking();

    const recognition = new Ctor();
    recognition.lang = language === 'hi' ? 'hi-IN' : 'en-IN';
    recognition.interimResults = false;
    recognition.maxAlternatives = 1;

    recognition.onresult = (event) => {
      const transcript = event.results?.[0]?.[0]?.transcript || '';
      if (transcript) {
        void sendQuery(transcript);
      }
    };
    recognition.onerror = () => setListening(false);
    recognition.onend = () => setListening(false);

    recognitionRef.current = recognition;
    setListening(true);
    recognition.start();
  }, [language, sendQuery, stopSpeaking]);

  const stopListening = useCallback(() => {
    recognitionRef.current?.stop();
    setListening(false);
  }, []);

  useEffect(() => {
    return () => {
      recognitionRef.current?.stop();
      if ('speechSynthesis' in window) window.speechSynthesis.cancel();
    };
  }, []);

  return (
    <VoiceContext.Provider
      value={{
        messages,
        listening,
        speaking,
        ttsEnabled,
        setTtsEnabled,
        language,
        setLanguage,
        latestReportId,
        setLatestReportId,
        speechSupported,
        startListening,
        stopListening,
        sendQuery,
        speakText,
        stopSpeaking,
        analyzeTriggerNonce,
      }}
    >
      {children}
    </VoiceContext.Provider>
  );
};

export function useVoiceAssistant() {
  const ctx = useContext(VoiceContext);
  if (!ctx) throw new Error('useVoiceAssistant must be used inside VoiceProvider');
  return ctx;
}
