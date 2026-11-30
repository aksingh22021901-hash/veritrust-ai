import React, { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Camera,
  CheckCircle2,
  ShieldAlert,
  Timer,
  RefreshCw,
  FileText,
  AlertTriangle,
} from 'lucide-react';
import { api } from '../services/api';
import type { LivenessEvaluateResponse, LivenessStartResponse } from '../types/verification';
import { ConfidenceGauge } from '../components/common/ConfidenceGauge';
import { StatusBadge } from '../components/common/StatusBadge';
import { useVoiceAssistant } from '../hooks/useVoiceAssistant';

export const LivenessPage: React.FC = () => {
  const { setLatestReportId, speakText } = useVoiceAssistant();
  const [consentChecked, setConsentChecked] = useState(false);
  const [cameraActive, setCameraActive] = useState(false);
  const [session, setSession] = useState<LivenessStartResponse | null>(null);
  const [evalState, setEvalState] = useState<LivenessEvaluateResponse | null>(null);
  const [secondsLeft, setSecondsLeft] = useState(0);
  const [error, setError] = useState<string | null>(null);

  const videoRef = useRef<HTMLVideoElement | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const pollTimerRef = useRef<number | null>(null);

  const stopCamera = () => {
    if (pollTimerRef.current) {
      window.clearInterval(pollTimerRef.current);
      pollTimerRef.current = null;
    }
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
    setCameraActive(false);
  };

  useEffect(() => {
    return () => stopCamera();
  }, []);

  // Countdown timer
  useEffect(() => {
    if (!session || (evalState && evalState.status !== 'active')) return;
    const interval = window.setInterval(() => {
      const diff = Math.max(0, Math.floor((new Date(session.expires_at).getTime() - Date.now()) / 1000));
      setSecondsLeft(diff);
      if (diff <= 0) {
        stopCamera();
      }
    }, 500);
    return () => window.clearInterval(interval);
  }, [session, evalState]);

  const startVerification = async () => {
    if (!consentChecked) {
      setError('Please confirm your webcam consent before starting human verification.');
      return;
    }
    setError(null);
    setEvalState(null);

    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { width: { ideal: 640 }, height: { ideal: 480 }, facingMode: 'user' },
        audio: false,
      });
      streamRef.current = stream;
      setCameraActive(true);

      const started = await api.startLiveness(true, 3);
      setSession(started);
      setSecondsLeft(started.ttl_seconds);

      if (videoRef.current) {
        videoRef.current.srcObject = stream;
        await videoRef.current.play();
      }

      if (started.challenges[0]) {
        speakText(started.challenges[0].instruction_en, 'en-IN');
      }

      // Send frames every 700ms for real-time MediaPipe/OpenCV evaluation
      let inFlight = false;
      let prevStep = 0;
      pollTimerRef.current = window.setInterval(async () => {
        if (inFlight || !videoRef.current || !canvasRef.current) return;
        const video = videoRef.current;
        if (video.readyState < 2) return;

        inFlight = true;
        try {
          const canvas = canvasRef.current;
          canvas.width = 480;
          canvas.height = 360;
          const ctx = canvas.getContext('2d');
          if (!ctx) return;
          ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
          const frameB64 = canvas.toDataURL('image/jpeg', 0.8);

          const res = await api.evaluateLivenessFrame(started.session_id, frameB64);
          setEvalState(res);

          if (res.current_step_index > prevStep && res.status === 'active') {
            prevStep = res.current_step_index;
            const nextCh = res.challenges[res.current_step_index];
            if (nextCh) speakText(nextCh.instruction_en, 'en-IN');
          }

          if (res.status !== 'active') {
            stopCamera();
            if (res.report_id) setLatestReportId(res.report_id);
          }
        } catch (err) {
          setError(err instanceof Error ? err.message : 'Frame evaluation failed.');
        } finally {
          inFlight = false;
        }
      }, 700);
    } catch (err) {
      stopCamera();
      setError(
        err instanceof Error
          ? `Webcam access or session error: ${err.message}`
          : 'Unable to access webcam.'
      );
    }
  };

  const challenges = evalState?.challenges || session?.challenges || [];
  const activeIdx = evalState?.current_step_index ?? 0;
  const activeChallenge = challenges[activeIdx];
  const finalStatus = evalState?.status || session?.status;

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6">
      <div>
        <h1 className="text-2xl sm:text-3xl font-bold text-slate-900 dark:text-white">
          Live Human Liveness Verification
        </h1>
        <p className="text-sm text-slate-600 dark:text-slate-400">
          Randomized challenge-response verification using live computer vision (head pose, EAR blinks, and smile expression).
        </p>
      </div>

      {/* Anti-spoof transparency notice */}
      <div className="rounded-2xl border border-amber-500/35 bg-amber-500/10 p-4 flex items-start gap-3 text-xs text-amber-800 dark:text-amber-200">
        <AlertTriangle className="w-5 h-5 text-amber-500 shrink-0 mt-0.5" />
        <p>
          <strong>Important Security Limitation:</strong> Webcam liveness challenges verify live motion and responsiveness,
          but simple blinking or face detection is <strong>not conclusive proof</strong> against sophisticated spoofing
          attacks (such as virtual deepfake cameras or high-resolution replay attacks). No biometric identity is stored.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Webcam Viewport & Consent */}
        <div className="lg:col-span-7 cyber-card rounded-2xl p-5 space-y-4">
          <div className="relative rounded-2xl overflow-hidden bg-slate-950 border border-slate-800 aspect-[4/3] flex items-center justify-center">
            <video
              ref={videoRef}
              playsInline
              muted
              className={`w-full h-full object-cover -scale-x-100 ${cameraActive ? 'block' : 'hidden'}`}
            />
            <canvas ref={canvasRef} className="hidden" />

            {!cameraActive && (
              <div className="text-center p-6 space-y-3">
                <Camera className="w-12 h-12 text-emerald-500 mx-auto" />
                <p className="text-sm font-semibold text-white">Webcam is currently inactive</p>
                <p className="text-xs text-slate-400 max-w-sm mx-auto">
                  Grant consent below and click Start Human Verification to begin randomized liveness prompts.
                </p>
              </div>
            )}

            {cameraActive && activeChallenge && finalStatus === 'active' && (
              <div className="absolute inset-x-4 bottom-4 rounded-xl bg-slate-950/85 backdrop-blur-md border border-cyan-500/40 p-3.5 text-center">
                <div className="text-[11px] uppercase tracking-wider text-cyan-400 font-semibold">
                  Challenge {activeIdx + 1} of {challenges.length}
                </div>
                <div className="text-base font-bold text-white mt-0.5">{activeChallenge.instruction_en}</div>
                <div className="text-xs text-cyan-200 mt-0.5">{activeChallenge.instruction_hi}</div>
              </div>
            )}

            {cameraActive && (
              <div className="absolute top-3 right-3 px-3 py-1 rounded-full bg-slate-950/80 border border-slate-700 text-xs font-mono text-white flex items-center gap-1.5">
                <Timer className="w-3.5 h-3.5 text-cyan-400" />
                <span>{secondsLeft}s</span>
              </div>
            )}
          </div>

          <label className="flex items-start gap-2.5 text-xs text-slate-700 dark:text-slate-300 cursor-pointer">
            <input
              type="checkbox"
              checked={consentChecked}
              onChange={(e) => setConsentChecked(e.target.checked)}
              className="mt-0.5 rounded accent-emerald-500"
            />
            <span>
              I give explicit consent to activate my webcam temporarily for live challenge-response verification. Frames
              are evaluated in memory and discarded immediately without facial recognition.
            </span>
          </label>

          <div className="flex flex-wrap gap-3">
            <button
              type="button"
              onClick={() => void startVerification()}
              disabled={!consentChecked || cameraActive}
              className="flex-1 py-3 px-5 rounded-xl bg-gradient-to-r from-emerald-500 to-teal-600 text-white font-semibold text-sm flex items-center justify-center gap-2 disabled:opacity-50"
            >
              <RefreshCw className="w-4 h-4" />
              <span>{session ? 'Restart Challenge Session' : 'Start Human Verification'}</span>
            </button>
            {cameraActive && (
              <button
                type="button"
                onClick={stopCamera}
                className="px-4 py-3 rounded-xl border border-rose-500/40 text-rose-500 text-sm font-semibold hover:bg-rose-500/10"
              >
                Stop Camera
              </button>
            )}
          </div>

          {error && (
            <div className="rounded-xl bg-rose-500/10 border border-rose-500/30 p-3 text-xs text-rose-500">
              {error}
            </div>
          )}
        </div>

        {/* Live Telemetry, Checklist & Attempt Logs */}
        <div className="lg:col-span-5 space-y-5">
          {evalState && evalState.status !== 'active' && (
            <div className="cyber-card rounded-2xl p-5 flex items-center justify-between gap-4">
              <div className="space-y-2">
                <StatusBadge
                  verdict={evalState.status === 'passed' ? 'Passed' : evalState.status.toUpperCase()}
                  large
                />
                <p className="text-xs text-slate-600 dark:text-slate-300">{evalState.feedback_en}</p>
                {evalState.report_id && (
                  <Link
                    to={`/report/${evalState.report_id}`}
                    className="inline-flex items-center gap-1.5 text-xs font-semibold text-cyan-500 hover:underline"
                  >
                    <FileText className="w-3.5 h-3.5" />
                    <span>View Report & Export PDF</span>
                  </Link>
                )}
              </div>
              <ConfidenceGauge
                score={evalState.confidence_score}
                verdict={evalState.status === 'passed' ? 'Passed' : 'Failed'}
              />
            </div>
          )}

          <div className="cyber-card rounded-2xl p-5 space-y-3">
            <h3 className="text-sm font-bold text-slate-900 dark:text-white">Challenge Sequence</h3>
            {challenges.length === 0 ? (
              <p className="text-xs text-slate-500">Start a session to generate randomized liveness challenges.</p>
            ) : (
              <div className="space-y-2">
                {challenges.map((ch, idx) => (
                  <div
                    key={ch.step}
                    className={`rounded-xl p-3 border text-xs flex items-center justify-between gap-2 ${
                      ch.completed
                        ? 'border-emerald-500/40 bg-emerald-500/10 text-emerald-600 dark:text-emerald-300'
                        : idx === activeIdx && finalStatus === 'active'
                          ? 'border-cyan-500/50 bg-cyan-500/10'
                          : 'border-slate-200 dark:border-slate-800'
                    }`}
                  >
                    <div>
                      <div className="font-semibold">{ch.instruction_en}</div>
                      <div className="text-[11px] opacity-80">{ch.instruction_hi}</div>
                    </div>
                    {ch.completed ? (
                      <CheckCircle2 className="w-4 h-4 text-emerald-500 shrink-0" />
                    ) : (
                      <span className="font-mono text-[10px] opacity-70">#{idx + 1}</span>
                    )}
                  </div>
                ))}
              </div>
            )}

            {evalState && (
              <div className="rounded-xl bg-slate-100 dark:bg-slate-900 p-3 text-xs space-y-1">
                <div className="font-semibold text-slate-900 dark:text-white">Live Vision Feedback</div>
                <p className="text-slate-600 dark:text-slate-300">{evalState.feedback_en}</p>
                <p className="text-cyan-600 dark:text-cyan-300">{evalState.feedback_hi}</p>
                {Object.keys(evalState.metrics).length > 0 && (
                  <div className="pt-1 font-mono text-[11px] text-slate-500 flex flex-wrap gap-3">
                    <span>Engine: {String(evalState.metrics.engine || '-')}</span>
                    <span>Yaw: {String(evalState.metrics.yaw_offset ?? '-')}</span>
                    <span>EAR: {String(evalState.metrics.ear ?? '-')}</span>
                    <span>Smile: {String(evalState.metrics.smile_score ?? '-')}</span>
                  </div>
                )}
              </div>
            )}
          </div>

          {/* Attempt Logs */}
          <div className="cyber-card rounded-2xl p-5 space-y-2">
            <h3 className="text-sm font-bold text-slate-900 dark:text-white flex items-center gap-2">
              <ShieldAlert className="w-4 h-4 text-cyan-500" />
              Session Attempt Logs
            </h3>
            <div className="max-h-48 overflow-y-auto space-y-1.5 text-[11px] font-mono">
              {(evalState?.attempt_logs || []).slice(-10).reverse().map((log, i) => (
                <div
                  key={i}
                  className="flex items-center justify-between gap-2 px-2.5 py-1.5 rounded-lg bg-slate-100 dark:bg-slate-900/80"
                >
                  <span className="text-slate-500">{new Date(log.timestamp_utc).toLocaleTimeString()}</span>
                  <span className="text-cyan-500">{log.challenge_code}</span>
                  <span className={log.passed_step ? 'text-emerald-500' : 'text-slate-400'}>
                    {log.passed_step ? 'PASS' : log.note}
                  </span>
                </div>
              ))}
              {(!evalState || evalState.attempt_logs.length === 0) && (
                <p className="text-slate-500 font-sans">No attempt telemetry yet.</p>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
