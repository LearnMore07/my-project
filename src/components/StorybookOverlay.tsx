import { X } from "lucide-react";
import { motion } from "motion/react";
import { cn } from "../utils";
import { MoodRecord } from "../App";

interface StorybookOverlayProps {
  records: MoodRecord[];
  onClose: () => void;
}

const MOOD_LABELS: Record<string, { emoji: string; title: string }> = {
  joy: { emoji: "😊", title: "喜悦" },
  blue: { emoji: "😔", title: "忧郁" },
  fire: { emoji: "😠", title: "愤怒" },
  knot: { emoji: "🤯", title: "焦虑" },
  leaf: { emoji: "😐", title: "平静" },
};

export function StorybookOverlay({ records, onClose }: StorybookOverlayProps) {
  return (
    <div className="fixed inset-0 z-50 flex flex-col items-center">
      {/* Backdrop */}
      <motion.div 
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        exit={{ opacity: 0 }}
        className="absolute inset-0 bg-slate-900/20 backdrop-blur-md"
        onClick={onClose}
      />
      
      {/* Close Button */}
      <motion.button 
        initial={{ opacity: 0, scale: 0.8 }}
        animate={{ opacity: 1, scale: 1 }}
        exit={{ opacity: 0, scale: 0.8 }}
        onClick={onClose}
        className="absolute top-12 right-6 z-10 w-10 h-10 bg-white/30 backdrop-blur-md rounded-full flex items-center justify-center text-slate-700 shadow-sm border border-white/40 hover:bg-white/50 transition-colors"
      >
        <X className="w-5 h-5" />
      </motion.button>

      {/* Scrollable List */}
      <div className="relative w-full h-full overflow-y-auto pt-28 pb-20 px-6 flex flex-col items-center gap-5 scrollbar-hide">
        {records.map((record, index) => {
          const moodInfo = MOOD_LABELS[record.mood] || MOOD_LABELS.leaf;
          
          return (
            <motion.div 
              layoutId={`card-${record.id}`}
              key={record.id}
              className="w-full max-w-[260px] bg-white/50 backdrop-blur-xl border border-white/60 shadow-lg rounded-3xl p-5 flex flex-col gap-3"
              style={{ 
                boxShadow: `0 10px 40px -10px ${record.color}40`,
                borderLeft: `4px solid ${record.color}`
              }}
            >
              <motion.div layoutId={`card-content-${record.id}`} className="flex flex-col gap-3">
                {/* Header */}
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <div className="w-8 h-8 rounded-full flex items-center justify-center text-lg shadow-inner border border-white/50" style={{ backgroundColor: record.color }}>
                      {moodInfo.emoji}
                    </div>
                    <span className="text-sm font-semibold text-slate-700">{moodInfo.title}</span>
                  </div>
                  <span className="text-[11px] font-medium text-slate-500 bg-white/40 px-2 py-1 rounded-full">
                    {new Date(record.date).toLocaleDateString("zh-CN", { month: "short", day: "numeric" })}
                  </span>
                </div>
                
                {/* User Note */}
                {record.note && (
                  <p className="text-sm text-slate-700 leading-relaxed mt-1 whitespace-pre-wrap">
                    {record.note}
                  </p>
                )}
                
                {/* AI Response */}
                {record.aiResponse && (
                  <div className="pt-3 mt-1 border-t border-white/40">
                    <div className="flex items-start gap-2">
                      <span className="text-[10px] mt-0.5 opacity-60">🐾</span>
                      <p className="text-[13px] text-[#5A7A93] leading-relaxed italic font-medium">
                        {record.aiResponse}
                      </p>
                    </div>
                  </div>
                )}
              </motion.div>
            </motion.div>
          );
        })}
      </div>
    </div>
  );
}
