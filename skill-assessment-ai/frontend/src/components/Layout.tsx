import { ReactNode, useEffect, useState } from 'react';
import { useNavigate, useLocation } from 'react-router-dom';
import { ArrowLeft, RotateCcw, Home, Moon, RefreshCw, Sun } from 'lucide-react';
import { Button } from './ui/button';
import { Stepper } from './Stepper';
import { useStore } from '@/lib/store';

interface LayoutProps {
  children: ReactNode;
  showStepper?: boolean;
  currentStep?: number;
}

export function Layout({ children, showStepper = false, currentStep = 0 }: LayoutProps) {
  const navigate = useNavigate();
  const location = useLocation();
  const { resetStore, retryAction, retryLabel, setRetryAction } = useStore();
  const [darkMode, setDarkMode] = useState(() => localStorage.getItem('skill-assessment-theme') === 'dark');

  useEffect(() => {
    document.documentElement.classList.toggle('dark', darkMode);
    localStorage.setItem('skill-assessment-theme', darkMode ? 'dark' : 'light');
  }, [darkMode]);

  const handleBack = () => {
    navigate(-1);
  };

  const handleRestart = () => {
    if (confirm('Are you sure you want to start a new assessment? All progress will be lost.')) {
      resetStore();
      navigate('/');
    }
  };

  const handleHome = () => {
    navigate('/');
  };

  const handleRetry = async () => {
    if (!retryAction) return;
    await retryAction();
    setRetryAction(null);
  };

  const showBackButton = location.pathname !== '/';

  return (
    <div className="min-h-screen bg-gradient-to-br from-violet-50 via-purple-50 to-pink-50 text-foreground dark:from-slate-950 dark:via-slate-900 dark:to-violet-950">
      {/* Top Navigation Bar */}
      <div className="bg-card border-b shadow-sm sticky top-0 z-50">
        <div className="max-w-7xl mx-auto px-4 py-3 flex items-center justify-between">
          <div className="flex items-center gap-3">
            {showBackButton && (
              <Button variant="ghost" size="sm" onClick={handleBack}>
                <ArrowLeft className="w-4 h-4 mr-1" />
                Back
              </Button>
            )}
            <h1 className="text-xl font-bold bg-gradient-to-r from-violet-600 to-purple-600 bg-clip-text text-transparent">
              Skill Assessment AI
            </h1>
          </div>

          <div className="flex items-center gap-2">
            <Button variant="outline" size="sm" onClick={() => setDarkMode((value) => !value)} title="Toggle dark mode">
              {darkMode ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
            </Button>
            {retryAction && (
              <Button variant="outline" size="sm" onClick={handleRetry}>
                <RefreshCw className="w-4 h-4 mr-1" />
                {retryLabel}
              </Button>
            )}
            <Button variant="outline" size="sm" onClick={handleHome}>
              <Home className="w-4 h-4 mr-1" />
              Home
            </Button>
            <Button variant="outline" size="sm" onClick={handleRestart}>
              <RotateCcw className="w-4 h-4 mr-1" />
              Restart
            </Button>
          </div>
        </div>

        {/* Stepper */}
        {showStepper && (
          <div className="max-w-4xl mx-auto px-4 pb-4">
            <Stepper currentStep={currentStep} />
          </div>
        )}
      </div>

      {/* Page Content */}
      <div className="max-w-7xl mx-auto">
        {children}
      </div>
    </div>
  );
}
