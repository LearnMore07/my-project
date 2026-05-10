import { useEffect, useState } from "react";
import { Home } from "./components/Home";
import { Login } from "./components/Login";
import { StudentProfileFrame } from "./components/StudentProfileFrame";
import { ExploreHub } from "./components/HalfScreens/ExploreHub";
import { BehaviorTraining } from "./components/HalfScreens/BehaviorTraining";
import { Counseling } from "./components/HalfScreens/Counseling";
import { ReportParser } from "./components/HalfScreens/ReportParser";
import { ProblemSolvingCard } from "./components/HalfScreens/ProblemSolvingCard";
import { MoodCheckin } from "./components/HalfScreens/MoodCheckin";
import { AudioPlayer } from "./components/HalfScreens/AudioPlayer";
import { GuideReader } from "./components/HalfScreens/GuideReader";
import {
  ScaleAssessment,
  type ScaleAssessmentResult,
} from "./components/HalfScreens/ScaleAssessment";
import { cn } from "./utils";
import {
  createMoodCheckin,
  fetchGuideById,
  fetchGuides,
  fetchProfileOverview,
  streamChat,
  type AgentRole,
  type ChatStreamEvent,
  type Guide,
  type ProfileOverview,
  type ToolResultPayload,
} from "./api";

export type Page = "home" | "profile";
export type HalfScreen =
  | "none"
  | "explore"
  | "training"
  | "counseling"
  | "report"
  | "problem-solving"
  | "mood-checkin"
  | "audio-player"
  | "guide-reader"
  | "scale-assessment";

export interface RetrievedDoc {
  id: string;
  guideId: string;
  title: string;
  page?: number;
  nodeId?: string;
  snippet?: string;
}

export interface ActionCard {
  toolId: string;
  scaleIntent?: string;
  toolVariant?: string;
  sourceMessageId?: string;
  status?: "pending" | "in_progress" | "completed" | "skipped";
  resultSummary?: string;
  title: string;
  description: string;
  primaryLabel: string;
  secondaryLabel: string;
}

export interface Message {
  id: string;
  role: "user" | "agent";
  kind?: "reply" | "node";
  loopIndex?: number;
  replySequence?: number;
  nodeType?: "profile_read" | "kb_retrieve";
  nodeStatus?: "running" | "done";
  content: string;
  statusText?: string;
  type?: "text" | "audio" | "image";
  profileRef?: {
    name: string;
    content: string;
  };
  retrievedDocs?: RetrievedDoc[];
  actionCard?: ActionCard;
  planState?: {
    goal: string;
    status: string;
    currentStepIndex?: number | null;
    steps: Array<{ id: string; text: string; status: string }>;
  };
}

export interface MoodRecord {
  id: string;
  mood: string;
  color: string;
  note: string;
  date: Date;
  aiResponse?: string;
}

export interface TestRecord {
  id: string;
  title: string;
  result: string;
  desc: string;
  date: Date;
  color: string;
}

interface GuideReaderState {
  guide: Guide;
  page?: number;
  nodeId?: string;
}

interface PendingTool {
  toolId: string;
  label: string;
  scaleIntent?: string;
  toolVariant?: string;
  sourceMessageId?: string;
}

const DEMO_USER_ID = "demo-user";

const TOOL_ENTRY: Record<string, { screen: HalfScreen; label: string }> = {
  tool_breathing: { screen: "audio-player", label: "呼吸练习" },
  tool_sleep_micro: { screen: "audio-player", label: "睡眠微流程" },
  tool_behavior_activation: { screen: "training", label: "行为激活" },
  tool_problem_solving: { screen: "problem-solving", label: "问题解决卡" },
  tool_emotion_narrative: { screen: "mood-checkin", label: "情绪叙事" },
  tool_scale_assessment: { screen: "scale-assessment", label: "量表评估" },
};

function inferToolVariant(toolId: string, toolVariant?: string): string | undefined {
  if (toolVariant) {
    return toolVariant;
  }
  if (toolId === "tool_sleep_micro") {
    return "sleep";
  }
  if (toolId === "tool_breathing") {
    return "breathing";
  }
  if (toolId === "tool_problem_solving") {
    return "structured_solver";
  }
  return undefined;
}

