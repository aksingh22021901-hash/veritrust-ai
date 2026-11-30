import React, { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  UploadCloud,
  ShieldCheck,
  FileCheck2,
  AlertTriangle,
  FileText,
  Sparkles,
  Trash2,
} from 'lucide-react';
import { api } from '../services/api';
import type { ImageAnalysisResult } from '../types/verification';
import { StatusBadge } from '../components/common/StatusBadge';
import { ConfidenceGauge } from '../components/common/ConfidenceGauge';
import { ProgressPipeline } from '../components/common/ProgressPipeline';
import { HeatmapOverlayViewer } from '../components/forensics/HeatmapOverlayViewer';
import { useVoiceAssistant } from '../hooks/useVoiceAssistant';

const PIPELINE_STEPS = [
  'Upload',
  'Validation',
  'Metadata / C2PA',
  'ViT AI Model',
  'Forensic Heatmap',
  'Verdict Report',
];

export const ImageAnalysisPage: React.FC = () => {
  const { setLatestReportId, analyzeTriggerNonce } = useVoiceAssistant();
  const [file, setFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string>('');
  const [saveResult, setSaveResult] = useState(false);
  const [running, setRunning] = useState(false);
  const [activeStep, setActiveStep] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<ImageAnalysisResult | null>(null);
  const inputRef = useRef<HTMLInputElement | null>(null);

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
      setError('Please select a JPG, JPEG, PNG, or WEBP image first.');
      return;
    }
    setRunning(true);
    setError(null);
    setActiveStep(1);

    const timer = window.setInterval(() => {
      setActiveStep((s) => (s < PIPELINE_STEPS.length - 1 ? s + 1 : s));
    }, 450);

    try {
      const res = await api.analyzeImage(file, saveResult);
      setResult(res);
      setLatestReportId(res.id);
      setActiveStep(PIPELINE_STEPS.length);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Image analysis failed.');
    } finally {
      window.clearInterval(timer);
      setRunning(false);
    }
  };

  useEffect(() => {
    if (analyzeTriggerNonce > 0 && file && !running) {
      void handleAnalyze();
    }
  }, [analyzeTriggerNonce]);

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl sm:text-3xl font-bold text-slate-900 dark:text-white">
            AI Image Verification & Forensic Heatmap
          </h1>
          <p className="text-sm text-slate-600 dark:text-slate-400">
            Inspect images for AI generation patterns, manipulation residuals, EXIF camera provenance, and C2PA markers.
          </p>
        </div>
      </div>

      {/* Upload Dropzone & Preview */}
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
              accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp"
              className="hidden"
              onChange={(e) => selectFile(e.target.files?.[0] || null)}
            />
            <UploadCloud className="w-10 h-10 text-cyan-500 mx-auto mb-2" />
            <p className="text-sm font-semibold text-slate-800 dark:text-slate-100">
              Drag & drop image or click to browse
            </p>
            <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
              Supports JPG, JPEG, PNG, WEBP (max 20 MB). Auto-deleted after analysis.
            </p>
          </div>

          {previewUrl && (
            <div className="space-y-2">
              <div className="flex items-center justify-between text-xs text-slate-500 dark:text-slate-400">
                <span className="font-mono truncate max-w-[230px]">{file?.name}</span>
                <button
                  type="button"
                  onClick={() => {
                    setFile(null);
                    setPreviewUrl('');
                    setResult(null);
                  }}
                  className="text-rose-500 inline-flex items-center gap-1 hover:underline"
                >
                  <Trash2 className="w-3.5 h-3.5" /> Clear
                </button>
              </div>
              <img
                src={previewUrl}
                alt="Uploaded preview"
                className="w-full max-h-64 object-contain rounded-xl bg-slate-950 border border-slate-200 dark:border-slate-800"
              />
            </div>
          )}

          <label className="flex items-center gap-2 text-xs text-slate-600 dark:text-slate-300 cursor-pointer">
            <input
              type="checkbox"
              checked={saveResult}
              onChange={(e) => setSaveResult(e.target.checked)}
              className="rounded accent-cyan-500"
            />
            <span>Save anonymized report summary to history (raw file still auto-deleted)</span>
          </label>

          <button
            type="button"
            disabled={!file || running}
            onClick={() => void handleAnalyze()}
            className="w-full py-3 rounded-xl bg-gradient-to-r from-cyan-500 to-blue-600 text-white font-semibold text-sm flex items-center justify-center gap-2 disabled:opacity-50 hover:brightness-110 transition"
          >
            <Sparkles className="w-4 h-4" />
            <span>{running ? 'Running Forensic Pipeline...' : 'Analyze Image'}</span>
          </button>

          {error && (
            <div className="rounded-xl bg-rose-500/10 border border-rose-500/30 p-3 text-xs text-rose-500">
              {error}
            </div>
          )}
        </div>

        {/* Verdict & Provenance Summary */}
        <div className="lg:col-span-7 space-y-5">
          {(running || result) && (
            <ProgressPipeline steps={PIPELINE_STEPS} activeStep={activeStep} running={running} />
          )}

          {result ? (
            <div className="cyber-card rounded-2xl p-5 space-y-5">
              <div className="flex flex-wrap items-center justify-between gap-4">
                <div className="space-y-2">
                  <div className="text-xs uppercase tracking-wider text-slate-500 dark:text-slate-400">
                    Verification Classification
                  </div>
                  <StatusBadge verdict={result.prediction} large />
                  <p className="text-sm text-slate-700 dark:text-slate-200 max-w-xl leading-relaxed">
                    {result.explanation}
                  </p>
                </div>
                <ConfidenceGauge score={result.confidence_score} verdict={result.prediction} />
              </div>

              {/* Digital Authenticity & C2PA Provenance */}
              <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900/60 p-4 space-y-2">
                <div className="flex items-center justify-between">
                  <h3 className="text-sm font-semibold text-slate-900 dark:text-white flex items-center gap-2">
                    <FileCheck2 className="w-4 h-4 text-cyan-500" />
                    Digital Authenticity & Provenance (EXIF / C2PA)
                  </h3>
                  <span className="text-xs font-mono text-slate-500 dark:text-slate-400">
                    {result.width}x{result.height} • {result.format}
                  </span>
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs">
                  <div>
                    <span className="text-slate-500">C2PA Credentials:</span>{' '}
                    <span className="font-medium text-slate-800 dark:text-slate-200">
                      {result.provenance.c2pa_status}
                    </span>
                  </div>
                  <div>
                    <span className="text-slate-500">Camera EXIF:</span>{' '}
                    <span className="font-medium text-slate-800 dark:text-slate-200">
                      {result.provenance.has_exif
                        ? `${result.provenance.camera_make || 'Present'} ${result.provenance.camera_model || ''}`
                        : 'Absent / Stripped'}
                    </span>
                  </div>
                  <div>
                    <span className="text-slate-500">AI Software Tag:</span>{' '}
                    <span className="font-medium text-slate-800 dark:text-slate-200">
                      {result.provenance.ai_software_signature || 'None detected'}
                    </span>
                  </div>
                  <div>
                    <span className="text-slate-500">SHA-256:</span>{' '}
                    <span className="font-mono text-slate-700 dark:text-slate-300">
                      {result.file_sha256.slice(0, 16)}...
                    </span>
                  </div>
                </div>
              </div>

              {/* Indicators */}
              <div className="space-y-2">
                <h3 className="text-sm font-semibold text-slate-900 dark:text-white">Detection Indicators</h3>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                  {result.indicators.map((ind) => (
                    <div
                      key={ind.name}
                      className="rounded-xl border border-slate-200 dark:border-slate-800 p-3 text-xs space-y-1"
                    >
                      <div className="flex items-center justify-between">
                        <span className="font-semibold text-slate-900 dark:text-white">{ind.name}</span>
                        <span className="uppercase text-[10px] font-mono px-1.5 py-0.5 rounded bg-slate-100 dark:bg-slate-800">
                          {ind.severity}
                        </span>
                      </div>
                      <p className="text-slate-700 dark:text-slate-300">{ind.summary}</p>
                      {ind.details && <p className="text-[11px] text-slate-500">{ind.details}</p>}
                    </div>
                  ))}
                </div>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-slate-200 dark:border-slate-800">
                <div className="text-xs text-amber-600 dark:text-amber-300 flex items-center gap-1.5">
                  <AlertTriangle className="w-4 h-4 shrink-0" />
                  <span>{result.limitations[0]}</span>
                </div>
                <Link
                  to={`/report/${result.id}`}
                  className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-cyan-500 text-white text-xs font-semibold hover:bg-cyan-600"
                >
                  <FileText className="w-3.5 h-3.5" />
                  <span>Open Detailed Report & PDF</span>
                </Link>
              </div>
            </div>
          ) : (
            <div className="cyber-card rounded-2xl p-8 text-center space-y-3">
              <ShieldCheck className="w-12 h-12 text-cyan-500 mx-auto opacity-80" />
              <h3 className="text-lg font-bold text-slate-900 dark:text-white">Ready for Image Forensics</h3>
              <p className="text-sm text-slate-500 dark:text-slate-400 max-w-md mx-auto">
                Upload a photo on the left and click <strong>Analyze Image</strong> to inspect AI predictions,
                C2PA provenance, and the interactive Forensic Heatmap.
              </p>
            </div>
          )}
        </div>
      </div>

      {/* Interactive AI Forensic Heatmap */}
      {result && result.forensic_heatmap.available && previewUrl && (
        <HeatmapOverlayViewer originalPreviewUrl={previewUrl} heatmap={result.forensic_heatmap} />
      )}
    </div>
  );
};
