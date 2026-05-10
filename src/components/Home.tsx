import { useState, useRef, useEffect } from "react";
import { User, Flame, Sparkles, Mic, Plus, Send, LogOut } from "lucide-react";
import { motion, AnimatePresence } from "motion/react";
import { StorybookOverlay } from "./StorybookOverlay";
import { AgentMessageBubble } from "./AgentMessageBubble";
import { CameraEmotionWidget } from "./CameraEmotionWidget";
import { cn } from "../utils";
import type { ActionCard, HalfScreen, Message, MoodRecord, RetrievedDoc } from "../App";
import type { AgentRole } from "../api";

function calculateStreak(records: MoodRecord[]): number {
  if (records.length === 0) return 0;
  const daySet = new Set(
    records.map((r) => {
      const d = r.date instanceof Date ? r.date : new Date(r.date);
      return `${d.getFullYear()}-${d.getMonth()}-${d.getDate()}`;
    }),
  );
  let streak = 0;
  const now = new Date();
  for (let i = 0; i < 365; i++) {
    const check = new Date(now.getFullYear(), now.getMonth(), now.getDate() - i);
    const key = `${check.getFullYear()}-${check.getMonth()}-${check.getDate()}`;
    if (daySet.has(key)) {
      streak++;
    } else if (i > 0) {
      break;
    }
  }
  return streak;
}

interface HomeProps {
  selectedRole: AgentRole;
  roleLocked: boolean;
  onSelectRole: (role: AgentRole) => void;
  openProfile: () => void;
  openHalfScreen: (screen: HalfScreen) => void;
  messages: Message[];
  onSendMessage: (content: string) => void;
  moodRecords: MoodRecord[];
  testRecords: any[];
  onOpenGuide: (doc: RetrievedDoc) => void;
  onStartActionCard: (card: ActionCard) => void;
  onSkipActionCard?: (card: ActionCard) => void;
  onLogout: () => void;
}