function roleGreeting(role: AgentRole): string {
  if (role === "owl") {
    return "你好，我是「猫头鹰」心理助手。无论是情绪起伏还是行为迷思，我们都可以一起拆解，今天想聊什么？";
  }
  return "你好，我是「水豚」陪伴助手。先不用着急变好，我会在这里陪你慢慢说。";
}

function createInitialMessage(role: AgentRole): Message {
  return {
    id: `init-${role}-${Date.now()}`,
    role: "agent",
    content: "你好，我是“水豚”陪伴助手。先不用急着变好，我会在这里陪你慢慢说。",
  };
}

function roleName(role: AgentRole): string {
  return role === "owl" ? "猫头鹰" : "水豚";
}

function progressLabel(role: AgentRole, phase: string): string {
  const prefix = roleName(role);
  if (phase === "retrieving_profile") {
    return `${prefix} 正在读取你的档案`;
  }
  if (phase === "retrieving_docs") {
    return `${prefix} 正在检索资料`;
  }
  if (phase === "composing_reply") {
    return `${prefix} 正在组织回复`;
  }
  return `${prefix} 思考中...`;
}

function parseLoopIndex(data: Record<string, unknown>, fallback = 0): number {
  const raw = data.loop_index;
  if (typeof raw === "number" && Number.isFinite(raw)) {
    return raw;
  }
  if (typeof raw === "string" && /^\d+$/.test(raw.trim())) {
    return Number.parseInt(raw.trim(), 10);
  }
  return fallback;
}

function replyMessageId(roundId: string, loopIndex: number, replySequence = 0): string {
  if (replySequence <= 0) {
    return `${roundId}-reply-${loopIndex}`;
  }
  return `${roundId}-reply-${loopIndex}-${replySequence}`;
}

function nodeMessageId(roundId: string, loopIndex: number, nodeType: "profile_read" | "kb_retrieve"): string {
  return `${roundId}-node-${nodeType}-${loopIndex}`;
}

function upsertMessage(messages: Message[], nextMessage: Message): Message[] {
  const index = messages.findIndex((msg) => msg.id === nextMessage.id);
  if (index < 0) {
    return [...messages, nextMessage];
  }
  const next = [...messages];
  next[index] = { ...next[index], ...nextMessage };
  return next;
}

function parseReplySequence(messageId: string, roundId: string, loopIndex: number): number | null {
  const baseId = replyMessageId(roundId, loopIndex, 0);
  if (messageId === baseId) {
    return 0;
  }
  const prefix = `${baseId}-`;
  if (!messageId.startsWith(prefix)) {
    return null;
  }
  const suffix = messageId.slice(prefix.length).trim();
  if (!/^\d+$/.test(suffix)) {
    return null;
  }
  return Number.parseInt(suffix, 10);
}

function listLoopReplies(messages: Message[], roundId: string, loopIndex: number): Message[] {
  return messages
    .filter((msg) => {
      if (msg.role !== "agent" || msg.kind !== "reply") {
        return false;
      }
      return parseReplySequence(msg.id, roundId, loopIndex) !== null;
    })
    .sort((left, right) => {
      const leftSeq = parseReplySequence(left.id, roundId, loopIndex) ?? 0;
      const rightSeq = parseReplySequence(right.id, roundId, loopIndex) ?? 0;
      return leftSeq - rightSeq;
    });
}

function latestLoopReply(messages: Message[], roundId: string, loopIndex: number): Message | undefined {
  const replies = listLoopReplies(messages, roundId, loopIndex);
  if (!replies.length) {
    return undefined;
  }
  return replies[replies.length - 1];
}

function ensureReplyMessage(messages: Message[], roundId: string, loopIndex: number, role: AgentRole): Message[] {
  if (latestLoopReply(messages, roundId, loopIndex)) {
    return messages;
  }
  const id = replyMessageId(roundId, loopIndex, 0);
  return [
    ...messages,
    {
      kind: "reply",
      id,
      role: "agent",
      loopIndex,
      replySequence: 0,
      content: "",
      statusText: `${roleName(role)} 思考中...`,
    },
  ];
}

function updateReplyMessage(
  messages: Message[],
  roundId: string,
  loopIndex: number,
  updater: (message: Message) => Message,
): Message[] {
  const current = latestLoopReply(messages, roundId, loopIndex);
  if (!current) {
    return messages;
  }
  const id = current.id;
  return messages.map((msg) => (msg.id === id ? updater(msg) : msg));
}

