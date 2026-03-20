import { useState } from "react";
import { Sparkles, BookOpen, ChevronRight, X } from "lucide-react";
import { cn } from "../../utils";
import type { Guide } from "../../api";
import type { ActionCard } from "../../App";
import { Counseling } from "./Counseling";

interface ScaleEntry {
  id: string;
  icon: string;
  iconClassName: string;
  title: string;
  subtitle: string;
  description: string;
  scaleIntent: string;
}

const GENERAL_SCALE_ENTRIES: ScaleEntry[] = [
  {
    id: "social_battery",
    icon: "🔋",
    iconClassName: "bg-emerald-100",
    title: "社交电量测试",
    subtitle: "趣味心理 · 社交风格 · 约2分钟",
    description: "测测你是高社交能量、平衡型还是偏独处型。",
    scaleIntent: "social_battery",
  },
  {
    id: "procrastination_type",
    icon: "⏳",
    iconClassName: "bg-amber-100",
    title: "拖延类型测试",
    subtitle: "趣味心理 · 执行习惯 · 约2分钟",
    description: "识别你常见的拖延模式和启动特点。",
    scaleIntent: "procrastination_type",
  },
  {
    id: "learning_motivation",
    icon: "🚀",
    iconClassName: "bg-indigo-100",
    title: "学习动力类型",
    subtitle: "趣味心理 · 学习动机 · 约2分钟",
    description: "看看你的学习动力更偏内驱还是外驱。",
    scaleIntent: "learning_motivation",
  },
  {
    id: "emotion_expression",
    icon: "💬",
    iconClassName: "bg-pink-100",
    title: "情绪表达方式",
    subtitle: "趣味心理 · 情绪沟通 · 约2分钟",
    description: "了解你是开放表达还是更偏内隐表达。",
    scaleIntent: "emotion_expression",
  },
  {
    id: "conflict_style",
    icon: "⚖️",
    iconClassName: "bg-slate-100",
    title: "冲突处理方式",
    subtitle: "趣味心理 · 人际应对 · 约2分钟",
    description: "识别你在冲突情境下的默认处理策略。",
    scaleIntent: "conflict_style",
  },
  {
    id: "emotion_recovery",
    icon: "🫧",
    iconClassName: "bg-cyan-100",
    title: "情绪恢复方式",
    subtitle: "趣味心理 · 自我恢复 · 约2分钟",
    description: "找到你更有效的情绪恢复渠道。",
    scaleIntent: "emotion_recovery",
  },
  {
    id: "schedule_persona",
    icon: "⏰",
    iconClassName: "bg-lime-100",
    title: "作息型人格",
    subtitle: "趣味心理 · 生物节律 · 约2分钟",
    description: "看看你是早鸟、中间型还是夜猫子。",
    scaleIntent: "schedule_persona",
  },
  {
    id: "decision_style",
    icon: "🧩",
    iconClassName: "bg-violet-100",
    title: "决策风格",
    subtitle: "趣味心理 · 决策偏好 · 约2分钟",
    description: "识别你更偏分析决策还是直觉快决。",
    scaleIntent: "decision_style",
  },
  {
    id: "focus_style",
    icon: "🎯",
    iconClassName: "bg-rose-100",
    title: "专注力类型",
    subtitle: "趣味心理 · 注意力模式 · 约2分钟",
    description: "测测你的专注稳定性和分心倾向。",
    scaleIntent: "focus_style",
  },
  {
    id: "animal_personality",
    icon: "🦊",
    iconClassName: "bg-orange-100",
    title: "心理动物人格",
    subtitle: "趣味心理 · 人格映射 · 约2分钟",
    description: "看看你更接近猫头鹰、海豚、狐狸还是熊猫。",
    scaleIntent: "animal_personality",
  },
];

