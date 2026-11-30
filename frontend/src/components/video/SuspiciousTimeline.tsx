import React from 'react';
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
} from 'recharts';
import { Clock, AlertTriangle } from 'lucide-react';
import type { FrameTimelinePoint, SuspiciousTimestamp } from '../../types/verification';

interface SuspiciousTimelineProps {
  timeline: FrameTimelinePoint[];
  suspicious: SuspiciousTimestamp[];
  onSeekTimestamp?: (seconds: number) => void;
}

export const SuspiciousTimeline: React.FC<SuspiciousTimelineProps> = ({
  timeline,
  suspicious,
  onSeekTimestamp,
}) => {
  const chartData = timeline.map((pt) => ({
    time: `${pt.timestamp_sec}s`,
    timestamp_sec: pt.timestamp_sec,
    anomaly: Math.round(pt.combined_anomaly * 100),
    deepfake: pt.deepfake_probability != null ? Math.round(pt.deepfake_probability * 100) : 0,
    temporal: Math.round(pt.temporal_anomaly * 100),
  }));

  return (
    <div className="space-y-5">
      <div className="cyber-card rounded-2xl p-5">
        <div className="flex items-center justify-between mb-4">
          <div>
            <h3 className="text-base font-semibold text-slate-900 dark:text-white flex items-center gap-2">
              <Clock className="w-4 h-4 text-cyan-500" />
              Suspicious Frame Timeline
            </h3>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Combined deepfake and temporal flicker anomaly score across sampled timestamps.
            </p>
          </div>
        </div>

        <div className="h-56 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={chartData}>
              <defs>
                <linearGradient id="anomGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#f43f5e" stopOpacity={0.55} />
                  <stop offset="95%" stopColor="#f43f5e" stopOpacity={0.05} />
                </linearGradient>
                <linearGradient id="tempGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#06b6d4" stopOpacity={0.45} />
                  <stop offset="95%" stopColor="#06b6d4" stopOpacity={0.02} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.25} />
              <XAxis dataKey="time" tick={{ fontSize: 11, fill: '#94a3b8' }} />
              <YAxis domain={[0, 100]} tick={{ fontSize: 11, fill: '#94a3b8' }} unit="%" />
              <Tooltip
                contentStyle={{
                  backgroundColor: '#0f172a',
                  borderColor: '#334155',
                  borderRadius: '12px',
                  fontSize: '12px',
                  color: '#f8fafc',
                }}
              />
              <Area
                type="monotone"
                dataKey="anomaly"
                name="Combined Anomaly %"
                stroke="#f43f5e"
                fill="url(#anomGrad)"
                strokeWidth={2}
              />
              <Area
                type="monotone"
                dataKey="temporal"
                name="Temporal Flicker %"
                stroke="#06b6d4"
                fill="url(#tempGrad)"
                strokeWidth={1.8}
              />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      </div>

      {suspicious.length > 0 && (
        <div className="cyber-card rounded-2xl p-5">
          <h4 className="text-sm font-semibold text-slate-900 dark:text-white mb-3 flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 text-rose-500" />
            Flagged Timestamps ({suspicious.length}) — Click to Jump Video
          </h4>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            {suspicious.map((item) => (
              <button
                key={`${item.frame_index}-${item.timestamp_sec}`}
                type="button"
                onClick={() => onSeekTimestamp?.(item.timestamp_sec)}
                className="text-left rounded-xl overflow-hidden border border-rose-500/35 bg-rose-500/5 hover:bg-rose-500/15 transition-colors group"
              >
                {item.preview_base64 && (
                  <img
                    src={`data:image/jpeg;base64,${item.preview_base64}`}
                    alt={`Frame at ${item.timestamp_sec}s`}
                    className="w-full h-28 object-cover group-hover:scale-[1.02] transition-transform"
                  />
                )}
                <div className="p-2.5 space-y-1">
                  <div className="flex items-center justify-between text-xs font-mono">
                    <span className="font-bold text-rose-500">{item.timestamp_sec.toFixed(2)}s</span>
                    <span className="text-slate-500 dark:text-slate-400">
                      Score {(item.anomaly_score * 100).toFixed(0)}%
                    </span>
                  </div>
                  <p className="text-[11px] text-slate-600 dark:text-slate-300 line-clamp-2">
                    {item.reason}
                  </p>
                </div>
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};
