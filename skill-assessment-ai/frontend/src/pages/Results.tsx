import { useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { motion } from 'framer-motion';
import {
  Award,
  BookOpen,
  Briefcase,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Copy,
  FileText,
  Flame,
  History,
  Target,
  Trophy,
} from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Progress } from '@/components/ui/progress';
import { Skeleton } from '@/components/ui/skeleton';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { RadarChart } from '@/components/RadarChart';
import { WeeklyRoadmap } from '@/components/WeeklyRoadmap';
import { Layout } from '@/components/Layout';
import { useStore } from '@/lib/store';
import { api } from '@/lib/api';
import type { AssessmentHistoryItem, LearningPlanItem, ResumeOptimizeResponse, SkillGap } from '@/types';

const bandLevels: Record<string, number> = {
  novice: 0,
  advanced_beginner: 1,
  competent: 2,
  proficient: 3,
  expert: 4,
};

const levelNames = ['Novice', 'Advanced Beginner', 'Competent', 'Proficient', 'Expert'];

const bandLabel = (value: string) =>
  value.replace(/_/g, ' ').replace(/\b\w/g, (char) => char.toUpperCase());

const gapPriorityScore = (gap: SkillGap) => {
  const importanceWeight = { critical: 3, important: 2, preferred: 1 }[gap.importance] ?? 1;
  return gap.gap_size * importanceWeight * 10;
};

