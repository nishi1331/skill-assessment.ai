import { useMemo, useState } from 'react';
import { BookOpen, Calendar, CheckCircle2, Clock, Code, ExternalLink, Target } from 'lucide-react';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Progress } from '@/components/ui/progress';
import type { LearningPlan, LearningPlanItem } from '@/types';

interface WeeklyRoadmapProps {
  learningPlan: LearningPlan;
}

const bandLabel = (value: string) =>
  value.replace(/_/g, ' ').replace(/\b\w/g, (char) => char.toUpperCase());

const resourceIcon = (type: string) => {
  if (type === 'project') return <Code className="h-4 w-4" />;
  return <BookOpen className="h-4 w-4" />;
};

export function WeeklyRoadmap({ learningPlan }: WeeklyRoadmapProps) {
  const storageKey = `learning-plan-progress:${learningPlan.id}`;
  const [completedTasks, setCompletedTasks] = useState<Record<string, boolean>>(() => {
    try {
      return JSON.parse(localStorage.getItem(storageKey) || '{}');
    } catch {
      return {};
    }
  });

  const weeks = useMemo(() => {
    const grouped = new Map<number, LearningPlanItem[]>();
    learningPlan.items.forEach((item) => {
      const week = typeof item.week_number === 'number' ? item.week_number + 1 : 1;
      grouped.set(week, [...(grouped.get(week) || []), item]);
    });

    return Array.from({ length: Math.max(learningPlan.total_weeks, grouped.size, 1) }, (_, index) => {
      const weekNumber = index + 1;
      const items = grouped.get(weekNumber) || [];
      return {
        weekNumber,
        items,
        hours: items.reduce((sum, item) => sum + item.total_estimated_hours, 0),
      };
    });
  }, [learningPlan.items, learningPlan.total_weeks]);

  const totalTasks = learningPlan.items.length;
  const completedCount = Object.values(completedTasks).filter(Boolean).length;
  const completion = totalTasks ? Math.round((completedCount / totalTasks) * 100) : 0;

  const toggleTask = (taskId: string) => {
    const next = { ...completedTasks, [taskId]: !completedTasks[taskId] };
    setCompletedTasks(next);
    localStorage.setItem(storageKey, JSON.stringify(next));
    localStorage.setItem('skill-assessment-last-touch', new Date().toISOString());
  };

  return (
    <div className="space-y-6">
      <Card>
        <CardContent className="pt-6">
          <div className="grid gap-4 md:grid-cols-4">
            <div className="flex items-center gap-3">
              <Calendar className="h-8 w-8 text-violet-600" />
              <div>
                <p className="text-sm text-gray-600">Duration</p>
                <p className="text-2xl font-bold">{learningPlan.total_weeks} weeks</p>
              </div>
            </div>
            <div className="flex items-center gap-3">
              <Clock className="h-8 w-8 text-blue-600" />
              <div>
                <p className="text-sm text-gray-600">Weekly Budget</p>
                <p className="text-2xl font-bold">{learningPlan.weekly_hour_budget}h</p>
              </div>
            </div>
            <div className="flex items-center gap-3">
              <Target className="h-8 w-8 text-emerald-600" />
              <div>
                <p className="text-sm text-gray-600">Tasks</p>
                <p className="text-2xl font-bold">{completedCount}/{totalTasks}</p>
              </div>
            </div>
            <div>
              <div className="mb-2 flex justify-between text-sm">
                <span className="text-gray-600">Plan Progress</span>
                <span className="font-semibold">{completion}%</span>
              </div>
              <Progress value={completion} />
            </div>
          </div>
        </CardContent>
      </Card>

      <div className="relative space-y-5 before:absolute before:left-5 before:top-2 before:h-[calc(100%-1rem)] before:w-px before:bg-violet-200">
        {weeks.map((week) => (
          <div key={week.weekNumber} className="relative pl-14">
            <div className="absolute left-0 top-1 flex h-10 w-10 items-center justify-center rounded-full bg-violet-600 text-sm font-bold text-white">
              W{week.weekNumber}
            </div>
            <Card>
              <CardHeader className="pb-3">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <CardTitle className="text-xl">Week {week.weekNumber}</CardTitle>
                  <Badge variant="outline">{week.hours} planned hours</Badge>
                </div>
              </CardHeader>
              <CardContent className="space-y-4">
                {week.items.length === 0 ? (
                  <p className="text-sm text-gray-500">Buffer week for review, practice, and catch-up.</p>
                ) : (
                  week.items.map((item, index) => {
                    const taskId = `${item.skill_name}:${week.weekNumber}:${index}`;
                    const done = Boolean(completedTasks[taskId]);

                    return (
                      <div key={taskId} className="rounded-lg border bg-white p-4">
                        <div className="flex flex-wrap items-start justify-between gap-3">
                          <div>
                            <div className="flex flex-wrap items-center gap-2">
                              <h3 className="font-semibold text-gray-900">{item.skill_name}</h3>
                              <Badge variant="secondary">
                                {bandLabel(item.current_band)} to {bandLabel(item.target_band)}
                              </Badge>
                            </div>
                            <p className="mt-2 text-sm text-gray-600">{item.why_adjacent}</p>
                          </div>
                          <Button variant={done ? 'default' : 'outline'} size="sm" onClick={() => toggleTask(taskId)}>
                            <CheckCircle2 className="h-4 w-4" />
                            {done ? 'Done' : 'Mark Done'}
                          </Button>
                        </div>

                        <div className="mt-4 grid gap-3 lg:grid-cols-2">
                          {item.resources.slice(0, 3).map((resource) => (
                            <a
                              key={resource.url}
                              href={resource.url}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="group rounded-lg border border-violet-100 bg-violet-50 p-3 transition hover:border-violet-300 hover:bg-violet-100"
                            >
                              <div className="flex items-start justify-between gap-3">
                                <div className="flex gap-3">
                                  <span className="mt-0.5 text-violet-700">{resourceIcon(resource.type)}</span>
                                  <div>
                                    <p className="text-sm font-medium text-gray-900 group-hover:text-violet-800">
                                      {resource.title}
                                    </p>
                                    <p className="mt-1 text-xs text-gray-600">
                                      {resource.type} - {resource.estimated_hours}h - {resource.difficulty}
                                    </p>
                                  </div>
                                </div>
                                <ExternalLink className="h-4 w-4 text-gray-400" />
                              </div>
                            </a>
                          ))}
                        </div>

                        {item.practice_artifact && (
                          <div className="mt-4 rounded-lg border border-emerald-200 bg-emerald-50 p-3">
                            <p className="text-sm font-semibold text-emerald-900">Practice artifact</p>
                            <p className="mt-1 text-sm text-emerald-800">{item.practice_artifact}</p>
                          </div>
                        )}
                      </div>
                    );
                  })
                )}
              </CardContent>
            </Card>
          </div>
        ))}
      </div>
    </div>
  );
}