export function Home({
  selectedRole,
  roleLocked,
  onSelectRole,
  openProfile,
  openHalfScreen,
  messages,
  onSendMessage,
  moodRecords,
  testRecords,
  onOpenGuide,
  onStartActionCard,
  onSkipActionCard,
  onLogout,
}: HomeProps) {
  const [inputText, setInputText] = useState("");
  const scrollRef = useRef<HTMLDivElement>(null);
  const [isBreathing, setIsBreathing] = useState(true);
  const [isStorybookOpen, setIsStorybookOpen] = useState(false);
  const [slideDirection, setSlideDirection] = useState<"left" | "right">("left");

  const touchStartX = useRef<number | null>(null);
  const touchEndX = useRef<number | null>(null);

  const handleSelectRoleWithDirection = (role: AgentRole) => {
    if (role === selectedRole) return;
    setSlideDirection(role === "capybara" ? "left" : "right");
    onSelectRole(role);
  };

  const handleTouchStart = (e: React.TouchEvent) => {
    if (roleLocked) return;
    touchStartX.current = e.touches[0].clientX;
  };

  const handleTouchMove = (e: React.TouchEvent) => {
    if (roleLocked) return;
    touchEndX.current = e.touches[0].clientX;
  };

  const handleTouchEnd = () => {
    if (roleLocked) return;
    if (touchStartX.current !== null && touchEndX.current !== null) {
      const diff = touchStartX.current - touchEndX.current;
      if (Math.abs(diff) > 50) {
        if (diff > 0 && selectedRole === "owl") {
          handleSelectRoleWithDirection("capybara");
        } else if (diff < 0 && selectedRole === "capybara") {
          handleSelectRoleWithDirection("owl");
        }
      }
    }
    touchStartX.current = null;
    touchEndX.current = null;
  };

  const scrollToBottom = () => {
    if (scrollRef.current) {
      scrollRef.current.scrollTo({
        top: scrollRef.current.scrollHeight,
        behavior: "smooth",
      });
    }
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  const handleSend = () => {
    if (!inputText.trim()) return;
    onSendMessage(inputText);
    setInputText("");
  };

  const handleCapybaraClick = () => {
    setIsBreathing(false);
    setTimeout(() => setIsBreathing(true), 1000);
  };

  const owlConfig = {
    quickQueries: ["拖延怎么克服？", "压力大如何缓解？", "怎么和舍友相处？", "分手后怎么走出来？"],
    tools: [
      {
        id: "tool_problem_solving",
        icon: "🎯",
        label: "问题解决卡",
        card: { toolId: "tool_problem_solving", toolVariant: "structured_solver", title: "问题解决卡", description: "来分解一下你的困扰吧", primaryLabel: "开始解决", secondaryLabel: "先不做" } as ActionCard
      },
      {
        id: "tool_behavior_activation",
        icon: "📈",
        label: "学习专注微实验",
        card: { toolId: "tool_behavior_activation", title: "学习专注微实验", description: "从一个小实验开始进入状态", primaryLabel: "开始实验", secondaryLabel: "先不做" } as ActionCard
      },
      {
        id: "tool_behavior_activation",
        icon: "🧱",
        label: "拖延拆解器",
        card: { toolId: "tool_behavior_activation", title: "拖延拆解器", description: "把困难的任务拆小一点", primaryLabel: "开始拆解", secondaryLabel: "先不做" } as ActionCard
      },
      {
        id: "tool_scale_assessment_general",
        icon: "🧭",
        label: "泛心理量表",
        card: {
          toolId: "tool_scale_assessment",
          scaleIntent: "social_battery",
          title: "泛心理快筛量表",
          description: "用 1-2 分钟做一次低门槛状态快筛",
          primaryLabel: "开始量表",
          secondaryLabel: "先不做",
        } as ActionCard
      },
      {
        id: "tool_scale_assessment_professional",
        icon: "🧪",
        label: "专业心理量表",
        card: {
          toolId: "tool_scale_assessment",
          scaleIntent: "depression_state",
          title: "专业心理量表",
          description: "做更细致的专业筛查，得到分层建议",
          primaryLabel: "开始量表",
          secondaryLabel: "先不做",
        } as ActionCard
      }
    ]
  };

  const capybaraConfig = {
    quickQueries: ["状态糟", "焦虑缓解", "睡不好", "失败感"],
    tools: [
      {
        id: "tool_breathing",
        icon: "🎧",
        label: "2分钟呼吸",
        card: { toolId: "tool_breathing", toolVariant: "breathing", title: "2分钟呼吸", description: "先停下来，听听呼吸的声音", primaryLabel: "开始呼吸", secondaryLabel: "先不做" } as ActionCard
      },
      {
        id: "tool_emotion_narrative",
        icon: "📝",
        label: "情绪叙事卡",
        card: { toolId: "tool_emotion_narrative", title: "情绪叙事卡", description: "把心里话说出来会好受些", primaryLabel: "开始叙事", secondaryLabel: "先不做" } as ActionCard
      },
      {
        id: "tool_sleep_micro",
        icon: "🌙",
        label: "睡前安定流程",
        card: { toolId: "tool_sleep_micro", toolVariant: "sleep", title: "睡前安定流程", description: "放松身心，准备休息", primaryLabel: "开始放松", secondaryLabel: "先不做" } as ActionCard
      },
      {
        id: "tool_scale_assessment_general",
        icon: "🧭",
        label: "泛心理量表",
        card: {
          toolId: "tool_scale_assessment",
          scaleIntent: "emotion_recovery",
          title: "泛心理快筛量表",
          description: "先做一轮轻量筛查，再决定下一步",
          primaryLabel: "开始量表",
          secondaryLabel: "先不做",
        } as ActionCard
      },
      {
        id: "tool_scale_assessment_professional",
        icon: "🧪",
        label: "专业心理量表",
        card: {
          toolId: "tool_scale_assessment",
          scaleIntent: "anxiety_level",
          title: "专业心理量表",
          description: "进入更细致的焦虑/睡眠/情绪专业评估",
          primaryLabel: "开始量表",
          secondaryLabel: "先不做",
        } as ActionCard
      }
    ]
  };

  const currentConfig = capybaraConfig;

  const animationVariants = {
    initial: (direction: "left" | "right") => ({
      x: direction === "left" ? 300 : -300,
      opacity: 0,
    }),
    animate: {
      x: 0,
      opacity: 1,
      transition: { type: "spring" as const, stiffness: 300, damping: 30 },
    },
    exit: (direction: "left" | "right") => ({
      x: direction === "left" ? -300 : 300,
      opacity: 0,
      transition: { duration: 0.2 },
    }),
  };

  return (
    <div className="flex flex-col h-full w-full relative pt-16 overflow-hidden">
      {/* Top: Header */}
      <div className="absolute top-0 left-0 right-0 p-4 flex justify-between items-center z-20">
        <button
          onClick={openProfile}
          className="w-10 h-10 shrink-0 rounded-full bg-white/30 backdrop-blur-md flex items-center justify-center border border-white/40 shadow-sm text-slate-600 hover:bg-white/50 transition-colors"
        >
          <User className="w-5 h-5" />
        </button>

        <div className="flex-1 flex justify-center">
          <div className="rounded-full border border-white/50 bg-white/40 px-4 py-1.5 text-sm font-semibold text-[#D97757] shadow-sm backdrop-blur-md">
            水豚陪伴
          </div>
        </div>

        <div className={cn("flex shrink-0 items-center gap-1 bg-white/30 backdrop-blur-md px-3 py-1.5 rounded-full border border-white/40 shadow-sm text-sm font-medium transition-colors", selectedRole === "capybara" ? "text-[#D97757]" : "text-slate-700")}>
          <Flame className={cn("w-4 h-4", selectedRole === "capybara" ? "text-[#D97757]" : "text-orange-400")} />
          <span>{calculateStreak(moodRecords)}天</span>
        </div>
      </div>

      <button
        onClick={onLogout}
        className="absolute left-4 top-16 z-20 flex h-10 w-10 items-center justify-center rounded-full border border-white/40 bg-white/35 text-slate-600 shadow-sm backdrop-blur-md transition-colors hover:bg-white/55"
        aria-label="退出登录"
        title="退出登录"
      >
        <LogOut className="h-5 w-5" />
      </button>

      <CameraEmotionWidget />

      {/* Middle: Capybara Companion & Chat Area */}
      <div
        ref={scrollRef}
        className="flex-1 flex flex-col px-4 overflow-y-auto relative z-0 pt-4"
      >
        <AnimatePresence mode="wait" custom={slideDirection}>
          <motion.div
            key={selectedRole}
            custom={slideDirection}
            variants={animationVariants}
            initial="initial"
            animate="animate"
            exit="exit"
            className="flex flex-col items-center justify-center w-full max-w-md mx-auto pt-0 pb-4 shrink-0"
          >
            {/* Character Container */}
            <div 
              className={cn(
                "relative cursor-pointer pointer-events-auto transition-transform duration-500 z-10 w-80 h-80",
                selectedRole === "capybara" ? "scale-[1.7]" : "",
                isBreathing ? "animate-[breathe_5s_ease-in-out_infinite]" : ""
              )}
              onClick={handleCapybaraClick}
              onTouchStart={handleTouchStart}
              onTouchMove={handleTouchMove}
              onTouchEnd={handleTouchEnd}
            >
            <img 
              src={selectedRole === "owl" ? "/owl.png" : "/capybara.png"} 
              alt={selectedRole === "owl" ? "Owl Companion" : "Capybara Companion"}
              className="w-full h-full object-contain drop-shadow-2xl mix-blend-multiply"
              onError={(e) => {
                (e.target as HTMLImageElement).src = `https://api.dicebear.com/7.x/shapes/svg?seed=${selectedRole}&backgroundColor=transparent`;
              }}
            />

            {/* Interaction Bubble */}
            {!isBreathing && (
              <div 
                className={cn(
                  "absolute left-1/2 -translate-x-1/2 bg-white/80 backdrop-blur-sm px-3 py-1 rounded-full shadow-sm animate-bounce text-sm",
                  selectedRole === "owl" ? "top-4" : "top-20"
                )}
              >
                ❤️
              </div>
            )}
          </div>

          {/* Narrative Deck (Cards) */}
          <div className="relative w-full h-32 mt-[-10rem] pointer-events-none flex flex-col items-center justify-end z-20">
            <div 
              className="relative w-64 h-24 pointer-events-auto cursor-pointer group"
              onClick={() => {
                if (selectedRole === "capybara") {
                  moodRecords.length > 0 ? setIsStorybookOpen(true) : openHalfScreen("mood-checkin");
                } else {
                  // Owl specific click handling, e.g., open a half screen to see all past records.
                }
              }}
            >
              {selectedRole === "capybara" ? (
                moodRecords.length === 0 ? null : (
                  moodRecords.slice(0, 3).map((record, index) => {
                    const isTop = index === 0;
                    const offset = index * 10;
                    const rotation = index * -5;
                    const scale = 1 - index * 0.05;
                    
                    return (
                      <motion.div 
                        layoutId={`card-${record.id}`}
                        key={record.id}
                        className={cn(
                          "absolute inset-0 rounded-2xl shadow-lg group-hover:-translate-y-2 transition-colors",
                          isTop ? "bg-[#FFF9EE]/80 backdrop-blur-md border border-white/80" : "bg-[#FFF9EE]/50 backdrop-blur-sm border border-white/40"
                        )}
                        initial={false}
                        animate={{
                          y: -offset,
                          rotate: rotation,
                          scale: scale,
                          zIndex: 10 - index,
                        }}
                        transition={{ type: "spring", stiffness: 300, damping: 30 }}
                        style={{
                          borderLeft: `4px solid ${record.color}`
                        }}
                      >
                        {isTop && (
                          <motion.div layoutId={`card-content-${record.id}`} className="w-full h-full flex flex-col items-center justify-center text-[#8C6B5D]">
                            <span className="text-2xl mb-1">{record.mood === 'joy' ? '😊' : record.mood === 'blue' ? '😔' : record.mood === 'fire' ? '😠' : record.mood === 'knot' ? '🤯' : '😐'}</span>
                            <span className="text-xs font-medium opacity-80">
                              {new Date(record.date).toDateString() === new Date().toDateString() ? "今日情绪已记录" : "最近一次记录"}
                            </span>
                            {record.note && <span className="text-[10px] opacity-60 mt-1 max-w-[80%] truncate">{record.note}</span>}
                          </motion.div>
                        )}
                      </motion.div>
                    );
                  })
                )
              ) : (
                // Owl Cards
                testRecords.length === 0 ? (
                <div className="absolute inset-0 rounded-2xl backdrop-blur-md border border-white/80 shadow-sm flex flex-col items-center justify-center transition-colors cursor-pointer bg-[#F0F4F8]/70 hover:bg-[#F0F4F8]/90" onClick={() => {
                    onStartActionCard({
                      toolId: "tool_scale_assessment",
                      scaleIntent: "social_battery",
                      title: "泛心理快筛量表",
                      description: "用 1-2 分钟做一次低门槛状态快筛",
                      primaryLabel: "开始量表",
                      secondaryLabel: "先不做",
                    } as ActionCard);
                  }}>
                    <span className="text-xl mb-1">🧭</span>
                    <span className="text-xs font-medium text-[#7B9BB3]">点击进行第一次快筛测试</span>
                  </div>
                ) : (
                  testRecords.slice(0, 2).map((test, index) => {
                     const isTop = index === 0;
                     const offset = index * 10;
                     const rotation = index * -5;
                     const scale = 1 - index * 0.05;
                     
                     return (
                       <motion.div 
                         key={test.id}
                         className={cn(
                           "absolute inset-0 rounded-2xl shadow-sm group-hover:-translate-y-2 transition-colors",
                           isTop ? "bg-[#F0F4F8]/80 backdrop-blur-md border border-white/80" : "bg-[#F0F4F8]/50 backdrop-blur-sm border border-white/40"
                         )}
                         initial={false}
                         animate={{
                           y: -offset,
                           rotate: rotation,
                           scale: scale,
                           zIndex: 10 - index,
                         }}
                         transition={{ type: "spring", stiffness: 300, damping: 30 }}
                         style={{
                           borderLeft: `4px solid ${test.color}`
                         }}
                       >
                         {isTop && (
                           <div className="w-full h-full flex flex-col items-center justify-center px-4 text-center text-[#5C7E99]">
                             <div className="font-semibold text-sm mb-0.5">{test.title}</div>
                             <div className="text-xs opacity-80 mb-1">{test.result}</div>
                             <div className="text-[10px] opacity-60 max-w-full truncate">{test.desc}</div>
                             <div className="absolute top-2 right-2 text-[10px] opacity-40">
                               {new Date(test.date).toLocaleDateString()}
                             </div>
                           </div>
                         )}
                       </motion.div>
                     );
                  })
                )
              )}
            </div>
          </div>

          </motion.div>
        </AnimatePresence>

        {/* Spacer to push chat to bottom if it's short */}
        <div className="flex-1 min-h-[1rem]" />

        {/* Chat Messages */}
        <div className="flex flex-col gap-4 w-full max-w-md mx-auto pb-52 pt-0">
          {messages.map((msg) => (
            <div key={msg.id}>
              {msg.role === "user" ? (
                <div className={cn("max-w-[80%] rounded-2xl rounded-br-sm px-4 py-3 text-white shadow-sm backdrop-blur-md animate-in slide-in-from-bottom-2 fade-in duration-300 self-end ml-auto transition-colors", selectedRole === "capybara" ? "bg-[#D97757]" : "bg-[#7B9BB3]")}>
                  {msg.content}
                </div>
              ) : (
                <AgentMessageBubble
                  message={msg}
                  onOpenGuide={onOpenGuide}
                  onStartActionCard={onStartActionCard}
                  onSkipActionCard={onSkipActionCard}
                />
              )}
            </div>
          ))}
        </div>
      </div>

      {/* Side: Explore Widget */}
      <button
        onClick={() => openHalfScreen("explore")}
        className="absolute right-4 top-[27rem] w-12 h-12 bg-white/40 backdrop-blur-md rounded-full flex items-center justify-center shadow-lg border border-white/50 animate-bounce z-20 hover:scale-105 transition-transform"
      >
        <span className="text-xl">🔮</span>
        <div className="absolute -top-1 -right-1 w-2.5 h-2.5 bg-rose-400 rounded-full border-2 border-white" />
      </button>

      {/* Bottom: Smart Suggestions & Input */}
      <div className={cn("absolute bottom-0 left-0 right-0 p-4 pt-12 z-20 pointer-events-none transition-colors duration-700", selectedRole === "capybara" ? "bg-gradient-to-t from-[#FFE8D6] via-[#FFE8D6]/80 to-transparent" : "bg-gradient-to-t from-[#DCE6F1] via-[#DCE6F1]/80 to-transparent")}>
        <div className="max-w-md mx-auto w-full flex flex-col gap-3 pointer-events-auto">
          {/* Smart Suggestions */}
          <AnimatePresence mode="popLayout" custom={slideDirection}>
            <motion.div 
               key={`suggestions-${selectedRole}`}
               custom={slideDirection}
               variants={animationVariants}
               initial="initial"
               animate="animate"
               exit="exit"
               className="flex gap-2 overflow-x-auto pb-1 scrollbar-hide"
            >
              {currentConfig.quickQueries.map((query, index) => (
                <button
                  key={`q-${index}`}
                  onClick={() => onSendMessage(query)}
                  className="whitespace-nowrap px-4 py-2 bg-white/40 backdrop-blur-md rounded-full text-sm font-medium text-slate-600 shadow-sm border border-white/40 hover:bg-white/60 transition-colors"
                >
                  {query}
                </button>
              ))}
              {currentConfig.tools.map((tool, index) => (
                <button
                  key={`tool-${index}`}
                  onClick={() => onStartActionCard(tool.card)}
                  className="whitespace-nowrap px-4 py-2 bg-white/60 backdrop-blur-md rounded-full text-sm font-medium text-slate-600 shadow-sm border border-white/50 hover:bg-white/80 transition-colors"
                >
                  {tool.icon} {tool.label}
                </button>
              ))}
            </motion.div>
          </AnimatePresence>

          {/* Chat Input Bar */}
          <div className="flex items-center gap-2 bg-white/80 backdrop-blur-xl p-2 rounded-full shadow-md border border-white/60">
            <button
              onClick={() => openHalfScreen("report")}
              className="w-10 h-10 flex items-center justify-center rounded-full text-slate-500 hover:bg-slate-100/50 transition-colors"
            >
              <Plus className="w-5 h-5" />
            </button>
            <input
              type="text"
              value={inputText}
              onChange={(e) => setInputText(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && handleSend()}
              placeholder="和我说说心里话..."
              className="flex-1 bg-transparent border-none outline-none text-slate-700 placeholder-slate-400 px-2"
            />
            {inputText ? (
              <button
                onClick={handleSend}
                className={cn("w-10 h-10 flex items-center justify-center rounded-full text-white shadow-sm transition-colors", selectedRole === "capybara" ? "bg-[#D97757] hover:bg-[#C26344]" : "bg-[#7B9BB3] hover:bg-[#6A8AA2]")}
              >
                <Send className="w-4 h-4 ml-1" />
              </button>
            ) : (
              <button
                onClick={() => { const msg = '语音输入即将推出，敬请期待！'; alert(msg); }}
                className="w-10 h-10 flex items-center justify-center rounded-full text-slate-500 hover:bg-slate-100/50 transition-colors"
              >
                <Mic className="w-5 h-5" />
              </button>
            )}
          </div>
        </div>
      </div>

      {/* Storybook Overlay */}
      <AnimatePresence>
        {isStorybookOpen && (
          <StorybookOverlay 
            records={moodRecords} 
            onClose={() => setIsStorybookOpen(false)} 
          />
        )}
      </AnimatePresence>
    </div>
  );
}
