import { useState, useEffect } from "react";
import {
  Target,
  CheckCircle2,
  Circle,
  Play,
  Pause,
  RotateCcw,
  X,
} from "lucide-react";
import { cn } from "../../utils";

interface BehaviorTrainingProps {
  onClose: () => void;
  onComplete?: (summary: string) => void;
}

export function BehaviorTraining({ onClose, onComplete }: BehaviorTrainingProps) {
  const [timeLeft, setTimeLeft] = useState(25 * 60);
  const [isActive, setIsActive] = useState(false);
  const [habits, setHabits] = useState([
    { id: 1, text: "喝一杯水", completed: false },
    { id: 2, text: "远离手机 10 分钟", completed: false },
    { id: 3, text: "深呼吸 3 次", completed: true },
  ]);

  useEffect(() => {
    let interval: NodeJS.Timeout;
    if (isActive && timeLeft > 0) {
      interval = setInterval(() => {
        setTimeLeft((time) => time - 1);
      }, 1000);
    } else if (timeLeft === 0) {
      setIsActive(false);
      // Play sound or show notification here
    }
    return () => clearInterval(interval);
  }, [isActive, timeLeft]);

  const toggleTimer = () => setIsActive(!isActive);
  const resetTimer = () => {
    setIsActive(false);
    setTimeLeft(25 * 60);
  };

  const toggleHabit = (id: number) => {
    setHabits(
      habits.map((h) => (h.id === id ? { ...h, completed: !h.completed } : h)),
    );
  };

  const formatTime = (seconds: number) => {
    const mins = Math.floor(seconds / 60);
    const secs = seconds % 60;
    return `${mins.toString().padStart(2, "0")}:${secs.toString().padStart(2, "0")}`;
  };

  const handleComplete = () => {
    const completed = habits.filter((habit) => habit.completed).length;
    const summary = `完成 ${completed}/${habits.length} 个微习惯，剩余专注计时 ${formatTime(timeLeft)}。`;
    onComplete?.(summary);
  };

  return (
    <div className="flex flex-col h-full bg-slate-50">
      <div className="px-5 pb-4 flex items-center justify-between sticky top-0 bg-slate-50 z-10">
        <h2 className="text-xl font-bold flex items-center gap-2 text-slate-800">
          <Target className="w-5 h-5 text-emerald-500" />
          行为训练打卡台
        </h2>
        <button
          onClick={onClose}
          className="p-2 -mr-2 text-slate-400 hover:bg-slate-200 rounded-full transition-colors"
        >
          <X className="w-5 h-5" />
        </button>
      </div>

      <div className="px-5 pb-8 space-y-8 overflow-y-auto">
        {/* Pomodoro Timer */}
        <section className="bg-white rounded-3xl p-6 shadow-sm border border-slate-100 flex flex-col items-center">
          <h3 className="font-semibold text-slate-700 mb-6">专注训练</h3>

          <div className="relative w-48 h-48 flex items-center justify-center mb-8">
            <svg
              className="absolute inset-0 w-full h-full -rotate-90"
              viewBox="0 0 100 100"
            >
              <circle
                cx="50"
                cy="50"
                r="45"
                fill="none"
                stroke="#f1f5f9"
                strokeWidth="4"
              />
              <circle
                cx="50"
                cy="50"
                r="45"
                fill="none"
                stroke="#10b981"
                strokeWidth="4"
                strokeDasharray="283"
                strokeDashoffset={283 - 283 * (timeLeft / (25 * 60))}
                className="transition-all duration-1000 ease-linear"
              />
            </svg>
            <div className="text-5xl font-mono font-light text-slate-800 tracking-tighter">
              {formatTime(timeLeft)}
            </div>
          </div>

          <div className="flex items-center gap-4">
            <button
              onClick={toggleTimer}
              className={cn(
                "w-14 h-14 rounded-full flex items-center justify-center shadow-md transition-transform hover:scale-105",
                isActive
                  ? "bg-rose-100 text-rose-500"
                  : "bg-emerald-500 text-white",
              )}
            >
              {isActive ? (
                <Pause className="w-6 h-6" />
              ) : (
                <Play className="w-6 h-6 ml-1" />
              )}
            </button>
            <button
              onClick={resetTimer}
              className="w-12 h-12 rounded-full bg-slate-100 text-slate-500 flex items-center justify-center hover:bg-slate-200 transition-colors"
            >
              <RotateCcw className="w-5 h-5" />
            </button>
          </div>
        </section>

        {/* Micro Habits */}
        <section>
          <div className="flex items-center justify-between mb-4">
            <h3 className="font-semibold text-slate-700">今日微习惯</h3>
            <span className="text-xs font-medium text-emerald-500 bg-emerald-50 px-2 py-1 rounded-full">
              {habits.filter((h) => h.completed).length}/{habits.length} 已完成
            </span>
          </div>

          <div className="space-y-3">
            {habits.map((habit) => (
              <button
                key={habit.id}
                onClick={() => toggleHabit(habit.id)}
                className={cn(
                  "w-full flex items-center gap-3 p-4 rounded-2xl border transition-all duration-300",
                  habit.completed
                    ? "bg-slate-50 border-slate-100 opacity-60"
                    : "bg-white border-slate-200 shadow-sm hover:border-emerald-200",
                )}
              >
                {habit.completed ? (
                  <CheckCircle2 className="w-6 h-6 text-emerald-500 shrink-0" />
                ) : (
                  <Circle className="w-6 h-6 text-slate-300 shrink-0" />
                )}
                <span
                  className={cn(
                    "font-medium text-left flex-1 transition-all",
                    habit.completed
                      ? "text-slate-400 line-through"
                      : "text-slate-700",
                  )}
                >
                  {habit.text}
                </span>
                {habit.completed && (
                  <span className="text-xs text-emerald-500 font-medium animate-in fade-in zoom-in duration-300">
                    +5 守护值
                  </span>
                )}
              </button>
            ))}
          </div>
        </section>

        <section>
          <button
            onClick={handleComplete}
            className="w-full rounded-2xl bg-emerald-500 px-4 py-3 text-sm font-semibold text-white shadow-sm transition-colors hover:bg-emerald-600"
          >
            完成并返回对话
          </button>
        </section>
      </div>
    </div>
  );
}
