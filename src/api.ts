export interface Guide {
  id: string;
  title: string;
  category?: string | null;
  file_url: string;
  published: boolean;
  index_status: "pending" | "processing" | "ready" | "failed";
  pageindex_doc_id?: string | null;
}

export interface GuideNode {
  guide_id: string;
  node_id: string;
  page?: number | null;
  content: string;
}

export interface ChatStreamEvent {
  type: string;
  data: Record<string, unknown>;
}

export type AgentRole = "owl" | "capybara";

export interface ToolResultPayload {
  tool_id: string;
  status?: string;
  summary?: string;
  score_delta?: number;
  scale_type?: string;
  score?: number;
  level?: string;
  category?: string;
  recommendation?: string;
  extra?: Record<string, unknown>;
}

export interface MoodCheckinPayload {
  mood: string;
  color: string;
  note: string;
  ai_response?: string;
}

export interface CounselingBookingPayload {
  user_id: string;
  counselor_name: string;
  slot: string;
  note?: string;
}

export interface ProfileFact {
  id?: string;
  type?: string;
  summary?: string;
  happened_at?: string;
  payload?: Record<string, unknown>;
}

export interface ProfileOverview {
  user_id: string;
  display_name: string;
  highlights: string[];
  mood_records: Array<{
    id?: string;
    mood?: string;
    color?: string;
    note?: string;
    aiResponse?: string;
    date?: string;
  }>;
  scale_results: Array<{
    id?: string;
    scale_type?: string;
    score?: number;
    level?: string;
    category?: string;
    recommendation?: string;
    summary?: string;
    happened_at?: string;
  }>;
  recent_facts: ProfileFact[];
  bookings: Array<Record<string, unknown>>;
  personality_tags?: Array<{
    scale_type: string;
    level: string;
    category: string;
  }>;
  radar_dimensions?: Array<{
    name: string;
    value: number;
  }>;
  training_progress?: Array<{
    tool_id: string;
    label: string;
    count: number;
  }>;
}

const API_BASE =
  (import.meta as any).env?.VITE_API_BASE ??
  `${window.location.protocol}//${window.location.hostname}:8787`;

export async function fetchGuides(): Promise<Guide[]> {
  const response = await fetch(`${API_BASE}/api/guides`);
  if (!response.ok) {
    throw new Error(`Failed to fetch guides: ${response.status}`);
  }
  const payload = await response.json();
  return payload.guides ?? [];
}

export async function fetchGuideById(guideId: string): Promise<Guide> {
  const response = await fetch(`${API_BASE}/api/guides/${guideId}`);
  if (!response.ok) {
    throw new Error(`Failed to fetch guide ${guideId}`);
  }
  const payload = await response.json();
  return payload.guide;
}

export async function fetchGuideNode(
  guideId: string,
  nodeId: string,
): Promise<GuideNode> {
  const response = await fetch(`${API_BASE}/api/guides/${guideId}/node/${nodeId}`);
  if (!response.ok) {
    throw new Error(`Failed to fetch node ${nodeId}`);
  }
  const payload = await response.json();
  return payload.node;
}

function parseSseChunk(
  raw: string,
  onEvent: (event: ChatStreamEvent) => void,
): void {
  const parts = raw.split("\n\n");
  for (const part of parts) {
    const lines = part.trim().split("\n");
    if (!lines.length) continue;
    let eventName = "message";
    let dataRaw = "{}";
    for (const line of lines) {
      if (line.startsWith("event:")) {
        eventName = line.slice(6).trim();
      }
      if (line.startsWith("data:")) {
        dataRaw = line.slice(5).trim();
      }
    }
    try {
      onEvent({ type: eventName, data: JSON.parse(dataRaw) });
    } catch {
      onEvent({ type: eventName, data: {} });
    }
  }
}

export async function streamChat(
  sessionId: string,
  message: string,
  onEvent: (event: ChatStreamEvent) => void,
  options?: {
    userId?: string;
    selectedRole?: AgentRole;
    toolResult?: ToolResultPayload;
  },
): Promise<void> {
  const response = await fetch(`${API_BASE}/api/chat/stream`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "text/event-stream",
    },
    body: JSON.stringify({
      session_id: sessionId,
      message,
      user_id: options?.userId ?? "demo-user",
      selected_role: options?.selectedRole ?? "capybara",
      tool_result: options?.toolResult ?? null,
    }),
  });

  if (!response.ok || !response.body) {
    throw new Error(`Chat stream failed: ${response.status}`);
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder("utf-8");
  let buffer = "";

  while (true) {
    const { value, done } = await reader.read();
    if (done) {
      if (buffer.trim()) {
        parseSseChunk(buffer, onEvent);
      }
      break;
    }
    buffer += decoder.decode(value, { stream: true });
    const chunks = buffer.split("\n\n");
    buffer = chunks.pop() ?? "";
    for (const chunk of chunks) {
      parseSseChunk(chunk + "\n\n", onEvent);
    }
  }
}

export async function fetchProfileOverview(userId: string): Promise<ProfileOverview> {
  const response = await fetch(`${API_BASE}/api/profile/${encodeURIComponent(userId)}/overview`);
  if (!response.ok) {
    throw new Error(`Failed to fetch profile overview: ${response.status}`);
  }
  return (await response.json()) as ProfileOverview;
}

export async function createMoodCheckin(
  userId: string,
  payload: MoodCheckinPayload,
): Promise<Record<string, unknown>> {
  const response = await fetch(`${API_BASE}/api/profile/${encodeURIComponent(userId)}/mood-checkins`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!response.ok) {
    throw new Error(`Failed to create mood checkin: ${response.status}`);
  }
  return (await response.json()) as Record<string, unknown>;
}

export async function fetchCounselingBookings(userId: string): Promise<Array<Record<string, unknown>>> {
  const response = await fetch(
    `${API_BASE}/api/counseling/bookings?user_id=${encodeURIComponent(userId)}`,
  );
  if (!response.ok) {
    throw new Error(`Failed to fetch counseling bookings: ${response.status}`);
  }
  const payload = (await response.json()) as { items?: Array<Record<string, unknown>> };
  return payload.items ?? [];
}

export async function createCounselingBooking(
  payload: CounselingBookingPayload,
): Promise<Record<string, unknown>> {
  const response = await fetch(`${API_BASE}/api/counseling/bookings`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!response.ok) {
    throw new Error(`Failed to create counseling booking: ${response.status}`);
  }
  return (await response.json()) as Record<string, unknown>;
}

export async function uploadReport(
  userId: string,
  title: string,
  file: File,
): Promise<Record<string, unknown>> {
  const formData = new FormData();
  formData.append("user_id", userId);
  formData.append("title", title);
  formData.append("file", file);
  const response = await fetch(`${API_BASE}/api/reports/upload`, {
    method: "POST",
    body: formData,
  });
  if (!response.ok) {
    throw new Error(`Failed to upload report: ${response.status}`);
  }
  return (await response.json()) as Record<string, unknown>;
}
