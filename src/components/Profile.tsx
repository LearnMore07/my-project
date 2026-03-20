import {
  X,
  Brain,
  Target,
  HeartPulse,
  CalendarClock,
  Sparkles,
  TrendingUp,
  Clock,
  Share2,
  Wind,
  Moon,
  Puzzle,
  ClipboardCheck,
} from "lucide-react";
import { MoodRecord } from "../App";
import type { ProfileOverview } from "../api";

interface ProfileProps {
  closeProfile: () => void;
  moodRecords: MoodRecord[];
  profileOverview: ProfileOverview | null;
  loading?: boolean;
}

const MOOD_LABELS: Record<string, { emoji: string; title: string }> = {
  joy: { emoji: "😊", title: "喜悦" },
  blue: { emoji: "😔", title: "忧郁" },
  fire: { emoji: "😠", title: "愤怒" },
  knot: { emoji: "🤯", title: "焦虑" },
  leaf: { emoji: "😐", title: "平静" },
};

function normalizeMoodRecords(
  fallback: MoodRecord[],
  overview: ProfileOverview | null,
): MoodRecord[] {
  if (!overview || !Array.isArray(overview.mood_records) || overview.mood_records.length === 0) {
    return fallback;
  }
  return overview.mood_records.map((record, idx) => ({
    id: String(record.id ?? `mood-${idx}`),
    mood: String(record.mood ?? "leaf"),
    color: String(record.color ?? "#A7F3D0"),
    note: String(record.note ?? ""),
    date: record.date ? new Date(record.date) : new Date(),
    aiResponse: record.aiResponse ? String(record.aiResponse) : undefined,
  }));
}

function formatFriendlyDate(dateStr: string): string {
  try {
    const date = new Date(dateStr);
    const now = new Date();
    const diffMs = now.getTime() - date.getTime();
    const diffDays = Math.floor(diffMs / (1000 * 60 * 60 * 24));
    if (diffDays === 0) return "今天";
    if (diffDays === 1) return "昨天";
    if (diffDays === 2) return "前天";
    if (diffDays < 7) return `${diffDays}天前`;
    return date.toLocaleDateString("zh-CN", { month: "numeric", day: "numeric" }) + "日";
  } catch {
    return dateStr;
  }
}

function getFactIcon(type?: string) {
  switch (type) {
    case "tool_result":
      return <Target className="w-3.5 h-3.5 text-slate-400" />;
    case "mood_checkin":
      return <HeartPulse className="w-3.5 h-3.5 text-slate-400" />;
    case "scale_result":
      return <Brain className="w-3.5 h-3.5 text-slate-400" />;
    default:
      return <Clock className="w-3.5 h-3.5 text-slate-400" />;
  }
}

const TAG_COLORS = [
  { bg: "#F8FAFC", color: "#475569" },
  { bg: "#F1F5F9", color: "#475569" },
  { bg: "#F8FAFC", color: "#475569" },
  { bg: "#F1F5F9", color: "#475569" },
  { bg: "#F8FAFC", color: "#475569" },
  { bg: "#F1F5F9", color: "#475569" },
];

const TOOL_ICONS: Record<string, React.ReactNode> = {
  tool_breathing: <Wind className="w-4 h-4 text-slate-400" />,
  tool_sleep_micro: <Moon className="w-4 h-4 text-slate-400" />,
  tool_behavior_training: <Target className="w-4 h-4 text-slate-400" />,
  tool_problem_solving: <Puzzle className="w-4 h-4 text-slate-400" />,
  tool_scale_assessment: <ClipboardCheck className="w-4 h-4 text-slate-400" />,
};

