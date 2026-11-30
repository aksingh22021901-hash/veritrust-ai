import React, { useEffect, useState } from 'react';
import { useParams, Link } from 'react-router-dom';
import {
  Download,
  AlertTriangle,
  ArrowLeft,
  Volume2,
  ShieldCheck,
  Clock,
} from 'lucide-react';
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
} from 'recharts';
import { api } from '../services/api';
import { StatusBadge } from '../components/common/StatusBadge';
import { ConfidenceGauge } from '../components/common/ConfidenceGauge';
import { useVoiceAssistant } from '../hooks/useVoiceAssistant';

export const ReportPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const { setLatestReportId, sendQuery } = useVoiceAssistant();
  const [report, setReport] = useState<Record<string, unknown> | null>(null);
  const [resolvedId, setResolvedId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const load = async () => {
      setLoading(true);
      setError(null);
      try {
        let targetId = id;
        if (!targetId || targetId === 'latest') {
          const all = await api.listReports(1);
          if (!all.length) {
            setReport(null);
            setResolvedId(null);
            setLoading(false);
            return;
          }
          targetId = all[0].id;
        }
        const detail = await api.getReportDetail(targetId);
        setReport(detail);
        setResolvedId(targetId);
        setLatestReportId(targetId);
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Unable to load report.');
      } finally {
        setLoading(false);
      }
    };
    void load();
  }, [id, setLatestReportId]);

  if (loading) {
    return (
      <div className="max-w-5xl mx-auto px-4 py-16 text-center text-sm text-slate-500">
        Loading forensic verification report...
      </div>
    );
  }

  if (error || !report || !resolvedId) {
    return (
      <div className="max-w-3xl mx-auto px-4 py-16 text-center space-y-4">
        <ShieldCheck className="w-12 h-12 text-cyan-500 mx-auto" />
        <h2 className="text-xl font-bold text-slate-900 dark:text-white">
          {error || 'No verification reports available yet'}
        </h2>
        <p className="text-sm text-slate-500">
          Run an image, video, or human liveness check to generate a downloadable forensic report.
        </p>
        <Link
          to="/dashboard"
          className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-cyan-500 text-white text-sm font-semibold"
        >
          <ArrowLeft className="w-4 h-4" /> Go to Dashboard
        </Link>
      </div>
    );
  }

  const prediction = String(report.prediction || 'Inconclusive');
  const confidence = Number(report.confidence_score || 0);
  const explanation = String(report.explanation || '');
  const indicators = (report.indicators as Array<Record<string, unknown>>) || [];
  const limitations = (report.limitations as string[]) || [];
  const processing = (report.processing_info as Record<string, unknown>) || {};

  const chartData = indicators
    .filter((i) => typeof i.score === 'number')
    .map((i) => ({
      name: String(i.name).slice(0, 20),
      score: Math.round(Number(i.score) * 100),
    }));

  return (
    <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <Link to="/dashboard" className="text-xs text-cyan-500 inline-flex items-center gap-1 mb-1 hover:underline">
            <ArrowLeft className="w-3.5 h-3.5" /> Back to Dashboard
          </Link>
          <h1 className="text-2xl sm:text-3xl font-bold text-slate-900 dark:text-white">
            Detailed Forensic Verification Report
          </h1>
          <p className="text-xs font-mono text-slate-500 dark:text-slate-400">
            ID: {resolvedId} • File: {String(report.filename || '')}
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => void sendQuery('Explain my verification report in Hindi')}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl border border-cyan-500/40 bg-cyan-500/10 text-cyan-600 dark:text-cyan-300 text-xs font-semibold"
          >
            <Volume2 className="w-4 h-4" />
            <span>Explain in Hindi</span>
          </button>
          <a
            href={api.getPdfDownloadUrl(resolvedId)}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-gradient-to-r from-cyan-500 to-blue-600 text-white text-xs font-semibold shadow-lg shadow-cyan-500/20"
          >
            <Download className="w-4 h-4" />
            <span>Download PDF Report</span>
          </a>
        </div>
      </div>

      {/* Verdict Hero Card */}
      <div className="cyber-card rounded-2xl p-6 flex flex-wrap items-center justify-between gap-6">
        <div className="space-y-3 max-w-2xl">
          <div className="text-xs uppercase tracking-wider text-slate-500">Final Classification</div>
          <StatusBadge verdict={prediction} large />
          <p className="text-sm text-slate-700 dark:text-slate-200 leading-relaxed">{explanation}</p>
          <div className="flex flex-wrap items-center gap-4 text-xs text-slate-500 font-mono">
            <span className="inline-flex items-center gap-1">
              <Clock className="w-3.5 h-3.5" /> {String(processing.processing_ms ?? 0)} ms
            </span>
            <span>Pipeline: {String(processing.pipeline || 'VeriTrust Forensic Engine')}</span>
          </div>
        </div>
        <ConfidenceGauge score={confidence} verdict={prediction} />
      </div>

      {/* Indicator Chart & Breakdown */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {chartData.length > 0 && (
          <div className="lg:col-span-5 cyber-card rounded-2xl p-5">
            <h3 className="text-sm font-bold text-slate-900 dark:text-white mb-4">
              Forensic Signal Scores (%)
            </h3>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chartData} layout="vertical" margin={{ left: 10, right: 20 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.25} />
                  <XAxis type="number" domain={[0, 100]} tick={{ fontSize: 11, fill: '#94a3b8' }} />
                  <YAxis type="category" dataKey="name" width={120} tick={{ fontSize: 11, fill: '#94a3b8' }} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: '#0f172a',
                      borderColor: '#334155',
                      borderRadius: '10px',
                      color: '#f8fafc',
                    }}
                  />
                  <Bar dataKey="score" fill="#06b6d4" radius={[0, 6, 6, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        )}

        <div className={`${chartData.length > 0 ? 'lg:col-span-7' : 'lg:col-span-12'} cyber-card rounded-2xl p-5 space-y-3`}>
          <h3 className="text-sm font-bold text-slate-900 dark:text-white">Detection Indicators & Evidence</h3>
          <div className="space-y-2.5">
            {indicators.map((ind, idx) => (
              <div key={idx} className="rounded-xl border border-slate-200 dark:border-slate-800 p-3 text-xs space-y-1">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-slate-900 dark:text-white">{String(ind.name)}</span>
                  <span className="uppercase font-mono text-[10px] px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800">
                    {String(ind.category)} • {String(ind.severity)}
                  </span>
                </div>
                <p className="text-slate-700 dark:text-slate-300">{String(ind.summary)}</p>
                {Boolean(ind.details) && <p className="text-[11px] text-slate-500">{String(ind.details)}</p>}
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Limitations */}
      <div className="rounded-2xl border border-amber-500/35 bg-amber-500/10 p-5 space-y-2">
        <h3 className="text-sm font-bold text-amber-700 dark:text-amber-300 flex items-center gap-2">
          <AlertTriangle className="w-4 h-4" />
          Methodology Limitations & Scientific Caveats
        </h3>
        <ul className="list-disc pl-5 text-xs text-amber-800 dark:text-amber-200 space-y-1">
          {limitations.map((lim, i) => (
            <li key={i}>{lim}</li>
          ))}
        </ul>
      </div>
    </div>
  );
};
