import React, { useState } from 'react';
import { Mic, MicOff, Send, Volume2, VolumeX, Languages, Sparkles } from 'lucide-react';
import { useVoiceAssistant } from '../hooks/useVoiceAssistant';

const SAMPLE_COMMANDS = [
  'Check whether this photo is real or fake.',
  'Analyze this video.',
  'Explain why this image looks suspicious.',
  'Start human verification.',
  'Explain my verification report in Hindi.',
  'AI Forensic Heatmap कैसे काम करता है?',
];

export const VoiceAssistantPage: React.FC = () => {
  const {
    messages,
    listening,
    speaking,
    ttsEnabled,
    setTtsEnabled,
    language,
    setLanguage,
    speechSupported,
    startListening,
    stopListening,
    sendQuery,
    stopSpeaking,
  } = useVoiceAssistant();

  const [text, setText] = useState('');

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!text.trim()) return;
    void sendQuery(text);
    setText('');
  };

  return (
    <div className="max-w-5xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl sm:text-3xl font-bold text-slate-900 dark:text-white">
            Bilingual AI Voice Assistant (English & हिंदी)
          </h1>
          <p className="text-sm text-slate-600 dark:text-slate-400">
            Voice navigation, verification commands, spoken forensic report summaries, and deepfake Q&A.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <div className="flex items-center gap-1 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-xl p-1 text-xs">
            <Languages className="w-3.5 h-3.5 text-cyan-500 ml-1.5" />
            {(['auto', 'en', 'hi'] as const).map((langOpt) => (
              <button
                key={langOpt}
                type="button"
                onClick={() => setLanguage(langOpt)}
                className={`px-2.5 py-1 rounded-lg font-medium ${
                  language === langOpt
                    ? 'bg-cyan-500 text-white'
                    : 'text-slate-600 dark:text-slate-300'
                }`}
              >
                {langOpt === 'auto' ? 'Auto' : langOpt === 'en' ? 'English' : 'हिंदी'}
              </button>
            ))}
          </div>

          <button
            type="button"
            onClick={() => {
              if (speaking) stopSpeaking();
              setTtsEnabled(!ttsEnabled);
            }}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 text-xs font-semibold"
          >
            {ttsEnabled ? <Volume2 className="w-4 h-4 text-emerald-500" /> : <VolumeX className="w-4 h-4 text-slate-400" />}
            <span>{ttsEnabled ? 'Voice On' : 'Voice Muted'}</span>
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Voice Control & Quick Prompts */}
        <div className="lg:col-span-4 cyber-card rounded-2xl p-5 space-y-5">
          <div className="text-center space-y-3 py-4">
            <button
              type="button"
              disabled={!speechSupported}
              onClick={listening ? stopListening : startListening}
              className={`w-24 h-24 rounded-full mx-auto flex items-center justify-center text-white shadow-2xl transition-all ${
                listening
                  ? 'bg-rose-500 animate-pulse shadow-rose-500/40 scale-105'
                  : 'bg-gradient-to-br from-cyan-500 to-blue-600 shadow-cyan-500/30 hover:scale-105'
              } disabled:opacity-40`}
            >
              {listening ? <MicOff className="w-9 h-9" /> : <Mic className="w-9 h-9" />}
            </button>
            <div className="text-sm font-bold text-slate-900 dark:text-white">
              {listening ? 'Listening... Speak now' : speechSupported ? 'Tap Microphone to Speak' : 'Use Text Chat Below'}
            </div>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              {speechSupported
                ? 'Microphone activates only when you click the button (user consent enforced).'
                : 'SpeechRecognition is unavailable in this browser; full bilingual text chat is active.'}
            </p>
          </div>

          <div className="space-y-2">
            <div className="text-xs font-semibold uppercase tracking-wider text-slate-500 flex items-center gap-1.5">
              <Sparkles className="w-3.5 h-3.5 text-cyan-500" />
              Try Voice / Text Commands
            </div>
            <div className="space-y-1.5">
              {SAMPLE_COMMANDS.map((cmd) => (
                <button
                  key={cmd}
                  type="button"
                  onClick={() => void sendQuery(cmd)}
                  className="w-full text-left text-xs px-3 py-2 rounded-xl bg-slate-100 dark:bg-slate-900 hover:bg-cyan-500/15 border border-slate-200 dark:border-slate-800 transition-colors"
                >
                  {cmd}
                </button>
              ))}
            </div>
          </div>
        </div>

        {/* Conversation Transcript */}
        <div className="lg:col-span-8 cyber-card rounded-2xl p-5 flex flex-col h-[540px]">
          <div className="flex-1 overflow-y-auto space-y-3 pr-1">
            {messages.map((m) => (
              <div key={m.id} className={`flex ${m.sender === 'user' ? 'justify-end' : 'justify-start'}`}>
                <div
                  className={`max-w-[82%] rounded-2xl px-4 py-3 text-sm leading-relaxed ${
                    m.sender === 'user'
                      ? 'bg-gradient-to-r from-cyan-600 to-blue-600 text-white'
                      : 'bg-slate-100 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 text-slate-800 dark:text-slate-100'
                  }`}
                >
                  <p>{m.text}</p>
                  <div className="text-[10px] opacity-65 mt-1">{m.timestamp}</div>
                </div>
              </div>
            ))}
          </div>

          <form onSubmit={handleSubmit} className="pt-4 mt-3 border-t border-slate-200 dark:border-slate-800 flex gap-2">
            <input
              type="text"
              value={text}
              onChange={(e) => setText(e.target.value)}
              placeholder="Type a command or question in English or हिंदी..."
              className="flex-1 rounded-xl bg-slate-100 dark:bg-slate-900 border border-slate-200 dark:border-slate-700 px-4 py-3 text-sm focus:outline-none focus:border-cyan-500"
            />
            <button
              type="submit"
              className="px-5 py-3 rounded-xl bg-cyan-500 hover:bg-cyan-600 text-white font-semibold text-sm inline-flex items-center gap-2"
            >
              <Send className="w-4 h-4" />
              <span>Send</span>
            </button>
          </form>
        </div>
      </div>
    </div>
  );
};
