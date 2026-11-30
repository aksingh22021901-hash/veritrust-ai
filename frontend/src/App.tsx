import React from 'react';
import { BrowserRouter, Route, Routes } from 'react-router-dom';
import { useTheme } from './hooks/useTheme';
import { VoiceProvider } from './hooks/useVoiceAssistant';
import { Navbar } from './components/layout/Navbar';
import { FloatingVoiceWidget } from './components/voice/FloatingVoiceWidget';
import { LandingPage } from './pages/LandingPage';
import { DashboardPage } from './pages/DashboardPage';
import { ImageAnalysisPage } from './pages/ImageAnalysisPage';
import { VideoAnalysisPage } from './pages/VideoAnalysisPage';
import { LivenessPage } from './pages/LivenessPage';
import { VoiceAssistantPage } from './pages/VoiceAssistantPage';
import { ReportPage } from './pages/ReportPage';

const AppShell: React.FC = () => {
  const { theme, toggleTheme } = useTheme();

  return (
    <div className="min-h-screen flex flex-col bg-slate-50 text-slate-900 dark:bg-[#070b14] dark:text-slate-100 transition-colors">
      <Navbar theme={theme} toggleTheme={toggleTheme} />
      <main className="flex-1">
        <Routes>
          <Route path="/" element={<LandingPage />} />
          <Route path="/dashboard" element={<DashboardPage />} />
          <Route path="/image" element={<ImageAnalysisPage />} />
          <Route path="/video" element={<VideoAnalysisPage />} />
          <Route path="/liveness" element={<LivenessPage />} />
          <Route path="/voice" element={<VoiceAssistantPage />} />
          <Route path="/report/:id" element={<ReportPage />} />
        </Routes>
      </main>
      <FloatingVoiceWidget />
    </div>
  );
};

export function App() {
  return (
    <BrowserRouter>
      <VoiceProvider>
        <AppShell />
      </VoiceProvider>
    </BrowserRouter>
  );
}

export default App;
