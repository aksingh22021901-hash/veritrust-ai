import React, { useState } from 'react';
import { Layers, Flame, Image as ImageIcon, SlidersHorizontal, AlertCircle } from 'lucide-react';
import type { ForensicHeatmapData } from '../../types/verification';

interface HeatmapOverlayViewerProps {
  originalPreviewUrl: string;
  heatmap: ForensicHeatmapData;
}

export const HeatmapOverlayViewer: React.FC<HeatmapOverlayViewerProps> = ({
  originalPreviewUrl,
  heatmap,
}) => {
  const [mode, setMode] = useState<'overlay' | 'heatmap' | 'original' | 'split'>('overlay');
  const [splitPct, setSplitPct] = useState(55);

  const overlaySrc = heatmap.overlay_base64
    ? `data:image/png;base64,${heatmap.overlay_base64}`
    : originalPreviewUrl;
  const pureSrc = heatmap.heatmap_base64
    ? `data:image/png;base64,${heatmap.heatmap_base64}`
    : originalPreviewUrl;

  return (
    <div className="cyber-card rounded-2xl p-5 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="text-base font-semibold text-slate-900 dark:text-white flex items-center gap-2">
            <Flame className="w-4 h-4 text-orange-500" />
            AI Forensic Heatmap
          </h3>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Highlights regions with elevated ELA compression and spatial noise residuals.
          </p>
        </div>

        <div className="flex flex-wrap gap-1.5 bg-slate-100 dark:bg-slate-900 p-1 rounded-xl border border-slate-200 dark:border-slate-800">
          {[
            { id: 'overlay', label: 'Overlay', icon: Layers },
            { id: 'heatmap', label: 'Heatmap', icon: Flame },
            { id: 'original', label: 'Original', icon: ImageIcon },
            { id: 'split', label: 'Split Compare', icon: SlidersHorizontal },
          ].map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              type="button"
              onClick={() => setMode(id as typeof mode)}
              className={`px-2.5 py-1.5 rounded-lg text-xs font-medium flex items-center gap-1.5 transition-colors ${
                mode === id
                  ? 'bg-cyan-500 text-white shadow-sm'
                  : 'text-slate-600 dark:text-slate-300 hover:bg-slate-200/70 dark:hover:bg-slate-800'
              }`}
            >
              <Icon className="w-3.5 h-3.5" />
              <span>{label}</span>
            </button>
          ))}
        </div>
      </div>

      <div className="relative rounded-xl overflow-hidden border border-slate-200 dark:border-slate-800 bg-slate-950 flex items-center justify-center max-h-[440px]">
        {mode === 'split' ? (
          <div className="relative w-full flex items-center justify-center select-none">
            <img
              src={originalPreviewUrl}
              alt="Original image"
              className="max-h-[420px] w-auto object-contain"
            />
            <div
              className="absolute inset-0 flex items-center justify-center overflow-hidden"
              style={{ clipPath: `inset(0 ${100 - splitPct}% 0 0)` }}
            >
              <img
                src={overlaySrc}
                alt="Forensic overlay"
                className="max-h-[420px] w-auto object-contain"
              />
            </div>
            <div
              className="absolute top-0 bottom-0 w-0.5 bg-cyan-400 shadow-[0_0_8px_#06b6d4]"
              style={{ left: `${splitPct}%` }}
            />
          </div>
        ) : (
          <div className="relative inline-block">
            <img
              src={
                mode === 'overlay'
                  ? overlaySrc
                  : mode === 'heatmap'
                    ? pureSrc
                    : originalPreviewUrl
              }
              alt={`Forensic ${mode} view`}
              className="max-h-[420px] w-auto object-contain"
            />
            {mode !== 'original' &&
              heatmap.suspicious_regions.map((reg, idx) => (
                <div
                  key={idx}
                  title={`${reg.note} (intensity ${(reg.intensity * 100).toFixed(0)}%)`}
                  style={{
                    left: `${reg.x_pct}%`,
                    top: `${reg.y_pct}%`,
                    width: `${reg.w_pct}%`,
                    height: `${reg.h_pct}%`,
                  }}
                  className="absolute border-2 border-amber-400/90 bg-amber-400/10 rounded pointer-events-none"
                >
                  <span className="absolute -top-5 left-0 bg-amber-500 text-slate-950 text-[10px] font-bold px-1.5 py-0.5 rounded">
                    #{idx + 1} {(reg.intensity * 100).toFixed(0)}%
                  </span>
                </div>
              ))}
          </div>
        )}
      </div>

      {mode === 'split' && (
        <div className="flex items-center gap-3">
          <span className="text-xs text-slate-500 dark:text-slate-400">Heatmap</span>
          <input
            type="range"
            min={5}
            max={95}
            value={splitPct}
            onChange={(e) => setSplitPct(Number(e.target.value))}
            className="w-full accent-cyan-500"
          />
          <span className="text-xs text-slate-500 dark:text-slate-400">Original</span>
        </div>
      )}

      <div className="grid grid-cols-3 gap-3 text-center">
        <div className="rounded-xl bg-slate-100 dark:bg-slate-900/80 p-2.5 border border-slate-200 dark:border-slate-800">
          <div className="text-[11px] text-slate-500 dark:text-slate-400">ELA Spread</div>
          <div className="text-sm font-bold font-mono text-slate-900 dark:text-white">
            {(heatmap.ela_mean_score * 100).toFixed(1)}%
          </div>
        </div>
        <div className="rounded-xl bg-slate-100 dark:bg-slate-900/80 p-2.5 border border-slate-200 dark:border-slate-800">
          <div className="text-[11px] text-slate-500 dark:text-slate-400">Noise Variance</div>
          <div className="text-sm font-bold font-mono text-slate-900 dark:text-white">
            {(heatmap.noise_inconsistency_score * 100).toFixed(1)}%
          </div>
        </div>
        <div className="rounded-xl bg-slate-100 dark:bg-slate-900/80 p-2.5 border border-slate-200 dark:border-slate-800">
          <div className="text-[11px] text-slate-500 dark:text-slate-400">FFT Spectrum</div>
          <div className="text-sm font-bold font-mono text-slate-900 dark:text-white">
            {(heatmap.high_freq_anomaly_score * 100).toFixed(1)}%
          </div>
        </div>
      </div>

      <p className="text-xs text-slate-600 dark:text-slate-300 flex items-start gap-2">
        <AlertCircle className="w-4 h-4 text-cyan-500 shrink-0 mt-0.5" />
        <span>{heatmap.explanation}</span>
      </p>
    </div>
  );
};
