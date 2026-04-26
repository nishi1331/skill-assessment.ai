import React, { useState, useEffect, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import { Send, User, Bot } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Progress } from '@/components/ui/progress';
import { Skeleton } from '@/components/ui/skeleton';
import { Layout } from '@/components/Layout';
import { useStore } from '@/lib/store';
import { api } from '@/lib/api';

export function Assessment() {
  const navigate = useNavigate();
  const {
    sessionId,
    messages,
    addMessage,
    setMessages,
    currentTurnId,
    setCurrentTurnId,
    currentSkill,
    setCurrentSkill,
    setAssessmentComplete,
    setAssessment,
    setCurrentStep,
    setRetryAction,
  } = useStore();

  const [answer, setAnswer] = useState('');
  const [loading, setLoading] = useState(false);
  const [transcriptLoading, setTranscriptLoading] = useState(false);
  const [error, setError] = useState('');
  const [currentDifficulty, setCurrentDifficulty] = useState<string>('');
  const [currentRationale, setCurrentRationale] = useState<string>('');
  const [skillProgress, setSkillProgress] = useState<{ current_skill: number; total_skills: number; turn_in_skill: number } | null>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!sessionId) {
      navigate('/');
      return;
    }

    // Fetch transcript to restore conversation on refresh
    const fetchTranscript = async () => {
      try {
        setTranscriptLoading(true);
        const transcript = await api.getTranscript(sessionId);

        const restoredMessages: Array<{ role: 'user' | 'assistant'; content: string; skill: string; difficulty?: string }> = [];

        transcript.turns.forEach((turn) => {
          restoredMessages.push({
            role: 'assistant',
            content: turn.question,
            skill: turn.skill_name,
            difficulty: turn.question_difficulty,
          });

          restoredMessages.push({
            role: 'user',
            content: turn.candidate_answer,
            skill: turn.skill_name,
          });
        });

        const lastTurn = transcript.turns[transcript.turns.length - 1];
        if (transcript.pending_question) {
          restoredMessages.push({
            role: 'assistant',
            content: transcript.pending_question,
            skill: transcript.pending_skill || lastTurn?.skill_name || currentSkill,
            difficulty: transcript.pending_difficulty || undefined,
          });
        }

        if (restoredMessages.length > 0) {
          console.log('Restoring conversation history:', transcript.turns.length, 'answered turns');
          setMessages(restoredMessages);
          setCurrentTurnId(lastTurn ? lastTurn.turn_id + 1 : 0);
          setCurrentSkill(transcript.pending_skill || lastTurn?.skill_name || currentSkill);
          setCurrentDifficulty(
            transcript.pending_difficulty || lastTurn?.question_difficulty || 'competent'
          );
        }
      } catch (err) {
        console.error('Failed to fetch transcript:', err);
        // Not critical - user can continue from current state
      } finally {
        setTranscriptLoading(false);
      }
    };

    fetchTranscript();
  }, [sessionId, navigate, setCurrentSkill, setCurrentTurnId, setMessages]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  const submitAnswer = async (userAnswer: string, addOptimisticMessage = true) => {
    if (!userAnswer.trim() || !sessionId) return;

    try {
      setLoading(true);
      setError('');
      setRetryAction(null);

      if (addOptimisticMessage) {
        addMessage({
          role: 'user',
          content: userAnswer,
          skill: currentSkill,
        });
      }

      setAnswer('');

      // Submit to backend
      const response = await api.submitAnswer({
        session_id: sessionId,
        turn_id: currentTurnId,
        answer: userAnswer,
      });

      if (response.is_complete) {
        // Assessment complete - fetch results
        console.log('Assessment complete! Fetching results for session:', sessionId);

        try {
          const assessmentData = await api.getAssessmentBySession(sessionId);
          console.log('Assessment data received:', assessmentData);

          if (!assessmentData.assessment) {
            throw new Error('Assessment data is missing from response');
          }

          setAssessment(assessmentData.assessment);
          setAssessmentComplete(true);
          console.log('Navigating to results page...');
          setCurrentStep(2);
          navigate('/results');
        } catch (fetchError: any) {
          console.error('Failed to fetch assessment:', fetchError);
          setError(
            `Assessment completed but failed to load results: ${
              fetchError.response?.data?.detail || fetchError.message || 'Unknown error'
            }`
          );
          // Still show that assessment is complete
          addMessage({
            role: 'assistant',
            content: 'Assessment complete! However, there was an issue loading the results. Please refresh the page.',
            skill: currentSkill,
          });
        }
      } else {
        // Add feedback first (if any)
        if (response.feedback) {
          addMessage({
            role: 'assistant',
            content: response.feedback,
            skill: response.skill_name,
          });
        }

        // Add next question
        const questionText = response.is_followup
          ? `Follow-up on ${response.skill_name}: ${response.question}`
          : response.question;

        addMessage({
          role: 'assistant',
          content: questionText,
          skill: response.skill_name,
          difficulty: response.difficulty,
        });
        setCurrentTurnId(response.turn_id);
        setCurrentSkill(response.skill_name);

        // Store question metadata
        setCurrentDifficulty(response.difficulty || 'competent');
        setCurrentRationale(response.rationale || '');
        setSkillProgress(response.skill_progress || null);
      }
    } catch (err: any) {
      console.error('Error submitting answer:', err);
      setError(err.response?.data?.detail || err.message || 'Failed to submit answer');
      setRetryAction(() => submitAnswer(userAnswer, false), 'Retry answer');
    } finally {
      setLoading(false);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    await submitAnswer(answer);
  };

  const skillProgressItems = skillProgress
    ? Array.from({ length: skillProgress.total_skills }, (_, index) => index + 1)
    : [];

  return (
    <Layout showStepper={true} currentStep={1}>
      <div className="px-4 py-8">
        <div className="max-w-4xl mx-auto">
          {/* Progress Info */}
          <div className="mb-6 space-y-3">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-3">
                {skillProgress && (
                  <div className="text-sm text-gray-600">
                    Skill <span className="font-semibold text-violet-600">{skillProgress.current_skill}</span> of{' '}
                    <span className="font-semibold">{skillProgress.total_skills}</span>
                    {' '}- Question <span className="font-semibold text-violet-600">{skillProgress.turn_in_skill}</span>
                  </div>
                )}
              </div>
            </div>

            {skillProgress && (
              <div className="grid gap-2">
                <div className="flex gap-2">
                  {skillProgressItems.map((item) => (
                    <div key={item} className="h-2 flex-1 overflow-hidden rounded-full bg-gray-200">
                      <div
                        className={`h-full rounded-full transition-all ${
                          item < skillProgress.current_skill
                            ? 'bg-emerald-500'
                            : item === skillProgress.current_skill
                            ? 'bg-violet-600'
                            : 'bg-transparent'
                        }`}
                        style={{
                          width:
                            item < skillProgress.current_skill
                              ? '100%'
                              : item === skillProgress.current_skill
                              ? `${Math.min(100, skillProgress.turn_in_skill * 34)}%`
                              : '0%',
                        }}
                      />
                    </div>
                  ))}
                </div>
                <Progress value={(skillProgress.current_skill / skillProgress.total_skills) * 100} />
              </div>
            )}

            <div className="flex items-center gap-2 flex-wrap">
              {currentSkill && (
                <Badge variant="default" className="text-sm bg-violet-600">
                  {currentSkill}
                </Badge>
              )}
              {currentDifficulty && (
                <Badge
                  variant="outline"
                  className={`text-sm ${
                    currentDifficulty === 'expert' ? 'border-red-500 text-red-700' :
                    currentDifficulty === 'proficient' ? 'border-orange-500 text-orange-700' :
                    currentDifficulty === 'competent' ? 'border-yellow-500 text-yellow-700' :
                    currentDifficulty === 'advanced_beginner' ? 'border-blue-500 text-blue-700' :
                    'border-gray-500 text-gray-700'
                  }`}
                >
                  {currentDifficulty.replace('_', ' ')}
                </Badge>
              )}
              {currentRationale && (
                <span className="text-xs text-gray-500 italic">
                  {currentRationale}
                </span>
              )}
            </div>
          </div>
        </div>

        {/* Chat Container */}
        <div className="max-w-4xl mx-auto">
        <Card className="h-[calc(100vh-280px)] flex flex-col shadow-xl">
            {/* Messages */}
          <div className="flex-1 overflow-y-auto p-6 space-y-4">
            <AnimatePresence>
              {transcriptLoading && messages.length === 0 && (
                <div className="space-y-4">
                  <Skeleton className="h-16 w-3/4" />
                  <Skeleton className="ml-auto h-16 w-2/3" />
                  <Skeleton className="h-16 w-4/5" />
                </div>
              )}
              {messages.map((message, index) => (
                <motion.div
                  key={index}
                  initial={{ opacity: 0, y: 10 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0 }}
                  className={`flex ${message.role === 'user' ? 'justify-end' : 'justify-start'}`}
                >
                  <div
                    className={`flex gap-3 max-w-[80%] ${
                      message.role === 'user' ? 'flex-row-reverse' : 'flex-row'
                    }`}
                  >
                    {/* Avatar */}
                    <div
                      className={`w-10 h-10 rounded-full flex items-center justify-center flex-shrink-0 ${
                        message.role === 'user'
                          ? 'bg-violet-600'
                          : 'bg-gradient-to-br from-purple-600 to-pink-600'
                      }`}
                    >
                      {message.role === 'user' ? (
                        <User className="w-5 h-5 text-white" />
                      ) : (
                        <Bot className="w-5 h-5 text-white" />
                      )}
                    </div>

                    {/* Message Bubble */}
                    <div className="flex flex-col gap-1">
                      {message.skill && message.role === 'assistant' && (
                        <div className="flex gap-2 flex-wrap">
                          <Badge variant="secondary" className="text-xs w-fit">
                            {message.skill}
                          </Badge>
                          {message.difficulty && (
                            <Badge variant="outline" className="text-xs w-fit">
                              {message.difficulty.replace(/_/g, ' ')}
                            </Badge>
                          )}
                        </div>
                      )}
                      <div
                        className={`rounded-2xl px-4 py-3 ${
                          message.role === 'user'
                            ? 'bg-violet-600 text-white'
                            : 'bg-gray-100 text-gray-900'
                        }`}
                      >
                        <p className="text-sm leading-relaxed whitespace-pre-wrap">
                          {message.content}
                        </p>
                      </div>
                    </div>
                  </div>
                </motion.div>
              ))}
            </AnimatePresence>

            {/* Loading indicator */}
            {loading && (
              <motion.div
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                className="flex justify-start"
              >
                <div className="flex gap-3">
                  <div className="w-10 h-10 rounded-full bg-gradient-to-br from-purple-600 to-pink-600 flex items-center justify-center">
                    <Bot className="w-5 h-5 text-white" />
                  </div>
                  <div className="bg-gray-100 rounded-2xl px-4 py-3">
                    <div className="flex gap-1">
                      <div className="w-2 h-2 bg-gray-400 rounded-full animate-bounce" />
                      <div className="w-2 h-2 bg-gray-400 rounded-full animate-bounce delay-100" />
                      <div className="w-2 h-2 bg-gray-400 rounded-full animate-bounce delay-200" />
                    </div>
                  </div>
                </div>
              </motion.div>
            )}

            <div ref={messagesEndRef} />
          </div>

          {/* Error Message */}
          {error && (
            <div className="px-6 pb-2">
              <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-red-700 text-sm">
                {error}
              </div>
            </div>
          )}

          {/* Input Form */}
          <div className="border-t p-6">
            <form onSubmit={handleSubmit} className="flex gap-3">
              <textarea
                value={answer}
                onChange={(e) => setAnswer(e.target.value)}
                placeholder="Type your answer here... Be specific and provide examples."
                className="flex-1 px-4 py-3 border-2 border-gray-200 rounded-xl focus:outline-none focus:ring-2 focus:ring-violet-500 focus:border-transparent resize-none"
                rows={3}
                disabled={loading}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && !e.shiftKey) {
                    e.preventDefault();
                    handleSubmit(e);
                  }
                }}
              />
              <Button
                type="submit"
                size="lg"
                disabled={loading || !answer.trim()}
                className="self-end px-6"
              >
                <Send className="w-5 h-5" />
              </Button>
            </form>
            <p className="text-xs text-gray-500 mt-2 text-center">
              Press Enter to send - Shift + Enter for new line
            </p>
          </div>
        </Card>
        </div>
      </div>
    </Layout>
  );
}