function shouldSplitFinalReply(previous: string, incoming: string): boolean {
  const prev = previous.trim();
  const next = incoming.trim();
  if (!prev || !next) {
    return false;
  }
  if (prev === next) {
    return false;
  }
  if (next.startsWith(prev) && prev.length >= Math.floor(next.length * 0.75)) {
    return false;
  }
  return true;
}

function parseRetrievedDocs(data: Record<string, unknown>): RetrievedDoc[] {
  const docsRaw = Array.isArray(data.docs) ? data.docs : [];
  return docsRaw
    .map((d, idx) => {
      const record = d as Record<string, unknown>;
      const guideId = typeof record.guideId === "string" ? record.guideId : "";
      const title = typeof record.title === "string" ? record.title : "未命名指南";
      const nodeId = typeof record.nodeId === "string" ? record.nodeId : undefined;
      const page = typeof record.page === "number" ? record.page : undefined;
      const snippet = typeof record.snippet === "string" ? record.snippet : undefined;
      return {
        id: `${guideId || "guide"}-${nodeId || idx}`,
        guideId,
        title,
        page,
        nodeId,
        snippet,
      };
    })
    .filter((doc) => Boolean(doc.guideId));
}

function applyRoundEvent(
  messages: Message[],
  roundId: string,
  event: ChatStreamEvent,
  role: AgentRole,
): Message[] {
  const data = (event.data ?? {}) as Record<string, unknown>;
  const loopIndex = parseLoopIndex(data, 0);
  let next = messages;

  if (event.type === "loop_start") {
    return ensureReplyMessage(next, roundId, loopIndex, role);
  }

  if (event.type === "ack") {
    return next;
  }

  if (event.type === "progress") {
    const phase = typeof data.phase === "string" ? data.phase : "thinking";
    const status = typeof data.status === "string" ? data.status : "running";
    next = ensureReplyMessage(next, roundId, loopIndex, role);
    if (status !== "done") {
      next = updateReplyMessage(next, roundId, loopIndex, (message) => ({
        ...message,
        statusText: progressLabel(role, phase),
      }));
    }
    if (phase === "retrieving_profile") {
      next = upsertMessage(next, {
        id: nodeMessageId(roundId, loopIndex, "profile_read"),
        role: "agent",
        kind: "node",
        nodeType: "profile_read",
        nodeStatus: status === "done" ? "done" : "running",
        loopIndex,
        content:
          status === "done" ? `${roleName(role)} 已读取你的档案` : `${roleName(role)} 正在读取你的档案`,
      });
    }
    if (phase === "retrieving_docs") {
      next = upsertMessage(next, {
        id: nodeMessageId(roundId, loopIndex, "kb_retrieve"),
        role: "agent",
        kind: "node",
        nodeType: "kb_retrieve",
        nodeStatus: status === "done" ? "done" : "running",
        loopIndex,
        content:
          status === "done" ? `${roleName(role)} 已检索到相关资料` : `${roleName(role)} 正在检索资料`,
      });
    }
    return next;
  }

  if (event.type === "answer_delta") {
    const text = typeof data.text === "string" ? data.text : "";
    next = ensureReplyMessage(next, roundId, loopIndex, role);
    return updateReplyMessage(next, roundId, loopIndex, (message) => ({
      ...message,
      statusText: undefined,
      content: `${message.content}${text}`,
    }));
  }

  if (event.type === "answer_final") {
    const text = typeof data.text === "string" ? data.text : "";
    next = ensureReplyMessage(next, roundId, loopIndex, role);
    const current = latestLoopReply(next, roundId, loopIndex);
    if (!current) {
      return next;
    }
    const currentText = String(current.content || "");
    const shouldSplit = Boolean(text) && shouldSplitFinalReply(currentText, text);
    if (!shouldSplit) {
      return updateReplyMessage(next, roundId, loopIndex, (message) => ({
        ...message,
        statusText: undefined,
        content: text || message.content,
      }));
    }
    const currentSeq = parseReplySequence(current.id, roundId, loopIndex) ?? 0;
    const nextSeq = currentSeq + 1;
    const nextId = replyMessageId(roundId, loopIndex, nextSeq);
    const movedCard = current.actionCard
      ? {
          ...current.actionCard,
          sourceMessageId: nextId,
        }
      : undefined;
    const cleared = next.map((msg) =>
      msg.id === current.id
        ? {
            ...msg,
            statusText: undefined,
            actionCard: undefined,
            planState: undefined,
          }
        : msg,
    );
    return [
      ...cleared,
      {
        ...current,
        id: nextId,
        content: text,
        statusText: undefined,
        actionCard: movedCard,
        replySequence: nextSeq,
      },
    ];
  }

  if (event.type === "profile_meta" || event.type === "archive_meta") {
    const name = typeof data.name === "string" ? data.name : "心灵档案";
    const content = typeof data.content === "string" ? data.content : "";
    return upsertMessage(next, {
      id: nodeMessageId(roundId, loopIndex, "profile_read"),
      role: "agent",
      kind: "node",
      nodeType: "profile_read",
      nodeStatus: "done",
      loopIndex,
      content: `${roleName(role)} 已读取你的档案`,
      profileRef: { name, content },
    });
  }

  if (event.type === "kb_meta") {
    const docs = parseRetrievedDocs(data);
    return upsertMessage(next, {
      id: nodeMessageId(roundId, loopIndex, "kb_retrieve"),
      role: "agent",
      kind: "node",
      nodeType: "kb_retrieve",
      nodeStatus: "done",
      loopIndex,
      content: `${roleName(role)} 已检索到 ${docs.length} 篇资料`,
      retrievedDocs: docs,
    });
  }

  if (event.type === "action_card_meta") {
    const cardRaw = (data.card as Record<string, unknown>) || {};
    const toolId = typeof data.tool_id === "string" ? data.tool_id : "";
    if (!toolId) {
      return next;
    }
    next = ensureReplyMessage(next, roundId, loopIndex, role);
    const target = latestLoopReply(next, roundId, loopIndex);
    const targetId = target?.id ?? replyMessageId(roundId, loopIndex);
    const card: ActionCard = {
      toolId,
      sourceMessageId: targetId,
      status: "pending",
      scaleIntent: (typeof data.scale_intent === "string" && data.scale_intent) ? data.scale_intent : undefined,
      title: typeof cardRaw.title === "string" ? cardRaw.title : "建议先做一个小动作",
      description: typeof cardRaw.description === "string" ? cardRaw.description : "先做 2 分钟，再回来复盘。",
      primaryLabel: typeof cardRaw.primary_label === "string" ? cardRaw.primary_label : "开始执行",
      secondaryLabel: typeof cardRaw.secondary_label === "string" ? cardRaw.secondary_label : "先不做",
    };
    return next.map((msg) => (msg.id === targetId ? { ...msg, actionCard: card } : msg));
  }

  if (event.type === "plan_meta") {
    const record = data;
    const rawSteps = Array.isArray(record.steps) ? record.steps : [];
    const steps = rawSteps
      .map((item, idx) => {
        const step = item as Record<string, unknown>;
        const text = typeof step.text === "string" ? step.text : "";
        const status = typeof step.status === "string" ? step.status : "pending";
        if (!text) {
          return null;
        }
        return {
          id: typeof step.id === "string" ? step.id : `s${idx + 1}`,
          text,
          status,
        };
      })
      .filter((item): item is { id: string; text: string; status: string } => Boolean(item));
    const goal = typeof record.goal === "string" ? record.goal : "本轮执行计划";
    const status = typeof record.status === "string" ? record.status : "active";
    const currentStepIndex = typeof record.current_step_index === "number" ? record.current_step_index : undefined;
    next = ensureReplyMessage(next, roundId, loopIndex, role);
    return updateReplyMessage(next, roundId, loopIndex, (message) => ({
      ...message,
      planState: {
        goal,
        status,
        currentStepIndex,
        steps,
      },
    }));
  }

  return next;
}

