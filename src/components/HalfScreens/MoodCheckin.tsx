import { useState, useRef, useEffect } from "react";
import { X, Send, Archive } from "lucide-react";
import { motion, AnimatePresence } from "motion/react";
import { cn } from "../../utils";
import { MoodRecord } from "../../App";

interface MoodCheckinProps {
  onClose: () => void;
  onSubmit: (record: Omit<MoodRecord, "id" | "date">) => void;
}

const BADGES = [
  { id: "joy", emoji: "😊", label: "喜悦", color: "#FDE68A" }, // Warm yellow
  { id: "blue", emoji: "😔", label: "忧郁", color: "#BFDBFE" }, // Calm blue
  { id: "fire", emoji: "😠", label: "愤怒", color: "#FECACA" }, // Brick red
  { id: "knot", emoji: "🤯", label: "焦虑", color: "#E9D5FF" }, // Gray purple
  { id: "leaf", emoji: "😐", label: "平静", color: "#A7F3D0" }, // Mint green
];

const MOOD_SCRIPTS: Record<string, { t1: string; t2: string; closing: string }> = {
  joy: {
    t1: "我看‘喜悦’今天来拜访你了。它给你带来了什么特别的礼物？",
    t2: "真美好。为了让这份感觉停留得更久一点，你打算做些什么呢？",
    closing: "把这份喜悦小心地收藏起来吧，它会成为你未来的力量。"
  },
  blue: {
    t1: "我看‘忧郁’今天来拜访你了。它是不是在提醒你需要休息了？",
    t2: "原来如此。那么在它试图笼罩你的时候，你有没有哪怕一秒钟，做出了照顾自己的选择？",
    closing: "允许自己偶尔下点小雨，我会在这里为你撑伞。"
  },
  fire: {
    t1: "我看‘愤怒’今天来拜访你了。它是为了保护你的什么边界不受侵犯？",
    t2: "原来如此。那么在它试图控制你的时候，你有没有哪怕一秒钟，做出了不一样的选择？",
    closing: "你的愤怒很有力量，谢谢你如此坦诚地面对它。"
  },
  knot: {
    t1: "我看‘焦虑’今天又来找你了。它在担心未来可能发生的什么事？",
    t2: "我听到了。在这些担忧中，有没有哪一小部分是你现在就可以掌控的？",
    closing: "慢慢来，一步一步走，你比你想象的更强大。"
  },
  leaf: {
    t1: "我看‘平静’今天来拜访你了。是什么让你拥有了这份难得的宁静？",
    t2: "真好。如果给这份平静画一个形状，你觉得它会是什么样子的？",
    closing: "这份宁静很珍贵，把它好好收藏在心里吧。"
  }
};

