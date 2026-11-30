import React from 'react';
import { Link } from 'react-router-dom';
import { motion } from 'framer-motion';
import {
  ShieldCheck,
  Image as ImageIcon,
  Video,
  ScanFace,
  Mic,
  Flame,
  FileCheck2,
  Clock,
  ArrowRight,
  Lock,
  AlertTriangle,
} from 'lucide-react';

const FEATURES = [
  {
    icon: ImageIcon,
    title: 'AI Image Forensics',
    desc: 'Vision Transformer detection combined with Error Level Analysis (ELA), spatial noise variance, and 2D FFT spectral checks.',
    to: '/image',
  },
  {
    icon: Flame,
    title: 'AI Forensic Heatmap',
    desc: 'Visual overlay highlighting suspicious compression or noise anomalies with split-view inspection and hotspot coordinates.',
    to: '/image',
  },
  {
    icon: FileCheck2,
    title: 'Digital Authenticity & C2PA',
    desc: 'Inspects EXIF camera signatures, AI generator metadata tags, and C2PA Content Credentials (JUMBF) markers.',
    to: '/image',
  },
  {
    icon: Video,
    title: 'Video Deepfake & AV Sync',
    desc: 'Extracts frames via FFmpeg, tracks facial temporal flicker, and cross-correlates speech energy against lip motion.',
    to: '/video',
  },
  {
    icon: Clock,
    title: 'Suspicious Frame Timeline',
    desc: 'Interactive timestamp chart and clickable flagged frame previews that jump directly to anomalous video moments.',
    to: '/video',
  },
  {
    icon: ScanFace,
    title: 'Human Liveness Challenge',
    desc: 'Consent-gated webcam verification with randomized head turns, blink counting, and smile challenges using MediaPipe/OpenCV.',
    to: '/liveness',
  },
];

const STEPS = [
  { step: '01', title: 'Secure Upload', desc: 'Magic-byte validation & SHA-256 fingerprinting inside an isolated temporary sandbox.' },
  { step: '02', title: 'Provenance Scan', desc: 'Checks EXIF camera pipeline, AI generator tags, and C2PA JUMBF markers.' },
  { step: '03', title: 'Multi-Signal AI', desc: 'Runs pretrained PyTorch ViT models, ELA/FFT heatmaps, or FFmpeg temporal & AV sync.' },
  { step: '04', title: 'Calibrated Report', desc: 'Returns transparent evidence, limitations, bilingual voice summary, and PDF export.' },
];

