import { useEffect, useMemo, useRef, useState } from "react";
import { CheckCircle2, MoonStar, Pause, Play, Wind, X } from "lucide-react";
import { cn } from "../../utils";

type PracticeMode = "breathing" | "sleep";

interface AudioPlayerProps {
  onClose: () => void;
  mode?: PracticeMode;
  onComplete?: (summary: string, extra?: Record<string, unknown>) => void;
}

interface BreathingPhase {
  label: string;
  seconds: number;
}

interface SleepStep {
  id: string;
  label: string;
  done: boolean;
}

const BREATHING_PHASES: BreathingPhase[] = [
  { label: "吸气", seconds: 4 },
  { label: "停留", seconds: 2 },
  { label: "呼气", seconds: 6 },
  { label: "停留", seconds: 2 },
];

const INITIAL_SLEEP_STEPS: SleepStep[] = [
  { id: "screen", label: "放下手机，关闭高刺激内容", done: false },
  { id: "light", label: "调暗灯光，准备舒适睡眠环境", done: false },
  { id: "body", label: "做一次全身放松扫描", done: false },
];

const MODE_CONFIG: Record<
  PracticeMode,
  {
    title: string;
    subtitle: string;
    durationSeconds: number;
    coverSeed: string;
    completeLabel: string;
  }
> = {
  breathing: {
    title: "2 分钟呼吸引导",
    subtitle: "跟随节律，让身体从紧绷转为稳定",
    durationSeconds: 120,
    coverSeed: "breathing-waves",
    completeLabel: "完成呼吸并返回对话",
  },
  sleep: {
    title: "睡前安定流程",
    subtitle: "降速、放松、进入睡眠前状态",
    durationSeconds: 300,
    coverSeed: "sleep-night",
    completeLabel: "完成睡前流程并返回对话",
  },
};

