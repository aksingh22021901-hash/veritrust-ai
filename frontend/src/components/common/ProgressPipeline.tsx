import React from 'react';
import { motion } from 'framer-motion';
import { Check, Loader2 } from 'lucide-react';

interface ProgressPipelineProps {
  steps: string[];
  activeStep: number;
  running: boolean;
}

export const ProgressPipeline: React.FC<ProgressPipelineProps> = ({
  steps,
  activeStep,
  running,
}) => {
  return (
    <div className="cyber-card rounded-2xl p-4 sm:p-5">
      <div className="flex items-center justify-between mb-3">
        <span className="text-xs font-semibold uppercase tracking-wider text-cyan-500">
          AI Detection Pipeline
        </span>
        {running && (
          <span className="text-xs text-slate-500 dark:text-slate-400 flex items-center gap-1.5">
            <Loader2 className="w-3.5 h-3.5 animate-spin text-cyan-500" />
            Processing...
          </span>
        )}
      </div>
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2.5">
        {steps.map((label, idx) => {
          const done = !running && activeStep >= steps.length ? true : idx < activeStep;
          const current = running && idx === activeStep;
          return (
            <motion.div
              key={label}
              initial={{ opacity: 0.6 }}
              animate={{ opacity: done || current ? 1 : 0.5 }}
              className={`rounded-xl px-3 py-2.5 border text-xs flex items-center gap-2 ${
                done
                  ? 'border-emerald-500/40 bg-emerald-500/10 text-emerald-600 dark:text-emerald-300'
                  : current
                    ? 'border-cyan-500/60 bg-cyan-500/15 text-cyan-600 dark:text-cyan-300'
                    : 'border-slate-200 dark:border-slate-800 text-slate-500 dark:text-slate-400'
              }`}
            >
              <div className="w-5 h-5 rounded-full flex items-center justify-center shrink-0 bg-white/70 dark:bg-slate-900/70">
                {done ? (
                  <Check className="w-3 h-3 text-emerald-500" />
                ) : current ? (
                  <Loader2 className="w-3 h-3 animate-spin text-cyan-500" />
                ) : (
                  <span className="text-[10px] font-mono">{idx + 1}</span>
                )}
              </div>
              <span className="font-medium truncate">{label}</span>
            </motion.div>
          );
        })}
      </div>
    </div>
  );
};
