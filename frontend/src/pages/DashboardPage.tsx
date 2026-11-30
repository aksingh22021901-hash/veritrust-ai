import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Image as ImageIcon,
  Video,
  ScanFace,
  Mic,
  Trash2,
  ExternalLink,
  Cpu,
  Database,
  Film,
  RefreshCw,
} from 'lucide-react';
import { api } from '../services/api';
import type { HealthStatus, ReportSummaryItem } from '../types/verification';
import { StatusBadge } from '../components/common/StatusBadge';

export const DashboardPage: React.FC = () => {
  const [reports, setReports] = useState<ReportSummaryItem[]>([]);
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [loading, setLoading] = useState(true);

  const loadData = async () => {
    setLoading(true);
    try {
      const [repList, hStatus] = await Promise.all([api.listReports(25), api.getHealth()]);
      setReports(repList);
      setHealth(hStatus);
    } catch {
      // ignore initial error if backend still starting
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadData();
  }, []);

  const handleDelete = async (id: string) => {
    await api.deleteReport(id);
    setReports((prev) => prev.filter((r) => r.id !== id));
  };

  const quickModules = [
    {
      title: 'Image Verification',
      desc: 'Upload JPG, PNG, or WEBP for ViT AI detection, C2PA provenance & Forensic Heatmap.',
      to: '/image',
      icon: ImageIcon,
      accent: 'from-cyan-500 to-blue-600',
    },
    {
      title: 'Video Verification',
      desc: 'Upload MP4, MOV, or WEBM for FFmpeg frame analysis, temporal flicker & AV sync.',
      to: '/video',
      icon: Video,
      accent: 'from-purple-500 to-indigo-600',
    },
    {
      title: 'Human Liveness',
      desc: 'Consent-gated webcam challenge with randomized head turns, blinks, and smile checks.',
      to: '/liveness',
      icon: ScanFace,
      accent: 'from-emerald-500 to-teal-600',
    },
    {
      title: 'Bilingual Voice AI',
      desc: 'Speak or chat in Hindi or English to run checks and hear explanations of reports.',
      to: '/voice',
      icon: Mic,
      accent: 'from-amber-500 to-orange-600',
    },
  ];

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-8">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl sm:text-3xl font-bold text-slate-900 dark:text-white">
            Verification Command Center
          </h1>
          <p className="text-sm text-slate-600 dark:text-slate-400">
            Launch forensic media analysis, live human checks, and inspect audit history.
          </p>
        </div>

        <button
          type="button"
          onClick={() => void loadData()}
          className="inline-flex items-center gap-2 px-3.5 py-2 rounded-xl border border-slate-300 dark:border-slate-700 text-xs font-semibold hover:bg-slate-100 dark:hover:bg-slate-800"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
          <span>Refresh Telemetry</span>
        </button>
      </div>

      {/* System Runtime Status Bar */}
      {health && (
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
          <div className="cyber-card rounded-xl p-3.5 flex items-center gap-3">
            <Cpu className="w-5 h-5 text-cyan-500 shrink-0" />
            <div>
              <div className="text-[11px] text-slate-500 dark:text-slate-400">PyTorch / HF Models</div>
              <div className="text-xs font-bold text-slate-900 dark:text-white">
                {health.torch_installed && health.hf_models_enabled ? 'Active' : 'Fallback / Offline'}
              </div>
            </div>
          </div>
          <div className="cyber-card rounded-xl p-3.5 flex items-center gap-3">
            <Film className="w-5 h-5 text-purple-500 shrink-0" />
            <div>
              <div className="text-[11px] text-slate-500 dark:text-slate-400">FFmpeg Pipeline</div>
              <div className="text-xs font-bold text-slate-900 dark:text-white">
                {health.ffmpeg_available ? 'Ready' : 'OpenCV Fallback'}
              </div>
            </div>
          </div>
          <div className="cyber-card rounded-xl p-3.5 flex items-center gap-3">
            <ScanFace className="w-5 h-5 text-emerald-500 shrink-0" />
            <div>
              <div className="text-[11px] text-slate-500 dark:text-slate-400">MediaPipe Vision</div>
              <div className="text-xs font-bold text-slate-900 dark:text-white">
                {health.mediapipe_installed ? '468-Point Mesh' : 'OpenCV Cascade'}
              </div>
            </div>
          </div>
          <div className="cyber-card rounded-xl p-3.5 flex items-center gap-3">
            <Database className="w-5 h-5 text-amber-500 shrink-0" />
            <div>
              <div className="text-[11px] text-slate-500 dark:text-slate-400">Database & Queue</div>
              <div className="text-xs font-bold text-slate-900 dark:text-white uppercase">
                {health.database_backend} {health.celery_enabled ? '+ Celery' : '+ Async'}
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Module Launch Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {quickModules.map(({ title, desc, to, icon: Icon, accent }) => (
          <Link
            key={title}
            to={to}
            className="cyber-card rounded-2xl p-5 hover:border-cyan-500/50 transition-all group space-y-3"
          >
            <div className={`w-11 h-11 rounded-xl bg-gradient-to-br ${accent} text-white flex items-center justify-center shadow-lg`}>
              <Icon className="w-5 h-5" />
            </div>
            <h2 className="text-base font-bold text-slate-900 dark:text-white group-hover:text-cyan-500 transition-colors">
              {title}
            </h2>
            <p className="text-xs text-slate-600 dark:text-slate-300 leading-relaxed">{desc}</p>
          </Link>
        ))}
      </div>

      {/* Recent Analysis History */}
      <div className="cyber-card rounded-2xl p-5">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-lg font-bold text-slate-900 dark:text-white">Recent Analysis History</h2>
          <span className="text-xs text-slate-500 dark:text-slate-400">{reports.length} record(s)</span>
        </div>

        {reports.length === 0 ? (
          <div className="text-center py-10 text-sm text-slate-500 dark:text-slate-400">
            No verification runs recorded yet. Start with an Image, Video, or Human Liveness check!
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs sm:text-sm">
              <thead>
                <tr className="border-b border-slate-200 dark:border-slate-800 text-slate-500 dark:text-slate-400 text-xs uppercase">
                  <th className="py-2.5 pr-4">File / Session</th>
                  <th className="py-2.5 pr-4">Type</th>
                  <th className="py-2.5 pr-4">Verdict</th>
                  <th className="py-2.5 pr-4">Confidence</th>
                  <th className="py-2.5 pr-4">Timestamp</th>
                  <th className="py-2.5 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200/70 dark:divide-slate-800/70">
                {reports.map((r) => (
                  <tr key={r.id} className="hover:bg-slate-50 dark:hover:bg-slate-900/40">
                    <td className="py-3 pr-4 font-medium text-slate-900 dark:text-white max-w-[200px] truncate">
                      {r.filename || r.id}
                    </td>
                    <td className="py-3 pr-4 uppercase text-xs font-mono text-cyan-500">{r.media_type}</td>
                    <td className="py-3 pr-4">
                      <StatusBadge verdict={r.prediction} />
                    </td>
                    <td className="py-3 pr-4 font-mono">{r.confidence_score.toFixed(1)}%</td>
                    <td className="py-3 pr-4 text-xs text-slate-500 dark:text-slate-400">
                      {new Date(r.created_at).toLocaleString()}
                    </td>
                    <td className="py-3 text-right">
                      <div className="inline-flex items-center gap-2">
                        <Link
                          to={`/report/${r.id}`}
                          className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-cyan-500/15 text-cyan-600 dark:text-cyan-300 text-xs font-semibold hover:bg-cyan-500/25"
                        >
                          <span>Report</span>
                          <ExternalLink className="w-3 h-3" />
                        </Link>
                        <button
                          type="button"
                          onClick={() => void handleDelete(r.id)}
                          title="Delete record"
                          className="p-1.5 rounded-lg text-rose-500 hover:bg-rose-500/15"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
};
