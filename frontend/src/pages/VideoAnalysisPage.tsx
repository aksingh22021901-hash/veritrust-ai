import React, { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  UploadCloud,
  Video as VideoIcon,
  FileText,
  Volume2,
  AlertTriangle,
  Sparkles,
} from 'lucide-react';
import { api } from '../services/api';
import type { VideoAnalysisResult } from '../types/verification';
import { StatusBadge } from '../components/common/StatusBadge';
import { ConfidenceGauge } from '../components/common/ConfidenceGauge';
import { ProgressPipeline } from '../components/common/ProgressPipeline';
import { SuspiciousTimeline } from '../components/video/SuspiciousTimeline';
import { useVoiceAssistant } from '../hooks/useVoiceAssistant';

const VIDEO_STEPS = [
  'Upload',
  'FFmpeg Extract',
  'Frame Deepfake AI',
  'Temporal Check',
  'Audio-Video Sync',
  'Report Ready',
];

export const VideoAnalysisPage: React.FC = () => {
  const { setLatestReportId, analyzeTriggerNonce } = useVoiceAssistant();
  const [file, setFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState('');
  const [saveResult, setSaveResult] = useState(false);
  const [running, setRunning] = useState(false);
  const [activeStep, setActiveStep] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<VideoAnalysisResult | null>(null);
  const inputRef = useRef<HTMLInputElement | null>(null);
  const videoRef = useRef<HTMLVideoElement | null>(null);

  useEffect(() => {
    return () => {
      if (previewUrl) URL.revokeObjectURL(previewUrl);
    };
  }, [previewUrl]);

  const selectFile = (chosen: File | null) => {
    if (!chosen) return;
    setError(null);
    setResult(null);
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setFile(chosen);
    setPreviewUrl(URL.createObjectURL(chosen));
  };

  const handleAnalyze = async () => {
    if (!file) {
      setError('Please select an MP4, MOV, or WEBM video first.');
      return;
    }
    setRunning(true);
    setError(null);
    setActiveStep(1);

    try {
      const initial = await api.analyzeVideo(file, saveResult);
      setResult(initial);

      // Poll until completed or failed
      let current = initial;
      let tick = 1;
      while (current.status === 'queued' || current.status === 'processing') {
        await new Promise((r) => setTimeout(r, 1200));
        tick = Math.min(VIDEO_STEPS.length - 1, tick + 1);
        setActiveStep(tick);
        current = await api.getVideoStatus(initial.id);
        setResult(current);
      }

      setActiveStep(VIDEO_STEPS.length);
      if (current.status === 'completed') {
        setLatestReportId(current.id);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Video verification failed.');
    } finally {
      setRunning(false);
    }
  };

  useEffect(() => {
    if (analyzeTriggerNonce > 0 && file && !running) {
      void handleAnalyze();
    }
  }, [analyzeTriggerNonce]);

  const seekVideo = (seconds: number) => {
    if (videoRef.current) {
      videoRef.current.currentTime = seconds;
      void videoRef.current.play().catch(() => {});
    }
  };

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6">
      <div>
        <h1 className="text-2xl sm:text-3xl font-bold text-slate-900 dark:text-white">
          AI Video Deepfake & Temporal Verification
        </h1>
        <p className="text-sm text-slate-600 dark:text-slate-400">
          FFmpeg frame extraction, deepfake classification, temporal consistency, audio-video lip sync, and suspicious timestamp timeline.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-5 cyber-card rounded-2xl p-5 space-y-4">
          <div
            onDragOver={(e) => e.preventDefault()}
            onDrop={(e) => {
              e.preventDefault();
              selectFile(e.dataTransfer.files?.[0] || null);
            }}
            onClick={() => inputRef.current?.click()}
            className="border-2 border-dashed border-slate-300 dark:border-slate-700 hover:border-cyan-500 rounded-2xl p-6 text-center cursor-pointer transition-colors"
          >
            <input
              ref={inputRef}
              type="file"
              accept=".mp4,.mov,.webm,video/mp4,video/quicktime,video/webm"
              className="hidden"
              onChange={(e) => selectFile(e.target.files?.[0] || null)}
            />
            <UploadCloud className="w-10 h-10 text-purple-500 mx-auto mb-2" />
            <p className="text-sm font-semibold text-slate-800 dark:text-slate-100">
              Drag & drop video or click to browse
            </p>
            <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
              Supports MP4, MOV, WEBM (max 120 MB). Auto-deleted after analysis.
            </p>
          </div>

          {previewUrl && (
            <video
              ref={videoRef}
              src={previewUrl}
              controls
              className="w-full max-h-64 rounded-xl bg-black border border-slate-200 dark:border-slate-800"
            />
          )}

          <label className="flex items-center gap-2 text-xs text-slate-600 dark:text-slate-300 cursor-pointer">
            <input
              type="checkbox"
              checked={saveResult}
              onChange={(e) => setSaveResult(e.target.checked)}
              className="rounded accent-cyan-500"
            />
            <span>Save forensic report summary to history</span>
          </label>

          <button
            type="button"
            disabled={!file || running}
            onClick={() => void handleAnalyze()}
            className="w-full py-3 rounded-xl bg-gradient-to-r from-purple-500 to-indigo-600 text-white font-semibold text-sm flex items-center justify-center gap-2 disabled:opacity-50 hover:brightness-110 transition"
          >
            <Sparkles className="w-4 h-4" />
            <span>{running ? 'Analyzing Video Frames...' : 'Analyze Video'}</span>
          </button>

          {error && (
            <div className="rounded-xl bg-rose-500/10 border border-rose-500/30 p-3 text-xs text-rose-500">
              {error}
            </div>
          )}
        </div>

        <div className="lg:col-span-7 space-y-5">
          {(running || result) && (
            <ProgressPipeline steps={VIDEO_STEPS} activeStep={activeStep} running={running} />
          )}

          {result && result.status === 'completed' ? (
            <div className="cyber-card rounded-2xl p-5 space-y-5">
              <div className="flex flex-wrap items-center justify-between gap-4">
                <div className="space-y-2">
                  <div className="text-xs uppercase tracking-wider text-slate-500 dark:text-slate-400">
                    Overall Video Verdict
                  </div>
                  <StatusBadge verdict={result.prediction} large />
                  <p className="text-sm text-slate-700 dark:text-slate-200 max-w-xl">
                    {result.explanation}
                  </p>
                  <div className="text-xs font-mono text-slate-500 dark:text-slate-400">
                    {result.resolution} • {result.duration_sec}s • {result.fps} FPS • {result.frames_analyzed} frames analyzed
                  </div>
                </div>
                <ConfidenceGauge score={result.confidence_score} verdict={result.prediction} />
              </div>

              {result.audio_video_sync && (
                <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900/60 p-4 space-y-1">
                  <div className="flex items-center justify-between text-sm font-semibold text-slate-900 dark:text-white">
                    <span className="flex items-center gap-2">
                      <Volume2 className="w-4 h-4 text-cyan-500" />
                      Audio-Video Synchronization
                    </span>
                    <span className="text-xs font-mono uppercase px-2 py-0.5 rounded bg-cyan-500/15 text-cyan-500">
                      {result.audio_video_sync.sync_status}
                    </span>
                  </div>
                  <p className="text-xs text-slate-600 dark:text-slate-300">
                    {result.audio_video_sync.explanation}
                  </p>
                </div>
              )}

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
                {result.indicators.map((ind) => (
                  <div key={ind.name} className="rounded-xl border border-slate-200 dark:border-slate-800 p-3 text-xs space-y-1">
                    <div className="font-semibold text-slate-900 dark:text-white">{ind.name}</div>
                    <p className="text-slate-600 dark:text-slate-300">{ind.summary}</p>
                  </div>
                ))}
              </div>

              <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-slate-200 dark:border-slate-800">
                <span className="text-xs text-amber-600 dark:text-amber-300 flex items-center gap-1.5">
                  <AlertTriangle className="w-4 h-4 shrink-0" />
                  {result.limitations[0]}
                </span>
                <Link
                  to={`/report/${result.id}`}
                  className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-cyan-500 text-white text-xs font-semibold hover:bg-cyan-600"
                >
                  <FileText className="w-3.5 h-3.5" />
                  <span>Detailed Report & PDF</span>
                </Link>
              </div>
            </div>
          ) : (
            <div className="cyber-card rounded-2xl p-8 text-center space-y-3">
              <VideoIcon className="w-12 h-12 text-purple-500 mx-auto opacity-80" />
              <h3 className="text-lg font-bold text-slate-900 dark:text-white">Ready for Video Deepfake Analysis</h3>
              <p className="text-sm text-slate-500 dark:text-slate-400 max-w-md mx-auto">
                Upload an MP4, MOV, or WEBM clip to extract frames with FFmpeg, examine temporal continuity,
                check lip-audio alignment, and inspect suspicious timestamps.
              </p>
            </div>
          )}
        </div>
      </div>

      {result && result.frame_timeline.length > 0 && (
        <SuspiciousTimeline
          timeline={result.frame_timeline}
          suspicious={result.suspicious_timestamps}
          onSeekTimestamp={seekVideo}
        />
      )}
    </div>
  );
};