/* ====== SVG Radar Chart ====== */
function RadarChart({ dimensions }: { dimensions: Array<{ name: string; value: number }> }) {
  const cx = 120, cy = 120, r = 85;
  const n = dimensions.length;
  if (n < 3) return null;

  const angleStep = (2 * Math.PI) / n;
  const startAngle = -Math.PI / 2;

  const pointAt = (i: number, pct: number) => {
    const angle = startAngle + i * angleStep;
    return {
      x: cx + r * pct * Math.cos(angle),
      y: cy + r * pct * Math.sin(angle),
    };
  };

  const gridLevels = [0.25, 0.5, 0.75, 1.0];

  const dataPoints = dimensions.map((d, i) => pointAt(i, d.value / 100));
  const dataPath = dataPoints.map((p, i) => `${i === 0 ? "M" : "L"}${p.x},${p.y}`).join(" ") + "Z";

  const hasData = dimensions.some(d => d.value > 0);

  return (
    <svg viewBox="0 0 240 240" className="w-full max-w-[220px] mx-auto">
      {/* Grid */}
      {gridLevels.map((level) => {
        const pts = dimensions.map((_, i) => pointAt(i, level));
        const path = pts.map((p, i) => `${i === 0 ? "M" : "L"}${p.x},${p.y}`).join(" ") + "Z";
        return <path key={level} d={path} fill="none" stroke="#E2E8F0" strokeWidth="0.8" />;
      })}

      {/* Axes */}
      {dimensions.map((_, i) => {
        const p = pointAt(i, 1);
        return <line key={i} x1={cx} y1={cy} x2={p.x} y2={p.y} stroke="#E2E8F0" strokeWidth="0.6" />;
      })}

      {/* Data polygon */}
      {hasData && (
        <path d={dataPath} fill="rgba(148,163,184,0.1)" stroke="#94A3B8" strokeWidth="2" strokeLinejoin="round" />
      )}

      {/* Data dots */}
      {hasData && dataPoints.map((p, i) => (
        <circle key={i} cx={p.x} cy={p.y} r="3" fill="#94A3B8" />
      ))}

      {/* Labels */}
      {dimensions.map((d, i) => {
        const labelPos = pointAt(i, 1.25);
        return (
          <text
            key={i}
            x={labelPos.x}
            y={labelPos.y}
            textAnchor="middle"
            dominantBaseline="central"
            className="fill-slate-500"
            fontSize="11"
            fontWeight="500"
          >
            {d.name}
          </text>
        );
      })}
    </svg>
  );
}

