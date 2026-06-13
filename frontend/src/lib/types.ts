// frontend/src/lib/types.ts
// API response shapes — all dates are ISO strings, all IDs are UUIDs as strings.

export type ApiUser = {
  id: string;
  name: string;
  email: string;
  image: string | null;
  roleTitle: string;
  managerId: string | null;
  isAdmin: boolean;
  active: boolean;
  allocationPct: number;
  projectId: string | null;
  projectName: string | null;
  managerName: string | null;
  // Only on GET /api/users/{id}:
  canManage?: boolean;
};

export type ApiProject = {
  id: string;
  name: string;
  description: string | null;
  status: string;
};

export type ApiStandup = {
  id: string;
  userId: string;
  userName: string;
  date: string; // YYYY-MM-DD
  kind: string; // morning | evening
  yesterday: string | null;
  today: string | null;
  blockers: string | null;
  source: string;
};

export type ApiTask = {
  id: string;
  userId: string;
  userName: string;
  projectId: string | null;
  month: string;
  title: string;
  status: string;
  startDate: string | null;
  endDate: string | null;
  percentComplete: number;
  weeklyUpdate: string | null;
  blockers: string | null;
  managerComments: string | null;
  estimateHours: number | null;
  actualHours: number | null;
  hoursVariance: number | null;
};

export type ApiReview = {
  id: string;
  userId: string;
  userName: string;
  userRole: string;
  month: string;
  project: string | null;
  coreTasks: string | null;
  allocationPct: number;
  status: string;
  tasksPlanned: number;
  tasksCompleted: number;
  perfScore: number | null;
  remarks: string | null;
};

export type ApiProposal = {
  id: string;
  transcriptId: string;
  userId: string | null;
  userName: string | null;
  kind: string; // standup | task_update | new_task | new_project
  payload: {
    memberName?: string;
    yesterday?: string;
    today?: string;
    blockers?: string;
    taskTitle?: string;
    matchedTaskId?: string;
    newStatus?: string;
    percentComplete?: number;
    update?: string;
    note?: string;
    // new_project
    name?: string;
    description?: string;
    sourceMeetingSubject?: string;
  };
  status: string;
  meetingDate: string;
  meetingKind: string;
  subject: string;
};

export type ApiTranscript = {
  id: string;
  subject: string;
  date: string;
  kind: string;
  source: string;
  summary: string | null;
  proposalCount: number;
};

export type ApiAuditEntry = {
  id: string;
  actorName: string | null;
  viaAi: boolean;
  action: string;
  entity: string;
  entityId: string | null;
  detail: Record<string, unknown> | null;
  createdAt: string; // ISO datetime string
};

export type ApiDashboard = {
  stats: {
    activeMembers: number;
    avgScore: number | null;
    planned: number;
    completed: number;
    completionRate: number | null;
  };
  reviews: Array<{
    userId: string;
    userName: string;
    status: string;
    tasksPlanned: number;
    tasksCompleted: number;
    remarks: string | null;
  }>;
  trend: Array<{ month: string; avg: number | null }>;
  blockers: Array<{
    taskId: string;
    userName: string;
    title: string;
    blockers: string | null;
    status: string;
  }>;
  standupsToday: {
    date: string;
    members: Array<{
      id: string;
      name: string;
      roleTitle: string;
      morning: boolean;
      evening: boolean;
    }>;
  };
  recentAudit: Array<{
    id: string;
    actorName: string | null;
    action: string;
    viaAi: boolean;
    createdAt: string;
  }>;
};

export type ApiIntegration = {
  provider: string; status: string; expiresAt: string | null; connectedAt: string;
};

export type ApiMeeting = {
  id: string; subject: string | null; ownerName: string; startsAt: string | null;
  classification: string | null; hasTranscript: boolean; transcriptId: string | null;
  source: string; status: string;
};
export type ApiNote = {
  id: string; subjectId: string; authorId: string; authorName: string;
  body: string; noteDate: string; sharedWithManager: boolean; createdVia: string;
};

export type ApiValue = { id:string; key:string; label:string; icon:string; colorClass:string; tier:string; active:boolean; sortOrder:number };
export type ApiAward = { id:string; fromUserId:string; fromUserName:string; toUserId:string; toUserName:string; valueId:string; valueKey:string; valueLabel:string; valueIcon:string; valueColorClass:string; note:string|null; evidence:{sourceType?:string;sourceId?:string;quote?:string}|null; status:string; visibility:string; source:string; createdAt:string; issuedAt:string|null };
export type ApiFeedback = { id:string; toUserId:string; toUserName:string; projectId:string|null; type:string; ratings:Record<string,number>|null; body:string|null; anonymous:boolean; createdAt:string; fromUserId:string|null; fromUserName:string };
export type ApiFeedbackRequest = { id:string; cycleLabel:string; requesterId:string; requesterName:string; targetId:string; targetName:string; kind:string; dueDate:string|null; status:string; createdAt:string };
export type ApiLeaderboardRow = { userId:string; userName:string; count:number; byValue:Record<string,number> };

export type ApiBrief = { id:string; recipientId:string; briefDate:string; kind:string; contentMd:string; sourceRefs:{entity:string;entityId:string;label:string}[]|null; generatedAt:string };
export type ApiRollup = { id:string; managerId:string; rollDate:string; kind:string; summaryMd:string; sourceStandupIds:string[]|null; status:string; approvedAt:string|null; createdAt:string };
export type ApiUtilization = { userId:string; month:string; derivedPct:number|null; manual:boolean; manualPct:number; byProject:{projectName:string;effortPct:number;rationale:string|null}[]; };
export type ApiCalendarDay = { date:string; meetings:ApiMeeting[] };

export type ApiGoal = { id:string; ownerId:string; ownerName:string; title:string; description:string|null; targetDate:string|null; status:string; latestProgress:number|null; checkins:ApiCheckin[] };
export type ApiCheckin = { id:string; goalId:string; byUserId:string|null; progressPct:number; note:string|null; createdAt:string };
export type ApiAgentKey = { id:string; label:string|null; active:boolean; createdAt:string; lastUsedAt:string|null };
export type ApiMoodPoint = { date:string; avgMood:number; count:number };

export type ApiReviewDraft = { remarks:string; suggestedScore:number|null; rationale:string; evidence:{entity:string;entityId:string;label:string}[] };
export type ApiNotifyStatus = { email:boolean; teams:boolean; slack:boolean };

// Status constants (mirrored from the backend models)
export const MONTHLY_STATUSES = ["On Track", "Delayed", "At Risk", "Completed", "Not Started"] as const;
export const TASK_STATUSES = ["Not Started", "In Progress", "Blocked", "Done"] as const;