function formatClock(seconds: number): string {
  const mins = Math.floor(seconds / 60);
  const secs = seconds % 60;
  return `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
}

export function AudioPlayer({ onClose, onComplete, mode = "breathing" }: AudioPlayerProps) {
  const resolvedMode: PracticeMode = mode === "sleep" ? "sleep" : "breathing";
  const config = MODE_CONFIG[resolvedMode];
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const [isPlaying, setIsPlaying] = useState(true);
  const [remainingSeconds, setRemainingSeconds] = useState(config.durationSeconds);
  const [breathingState, setBreathingState] = useState({
    phaseIndex: 0,
    phaseRemaining: BREATHING_PHASES[0].seconds,
    completedCycles: 0,
  });
  const [sleepSteps, setSleepSteps] = useState<SleepStep[]>(INITIAL_SLEEP_STEPS);

  useEffect(() => {
    setRemainingSeconds(config.durationSeconds);
    setIsPlaying(true);
    setBreathingState({
      phaseIndex: 0,
      phaseRemaining: BREATHING_PHASES[0].seconds,
      completedCycles: 0,
    });
    setSleepSteps(INITIAL_SLEEP_STEPS);
  }, [config.durationSeconds, resolvedMode]);

  useEffect(() => {
    const audio = new Audio(
      "https://actions.google.com/sounds/v1/water/waves_crashing_on_rock_beach.ogg",
    );
    audio.loop = true;
    audioRef.current = audio;
    audio.play().catch(() => {
      setIsPlaying(false);
    });
    return () => {
      audio.pause();
      audio.src = "";
    };
  }, []);

  useEffect(() => {
    const audio = audioRef.current;
    if (!audio) {
      return;
    }
    if (isPlaying) {
      audio.play().catch(() => {
        setIsPlaying(false);
      });
      return;
    }
    audio.pause();
  }, [isPlaying]);

  useEffect(() => {
    if (!isPlaying || remainingSeconds <= 0) {
      return;
    }
    const timer = window.setInterval(() => {
      setRemainingSeconds((prev) => (prev <= 1 ? 0 : prev - 1));
      if (resolvedMode === "breathing") {
        setBreathingState((prev) => {
          if (prev.phaseRemaining > 1) {
            return { ...prev, phaseRemaining: prev.phaseRemaining - 1 };
          }
          const nextPhaseIndex = (prev.phaseIndex + 1) % BREATHING_PHASES.length;
          return {
            phaseIndex: nextPhaseIndex,
            phaseRemaining: BREATHING_PHASES[nextPhaseIndex].seconds,
            completedCycles: nextPhaseIndex === 0 ? prev.completedCycles + 1 : prev.completedCycles,
          };
        });
      }
    }, 1000);

    return () => {
      window.clearInterval(timer);
    };
  }, [isPlaying, remainingSeconds, resolvedMode]);

  useEffect(() => {
    if (remainingSeconds === 0) {
      setIsPlaying(false);
    }
  }, [remainingSeconds]);

  const elapsedSeconds = config.durationSeconds - remainingSeconds;
  const progress = (elapsedSeconds / config.durationSeconds) * 100;
  const phase = BREATHING_PHASES[breathingState.phaseIndex];
  const sleepDoneCount = useMemo(
    () => sleepSteps.filter((step) => step.done).length,
    [sleepSteps],
  );

  const togglePlay = () => {
    setIsPlaying((prev) => !prev);
  };

  const toggleSleepStep = (stepId: string) => {
    setSleepSteps((prev) =>
      prev.map((step) => (step.id === stepId ? { ...step, done: !step.done } : step)),
    );
  };

  const handleComplete = () => {
    if (resolvedMode === "breathing") {
      const summary = `完成呼吸引导 ${formatClock(elapsedSeconds)}，共进行 ${breathingState.completedCycles} 轮节律循环。`;
      onComplete?.(summary, {
        mode: resolvedMode,
        elapsed_seconds: elapsedSeconds,
        cycles: breathingState.completedCycles,
      });
      return;
    }
    const summary = `完成睡前安定流程，已完成 ${sleepDoneCount}/${sleepSteps.length} 个步骤，放松时长 ${formatClock(elapsedSeconds)}。`;
    onComplete?.(summary, {
      mode: resolvedMode,
      elapsed_seconds: elapsedSeconds,
      completed_steps: sleepDoneCount,
      total_steps: sleepSteps.length,
    });
  };

  return (
    <div className="relative flex h-full flex-col overflow-hidden bg-slate-900 text-white">
      <div className="absolute inset-0 z-0">
        <img
          src={`https://picsum.photos/seed/${config.coverSeed}/800/1200`}
          alt="Practice background"
          className="h-full w-full object-cover opacity-35"
          referrerPolicy="no-referrer"
        />
        <div className="absolute inset-0 bg-gradient-to-b from-slate-900/40 via-slate-900/75 to-slate-950" />
      </div>

      <div className="relative z-10 flex items-center justify-between px-5 py-4">
        <h2 className="flex items-center gap-2 text-lg font-medium text-white/90">
          {resolvedMode === "breathing" ? (
            <Wind className="h-5 w-5 text-cyan-300" />
          ) : (
            <MoonStar className="h-5 w-5 text-indigo-300" />
          )}
          {config.title}
        </h2>
        <button
          onClick={onClose}
          className="rounded-full p-2 text-white/50 transition-colors hover:bg-white/10 hover:text-white"
        >
          <X className="h-5 w-5" />
        </button>
      </div>

      <div className="relative z-10 flex flex-1 flex-col overflow-y-auto px-6 pb-16">
        <div className="mb-5 text-sm text-white/70">{config.subtitle}</div>

        <div className="mb-6 flex flex-col items-center justify-center">
          <div
            className={cn(
              "mb-4 flex h-44 w-44 items-center justify-center rounded-full border border-white/20 bg-white/10 text-center backdrop-blur-sm transition-transform duration-700",
              isPlaying ? "scale-100" : "scale-95",
            )}
          >
            {resolvedMode === "breathing" ? (
              <div>
                <div className="text-2xl font-semibold">{phase.label}</div>
                <div className="mt-1 text-sm text-cyan-200">{breathingState.phaseRemaining}s</div>
              </div>
            ) : (
              <div>
                <div className="text-2xl font-semibold">慢慢放松</div>
                <div className="mt-1 text-sm text-indigo-200">跟随呼吸，准备入睡</div>
              </div>
            )}
          </div>

          <div className="mb-2 text-3xl font-mono tracking-tight">{formatClock(remainingSeconds)}</div>
          {resolvedMode === "breathing" ? (
            <div className="text-xs text-cyan-200">已完成循环：{breathingState.completedCycles} 轮</div>
          ) : (
            <div className="text-xs text-indigo-200">
              睡前步骤：{sleepDoneCount}/{sleepSteps.length}
            </div>
          )}
        </div>

        {resolvedMode === "sleep" ? (
          <div className="mb-6 space-y-2 rounded-2xl border border-white/15 bg-white/5 p-4">
            <h3 className="text-sm font-semibold text-white/85">睡前安定清单</h3>
            {sleepSteps.map((step) => (
              <button
                key={step.id}
                onClick={() => toggleSleepStep(step.id)}
                className="flex w-full items-center gap-2 rounded-xl px-3 py-2 text-left transition-colors hover:bg-white/10"
              >
                <CheckCircle2
                  className={cn(
                    "h-4 w-4 shrink-0",
                    step.done ? "text-emerald-300" : "text-white/40",
                  )}
                />
                <span className={cn("text-sm", step.done ? "text-white/70 line-through" : "text-white/90")}>
                  {step.label}
                </span>
              </button>
            ))}
          </div>
        ) : (
          <div className="mb-6 rounded-2xl border border-white/15 bg-white/5 p-4 text-sm text-white/80">
            建议跟随提示呼吸，吸气时缓慢扩张腹部，呼气时放松肩颈，优先让节律稳定下来。
          </div>
        )}

        <div className="mb-6">
          <div className="mb-2 flex items-center justify-between text-xs text-white/70">
            <span>进度</span>
            <span>{Math.round(progress)}%</span>
          </div>
          <div className="h-1.5 overflow-hidden rounded-full bg-white/10">
            <div className="h-full bg-cyan-300 transition-all duration-300" style={{ width: `${progress}%` }} />
          </div>
        </div>

        <div className="mt-auto space-y-3">
          <button
            onClick={togglePlay}
            className="flex w-full items-center justify-center gap-2 rounded-xl bg-white px-4 py-3 font-semibold text-slate-900 transition-transform hover:scale-[1.01]"
          >
            {isPlaying ? <Pause className="h-5 w-5" /> : <Play className="h-5 w-5 ml-0.5" />}
            {isPlaying ? "暂停" : "继续"}
          </button>
          {onComplete ? (
            <button
              onClick={handleComplete}
              className="w-full rounded-xl bg-cyan-500 px-4 py-3 text-sm font-semibold text-white transition-colors hover:bg-cyan-600"
            >
              {config.completeLabel}
            </button>
          ) : null}
        </div>
      </div>
    </div>
  );
}