export const LandingPage: React.FC = () => {
  return (
    <div className="cyber-grid">
      {/* Hero */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 pt-14 pb-16">
        <motion.div
          initial={{ opacity: 0, y: 18 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.5 }}
          className="text-center max-w-4xl mx-auto space-y-6"
        >
          <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-cyan-500/10 border border-cyan-500/30 text-cyan-600 dark:text-cyan-300 text-xs font-semibold">
            <ShieldCheck className="w-4 h-4" />
            <span>AI Media Forensics & Human Liveness Platform</span>
          </div>

          <h1 className="text-4xl sm:text-5xl lg:text-6xl font-extrabold tracking-tight text-slate-900 dark:text-white leading-[1.1]">
            Verify Digital Reality with{' '}
            <span className="bg-gradient-to-r from-cyan-400 via-blue-500 to-emerald-400 bg-clip-text text-transparent">
              Transparent AI Forensics
            </span>
          </h1>

          <p className="text-base sm:text-lg text-slate-600 dark:text-slate-300 max-w-2xl mx-auto leading-relaxed">
            Analyze photographs, detect deepfake videos, inspect C2PA provenance, visualize suspicious regions with an
            AI Forensic Heatmap, and confirm live human presence — backed by an interactive Hindi & English Voice Assistant.
          </p>

          <div className="flex flex-wrap items-center justify-center gap-3 pt-2">
            <Link
              to="/dashboard"
              className="inline-flex items-center gap-2 px-6 py-3.5 rounded-xl bg-gradient-to-r from-cyan-500 to-blue-600 text-white font-semibold shadow-lg shadow-cyan-500/25 hover:brightness-110 transition"
            >
              <span>Start Verification</span>
              <ArrowRight className="w-4 h-4" />
            </Link>
            <Link
              to="/image"
              className="inline-flex items-center gap-2 px-5 py-3.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-800 dark:text-slate-100 font-semibold hover:border-cyan-500/60 transition"
            >
              <ImageIcon className="w-4 h-4 text-cyan-500" />
              <span>Analyze Image</span>
            </Link>
            <Link
              to="/voice"
              className="inline-flex items-center gap-2 px-5 py-3.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-800 dark:text-slate-100 font-semibold hover:border-cyan-500/60 transition"
            >
              <Mic className="w-4 h-4 text-emerald-500" />
              <span>Voice AI (EN / हिंदी)</span>
            </Link>
          </div>
        </motion.div>

        {/* Honest Transparency Banner */}
        <div className="mt-10 max-w-3xl mx-auto rounded-2xl border border-amber-500/30 bg-amber-500/10 px-4 py-3 flex items-start gap-3 text-xs sm:text-sm text-amber-800 dark:text-amber-200">
          <AlertTriangle className="w-5 h-5 text-amber-500 shrink-0 mt-0.5" />
          <p>
            <strong>Scientific Integrity Principle:</strong> No AI system can guarantee 100% authenticity. VeriTrust AI
            separates detected forensic artifacts, ML model probabilities, and provenance metadata—returning{' '}
            <em>Inconclusive</em> whenever evidence is insufficient rather than guessing.
          </p>
        </div>
      </section>

      {/* How It Works */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-12">
        <h2 className="text-2xl font-bold text-slate-900 dark:text-white text-center mb-8">
          How Verification Works
        </h2>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {STEPS.map((s) => (
            <div key={s.step} className="cyber-card rounded-2xl p-5 space-y-2">
              <span className="text-xs font-mono font-bold text-cyan-500">STAGE {s.step}</span>
              <h3 className="text-base font-bold text-slate-900 dark:text-white">{s.title}</h3>
              <p className="text-xs sm:text-sm text-slate-600 dark:text-slate-300 leading-relaxed">{s.desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Main Features */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-12 pb-20">
        <h2 className="text-2xl font-bold text-slate-900 dark:text-white text-center mb-8">
          Core Forensic & Verification Modules
        </h2>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
          {FEATURES.map(({ icon: Icon, title, desc, to }) => (
            <Link
              key={title}
              to={to}
              className="cyber-card rounded-2xl p-6 hover:border-cyan-500/50 transition-all group flex flex-col justify-between"
            >
              <div className="space-y-3">
                <div className="w-11 h-11 rounded-xl bg-cyan-500/15 border border-cyan-500/30 flex items-center justify-center text-cyan-500">
                  <Icon className="w-5 h-5" />
                </div>
                <h3 className="text-lg font-bold text-slate-900 dark:text-white group-hover:text-cyan-500 transition-colors">
                  {title}
                </h3>
                <p className="text-sm text-slate-600 dark:text-slate-300 leading-relaxed">{desc}</p>
              </div>
              <div className="mt-4 inline-flex items-center gap-1 text-xs font-semibold text-cyan-500">
                <span>Open Module</span>
                <ArrowRight className="w-3.5 h-3.5 group-hover:translate-x-1 transition-transform" />
              </div>
            </Link>
          ))}
        </div>

        <div className="mt-10 cyber-card rounded-2xl p-5 flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <Lock className="w-5 h-5 text-emerald-500 shrink-0" />
            <p className="text-xs sm:text-sm text-slate-600 dark:text-slate-300">
              <strong>Privacy-First Architecture:</strong> Uploaded images and videos are processed in isolated temporary
              directories and automatically deleted after verification. No facial recognition or identity tracking is performed.
            </p>
          </div>
          <Link
            to="/dashboard"
            className="px-4 py-2 rounded-xl bg-slate-900 dark:bg-white text-white dark:text-slate-900 text-xs font-semibold"
          >
            Go to Dashboard
          </Link>
        </div>
      </section>
    </div>
  );
};
