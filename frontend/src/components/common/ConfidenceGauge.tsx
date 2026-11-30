import React from 'react';
import { motion } from 'framer-motion';

interface ConfidenceGaugeProps {
  score: number;
  verdict: string;
}

export const ConfidenceGauge: React.FC<ConfidenceGaugeProps> = ({ score, verdict }) => {
  const clamped = Math.max(0, Math.min(100, score));
  const radius = 52;
  const circumference = 2 * Math.PI * radius;
  const offset = circumference - (clamped / 100) * circumference;

  const v = verdict.toLowerCase();
  const strokeColor = v.includes('authentic') || v === 'passed'
    ? '#10b981'
    : v.includes('ai') || v.includes('deepfake')
      ? '#f43f5e'
      : v.includes('manipulated')
        ? '#f97316'
        : '#f59e0b';

  return (
    <div className="flex flex-col items-center justify-center">
      <div className="relative w-36 h-36 flex items-center justify-center">
        <svg className="w-36 h-36 -rotate-90" viewBox="0 0 128 128">
          <circle
            cx="64"
            cy="64"
            r={radius}
            fill="none"
            stroke="currentColor"
            className="text-slate-200 dark:text-slate-800"
            strokeWidth="10"
          />
          <motion.circle
            cx="64"
            cy="64"
            r={radius}
            fill="none"
            stroke={strokeColor}
            strokeWidth="10"
            strokeLinecap="round"
            strokeDasharray={circumference}
            initial={{ strokeDashoffset: circumference }}
            animate={{ strokeDashoffset: offset }}
            transition={{ duration: 0.9, ease: 'easeOut' }}
          />
        </svg>
        <div className="absolute inset-0 flex flex-col items-center justify-center">
          <span className="text-2xl font-bold text-slate-900 dark:text-white font-mono">
            {clamped.toFixed(1)}%
          </span>
          <span className="text-[11px] uppercase tracking-wider text-slate-500 dark:text-slate-400">
            Confidence
          </span>
        </div>
      </div>
    </div>
  );
};
