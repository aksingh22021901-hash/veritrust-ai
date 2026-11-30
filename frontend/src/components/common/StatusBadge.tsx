import React from 'react';
import { CheckCircle2, AlertTriangle, ShieldAlert, HelpCircle } from 'lucide-react';

export const StatusBadge: React.FC<{ verdict: string; large?: boolean }> = ({ verdict, large }) => {
  const v = verdict.toLowerCase();
  let style =
    'bg-amber-500/15 text-amber-600 dark:text-amber-300 border-amber-500/30';
  let Icon = HelpCircle;

  if (v.includes('authentic') || v === 'passed') {
    style = 'bg-emerald-500/15 text-emerald-600 dark:text-emerald-300 border-emerald-500/30';
    Icon = CheckCircle2;
  } else if (v.includes('ai generated') || v.includes('deepfake')) {
    style = 'bg-rose-500/15 text-rose-600 dark:text-rose-300 border-rose-500/30';
    Icon = ShieldAlert;
  } else if (v.includes('manipulated') || v === 'failed') {
    style = 'bg-orange-500/15 text-orange-600 dark:text-orange-300 border-orange-500/30';
    Icon = AlertTriangle;
  }

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border font-semibold ${style} ${
        large ? 'px-4 py-1.5 text-sm' : 'px-2.5 py-0.5 text-xs'
      }`}
    >
      <Icon className={large ? 'w-4 h-4' : 'w-3.5 h-3.5'} />
      <span>{verdict}</span>
    </span>
  );
};
