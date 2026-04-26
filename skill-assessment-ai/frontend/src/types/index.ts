// API Types matching backend Pydantic models

export interface Skill {
  skill_name: string;
  importance: 'critical' | 'important' | 'preferred';
  target_proficiency?: string;
  context?: string;
}

export interface JobDescription {
  id?: string;
  title: string;
  company?: string;
  raw_text: string;
  required_skills: Skill[];
  nice_to_have_skills: Skill[];
  metadata?: Record<string, unknown>;
}

export interface Resume {
  id?: string;
  raw_text: string;
  candidate_name: string;
  experiences?: Array<{
    title: string;
    company: string;
    duration_months?: number | null;
    description: string;
    skills_mentioned: string[];
  }>;
  claimed_skills: string[];
  inferred_skills: string[];
  metadata?: Record<string, unknown>;
}

export interface ConversationTurn {
  turn_id: number;
  skill_name: string;
  question: string;
  answer: string;
  question_difficulty?: string;
  timestamp?: string | null;
}

export interface SkillAssessment {
  skill_name: string;
  assessed_band: 'novice' | 'advanced_beginner' | 'competent' | 'proficient' | 'expert';
  confidence: number;
  evidence_quotes: string[];
  behavioral_markers: string[];
  rubric_rule_matched?: string;
  turns_analyzed?: number[];
  reasoning?: string;
}

export interface SkillGap {
  skill_name: string;
  required_band: string;
  current_band: string;
  gap_size: number;
  importance: 'critical' | 'important' | 'preferred';
  is_adjacent: boolean;
}

export interface Assessment {
  id: string;
  session_id: string;
  jd_id: string;
  resume_id: string;
  overall_match_score: number;
  skill_assessments: SkillAssessment[];
  gaps: SkillGap[];
  created_at?: string;
  completed_at?: string;
  metadata?: Record<string, unknown>;
}

export interface Resource {
  title: string;
  url: string;
  type: 'documentation' | 'tutorial' | 'course' | 'project' | 'book' | 'video';
  estimated_hours: number;
  difficulty: string;
  provenance: string;
}

export interface LearningPlanItem {
  skill_name: string;
  current_band: string;
  target_band: string;
  total_estimated_hours: number;
  resources: Resource[];
  why_adjacent?: string;
  practice_artifact?: string;
  week_number?: number;
}

export interface LearningPlan {
  id: string;
  assessment_id: string;
  total_weeks: number;
  weekly_hour_budget: number;
  items: LearningPlanItem[];
  metadata?: Record<string, unknown>;
}

export interface ResumeOptimizeRequest {
  resume_text: string;
  jd_text: string;
}

export interface ResumeRewrite {
  before: string;
  after: string;
}

export interface ResumeOptimizeResponse {
  missing_keywords: string[];
  ats_score: number;
  bullet_rewrites: ResumeRewrite[];
  sections_present: string[];
  keyword_coverage: number;
}

export interface AssessmentHistoryItem {
  id: string;
  session_id: string;
  jd_id: string;
  resume_id: string;
  overall_match_score: number;
  created_at: string;
  skill_assessments: SkillAssessment[];
  gaps: SkillGap[];
}

// API Request/Response types

export interface StartAssessmentRequest {
  jd_text: string;
  resume_text: string;
}

export interface StartAssessmentResponse {
  session_id: string;
  jd: JobDescription;
  resume: Resume;
  first_question: string;
  first_skill: string;
}

export interface SubmitAnswerRequest {
  session_id: string;
  turn_id: number;
  answer: string;
}

export interface SubmitAnswerResponse {
  turn_id: number;
  skill_name: string;
  question: string;
  is_complete: boolean;
  difficulty?: string;
  rationale?: string;
  skill_progress?: {
    current_skill: number;
    total_skills: number;
    turn_in_skill: number;
  };
  feedback?: string;
  is_followup?: boolean;
}

export interface GetAssessmentResponse {
  assessment: Assessment;
  learning_plan?: LearningPlan | null;
}

export interface GenerateLearningPlanRequest {
  hours_per_week: number;
  max_weeks?: number;
}

export type GenerateLearningPlanResponse = LearningPlan;