const PROFESSIONAL_SCALE_ENTRIES: ScaleEntry[] = [
  {
    id: "depression_state",
    icon: "🌧️",
    iconClassName: "bg-blue-100",
    title: "抑郁状态评估",
    subtitle: "专业心理 · 6题 · 约2分钟",
    description: "评估近期情绪低落、动力下降和疲惫状态。",
    scaleIntent: "depression_state",
  },
  {
    id: "anxiety_level",
    icon: "⚡",
    iconClassName: "bg-amber-100",
    title: "焦虑水平评估",
    subtitle: "专业心理 · 6题 · 约2分钟",
    description: "评估紧张、不安和过度担忧水平。",
    scaleIntent: "anxiety_level",
  },
  {
    id: "sleep_quality",
    icon: "🌙",
    iconClassName: "bg-violet-100",
    title: "睡眠质量评估",
    subtitle: "专业心理 · 6题 · 约2分钟",
    description: "评估入睡困难、夜醒和日间状态影响。",
    scaleIntent: "sleep_quality",
  },
  {
    id: "stress_perception",
    icon: "📚",
    iconClassName: "bg-rose-100",
    title: "压力感知量表",
    subtitle: "专业心理 · 6题 · 约2分钟",
    description: "测量近期压力负荷与失控感。",
    scaleIntent: "stress_perception",
  },
  {
    id: "study_burnout",
    icon: "📉",
    iconClassName: "bg-cyan-100",
    title: "学习倦怠量表",
    subtitle: "专业心理 · 6题 · 约2分钟",
    description: "评估学习疲惫、兴趣下降与动力衰减。",
    scaleIntent: "study_burnout",
  },
  {
    id: "wellbeing",
    icon: "☀️",
    iconClassName: "bg-yellow-100",
    title: "心理幸福感",
    subtitle: "专业心理 · 6题 · 约2分钟",
    description: "评估积极情绪、满足感与生活意义。",
    scaleIntent: "wellbeing",
  },
  {
    id: "resilience",
    icon: "🧱",
    iconClassName: "bg-sky-100",
    title: "心理韧性",
    subtitle: "专业心理 · 6题 · 约2分钟",
    description: "评估面对挑战与挫折后的恢复能力。",
    scaleIntent: "resilience",
  },
  {
    id: "self_esteem",
    icon: "💎",
    iconClassName: "bg-teal-100",
    title: "自尊水平",
    subtitle: "专业心理 · 6题 · 约2分钟",
    description: "评估自我价值感与自我认同程度。",
    scaleIntent: "self_esteem",
  },
  {
    id: "social_anxiety",
    icon: "👥",
    iconClassName: "bg-indigo-100",
    title: "社交焦虑",
    subtitle: "专业心理 · 6题 · 约2分钟",
    description: "评估社交场景中的紧张、担忧和回避倾向。",
    scaleIntent: "social_anxiety",
  },
  {
    id: "emotion_regulation",
    icon: "🌊",
    iconClassName: "bg-blue-100",
    title: "情绪调节能力",
    subtitle: "专业心理 · 6题 · 约2分钟",
    description: "评估识别、理解与调节情绪的能力水平。",
    scaleIntent: "emotion_regulation",
  },
];

interface ToolEntry {
  id: string;
  toolId: string;
  icon: string;
  iconClassName: string;
  title: string;
  subtitle: string;
  description: string;
  primaryLabel: string;
}

const SELF_HELP_TOOL_ENTRIES: ToolEntry[] = [
  {
    id: "tool_breathing",
    toolId: "tool_breathing",
    icon: "🎧",
    iconClassName: "bg-sky-100",
    title: "2 分钟呼吸",
    subtitle: "放松工具 · 呼吸引导 · 约2分钟",
    description: "停下来，跟着节奏慢慢呼吸。",
    primaryLabel: "开始呼吸",
  },
  {
    id: "tool_sleep_micro",
    toolId: "tool_sleep_micro",
    icon: "🌙",
    iconClassName: "bg-violet-100",
    title: "睡前安定流程",
    subtitle: "放松工具 · 睡眠引导 · 约5分钟",
    description: "降速、放松、准备入睡。",
    primaryLabel: "开始睡前流程",
  },
  {
    id: "tool_behavior_activation",
    toolId: "tool_behavior_activation",
    icon: "📈",
    iconClassName: "bg-emerald-100",
    title: "行为激活打卡",
    subtitle: "行动工具 · 微习惯 · 约5分钟",
    description: "从最小一步开始行动。",
    primaryLabel: "开始打卡",
  },
  {
    id: "tool_problem_solving",
    toolId: "tool_problem_solving",
    icon: "🎯",
    iconClassName: "bg-amber-100",
    title: "问题解决卡",
    subtitle: "认知工具 · 结构化拆解 · 约5分钟",
    description: "把困扰拆解成可执行步骤。",
    primaryLabel: "开始拆解",
  },
  {
    id: "tool_emotion_narrative",
    toolId: "tool_emotion_narrative",
    icon: "📝",
    iconClassName: "bg-pink-100",
    title: "情绪叙事卡",
    subtitle: "表达工具 · 情绪书写 · 约3分钟",
    description: "用文字表达此刻的感受。",
    primaryLabel: "开始书写",
  },
];

