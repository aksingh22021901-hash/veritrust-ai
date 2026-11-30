import React, { useState } from 'react';
import { Mic, MicOff, MessageSquare, Send, X, Volume2, VolumeX } from 'lucide-react';
import { useVoiceAssistant } from '../../hooks/useVoiceAssistant';

export const FloatingVoiceWidget: React.FC = () => {
  const {
    messages,
    listening,
    ttsEnabled,
    setTtsEnabled,
    language,
    setLanguage,
    speechSupported,
    startListening,
    stopListening,
    sendQuery,
  } = useVoiceAssistant();

  const [open, setOpen] = useState(false);
  const [input, setInput] = useState('');
  const [micConsentGiven, setMicConsentGiven] = useState(false);

  const handleMicToggle = () => {
    if (!micConsentGiven) {
      setMicConsentGiven(true);
    }
    if (listening) {
      stopListening();
    } else {
      startListening();
    }
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim()) return;
    void sendQuery(input);
    setInput('');
  };

  return (
    <div className="fixed bottom-5 right-5 z-50">
      {open && (
        <div className="mb-3 w-[340px] sm:w-[380px] rounded-2xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-[#0d1424] shadow-2xl overflow-hidden">
          <div className="px-4 py-3 bg-gradient-to-r from-cyan-600 to-blue-600 text-white flex items-center justify-between">
            <div>
              <h4 className="text-sm font-semibold">VeriTrust Voice Assistant</h4>
              <p className="text-[11px] text-cyan-100">English & हिंदी Bilingual AI</p>
            </div>
            <div className="flex items-center gap-1.5">
              <button
                type="button"
                onClick={() => setTtsEnabled(!ttsEnabled)}
                title={ttsEnabled ? 'Mute voice output' : 'Enable voice output'}
                className="p-1.5 rounded-lg bg-white/15 hover:bg-white/25"
              >
                {ttsEnabled ? <Volume2 className="w-4 h-4" /> : <VolumeX className="w-4 h-4" />}
              </button>
              <button
                type="button"
                onClick={() => setOpen(false)}
                className="p-1.5 rounded-lg bg-white/15 hover:bg-white/25"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
          </div>

          <div className="px-3 py-2 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between gap-2 text-xs">
            <span className="text-slate-500 dark:text-slate-400">Language:</span>
            <div className="flex gap-1">
              {(['auto', 'en', 'hi'] as const).map((l) => (
                <button
                  key={l}
                  type="button"
                  onClick={() => setLanguage(l)}
                  className={`px-2 py-0.5 rounded-md font-medium ${
                    language === l
                      ? 'bg-cyan-500 text-white'
                      : 'bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300'
                  }`}
                >
                  {l === 'auto' ? 'Auto' : l === 'en' ? 'English' : 'हिंदी'}
                </button>
              ))}
            </div>
          </div>

          <div className="h-64 overflow-y-auto p-3 space-y-2.5 text-xs">
            {messages.map((m) => (
              <div
                key={m.id}
                className={`flex ${m.sender === 'user' ? 'justify-end' : 'justify-start'}`}
              >
                <div
                  className={`max-w-[85%] rounded-xl px-3 py-2 leading-relaxed ${
                    m.sender === 'user'
                      ? 'bg-cyan-600 text-white'
                      : 'bg-slate-100 dark:bg-slate-800 text-slate-800 dark:text-slate-100'
                  }`}
                >
                  {m.text}
                </div>
              </div>
            ))}
          </div>

          <div className="px-3 pb-2 flex flex-wrap gap-1.5">
            {[
              'Check photo real or fake',
              'Start human verification',
              'Explain my verification report in Hindi',
            ].map((cmd) => (
              <button
                key={cmd}
                type="button"
                onClick={() => void sendQuery(cmd)}
                className="text-[11px] px-2 py-1 rounded-full bg-slate-100 dark:bg-slate-800 hover:bg-cyan-500/20 text-slate-700 dark:text-slate-200 transition-colors"
              >
                {cmd}
              </button>
            ))}
          </div>

          <form
            onSubmit={handleSubmit}
            className="p-2.5 border-t border-slate-200 dark:border-slate-800 flex items-center gap-2"
          >
            {speechSupported && (
              <button
                type="button"
                onClick={handleMicToggle}
                title={listening ? 'Stop listening' : 'Speak command (mic consent)'}
                className={`p-2 rounded-xl transition-colors ${
                  listening
                    ? 'bg-rose-500 text-white animate-pulse'
                    : 'bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-200 hover:bg-cyan-500/20'
                }`}
              >
                {listening ? <MicOff className="w-4 h-4" /> : <Mic className="w-4 h-4" />}
              </button>
            )}
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask in English or हिंदी..."
              className="flex-1 text-xs bg-slate-100 dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-xl px-3 py-2 focus:outline-none focus:border-cyan-500"
            />
            <button
              type="submit"
              className="p-2 rounded-xl bg-cyan-500 hover:bg-cyan-600 text-white"
            >
              <Send className="w-4 h-4" />
            </button>
          </form>
        </div>
      )}

      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        className="flex items-center gap-2 px-4 py-3 rounded-full bg-gradient-to-r from-cyan-500 to-blue-600 text-white font-semibold text-sm shadow-xl shadow-cyan-500/30 hover:scale-[1.03] transition-transform"
      >
        <MessageSquare className="w-4 h-4" />
        <span className="hidden sm:inline">AI Voice Assistant</span>
      </button>
    </div>
  );
};