export function Results() {
  const navigate = useNavigate();
  const {
    assessment,
    learningPlan,
    jdText,
    resumeText,
    setLearningPlan,
    setCurrentStep,
    setRetryAction,
  } = useStore();

  const [activeTab, setActiveTab] = useState('overview');
  const [loadingPlan, setLoadingPlan] = useState(false);
  const [expandedSkills, setExpandedSkills] = useState<Set<string>>(new Set());
  const [resumeResult, setResumeResult] = useState<ResumeOptimizeResponse | null>(null);
  const [resumeLoading, setResumeLoading] = useState(false);
  const [history, setHistory] = useState<AssessmentHistoryItem[]>([]);
  const [historyLoading, setHistoryLoading] = useState(false);

  useEffect(() => {
    if (!assessment) {
      navigate('/');
      return;
    }
    setCurrentStep(2);
    setHistoryLoading(true);
    api.listAssessments()
      .then((data) => setHistory(data.assessments))
      .catch(() => setHistory([]))
      .finally(() => setHistoryLoading(false));
  }, [assessment, navigate, setCurrentStep]);

  const readinessScore = useMemo(() => {
    if (!assessment) return 0;
    if (assessment.gaps.length === 0) return 100;

    const weightedGap = assessment.gaps.reduce((sum, gap) => {
      const importanceWeight = { critical: 3, important: 2, preferred: 1 }[gap.importance] ?? 1;
      return sum + gap.gap_size * importanceWeight;
    }, 0);

    const maxGap = assessment.gaps.reduce((sum, gap) => {
      const importanceWeight = { critical: 3, important: 2, preferred: 1 }[gap.importance] ?? 1;
      return sum + (bandLevels[gap.required_band] || 1) * importanceWeight;
    }, 0);

    return maxGap ? Math.max(0, Math.round(100 - (weightedGap / maxGap) * 100)) : 100;
  }, [assessment]);

  const readinessBand = readinessScore >= 75 ? 'Ready' : readinessScore >= 45 ? 'Stretch' : 'Not ready';
  const sortedGaps = useMemo(
    () => [...(assessment?.gaps || [])].sort((a, b) => gapPriorityScore(b) - gapPriorityScore(a)),
    [assessment?.gaps]
  );

  const skillXp = useMemo(() => {
    const completedTaskCount = (() => {
      try {
        if (!learningPlan) return 0;
        const raw = localStorage.getItem(`learning-plan-progress:${learningPlan.id}`);
        return Object.values(JSON.parse(raw || '{}')).filter(Boolean).length;
      } catch {
        return 0;
      }
    })();

    return (assessment?.skill_assessments || []).map((skill) => {
      const level = bandLevels[skill.assessed_band] ?? 0;
      const xp = level * 100 + completedTaskCount * 25;
      return { skill, xp, levelName: levelNames[level], percent: Math.min(100, ((xp % 100) || 100)) };
    });
  }, [assessment?.skill_assessments, learningPlan]);

  const badges = useMemo(() => {
    const startedPlan = Boolean(learningPlan);
    const firstResourcesDone = skillXp.some((entry) => entry.xp >= (bandLevels[entry.skill.assessed_band] ?? 0) * 100 + 75);
    return [
      { label: 'Assessment Complete', earned: Boolean(assessment), icon: Award },
      { label: 'Plan Started', earned: startedPlan, icon: BookOpen },
      { label: 'First Resource Done', earned: firstResourcesDone, icon: CheckCircle2 },
    ];
  }, [assessment, learningPlan, skillXp]);

  const streakDays = useMemo(() => {
    const lastTouch = localStorage.getItem('skill-assessment-last-touch');
    return lastTouch ? 1 : 0;
  }, []);

  if (!assessment) return null;

  const handleGenerateLearningPlan = async () => {
    try {
      setLoadingPlan(true);
      setRetryAction(null);
      const response = await api.generateLearningPlan(assessment.id, {
        hours_per_week: 8,
        max_weeks: 12,
      });
      setLearningPlan(response);
      setCurrentStep(3);
    } catch {
      setRetryAction(handleGenerateLearningPlan, 'Retry plan');
    } finally {
      setLoadingPlan(false);
    }
  };

  const handleOptimizeResume = async () => {
    try {
      setResumeLoading(true);
      setRetryAction(null);
      const result = await api.optimizeResume({
        resume_text: resumeText,
        jd_text: jdText,
      });
      setResumeResult(result);
    } catch {
      setRetryAction(handleOptimizeResume, 'Retry resume');
    } finally {
      setResumeLoading(false);
    }
  };

  const toggleSkill = (skillName: string) => {
    const next = new Set(expandedSkills);
    if (next.has(skillName)) next.delete(skillName);
    else next.add(skillName);
    setExpandedSkills(next);
  };

  const previousAssessment = history.find((item) => item.id !== assessment.id && item.jd_id === assessment.jd_id);
  const previousSkillMap = new Map(
    previousAssessment?.skill_assessments.map((skill) => [skill.skill_name, skill.assessed_band]) || []
  );
  const skillDeltas = assessment.skill_assessments
    .map((skill) => {
      const previousBand = previousSkillMap.get(skill.skill_name);
      const delta = previousBand
        ? (bandLevels[skill.assessed_band] ?? 0) - (bandLevels[previousBand] ?? 0)
        : 0;
      return { skillName: skill.skill_name, previousBand, currentBand: skill.assessed_band, delta };
    })
    .filter((item) => item.previousBand && item.delta !== 0);
  const practiceItems: Array<Pick<LearningPlanItem, 'skill_name' | 'practice_artifact'> | Pick<SkillGap, 'skill_name'>> =
    (learningPlan?.items || sortedGaps).slice(0, 4);

  return (
    <Layout showStepper currentStep={activeTab === 'plan' ? 3 : activeTab === 'practice' ? 4 : activeTab === 'history' ? 5 : 2}>
      <div className="px-4 py-8">
        <Tabs value={activeTab} onValueChange={setActiveTab} className="space-y-6">
          <TabsList className="flex h-auto w-full flex-wrap justify-start gap-1">
            <TabsTrigger value="overview">Overview</TabsTrigger>
            <TabsTrigger value="skills">Skills</TabsTrigger>
            <TabsTrigger value="plan">Plan</TabsTrigger>
            <TabsTrigger value="practice">Practice</TabsTrigger>
            <TabsTrigger value="resume">Resume</TabsTrigger>
            <TabsTrigger value="history">History</TabsTrigger>
          </TabsList>

          <TabsContent value="overview" className="space-y-6">
            <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} className="grid gap-6 lg:grid-cols-4">
              <Card className="lg:col-span-2 overflow-hidden border-0 bg-gradient-to-br from-violet-700 to-indigo-700 text-white shadow-xl">
                <CardContent className="grid gap-6 p-6 md:grid-cols-[auto_1fr] md:items-center">
                  <div className="flex h-32 w-32 items-center justify-center rounded-full bg-white/15">
                    <span className="text-5xl font-bold">{readinessScore}</span>
                  </div>
                  <div>
                    <Badge className="mb-3 bg-white text-violet-700">{readinessBand}</Badge>
                    <h2 className="text-3xl font-bold">JD Readiness Score</h2>
                    <p className="mt-2 text-sm text-violet-100">
                      Weighted by critical gaps, target bands, and confidence from your answers.
                    </p>
                  </div>
                </CardContent>
              </Card>
              <MetricCard icon={Target} label="Skills assessed" value={assessment.skill_assessments.length} tone="text-emerald-600" />
              <MetricCard icon={Briefcase} label="Priority gaps" value={assessment.gaps.length} tone="text-orange-600" />
            </motion.div>

            {previousAssessment && (
              <Card className="border-emerald-200 bg-emerald-50">
                <CardContent className="flex flex-wrap items-center justify-between gap-3 pt-6">
                  <div>
                    <p className="font-semibold text-emerald-900">Compared with your previous matching assessment</p>
                    <p className="text-sm text-emerald-700">
                      Overall score moved from {Math.round(previousAssessment.overall_match_score)} to {Math.round(assessment.overall_match_score)}.
                    </p>
                    {skillDeltas.length > 0 && (
                      <div className="mt-2 flex flex-wrap gap-2">
                        {skillDeltas.slice(0, 4).map((delta) => (
                          <Badge key={delta.skillName} variant="outline" className="border-emerald-300 text-emerald-800">
                            {delta.skillName}: {bandLabel(delta.previousBand || '')} to {bandLabel(delta.currentBand)} ({delta.delta > 0 ? '+' : ''}{delta.delta})
                          </Badge>
                        ))}
                      </div>
                    )}
                  </div>
                  <Badge className="bg-emerald-600">
                    {Math.round(assessment.overall_match_score - previousAssessment.overall_match_score)} delta
                  </Badge>
                </CardContent>
              </Card>
            )}

            <div className="grid gap-6 lg:grid-cols-[1.3fr_0.7fr]">
              <Card>
                <CardHeader>
                  <CardTitle>Skill Proficiency Map</CardTitle>
                  <CardDescription>Current levels overlaid against target levels.</CardDescription>
                </CardHeader>
                <CardContent>
                  <RadarChart skills={assessment.skill_assessments} gaps={assessment.gaps} />
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle>Top Gaps</CardTitle>
                  <CardDescription>Ordered by importance and band distance.</CardDescription>
                </CardHeader>
                <CardContent className="space-y-3">
                  {sortedGaps.slice(0, 5).map((gap) => (
                    <div key={gap.skill_name} className="rounded-lg border p-3">
                      <div className="flex items-center justify-between gap-3">
                        <p className="font-semibold">{gap.skill_name}</p>
                        <Badge variant={gap.importance === 'critical' ? 'destructive' : 'secondary'}>
                          {gap.importance}
                        </Badge>
                      </div>
                      <p className="mt-1 text-sm text-gray-600">
                        {bandLabel(gap.current_band)} to {bandLabel(gap.required_band)}
                      </p>
                      <Progress value={Math.min(100, gapPriorityScore(gap))} className="mt-3" />
                    </div>
                  ))}
                </CardContent>
              </Card>
            </div>
          </TabsContent>

          <TabsContent value="skills">
            <div className="grid gap-6 lg:grid-cols-[0.75fr_1.25fr]">
              <Card>
                <CardHeader>
                  <CardTitle>XP and Badges</CardTitle>
                  <CardDescription>Lightweight progress layer for the demo.</CardDescription>
                </CardHeader>
                <CardContent className="space-y-4">
                  <div className="rounded-lg border bg-orange-50 p-3">
                    <div className="flex items-center gap-2 font-semibold text-orange-900">
                      <Flame className="h-4 w-4" />
                      Session streak: {streakDays || 1} day
                    </div>
                  </div>
                  {badges.map((badge) => {
                    const Icon = badge.icon;
                    return (
                      <div key={badge.label} className={`flex items-center gap-3 rounded-lg border p-3 ${badge.earned ? 'bg-emerald-50' : 'bg-gray-50 opacity-60'}`}>
                        <Icon className={badge.earned ? 'h-5 w-5 text-emerald-600' : 'h-5 w-5 text-gray-400'} />
                        <span className="font-medium">{badge.label}</span>
                      </div>
                    );
                  })}
                  {skillXp.map(({ skill, xp, levelName, percent }) => (
                    <div key={skill.skill_name}>
                      <div className="mb-1 flex justify-between text-sm">
                        <span>{skill.skill_name}</span>
                        <span className="font-semibold">{levelName} - {xp} XP</span>
                      </div>
                      <Progress value={percent} />
                    </div>
                  ))}
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle>Evidence-Based Skill Panels</CardTitle>
                  <CardDescription>Each score includes the answer evidence and rule that fired.</CardDescription>
                </CardHeader>
                <CardContent className="space-y-3">
                  {assessment.skill_assessments.map((skill) => {
                    const expanded = expandedSkills.has(skill.skill_name);
                    return (
                      <div key={skill.skill_name} className="overflow-hidden rounded-lg border">
                        <button className="flex w-full items-center justify-between bg-gray-50 px-4 py-3 text-left hover:bg-gray-100" onClick={() => toggleSkill(skill.skill_name)}>
                          <div className="flex flex-wrap items-center gap-3">
                            <h3 className="font-semibold">{skill.skill_name}</h3>
                            <Badge>{bandLabel(skill.assessed_band)}</Badge>
                            <span className="text-sm text-gray-600">{Math.round(skill.confidence * 100)}% confidence</span>
                          </div>
                          {expanded ? <ChevronUp className="h-5 w-5" /> : <ChevronDown className="h-5 w-5" />}
                        </button>
                        {expanded && (
                          <div className="space-y-4 bg-white p-4">
                            <Progress value={skill.confidence * 100} />
                            {skill.evidence_quotes.slice(0, 2).map((quote, index) => (
                              <blockquote key={index} className="border-l-4 border-violet-300 bg-violet-50 py-2 pl-3 text-sm italic text-gray-700">
                                "{quote}"
                              </blockquote>
                            ))}
                            <div className="rounded-lg border bg-gray-50 p-3">
                              <p className="text-sm font-semibold">Rule matched</p>
                              <p className="mt-1 text-sm text-gray-600">{skill.rubric_rule_matched || skill.reasoning || 'Evidence matched the rubric for this proficiency band.'}</p>
                            </div>
                            <div className="flex flex-wrap gap-2">
                              {skill.behavioral_markers.map((marker) => (
                                <Badge key={marker} variant="secondary">{marker}</Badge>
                              ))}
                            </div>
                          </div>
                        )}
                      </div>
                    );
                  })}
                </CardContent>
              </Card>
            </div>
          </TabsContent>

          <TabsContent value="plan">
            {!learningPlan ? (
              <Card className="border-emerald-200 bg-emerald-50">
                <CardHeader>
                  <CardTitle>Generate Weekly Roadmap</CardTitle>
                  <CardDescription>Turns gaps into weekly tasks, curated resources, and practice artifacts.</CardDescription>
                </CardHeader>
                <CardContent>
                  <Button size="lg" onClick={handleGenerateLearningPlan} disabled={loadingPlan} className="bg-emerald-600 hover:bg-emerald-700">
                    <BookOpen className="h-5 w-5" />
                    {loadingPlan ? 'Generating...' : 'Generate Learning Plan'}
                  </Button>
                  {loadingPlan && (
                    <div className="mt-6 space-y-3">
                      <Skeleton className="h-6 w-1/3" />
                      <Skeleton className="h-24 w-full" />
                      <Skeleton className="h-24 w-full" />
                    </div>
                  )}
                </CardContent>
              </Card>
            ) : learningPlan.items.length === 0 ? (
              <Card>
                <CardHeader>
                  <CardTitle>No curated resources found</CardTitle>
                  <CardDescription>The assessment succeeded, but the catalog has no resources for these gaps yet.</CardDescription>
                </CardHeader>
              </Card>
            ) : (
              <WeeklyRoadmap learningPlan={learningPlan} />
            )}
          </TabsContent>

          <TabsContent value="practice">
            <Card>
              <CardHeader>
                <CardTitle>Practice Arena</CardTitle>
                <CardDescription>
                  Hands-on deliverables for proving each weak skill, generated from the roadmap.
                </CardDescription>
              </CardHeader>
              <CardContent className="grid gap-4 md:grid-cols-2">
                {practiceItems.map((item) => (
                  <div key={item.skill_name} className="rounded-lg border p-4 space-y-3">
                    <div className="flex items-center justify-between gap-3">
                      <Badge variant="secondary">{item.skill_name}</Badge>
                      <span className="text-xs font-medium text-emerald-700">Portfolio proof</span>
                    </div>
                    <p className="text-sm text-gray-700">
                      {'practice_artifact' in item && item.practice_artifact
                        ? item.practice_artifact
                        : `Build a focused mini-project that demonstrates ${item.skill_name} at the target job level.`}
                    </p>
                    <div className="space-y-2 rounded-md bg-gray-50 p-3 text-xs text-gray-600">
                      <div className="flex gap-2">
                        <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 text-emerald-600" />
                        <span>Ship a small working artifact, not just notes.</span>
                      </div>
                      <div className="flex gap-2">
                        <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 text-emerald-600" />
                        <span>Write a short README explaining decisions, edge cases, and test results.</span>
                      </div>
                      <div className="flex gap-2">
                        <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 text-emerald-600" />
                        <span>Use this as interview evidence for the skill gap.</span>
                      </div>
                    </div>
                  </div>
                ))}
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="resume">
            <Card>
              <CardHeader>
                <CardTitle>Resume Optimizer</CardTitle>
                <CardDescription>Keyword gaps, ATS-style score, and bullet rewrites against this JD.</CardDescription>
              </CardHeader>
              <CardContent className="space-y-5">
                <Button onClick={handleOptimizeResume} disabled={resumeLoading || !resumeText || !jdText}>
                  <FileText className="h-4 w-4" />
                  {resumeLoading ? 'Optimizing...' : 'Run Resume Optimizer'}
                </Button>

                {resumeLoading && (
                  <div className="grid gap-4 lg:grid-cols-[0.7fr_1.3fr]">
                    <Skeleton className="h-36" />
                    <div className="space-y-3">
                      <Skeleton className="h-28" />
                      <Skeleton className="h-28" />
                    </div>
                  </div>
                )}

                {resumeResult && (
                  <div className="grid gap-5 lg:grid-cols-[0.7fr_1.3fr]">
                    <div className="space-y-4">
                      <div className="rounded-lg border p-4">
                        <p className="text-sm text-gray-600">ATS-style score</p>
                        <p className="text-4xl font-bold text-violet-700">{resumeResult.ats_score}</p>
                        <Progress value={resumeResult.ats_score} className="mt-3" />
                      </div>
                      <div className="rounded-lg border p-4">
                        <p className="font-semibold">Missing keywords</p>
                        <div className="mt-3 flex flex-wrap gap-2">
                          {resumeResult.missing_keywords.map((keyword) => (
                            <Badge key={keyword} variant="outline">{keyword}</Badge>
                          ))}
                        </div>
                      </div>
                    </div>
                    <div className="space-y-3">
                      {resumeResult.bullet_rewrites.map((rewrite, index) => (
                        <div key={index} className="rounded-lg border p-4">
                          <p className="text-sm font-semibold text-gray-500">Before</p>
                          <p className="mt-1 text-sm text-gray-700">{rewrite.before}</p>
                          <p className="mt-4 text-sm font-semibold text-violet-700">After</p>
                          <p className="mt-1 text-sm text-gray-900">{rewrite.after}</p>
                          <Button variant="outline" size="sm" className="mt-3" onClick={() => navigator.clipboard.writeText(rewrite.after)}>
                            <Copy className="h-4 w-4" />
                            Copy
                          </Button>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="history">
            <Card>
              <CardHeader>
                <CardTitle>Assessment History</CardTitle>
                <CardDescription>Recent saved assessments from local SQLite storage.</CardDescription>
              </CardHeader>
              <CardContent className="space-y-3">
                {historyLoading && (
                  <div className="space-y-3">
                    <Skeleton className="h-20" />
                    <Skeleton className="h-20" />
                    <Skeleton className="h-20" />
                  </div>
                )}
                {!historyLoading && history.map((item) => (
                  <div key={item.id} className="flex flex-wrap items-center justify-between gap-3 rounded-lg border p-4">
                    <div>
                      <div className="flex items-center gap-2">
                        <History className="h-4 w-4 text-violet-600" />
                        <p className="font-semibold">{item.id}</p>
                      </div>
                      <p className="mt-1 text-sm text-gray-600">{new Date(item.created_at).toLocaleString()}</p>
                    </div>
                    <div className="flex items-center gap-3">
                      <Badge variant="secondary">{Math.round(item.overall_match_score)} match</Badge>
                      <Badge variant="outline">{item.gaps.length} gaps</Badge>
                    </div>
                  </div>
                ))}
              </CardContent>
            </Card>
          </TabsContent>
        </Tabs>
      </div>
    </Layout>
  );
}

function MetricCard({ icon: Icon, label, value, tone }: { icon: typeof Trophy; label: string; value: number; tone: string }) {
  return (
    <Card>
      <CardContent className="pt-6">
        <Icon className={`mb-3 h-10 w-10 ${tone}`} />
        <p className={`text-4xl font-bold ${tone}`}>{value}</p>
        <p className="mt-1 text-sm text-gray-600">{label}</p>
      </CardContent>
    </Card>
  );
}