interface ExploreHubProps {
  onClose: () => void;
  onStartActionCard: (card: ActionCard) => void;
  guides: Guide[];
  onOpenGuide: (guide: Guide) => void;
  userId: string;
  onBooked?: () => void;
}

export function ExploreHub({
  onClose,
  onStartActionCard,
  guides,
  onOpenGuide,
  userId,
  onBooked,
}: ExploreHubProps) {
  const [activeTab, setActiveTab] = useState<'tools' | 'tests' | 'theater' | 'guide' | 'counseling'>('tools');
  const [isFlipped, setIsFlipped] = useState(false);

  return (
    <div className="flex flex-col h-full bg-slate-50">
      <div className="px-5 pb-4 flex items-center justify-between sticky top-0 bg-slate-50 z-10">
        <h2 className="text-xl font-bold flex items-center gap-2 text-slate-800">
          <Sparkles className="w-5 h-5 text-indigo-500" />
          泛心理探索广场
        </h2>
        <button
          onClick={onClose}
          className="p-2 -mr-2 text-slate-400 hover:bg-slate-200 rounded-full transition-colors"
        >
          <X className="w-5 h-5" />
        </button>
      </div>

      <div className="flex-1 overflow-y-auto px-5 pb-8 space-y-6">
        {/* Daily Healing Card */}
        <section>
          <div className="flex items-center justify-between mb-3">
            <h3 className="font-semibold text-slate-700">今日疗愈签</h3>
            <span className="text-xs text-slate-400">每天抽取一张</span>
          </div>
          <div 
            className="relative h-40 rounded-2xl shadow-sm group cursor-pointer perspective-1000"
            onClick={() => setIsFlipped(!isFlipped)}
          >
            <div className={cn(
              "w-full h-full transition-transform duration-700 preserve-3d relative",
              isFlipped ? "rotate-y-180" : ""
            )}>
              {/* Front */}
              <div className="absolute inset-0 backface-hidden rounded-2xl overflow-hidden">
                <img
                  src="https://picsum.photos/seed/healing/600/300?blur=2"
                  alt="Healing background"
                  className="absolute inset-0 w-full h-full object-cover"
                  referrerPolicy="no-referrer"
                />
                <div className="absolute inset-0 bg-gradient-to-t from-black/60 to-transparent" />
                <div className="absolute bottom-4 left-4 right-4 text-white">
                  <p className="font-serif text-lg italic leading-tight mb-2">
                    "允许一切发生，做自己情绪的观察者。"
                  </p>
                  <div className="flex items-center justify-between">
                    <span className="text-xs opacity-70">点击翻转卡牌</span>
                  </div>
                </div>
              </div>
              {/* Back */}
              <div className="absolute inset-0 backface-hidden rotate-y-180 rounded-2xl bg-indigo-50 border border-indigo-100 flex flex-col items-center justify-center p-6 text-center">
                <p className="text-sm text-indigo-800 font-medium mb-3">
                  今日解语：不必强求自己时刻保持积极，接纳当下的脆弱，本身就是一种勇敢。
                </p>
                <button 
                  onClick={(e) => { e.stopPropagation(); alert("已保存至相册！"); }}
                  className="px-4 py-1.5 bg-indigo-500 text-white rounded-full text-xs font-medium shadow-sm hover:bg-indigo-600 transition-colors"
                >
                  打卡分享
                </button>
              </div>
            </div>
          </div>
        </section>

        {/* Tabs Navigation */}
        <div className="flex gap-2 overflow-x-auto pb-2 scrollbar-hide border-b border-slate-200">
          <button 
            onClick={() => setActiveTab('tools')}
            className={cn("px-4 py-2 text-sm font-medium whitespace-nowrap transition-colors border-b-2", activeTab === 'tools' ? "border-indigo-500 text-indigo-600" : "border-transparent text-slate-500 hover:text-slate-700")}
          >
            自助工具
          </button>
          <button 
            onClick={() => setActiveTab('tests')}
            className={cn("px-4 py-2 text-sm font-medium whitespace-nowrap transition-colors border-b-2", activeTab === 'tests' ? "border-indigo-500 text-indigo-600" : "border-transparent text-slate-500 hover:text-slate-700")}
          >
            心理量表
          </button>
          <button 
            onClick={() => setActiveTab('theater')}
            className={cn("px-4 py-2 text-sm font-medium whitespace-nowrap transition-colors border-b-2", activeTab === 'theater' ? "border-indigo-500 text-indigo-600" : "border-transparent text-slate-500 hover:text-slate-700")}
          >
            心理剧场
          </button>
          <button 
            onClick={() => setActiveTab('guide')}
            className={cn("px-4 py-2 text-sm font-medium whitespace-nowrap transition-colors border-b-2", activeTab === 'guide' ? "border-indigo-500 text-indigo-600" : "border-transparent text-slate-500 hover:text-slate-700")}
          >
            心理指南
          </button>
          <button 
            onClick={() => setActiveTab('counseling')}
            className={cn("px-4 py-2 text-sm font-medium whitespace-nowrap transition-colors border-b-2", activeTab === 'counseling' ? "border-indigo-500 text-indigo-600" : "border-transparent text-slate-500 hover:text-slate-700")}
          >
            心理咨询
          </button>
        </div>

        {/* Tab Content */}
        <div className="pt-2">
          {activeTab === 'tools' && (
            <div className="grid gap-3 animate-in fade-in slide-in-from-right-4 duration-300">
              <div className="px-1 text-xs text-slate-500">
                停一停、做一做，从最小步骤开始
              </div>
              {SELF_HELP_TOOL_ENTRIES.map((entry) => (
                <button
                  key={entry.id}
                  onClick={() =>
                    onStartActionCard({
                      toolId: entry.toolId,
                      title: entry.title,
                      description: entry.description,
                      primaryLabel: entry.primaryLabel,
                      secondaryLabel: "先不做",
                    })
                  }
                  className="flex items-center gap-4 rounded-2xl border border-slate-100 bg-white p-4 text-left shadow-sm transition-colors group hover:border-indigo-200"
                >
                  <div
                    className={cn(
                      "w-12 h-12 rounded-xl flex items-center justify-center text-2xl shrink-0 group-hover:scale-110 transition-transform",
                      entry.iconClassName,
                    )}
                  >
                    {entry.icon}
                  </div>
                  <div className="flex-1">
                    <h4 className="mb-1 font-semibold text-slate-800">{entry.title}</h4>
                    <p className="text-xs text-slate-500">{entry.subtitle}</p>
                  </div>
                  <ChevronRight className="w-4 h-4 text-slate-300 group-hover:text-indigo-500 transition-colors" />
                </button>
              ))}
            </div>
          )}

          {activeTab === 'theater' && (
            <div className="flex flex-col items-center justify-center py-12 text-center animate-in fade-in slide-in-from-right-4 duration-300">
              <span className="text-5xl mb-4">🎭</span>
              <h3 className="text-lg font-bold text-slate-800 mb-2">心理剧场即将推出</h3>
              <p className="text-sm text-slate-500 max-w-[240px]">
                音频故事、漫画科普正在制作中，敬请期待…
              </p>
            </div>
          )}

          {activeTab === 'guide' && (
            <div className="space-y-4 animate-in fade-in slide-in-from-right-4 duration-300">
              {guides.length === 0 ? (
                <div className="rounded-2xl border border-slate-200 bg-white p-5 text-sm text-slate-500">
                  暂无已发布的心理指南，请先在后台上传并完成索引。
                </div>
              ) : (
                <div className="grid gap-3">
                  {guides.map((guide) => (
                    <button
                      key={guide.id}
                      onClick={() => onOpenGuide(guide)}
                      className="group flex items-start gap-3 rounded-xl border border-slate-100 bg-white p-3 text-left shadow-sm transition-colors hover:border-indigo-200"
                    >
                      <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-indigo-50 text-indigo-500">
                        <BookOpen className="h-5 w-5" />
                      </div>
                      <div className="flex-1">
                        <h4 className="mb-1 line-clamp-1 font-medium text-slate-800 transition-colors group-hover:text-indigo-600">
                          {guide.title}
                        </h4>
                        <p className="text-xs text-slate-500">
                          {guide.category ?? "心理指南"} · PDF 阅读
                        </p>
                      </div>
                    </button>
                  ))}
                </div>
              )}
            </div>
          )}

          {activeTab === 'tests' && (
            <div className="grid gap-3 animate-in fade-in slide-in-from-right-4 duration-300">
              <div className="px-1 text-xs text-slate-500">
                趣味心理量表（大学生高兴趣探索）
              </div>
              {GENERAL_SCALE_ENTRIES.map((entry) => (
                <button
                  key={entry.id}
                  onClick={() =>
                    onStartActionCard({
                      toolId: "tool_scale_assessment",
                      scaleIntent: entry.scaleIntent,
                      title: entry.title,
                      description: entry.description,
                      primaryLabel: "开始量表",
                      secondaryLabel: "先不做",
                    })
                  }
                  className="flex items-center gap-4 rounded-2xl border border-slate-100 bg-white p-4 text-left shadow-sm transition-colors group hover:border-indigo-200"
                >
                  <div
                    className={cn(
                      "w-12 h-12 rounded-xl flex items-center justify-center text-2xl shrink-0 group-hover:scale-110 transition-transform",
                      entry.iconClassName,
                    )}
                  >
                    {entry.icon}
                  </div>
                  <div className="flex-1">
                    <h4 className="mb-1 font-semibold text-slate-800">{entry.title}</h4>
                    <p className="text-xs text-slate-500">{entry.subtitle}</p>
                  </div>
                  <ChevronRight className="w-4 h-4 text-slate-300 group-hover:text-indigo-500 transition-colors" />
                </button>
              ))}

              <div className="mt-2 px-1 text-xs text-slate-500">
                专业心理量表（用于更稳定分层评估）
              </div>
              {PROFESSIONAL_SCALE_ENTRIES.map((entry) => (
                <button
                  key={entry.id}
                  onClick={() =>
                    onStartActionCard({
                      toolId: "tool_scale_assessment",
                      scaleIntent: entry.scaleIntent,
                      title: entry.title,
                      description: entry.description,
                      primaryLabel: "开始量表",
                      secondaryLabel: "先不做",
                    })
                  }
                  className="flex items-center gap-4 rounded-2xl border border-slate-100 bg-white p-4 text-left shadow-sm transition-colors group hover:border-indigo-200"
                >
                  <div
                    className={cn(
                      "w-12 h-12 rounded-xl flex items-center justify-center text-2xl shrink-0 group-hover:scale-110 transition-transform",
                      entry.iconClassName,
                    )}
                  >
                    {entry.icon}
                  </div>
                  <div className="flex-1">
                    <h4 className="mb-1 font-semibold text-slate-800">{entry.title}</h4>
                    <p className="text-xs text-slate-500">{entry.subtitle}</p>
                  </div>
                  <ChevronRight className="w-4 h-4 text-slate-300 group-hover:text-indigo-500 transition-colors" />
                </button>
              ))}
            </div>
          )}

          {activeTab === 'counseling' && (
            <Counseling 
              embedded
              userId={userId}
              onBooked={onBooked}
              onClose={onClose}
            />
          )}

        </div>
      </div>
    </div>
  );
}
