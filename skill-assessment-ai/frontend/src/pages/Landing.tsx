import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { motion } from 'framer-motion';
import { Upload, FileText, Sparkles, ArrowRight, CheckCircle2 } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card';
import { Layout } from '@/components/Layout';
import { useStore } from '@/lib/store';
import { api } from '@/lib/api';

export function Landing() {
  const navigate = useNavigate();
  const { setSessionId, setJdText, setResumeText, setJobDescription, setResume, addMessage, setCurrentTurnId, setCurrentSkill, setCurrentStep, setRetryAction } = useStore();

  const [jdFile, setJdFile] = useState<File | null>(null);
  const [resumeFile, setResumeFile] = useState<File | null>(null);
  const [jdTextInput, setJdTextInput] = useState('');
  const [resumeTextInput, setResumeTextInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [useTextInput, setUseTextInput] = useState(false);

  const handleFileChange = async (e: React.ChangeEvent<HTMLInputElement>, type: 'jd' | 'resume') => {
    const file = e.target.files?.[0];
    if (!file) return;

    // Validate file type
    const validExtensions = ['.pdf', '.txt', '.docx'];
    const fileName = file.name.toLowerCase();
    const isValid = validExtensions.some(ext => fileName.endsWith(ext));

    if (!isValid) {
      setError(`Invalid file type. Please upload PDF, DOCX, or TXT files only.`);
      e.target.value = ''; // Reset input
      return;
    }

    // Validate file size (max 10MB)
    const maxSize = 10 * 1024 * 1024; // 10MB
    if (file.size > maxSize) {
      setError(`File too large. Maximum size is 10MB.`);
      e.target.value = ''; // Reset input
      return;
    }

    // Clear any previous errors
    setError('');

    // Set the file
    if (type === 'jd') {
      setJdFile(file);
    } else {
      setResumeFile(file);
    }
  };

  const handleStartAssessment = async () => {
    try {
      setLoading(true);
      setError('');
      setRetryAction(null);

      let response;

      if (useTextInput) {
        // Use text input
        const jdText = jdTextInput;
        const resumeText = resumeTextInput;

        if (!jdText.trim() || !resumeText.trim()) {
          setError('Both Job Description and Resume must contain text');
          return;
        }

        setJdText(jdText);
        setResumeText(resumeText);

        response = await api.startAssessment({
          jd_text: jdText,
          resume_text: resumeText,
        });
      } else {
        // Use file upload
        if (!jdFile || !resumeFile) {
          setError('Please upload both Job Description and Resume files');
          return;
        }

        response = await api.startAssessmentWithFiles(jdFile, resumeFile);
      }

      // Store response data
      setSessionId(response.session_id);
      setJdText(response.jd.raw_text);
      setResumeText(response.resume.raw_text);
      setJobDescription(response.jd);
      setResume(response.resume);
      setCurrentTurnId(0);
      setCurrentSkill(response.first_skill);

      // Add first question to chat
      addMessage({
        role: 'assistant',
        content: response.first_question,
        skill: response.first_skill,
      });

      // Navigate to assessment
      setCurrentStep(1);
      navigate('/assessment');
    } catch (err: any) {
      console.error('Assessment start error:', err);

      // Extract detailed error message
      let errorMessage = 'Failed to start assessment';

      if (err.response?.data?.detail) {
        errorMessage = err.response.data.detail;
      } else if (err.message) {
        errorMessage = err.message;
      }

      // Handle specific error cases
      if (err.code === 'ECONNREFUSED' || err.code === 'ERR_NETWORK') {
        errorMessage = 'Cannot connect to backend server. Please ensure the backend is running on port 8000.';
      } else if (err.response?.status === 400) {
        errorMessage = `Invalid input: ${err.response.data.detail || 'Please check your files'}`;
      } else if (err.response?.status === 500) {
        errorMessage = `Server error: ${err.response.data.detail || 'Please try again'}`;
      }

      setError(errorMessage);
      setRetryAction(handleStartAssessment, 'Retry start');
    } finally {
      setLoading(false);
    }
  };

  return (
    <Layout showStepper={true} currentStep={0}>
      {/* Header */}
      <motion.div
        initial={{ opacity: 0, y: -20 }}
        animate={{ opacity: 1, y: 0 }}
        className="text-center pt-16 pb-8"
      >
        <div className="flex items-center justify-center gap-3 mb-4">
          <Sparkles className="w-12 h-12 text-violet-600" />
          <h1 className="text-6xl font-bold bg-gradient-to-r from-violet-600 to-purple-600 bg-clip-text text-transparent">
            Skill Assessment AI
          </h1>
        </div>
        <p className="text-xl text-gray-700 max-w-2xl mx-auto">
          AI-powered conversational skill assessment with adaptive difficulty and personalized learning plans
        </p>
      </motion.div>

      {/* Main Card */}
      <div className="max-w-4xl mx-auto px-4 pb-16">
        <motion.div
          initial={{ opacity: 0, scale: 0.95 }}
          animate={{ opacity: 1, scale: 1 }}
          transition={{ delay: 0.2 }}
        >
          <Card className="shadow-2xl">
            <CardHeader>
              <CardTitle className="text-3xl">Start Assessment</CardTitle>
              <CardDescription className="text-base">
                Upload your job description and resume, or paste the text directly
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-6">
              {/* Toggle Input Method */}
              <div className="flex gap-4 justify-center">
                <Button
                  variant={!useTextInput ? 'default' : 'outline'}
                  onClick={() => setUseTextInput(false)}
                >
                  <Upload className="w-4 h-4" />
                  Upload Files
                </Button>
                <Button
                  variant={useTextInput ? 'default' : 'outline'}
                  onClick={() => setUseTextInput(true)}
                >
                  <FileText className="w-4 h-4" />
                  Paste Text
                </Button>
              </div>

              {/* File Upload */}
              {!useTextInput && (
                <div className="grid md:grid-cols-2 gap-6">
                  <div className="space-y-3">
                    <label className="text-sm font-semibold text-gray-700 block">
                      Job Description
                    </label>
                    <div className={`border-2 border-dashed rounded-lg p-8 text-center transition-all bg-white ${
                      jdFile
                        ? 'border-violet-500 bg-violet-50'
                        : 'border-violet-300 hover:border-violet-500'
                    }`}>
                      <input
                        type="file"
                        accept=".txt,.pdf,.docx"
                        onChange={(e) => handleFileChange(e, 'jd')}
                        className="hidden"
                        id="jd-upload"
                      />
                      <label htmlFor="jd-upload" className="cursor-pointer">
                        <div className="relative inline-block">
                          <Upload className={`w-12 h-12 mx-auto mb-3 ${
                            jdFile ? 'text-violet-700' : 'text-violet-600'
                          }`} />
                          {jdFile && (
                            <CheckCircle2 className="w-6 h-6 text-green-600 absolute -top-1 -right-1 bg-white rounded-full" />
                          )}
                        </div>
                        <p className="text-sm font-medium text-gray-700">
                          {jdFile ? jdFile.name : 'Click to upload'}
                        </p>
                        <p className="text-xs text-gray-500 mt-1">
                          {jdFile
                            ? `${(jdFile.size / 1024).toFixed(1)} KB`
                            : 'PDF, DOCX, or TXT'
                          }
                        </p>
                      </label>
                    </div>
                  </div>

                  <div className="space-y-3">
                    <label className="text-sm font-semibold text-gray-700 block">
                      Resume / CV
                    </label>
                    <div className={`border-2 border-dashed rounded-lg p-8 text-center transition-all bg-white ${
                      resumeFile
                        ? 'border-purple-500 bg-purple-50'
                        : 'border-purple-300 hover:border-purple-500'
                    }`}>
                      <input
                        type="file"
                        accept=".txt,.pdf,.docx"
                        onChange={(e) => handleFileChange(e, 'resume')}
                        className="hidden"
                        id="resume-upload"
                      />
                      <label htmlFor="resume-upload" className="cursor-pointer">
                        <div className="relative inline-block">
                          <Upload className={`w-12 h-12 mx-auto mb-3 ${
                            resumeFile ? 'text-purple-700' : 'text-purple-600'
                          }`} />
                          {resumeFile && (
                            <CheckCircle2 className="w-6 h-6 text-green-600 absolute -top-1 -right-1 bg-white rounded-full" />
                          )}
                        </div>
                        <p className="text-sm font-medium text-gray-700">
                          {resumeFile ? resumeFile.name : 'Click to upload'}
                        </p>
                        <p className="text-xs text-gray-500 mt-1">
                          {resumeFile
                            ? `${(resumeFile.size / 1024).toFixed(1)} KB`
                            : 'PDF, DOCX, or TXT'
                          }
                        </p>
                      </label>
                    </div>
                  </div>
                </div>
              )}

              {/* Text Input */}
              {useTextInput && (
                <div className="grid md:grid-cols-2 gap-6">
                  <div className="space-y-3">
                    <label className="text-sm font-semibold text-gray-700 block">
                      Job Description
                    </label>
                    <textarea
                      value={jdTextInput}
                      onChange={(e) => setJdTextInput(e.target.value)}
                      placeholder="Paste the job description here..."
                      className="w-full h-64 p-4 border-2 border-violet-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-violet-500 focus:border-transparent resize-none"
                    />
                  </div>

                  <div className="space-y-3">
                    <label className="text-sm font-semibold text-gray-700 block">
                      Resume / CV
                    </label>
                    <textarea
                      value={resumeTextInput}
                      onChange={(e) => setResumeTextInput(e.target.value)}
                      placeholder="Paste your resume here..."
                      className="w-full h-64 p-4 border-2 border-purple-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-purple-500 focus:border-transparent resize-none"
                    />
                  </div>
                </div>
              )}

              {/* Error Message */}
              {error && (
                <motion.div
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  className="p-4 bg-red-50 border border-red-200 rounded-lg text-red-700 text-sm"
                >
                  <div className="font-semibold mb-2">Error</div>
                  <div className="whitespace-pre-line">{error}</div>
                </motion.div>
              )}

              {/* Start Button */}
              <div className="flex justify-center pt-4">
                <Button
                  size="lg"
                  onClick={handleStartAssessment}
                  disabled={loading || (!useTextInput && (!jdFile || !resumeFile)) || (useTextInput && (!jdTextInput.trim() || !resumeTextInput.trim()))}
                  className="px-12"
                >
                  {loading ? (
                    <>
                      <div className="animate-spin rounded-full h-5 w-5 border-b-2 border-white mr-2" />
                      Processing...
                    </>
                  ) : (
                    <>
                      Start Assessment
                      <ArrowRight className="w-5 h-5" />
                    </>
                  )}
                </Button>
              </div>
            </CardContent>
          </Card>
        </motion.div>

        {/* Features */}
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.4 }}
          className="grid md:grid-cols-3 gap-6 mt-12"
        >
          <Card>
            <CardContent className="pt-6">
              <div className="text-center">
                <div className="w-12 h-12 bg-violet-100 rounded-full flex items-center justify-center mx-auto mb-3">
                  <Sparkles className="w-6 h-6 text-violet-600" />
                </div>
                <h3 className="font-semibold text-lg mb-2">Adaptive Assessment</h3>
                <p className="text-sm text-gray-600">
                  Questions adjust difficulty based on your responses in real-time
                </p>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardContent className="pt-6">
              <div className="text-center">
                <div className="w-12 h-12 bg-purple-100 rounded-full flex items-center justify-center mx-auto mb-3">
                  <FileText className="w-6 h-6 text-purple-600" />
                </div>
                <h3 className="font-semibold text-lg mb-2">Evidence-Based Scoring</h3>
                <p className="text-sm text-gray-600">
                  Every score backed by direct quotes and behavioral markers
                </p>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardContent className="pt-6">
              <div className="text-center">
                <div className="w-12 h-12 bg-pink-100 rounded-full flex items-center justify-center mx-auto mb-3">
                  <ArrowRight className="w-6 h-6 text-pink-600" />
                </div>
                <h3 className="font-semibold text-lg mb-2">Learning Plans</h3>
                <p className="text-sm text-gray-600">
                  Personalized roadmaps with curated resources and schedules
                </p>
              </div>
            </CardContent>
          </Card>
        </motion.div>
      </div>
    </Layout>
  );
}