export function MoodCheckin({ onClose, onSubmit }: MoodCheckinProps) {
  const [selectedBadge, setSelectedBadge] = useState<string | null>(null);
  const [stage, setStage] = useState<0 | 1 | 2 | 3>(0);
  const [messages, setMessages] = useState<{role: 'agent'|'user', text: string}[]>([]);
  const [inputText, setInputText] = useState("");
  const messagesEndRef = useRef<HTMLDivElement>(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages, stage]);

  const handleSelectMood = (badgeId: string) => {
    setSelectedBadge(badgeId);
    setStage(1);
    setMessages([{ role: 'agent', text: MOOD_SCRIPTS[badgeId].t1 }]);
  };

  const handleSend = () => {
    if (!inputText.trim() || !selectedBadge) return;

    const newUserMsg = { role: 'user' as const, text: inputText.trim() };
    setMessages(prev => [...prev, newUserMsg]);
    setInputText("");

    if (stage === 1) {
      setStage(2);
      setTimeout(() => {
        setMessages(prev => [...prev, { role: 'agent', text: MOOD_SCRIPTS[selectedBadge].t2 }]);
      }, 800);
    } else if (stage === 2) {
      setStage(3);
      setTimeout(() => {
        setMessages(prev => [...prev, { role: 'agent', text: MOOD_SCRIPTS[selectedBadge].closing }]);
      }, 800);
    }
  };

  const handleSeal = () => {
    if (!selectedBadge) return;
    const userNotes = messages.filter(m => m.role === 'user').map(m => m.text).join('\n\n');
    const badge = BADGES.find(b => b.id === selectedBadge)!;
    
    onSubmit({
      mood: selectedBadge,
      color: badge.color,
      note: userNotes,
      aiResponse: MOOD_SCRIPTS[selectedBadge].closing
    });
  };

  const activeBadge = selectedBadge ? BADGES.find(b => b.id === selectedBadge) : null;

  return (
    <div className="flex flex-col h-full bg-[#F8FAFC]">
      {/* Header */}
      <div className="px-5 py-4 flex items-center justify-between shrink-0">
        {stage === 0 ? (
          <h2 className="text-lg font-bold text-slate-800">记录此刻</h2>
        ) : (
          <div className="flex items-center gap-3">
            <motion.div 
              layoutId={`badge-${selectedBadge}`}
              className="w-8 h-8 rounded-full flex items-center justify-center text-sm shadow-sm border border-white/50"
              style={{ backgroundColor: activeBadge?.color }}
            >
              {activeBadge?.emoji}
            </motion.div>
            <span className="text-sm font-semibold text-slate-700">与“{activeBadge?.label}”的对话</span>
          </div>
        )}
        <button
          onClick={onClose}
          className="p-2 -mr-2 text-slate-400 hover:bg-slate-200 rounded-full transition-colors"
        >
          <X className="w-5 h-5" />
        </button>
      </div>

      <div className="flex-1 overflow-hidden relative">
        <AnimatePresence mode="wait">
          {stage === 0 ? (
            <motion.div 
              key="selection"
              exit={{ opacity: 0, y: -20 }}
              className="h-full px-6 flex flex-col justify-center pb-12"
            >
              <h2 className="text-2xl font-bold text-slate-800 mb-2">
                此刻，哪位“访客”来到了你的心里？
              </h2>
              <p className="text-slate-500 text-sm mb-12">选择一个最符合你当前感受的徽章</p>

              <div className="flex justify-between items-center px-2">
                {BADGES.map((badge) => (
                  <motion.button
                    layoutId={`badge-${badge.id}`}
                    key={badge.id}
                    onClick={() => handleSelectMood(badge.id)}
                    className="w-14 h-14 rounded-full flex items-center justify-center text-2xl shadow-md hover:scale-110 transition-transform border-2 border-white/50 backdrop-blur-sm shrink-0"
                    style={{ backgroundColor: badge.color }}
                  >
                    {badge.emoji}
                  </motion.button>
                ))}
              </div>
            </motion.div>
          ) : (
            <motion.div 
              key="chat"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              className="h-full flex flex-col"
            >
              {/* Chat Messages */}
              <div className="flex-1 overflow-y-auto px-5 py-2 space-y-4 scrollbar-hide">
                <AnimatePresence>
                  {messages.map((msg, idx) => (
                    <motion.div
                      key={idx}
                      initial={{ opacity: 0, y: 10, scale: 0.95 }}
                      animate={{ opacity: 1, y: 0, scale: 1 }}
                      className={cn(
                        "max-w-[85%] rounded-2xl px-4 py-3 text-[15px] shadow-sm leading-relaxed",
                        msg.role === 'user' 
                          ? "bg-[#7B9BB3] text-white self-end rounded-br-sm ml-auto" 
                          : "bg-white text-slate-700 self-start rounded-bl-sm border border-slate-100"
                      )}
                    >
                      {msg.role === 'agent' && idx === messages.length - 1 && stage === 3 ? (
                        <div className="flex items-start gap-2">
                          <span className="text-[12px] mt-0.5 opacity-60">🐾</span>
                          <span className="italic font-medium text-[#5A7A93]">{msg.text}</span>
                        </div>
                      ) : (
                        msg.text
                      )}
                    </motion.div>
                  ))}
                </AnimatePresence>
                <div ref={messagesEndRef} className="h-4" />
              </div>

              {/* Input Area or Seal Button */}
              <div className="p-4 bg-white/50 backdrop-blur-md border-t border-slate-100 shrink-0">
                {stage < 3 ? (
                  <div className="flex items-center gap-2 bg-white p-2 rounded-full shadow-sm border border-slate-200">
                    <input
                      type="text"
                      value={inputText}
                      onChange={(e) => setInputText(e.target.value)}
                      onKeyDown={(e) => e.key === "Enter" && handleSend()}
                      placeholder="回复水豚..."
                      className="flex-1 bg-transparent border-none outline-none text-slate-700 placeholder-slate-400 px-3 text-sm"
                      autoFocus
                    />
                    <button
                      onClick={handleSend}
                      disabled={!inputText.trim()}
                      className="w-9 h-9 flex items-center justify-center rounded-full bg-[#7B9BB3] text-white disabled:opacity-50 disabled:bg-slate-300 transition-colors shrink-0"
                    >
                      <Send className="w-4 h-4 ml-0.5" />
                    </button>
                  </div>
                ) : (
                  <motion.button
                    initial={{ opacity: 0, y: 20 }}
                    animate={{ opacity: 1, y: 0 }}
                    onClick={handleSeal}
                    className="w-full py-3.5 bg-slate-800 text-white rounded-2xl font-medium shadow-md flex items-center justify-center gap-2 hover:bg-slate-700 transition-colors"
                  >
                    <Archive className="w-5 h-5" />
                    封存卡片
                  </motion.button>
                )}
              </div>
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </div>
  );
}