export function Profile({ closeProfile, moodRecords, profileOverview, loading = false }: ProfileProps) {
  const records = normalizeMoodRecords(moodRecords, profileOverview);

  const moodCounts = records.reduce((acc, record) => {
    acc[record.mood] = (acc[record.mood] || 0) + 1;
    return acc;
  }, {} as Record<string, number>);

  const topMood = Object.entries(moodCounts).sort((a, b) => b[1] - a[1])[0]?.[0] || "leaf";
  const topMoodInfo = MOOD_LABELS[topMood] ?? MOOD_LABELS.leaf;

  const facts = profileOverview?.recent_facts ?? [];
  const bookings = profileOverview?.bookings ?? [];
  const highlights = profileOverview?.highlights ?? [];
  const personalityTags = profileOverview?.personality_tags ?? [];
  const radarDimensions = profileOverview?.radar_dimensions ?? [];
  const trainingProgress = profileOverview?.training_progress ?? [];

  const hasRadarData = radarDimensions.some(d => d.value > 0);

  return (
    <div className="flex flex-col h-full w-full overflow-y-auto"
      style={{
        background: "linear-gradient(180deg, #FFFFFF 0%, #F8FAFC 100%)", // 白色到浅灰白渐变
      }}
    >
      {/* 顶部栏 */}
      <div className="sticky top-0 z-10 bg-white/70 backdrop-blur-xl px-5 py-3.5 flex items-center justify-between border-b border-slate-100">
        <h1 className="text-lg font-bold text-slate-800">心灵档案</h1>
        <button
          onClick={closeProfile}
          className="p-2 -mr-2 text-slate-400 hover:bg-slate-50 rounded-full transition-colors"
        >
          <X className="w-5 h-5" />
        </button>
      </div>

      <div className="p-4 space-y-4 pb-24">

        {/* ========== 用户卡片 ========== */}
        <div className="bg-white/70 backdrop-blur-xl rounded-3xl p-5 border border-slate-100 shadow-sm shadow-slate-200/20">
          <div className="flex items-center gap-4">
            <div className="relative">
              <div className="w-16 h-16 rounded-full flex items-center justify-center text-xl font-bold text-white shrink-0"
                style={{ background: "linear-gradient(135deg, #94A3B8 0%, #64748B 100%)" }} // 干净的高级灰
              >
                {(profileOverview?.display_name ?? "李")[0]}
              </div>
              <div className="absolute -bottom-0.5 -right-0.5 w-5 h-5 rounded-full bg-slate-400 border-2 border-white flex items-center justify-center">
                <Sparkles className="w-3 h-3 text-white" />
              </div>
            </div>
            <div className="flex-1">
              <h2 className="text-xl font-bold text-slate-800">{profileOverview?.display_name ?? "李同学"}</h2>
              <p className="text-sm text-slate-400 mt-0.5">你的心灵成长轨迹</p>
            </div>
          </div>
          {highlights.length > 0 && (
            <div className="mt-4 flex flex-wrap gap-2">
              {highlights.slice(0, 4).map((item, idx) => (
                <div
                  key={`${item}-${idx}`}
                  className="px-3 py-1.5 rounded-full text-xs font-medium bg-slate-50 text-slate-600 border border-slate-100"
                >
                  {item}
                </div>
              ))}
            </div>
          )}
        </div>

        {/* ========== 特质与性格墙 ========== */}
        <div className="bg-white/70 backdrop-blur-xl rounded-3xl p-5 border border-slate-100 shadow-sm shadow-slate-200/20">
          <div className="flex items-center justify-between mb-4">
            <h3 className="font-bold text-slate-800 flex items-center gap-2 text-[15px]">
              <div className="w-7 h-7 rounded-full bg-slate-50 flex items-center justify-center">
                <Brain className="w-4 h-4 text-slate-400" />
              </div>
              特质与性格墙
            </h3>
            <button className="text-xs text-slate-400 font-medium flex items-center gap-1 opacity-50 cursor-default">
              <Share2 className="w-3.5 h-3.5" /> 分享
            </button>
          </div>

          {/* Personality Tags */}
          {personalityTags.length > 0 ? (
            <div className="flex flex-wrap gap-2 mb-4">
              {personalityTags.map((tag, idx) => (
                <div
                  key={`${tag.scale_type}-${idx}`}
                  className="px-3 py-1.5 rounded-full text-xs font-bold border border-slate-100"
                  style={{
                    background: TAG_COLORS[idx % TAG_COLORS.length].bg,
                    color: TAG_COLORS[idx % TAG_COLORS.length].color,
                  }}
                >
                  #{tag.level}
                </div>
              ))}
            </div>
          ) : (
            <div className="flex flex-wrap gap-2 mb-4">
              <div className="px-3 py-1.5 bg-slate-50/60 text-slate-400 rounded-full text-xs border border-slate-100">
                完成量表测试解锁性格标签 ✨
              </div>
            </div>
          )}

          {/* Radar Chart */}
          {radarDimensions.length >= 3 && (
            <div className="mt-2">
              {hasRadarData ? (
                <RadarChart dimensions={radarDimensions} />
              ) : (
                <div className="flex flex-col items-center py-6 text-slate-300">
                  <div className="w-24 h-24 rounded-full border-2 border-dashed border-slate-200 flex items-center justify-center mb-2">
                    <TrendingUp className="w-8 h-8 text-slate-200" />
                  </div>
                  <p className="text-xs">完成更多量表后生成能力雷达图</p>
                </div>
              )}
            </div>
          )}
        </div>

        {/* ========== 行为训练打卡 ========== */}
        <div className="bg-white/70 backdrop-blur-xl rounded-3xl p-5 border border-slate-100 shadow-sm shadow-slate-200/20">
          <h3 className="font-bold text-slate-800 mb-4 flex items-center gap-2 text-[15px]">
            <div className="w-7 h-7 rounded-full bg-slate-50 flex items-center justify-center">
              <Target className="w-4 h-4 text-slate-400" />
            </div>
            行为训练打卡
          </h3>

          <div className="space-y-3">
            {trainingProgress.map((tp) => {
              const goalCount = 10;
              const pct = Math.min(100, Math.round((tp.count / goalCount) * 100));
              return (
                <div key={tp.tool_id} className="flex items-center gap-3">
                  <div className="w-8 h-8 rounded-xl bg-slate-50 flex items-center justify-center shrink-0 border border-slate-100">
                    {TOOL_ICONS[tp.tool_id] ?? <Target className="w-4 h-4 text-slate-400" />}
                  </div>
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center justify-between mb-1">
                      <span className="text-xs font-semibold text-slate-700">{tp.label}</span>
                      <span className="text-xs text-slate-400">{tp.count} 次</span>
                    </div>
                    <div className="h-2 rounded-full bg-slate-100 overflow-hidden">
                      <div
                        className="h-full rounded-full transition-all duration-500"
                        style={{
                          width: `${Math.max(pct, 3)}%`,
                          background: pct > 0
                            ? "linear-gradient(90deg, #CBD5E1, #94A3B8)"
                            : "transparent",
                        }}
                      />
                    </div>
                  </div>
                </div>
              );
            })}
            {trainingProgress.length === 0 && (
              <div className="text-sm text-slate-400 text-center py-2">暂无训练记录</div>
            )}
          </div>
        </div>

        {/* ========== 心情轨迹 ========== */}
        <div className="bg-white/70 backdrop-blur-xl rounded-3xl p-5 border border-slate-100 shadow-sm shadow-slate-200/20">
          <h3 className="font-bold text-slate-800 mb-4 flex items-center gap-2 text-[15px]">
            <div className="w-7 h-7 rounded-full bg-slate-50 flex items-center justify-center">
              <HeartPulse className="w-4 h-4 text-slate-400" />
            </div>
            心情轨迹
          </h3>

          {records.length > 0 ? (
            <>
              <div className="flex items-center gap-3 mb-4 p-3 rounded-2xl bg-slate-50 border border-slate-100">
                <div className="w-12 h-12 rounded-2xl bg-white flex items-center justify-center text-2xl shadow-sm border border-slate-100">
                  {topMoodInfo.emoji}
                </div>
                <div className="flex-1">
                  <div className="text-xs text-slate-400 font-medium">主导情绪</div>
                  <div className="text-sm text-slate-700 font-semibold mt-0.5">
                    最近以 <span className="text-slate-500">{topMoodInfo.title}</span> 为主
                  </div>
                </div>
              </div>
              <div className="flex gap-3 overflow-x-auto pb-1 scrollbar-hide">
                {records.slice(0, 8).map((record) => (
                  <div key={record.id} className="flex flex-col items-center gap-1.5 shrink-0">
                    <div
                      className="w-11 h-11 rounded-full flex items-center justify-center text-lg shadow-sm border-2 border-white"
                      style={{ backgroundColor: record.color }}
                    >
                      {MOOD_LABELS[record.mood]?.emoji ?? "😐"}
                    </div>
                    <span className="text-[10px] text-slate-400 font-medium">
                      {new Date(record.date).toLocaleDateString("zh-CN", { month: "short", day: "numeric" })}
                    </span>
                  </div>
                ))}
              </div>
            </>
          ) : (
            <div className="text-sm text-slate-400 text-center py-4">还没有心情记录，去首页记录一下吧 ✨</div>
          )}
        </div>

        {/* ========== 咨询日程 ========== */}
        <div className="bg-white/70 backdrop-blur-xl rounded-3xl p-5 border border-slate-100 shadow-sm shadow-slate-200/20">
          <h3 className="font-bold text-slate-800 mb-4 flex items-center gap-2 text-[15px]">
            <div className="w-7 h-7 rounded-full bg-slate-50 flex items-center justify-center">
              <CalendarClock className="w-4 h-4 text-slate-400" />
            </div>
            咨询日程
          </h3>
          {bookings.length > 0 ? (
            <div className="space-y-2">
              {bookings.slice(0, 4).map((booking) => (
                <div key={String(booking.id)} className="flex items-center gap-3 rounded-2xl bg-slate-50 px-4 py-3 border border-slate-100">
                  <div className="w-10 h-10 rounded-xl flex items-center justify-center text-lg shrink-0"
                    style={{ background: "linear-gradient(135deg, #F1F5F9, #E2E8F0)" }}
                  >
                    🩺
                  </div>
                  <div className="flex-1 min-w-0">
                    <div className="text-sm font-semibold text-slate-700 truncate">
                      {String(booking.counselor_name ?? "咨询师")}
                    </div>
                    <div className="text-xs text-slate-400 mt-0.5">{String(booking.slot ?? "")}</div>
                  </div>
                  <div className="px-2 py-0.5 rounded-full text-[10px] font-medium bg-slate-100 text-slate-500 border border-slate-200 shrink-0">
                    已预约
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <div className="text-sm text-slate-400 text-center py-2">暂无预约</div>
          )}
        </div>

        {/* ========== 最近动态 ========== */}
        <div className="bg-white/70 backdrop-blur-xl rounded-3xl p-5 border border-slate-100 shadow-sm shadow-slate-200/20">
          <h3 className="font-bold text-slate-800 mb-4 flex items-center gap-2 text-[15px]">
            <div className="w-7 h-7 rounded-full bg-slate-50 flex items-center justify-center">
              <Sparkles className="w-4 h-4 text-slate-400" />
            </div>
            最近动态
          </h3>
          {loading ? (
            <div className="text-sm text-slate-400 text-center py-4">加载中...</div>
          ) : facts.length === 0 ? (
            <div className="text-sm text-slate-400 text-center py-2">暂无动态记录</div>
          ) : (
            <div className="space-y-1">
              {facts.slice(0, 8).map((item) => (
                <div key={String(item.id)} className="flex items-start gap-3 py-2.5 border-b border-slate-100/60 last:border-b-0">
                  <div className="w-7 h-7 rounded-full bg-slate-50 flex items-center justify-center shrink-0 mt-0.5 border border-slate-100">
                    {getFactIcon(item.type)}
                  </div>
                  <div className="flex-1 min-w-0">
                    <div className="text-sm text-slate-700 leading-relaxed">{String(item.summary ?? "")}</div>
                    <div className="text-[11px] text-slate-400 mt-1">
                      {item.happened_at ? formatFriendlyDate(String(item.happened_at)) : ""}
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