export default function App() {
  const [studentId, setStudentId] = useState(
    () => window.localStorage.getItem("health-student-id") ?? "",
  );
  const [isAuthenticated, setIsAuthenticated] = useState(
    () => ["2301410114", "2308451077"].includes(window.localStorage.getItem("health-student-id") ?? ""),
  );
  const [page, setPage] = useState<Page>("home");
  const [halfScreenStack, setHalfScreenStack] = useState<HalfScreen[]>([]);
  const currentHalfScreen: HalfScreen = halfScreenStack.length > 0 ? halfScreenStack[halfScreenStack.length - 1] : "none";
  const [guides, setGuides] = useState<Guide[]>([]);
  const [guideReaderState, setGuideReaderState] = useState<GuideReaderState | null>(null);
  const [selectedRole, setSelectedRole] = useState<AgentRole>("capybara");
  const [messages, setMessages] = useState<Message[]>([createInitialMessage("capybara")]);
  const [sessionId, setSessionId] = useState(() => `session-${Date.now()}`);
  const [hasUserSentMessage, setHasUserSentMessage] = useState(false);
  const [pendingTool, setPendingTool] = useState<PendingTool | null>(null);
  const [profileOverview, setProfileOverview] = useState<ProfileOverview | null>(null);
  const [profileLoading, setProfileLoading] = useState(false);
  const [moodRecords, setMoodRecords] = useState<MoodRecord[]>([
    {
      id: "old1",
      mood: "leaf",
      color: "#6EE7B7",
      note: "今天看了一下午的书，感觉很平静。",
      date: new Date(Date.now() - 86400000),
      aiResponse: "能在喧嚣中找到属于自己的宁静角落，你做得很棒。",
    },
    {
      id: "old2",
      mood: "knot",
      color: "#A78BFA",
      note: "明天要答辩了，心里好慌，感觉什么都没准备好。",
      date: new Date(Date.now() - 172800000),
      aiResponse: "焦虑是因为你在乎。深呼吸，你已经走到了这里，相信你积累的力量。",
    },
  ]);

  const [testRecords] = useState<TestRecord[]>([
    {
      id: "test1",
      title: "泛心理快筛量表",
      result: "轻度疲惫",
      desc: "建议保证睡眠，适度放松",
      date: new Date(Date.now() - 86400000 * 2),
      color: "#6EE7B7"
    },
    {
      id: "test2",
      title: "学习专注微实验",
      result: "专注力待提升",
      desc: "建议使用番茄工作法",
      date: new Date(Date.now() - 86400000 * 5),
      color: "#93C5FD"
    }
  ]);

  useEffect(() => {
    let cancelled = false;
    async function loadGuides() {
      try {
        const result = await fetchGuides();
        if (!cancelled) {
          setGuides(result);
        }
      } catch {
        if (!cancelled) {
          setGuides([]);
        }
      }
    }
    loadGuides();
    return () => {
      cancelled = true;
    };
  }, []);

  const refreshProfileOverview = async () => {
    setProfileLoading(true);
    try {
      const profile = await fetchProfileOverview(studentId || DEMO_USER_ID);
      setProfileOverview(profile);
      if (Array.isArray(profile.mood_records) && profile.mood_records.length > 0) {
        const normalized: MoodRecord[] = profile.mood_records.map((item, idx) => ({
          id: String(item.id ?? `mood-${idx}`),
          mood: String(item.mood ?? "leaf"),
          color: String(item.color ?? "#A7F3D0"),
          note: String(item.note ?? ""),
          date: item.date ? new Date(item.date) : new Date(),
          aiResponse: item.aiResponse ? String(item.aiResponse) : undefined,
        }));
        setMoodRecords(normalized);
      }
    } catch {
      setProfileOverview(null);
    } finally {
      setProfileLoading(false);
    }
  };

  useEffect(() => {
    if (isAuthenticated) {
      void refreshProfileOverview();
    }
  }, [isAuthenticated, studentId]);

  const resetConversation = (role: AgentRole) => {
    setSelectedRole(role);
    setSessionId(`session-${Date.now()}`);
    setMessages([createInitialMessage(role)]);
    setHasUserSentMessage(false);
    setPendingTool(null);
  };

  const handleSelectRole = (role: AgentRole) => {
    if (role === selectedRole) {
      return;
    }
    resetConversation(role);
  };

  const openGuideReader = async (guide: Guide, pageNumber?: number, nodeId?: string) => {
    setGuideReaderState({
      guide,
      page: pageNumber,
      nodeId,
    });
    pushHalfScreen("guide-reader");
  };

  const handleOpenGuideFromCitation = async (doc: RetrievedDoc) => {
    try {
      const existed = guides.find((item) => item.id === doc.guideId);
      const targetGuide = existed ?? (await fetchGuideById(doc.guideId));
      if (!existed) {
        setGuides((prev) => [targetGuide, ...prev.filter((item) => item.id !== targetGuide.id)]);
      }
      await openGuideReader(targetGuide, doc.page, doc.nodeId);
    } catch {
      pushHalfScreen("explore");
    }
  };

  const handleSendMessage = async (
    content: string,
    options?: {
      toolResult?: ToolResultPayload;
    },
  ) => {
    const userMessage: Message = {
      id: `user-${Date.now()}`,
      role: "user",
      content,
    };
    const roundId = `agent-${Date.now()}-${Math.floor(Math.random() * 1000)}`;

    setHasUserSentMessage(true);
    setMessages((prev) => [...prev, userMessage]);

    try {
      await streamChat(
        sessionId,
        content,
        (event) => {
          setMessages((prev) => applyRoundEvent(prev, roundId, event, selectedRole));
        },
        {
          userId: studentId || DEMO_USER_ID,
          selectedRole,
          toolResult: options?.toolResult,
        },
      );
      if (options?.toolResult) {
        void refreshProfileOverview();
      }
    } catch (error) {
      console.error("Chat stream failed", error);
      setMessages((prev) => {
        const replyId = replyMessageId(roundId, 0);
        const withReply = ensureReplyMessage(prev, roundId, 0, selectedRole);
        return withReply.map((msg) =>
          msg.id === replyId
            ? {
                ...msg,
                statusText: undefined,
                content: "我暂时有点忙，稍后再试一次，我会继续陪着你。",
              }
            : msg,
        );
      });
    }
  };

  const completeToolAndContinue = (
    summary: string,
    extra?: Record<string, unknown>,
    override?: Partial<ToolResultPayload>,
  ) => {
    if (!pendingTool) {
      return;
    }
    if (pendingTool.sourceMessageId) {
      setMessages((prev) =>
        prev.map((msg) => {
          if (msg.id !== pendingTool.sourceMessageId || !msg.actionCard) {
            return msg;
          }
          return {
            ...msg,
            actionCard: {
              ...msg.actionCard,
              status: "completed",
              resultSummary: summary,
            },
          };
        }),
      );
    }
    const resolvedVariant = inferToolVariant(pendingTool.toolId, pendingTool.toolVariant);
    const mergedExtra = {
      ...(resolvedVariant ? { tool_variant: resolvedVariant } : {}),
      ...(extra ?? {}),
      ...(override?.extra ?? {}),
    };
    const payload: ToolResultPayload = {
      tool_id: override?.tool_id ?? pendingTool.toolId,
      status: override?.status ?? "completed",
      summary,
      score_delta: override?.score_delta,
      scale_type: override?.scale_type,
      score: override?.score,
      level: override?.level,
      category: override?.category,
      recommendation: override?.recommendation,
      extra: Object.keys(mergedExtra).length > 0 ? mergedExtra : undefined,
    };
    const text = `我已完成${pendingTool.label}。${summary}`.trim();
    setPendingTool(null);
    closeAllHalfScreens();
    void handleSendMessage(text, { toolResult: payload });
  };

  const handleActionCardStart = (card: ActionCard) => {
    if (card.sourceMessageId) {
      setMessages((prev) =>
        prev.map((msg) => {
          if (msg.id !== card.sourceMessageId || !msg.actionCard) {
            return msg;
          }
          return {
            ...msg,
            actionCard: {
              ...msg.actionCard,
              status: "in_progress",
            },
          };
        }),
      );
    }
    if (card.scaleIntent) {
      setPendingTool({
        toolId: "tool_scale_assessment",
        label: "量表评估",
        scaleIntent: card.scaleIntent,
        sourceMessageId: card.sourceMessageId,
      });
      pushHalfScreen("scale-assessment");
      return;
    }

    const entry = TOOL_ENTRY[card.toolId];
    if (!entry) {
      return;
    }
    const resolvedVariant = inferToolVariant(card.toolId, card.toolVariant);
    setPendingTool({
      toolId: card.toolId,
      label: entry.label,
      scaleIntent: card.scaleIntent,
      toolVariant: resolvedVariant,
      sourceMessageId: card.sourceMessageId,
    });
    pushHalfScreen(entry.screen);
  };

  const handleSkipActionCard = (card: ActionCard) => {
    if (card.sourceMessageId) {
      setMessages((prev) =>
        prev.map((msg) => {
          if (msg.id !== card.sourceMessageId || !msg.actionCard) {
            return msg;
          }
          return {
            ...msg,
            actionCard: {
              ...msg.actionCard,
              status: "skipped",
              resultSummary: "已跳过",
            },
          };
        }),
      );
    }
    const toolId = card.toolId;
    const entry = TOOL_ENTRY[toolId];
    const label = entry?.label ?? card.title;
    void handleSendMessage(`我先跳过了${label}。`, {
      toolResult: {
        tool_id: toolId,
        status: "skipped",
        summary: `用户跳过了 ${label}`,
      },
    });
  };

  const handleScaleComplete = (result: ScaleAssessmentResult) => {
    const summary = `${result.scaleName} 得分 ${result.score} 分，分层：${result.level}`;
    completeToolAndContinue(
      summary,
      {
        category: result.categoryLabel,
        recommendation: result.recommendation,
      },
      {
        tool_id: "tool_scale_assessment",
        scale_type: result.scaleType,
        score: result.score,
        level: result.level,
        category: result.categoryLabel,
        recommendation: result.recommendation,
      },
    );
  };

  const handleMoodSubmit = (record: Omit<MoodRecord, "id" | "date">) => {
    const persisted: MoodRecord = {
      ...record,
      id: Date.now().toString(),
      date: new Date(),
    };
    setMoodRecords((prev) => [persisted, ...prev]);
    void createMoodCheckin(studentId || DEMO_USER_ID, {
      mood: record.mood,
      color: record.color,
      note: record.note,
      ai_response: record.aiResponse,
    }).then(() => {
      void refreshProfileOverview();
    });

    if (pendingTool?.toolId === "tool_emotion_narrative") {
      const noteText = (record.note || "").trim();
      const noteSnippet = noteText
        ? `我写下：${noteText.slice(0, 120)}${noteText.length > 120 ? "…" : ""}`
        : "我没有填写具体感受。";
      const summary = `情绪徽章：${record.mood}。${noteSnippet}`;
      completeToolAndContinue(summary, {
        mood: record.mood,
        color: record.color,
        note: record.note,
        ai_response: record.aiResponse,
      });
      return;
    }

    closeAllHalfScreens();
  };

  const pushHalfScreen = (screen: HalfScreen) => {
    if (screen === "none") return;
    setHalfScreenStack((prev) => [...prev, screen]);
  };

  const popHalfScreen = () => {
    setHalfScreenStack((prev) => {
      if (prev.length <= 1) {
        // Closing the last screen — also clear pendingTool if appropriate
        const closing = prev[0];
        if (pendingTool && closing !== "mood-checkin" && closing !== "training") {
          setPendingTool(null);
        }
        return [];
      }
      return prev.slice(0, -1);
    });
  };

  const closeAllHalfScreens = () => {
    setHalfScreenStack([]);
  };

  const handleLogout = () => {
    window.localStorage.removeItem("health-student-id");
    setStudentId("");
    setIsAuthenticated(false);
    setPage("home");
    setHalfScreenStack([]);
    setGuideReaderState(null);
    resetConversation("capybara");
  };

  if (!isAuthenticated) {
    return (
      <Login
        onLogin={(studentId) => {
          window.localStorage.setItem("health-student-id", studentId);
          setStudentId(studentId);
          setIsAuthenticated(true);
        }}
      />
    );
  }

  return (
    <div
      className={cn(
        "fixed inset-0 overflow-hidden font-sans text-slate-800 transition-colors duration-700 ease-in-out",
        "bg-gradient-to-b from-[#FFF8EE] to-[#FFE8D6]"
      )}
    >
      <div
        className={cn(
          "absolute inset-0 transition-transform duration-500 ease-in-out",
          page === "home" ? "translate-x-0" : "-translate-x-full",
        )}
      >
        <Home
          selectedRole={selectedRole}
          roleLocked={hasUserSentMessage}
          onSelectRole={handleSelectRole}
          openProfile={() => setPage("profile")}
          openHalfScreen={pushHalfScreen}
          messages={messages}
          onSendMessage={handleSendMessage}
          moodRecords={moodRecords}
          testRecords={testRecords}
          onOpenGuide={handleOpenGuideFromCitation}
          onStartActionCard={handleActionCardStart}
          onSkipActionCard={handleSkipActionCard}
          onLogout={handleLogout}
        />
      </div>

      <div
        className={cn(
          "absolute inset-0 bg-slate-50 text-slate-900 transition-transform duration-500 ease-in-out",
          page === "profile" ? "translate-x-0" : "translate-x-full",
        )}
      >
          <StudentProfileFrame
            closeProfile={() => setPage("home")}
            studentId={studentId}
          />
      </div>

      <div
        className={cn(
          "pointer-events-none absolute inset-0 z-40 bg-black/20 backdrop-blur-sm transition-opacity duration-300",
          currentHalfScreen !== "none" ? "pointer-events-auto opacity-100" : "opacity-0",
        )}
        onClick={closeAllHalfScreens}
      />

      <div
        className={cn(
          "absolute bottom-0 left-0 right-0 z-50 flex h-[75%] flex-col overflow-hidden rounded-t-3xl border-t border-white/50 bg-white/90 text-slate-900 shadow-2xl backdrop-blur-xl transition-all duration-500 ease-out",
          currentHalfScreen !== "none"
            ? "translate-y-0 opacity-100"
            : "pointer-events-none translate-y-full opacity-0",
        )}
      >
        <div className="flex w-full justify-center pb-2 pt-3" onClick={popHalfScreen}>
          <div className="h-1.5 w-12 rounded-full bg-slate-300/50" />
        </div>

        <div className="flex-1 overflow-y-auto">
          {currentHalfScreen === "explore" && (
            <ExploreHub
              onClose={popHalfScreen}
              onStartActionCard={handleActionCardStart}
              userId={studentId || DEMO_USER_ID}
              onBooked={() => {
                void refreshProfileOverview();
              }}
              guides={guides}
              onOpenGuide={(guide) => openGuideReader(guide)}
            />
          )}
          {currentHalfScreen === "training" && (
            <BehaviorTraining
              onClose={popHalfScreen}
              onComplete={(summary) => completeToolAndContinue(summary)}
            />
          )}
          {currentHalfScreen === "counseling" && (
            <Counseling
              onClose={popHalfScreen}
              userId={studentId || DEMO_USER_ID}
              onBooked={() => {
                void refreshProfileOverview();
              }}
            />
          )}
          {currentHalfScreen === "report" && (
            <ReportParser
              onClose={popHalfScreen}
              userId={studentId || DEMO_USER_ID}
              onComplete={undefined}
            />
          )}
          {currentHalfScreen === "problem-solving" && (
            <ProblemSolvingCard
              onClose={popHalfScreen}
              onComplete={(summary, extra) => completeToolAndContinue(summary, extra)}
            />
          )}
          {currentHalfScreen === "mood-checkin" && (
            <MoodCheckin onClose={popHalfScreen} onSubmit={handleMoodSubmit} />
          )}
          {currentHalfScreen === "audio-player" && (
            <AudioPlayer
              mode={inferToolVariant(pendingTool?.toolId ?? "", pendingTool?.toolVariant) === "sleep" ? "sleep" : "breathing"}
              onClose={popHalfScreen}
              onComplete={
                pendingTool?.toolId === "tool_breathing" || pendingTool?.toolId === "tool_sleep_micro"
                  ? (summary, extra) => completeToolAndContinue(summary, extra)
                  : undefined
              }
            />
          )}
          {currentHalfScreen === "guide-reader" && guideReaderState && (
            <GuideReader
              guide={guideReaderState.guide}
              initialPage={guideReaderState.page}
              nodeId={guideReaderState.nodeId}
              onClose={popHalfScreen}
            />
          )}
          {currentHalfScreen === "scale-assessment" && (
            <ScaleAssessment
              onClose={popHalfScreen}
              initialScaleIntent={pendingTool?.scaleIntent}
              onComplete={handleScaleComplete}
            />
          )}
        </div>
      </div>
    </div>
  );
}
