import { useMemo, useState } from "react";
import { ArrowLeft, CheckCircle2, Lightbulb, X } from "lucide-react";
import { cn } from "../../utils";

interface ProblemSolvingCardProps {
  onClose: () => void;
  onComplete?: (summary: string, extra?: Record<string, unknown>) => void;
}

const TOTAL_STEPS = 4;

export function ProblemSolvingCard({ onClose, onComplete }: ProblemSolvingCardProps) {
  const [step, setStep] = useState(0);
  const [problem, setProblem] = useState("");
  const [controllablePart, setControllablePart] = useState("");
  const [goal24h, setGoal24h] = useState("");
  const [options, setOptions] = useState(["", "", ""]);
  const [selectedOptionIndex, setSelectedOptionIndex] = useState<number | null>(null);
  const [firstAction, setFirstAction] = useState("");
  const [actionTime, setActionTime] = useState("今天晚上");
  const [backupPlan, setBackupPlan] = useState("");

  const progress = ((step + 1) / TOTAL_STEPS) * 100;

  const canNext = useMemo(() => {
    if (step === 0) {
      return problem.trim().length >= 8;
    }
    if (step === 1) {
      return controllablePart.trim().length >= 6 && goal24h.trim().length >= 6;
    }
    if (step === 2) {
      const validOptions = options.map((item) => item.trim()).filter(Boolean);
      if (selectedOptionIndex === null) {
        return false;
      }
      return validOptions.length >= 2 && options[selectedOptionIndex].trim().length > 0;
    }
    if (step === 3) {
      return firstAction.trim().length >= 4;
    }
    return false;
  }, [controllablePart, firstAction, goal24h, options, problem, selectedOptionIndex, step]);

  const nextStep = () => {
    if (!canNext) {
      return;
    }
    setStep((prev) => Math.min(TOTAL_STEPS - 1, prev + 1));
  };

  const prevStep = () => {
    setStep((prev) => Math.max(0, prev - 1));
  };

  const updateOption = (index: number, value: string) => {
    setOptions((prev) => prev.map((item, idx) => (idx === index ? value : item)));
  };

  const finish = () => {
    if (!canNext) {
      return;
    }
    const selectedOption = selectedOptionIndex !== null ? options[selectedOptionIndex].trim() : "";
    const summary = `完成问题拆解：将“${problem.trim().slice(0, 28)}”收敛为“${goal24h.trim().slice(0, 20)}”，选择方案“${selectedOption.slice(0, 20)}”，并计划在${actionTime}先做“${firstAction.trim().slice(0, 20)}”。`;
    onComplete?.(summary, {
      problem: problem.trim(),
      controllable_part: controllablePart.trim(),
      goal_24h: goal24h.trim(),
      selected_option: selectedOption,
      first_action: firstAction.trim(),
      action_time: actionTime,
      backup_plan: backupPlan.trim() || undefined,
    });
  };

  return (
    <div className="flex h-full flex-col bg-slate-50">
      <div className="sticky top-0 z-10 bg-slate-50 px-5 pb-4">
        <div className="mb-3 flex items-center justify-between">
          <div className="flex items-center gap-2">
            {step > 0 ? (
              <button
                onClick={prevStep}
                className="rounded-full p-1.5 text-slate-500 transition-colors hover:bg-slate-200"
              >
                <ArrowLeft className="h-4 w-4" />
              </button>
            ) : null}
            <h2 className="flex items-center gap-2 text-xl font-bold text-slate-800">
              <Lightbulb className="h-5 w-5 text-amber-500" />
              问题解决卡
            </h2>
          </div>
          <button
            onClick={onClose}
            className="rounded-full p-2 text-slate-400 transition-colors hover:bg-slate-200"
          >
            <X className="h-5 w-5" />
          </button>
        </div>
        <div className="mb-2 flex items-center justify-between text-xs text-slate-500">
          <span>
            第 {step + 1}/{TOTAL_STEPS} 步
          </span>
          <span>{Math.round(progress)}%</span>
        </div>
        <div className="h-1.5 overflow-hidden rounded-full bg-slate-200">
          <div
            className="h-full bg-amber-500 transition-all duration-300"
            style={{ width: `${progress}%` }}
          />
        </div>
      </div>

      <div className="flex-1 overflow-y-auto px-5 pb-6">
        {step === 0 ? (
          <section className="space-y-3 rounded-2xl bg-white p-4 shadow-sm">
            <h3 className="text-base font-semibold text-slate-800">1. 先把困扰说清楚</h3>
            <p className="text-sm text-slate-500">用一句具体描述，避免“我什么都不行”这种泛化表达。</p>
            <textarea
              value={problem}
              onChange={(event) => setProblem(event.target.value)}
              rows={6}
              placeholder="例：论文进度落后，我每次打开文档就逃避刷手机。"
              className="w-full resize-none rounded-xl border border-slate-200 px-3 py-2 text-sm text-slate-700 outline-none transition-colors focus:border-amber-400"
            />
          </section>
        ) : null}

        {step === 1 ? (
          <section className="space-y-4 rounded-2xl bg-white p-4 shadow-sm">
            <h3 className="text-base font-semibold text-slate-800">2. 缩小到可控范围</h3>
            <div>
              <label className="mb-1 block text-sm font-medium text-slate-600">我现在能控制的部分</label>
              <textarea
                value={controllablePart}
                onChange={(event) => setControllablePart(event.target.value)}
                rows={4}
                placeholder="例：先把论文第一节结构列出来，不管写得完不完美。"
                className="w-full resize-none rounded-xl border border-slate-200 px-3 py-2 text-sm text-slate-700 outline-none transition-colors focus:border-amber-400"
              />
            </div>
            <div>
              <label className="mb-1 block text-sm font-medium text-slate-600">24小时可达成的小目标</label>
              <input
                value={goal24h}
                onChange={(event) => setGoal24h(event.target.value)}
                placeholder="例：今晚 21:30 前完成论文第一节提纲。"
                className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm text-slate-700 outline-none transition-colors focus:border-amber-400"
              />
            </div>
          </section>
        ) : null}

        {step === 2 ? (
          <section className="space-y-4 rounded-2xl bg-white p-4 shadow-sm">
            <h3 className="text-base font-semibold text-slate-800">3. 生成方案并选一个</h3>
            <p className="text-sm text-slate-500">至少写两个方案，再选一个最容易马上执行的。</p>
            <div className="space-y-3">
              {options.map((option, index) => (
                <div key={index} className="flex items-center gap-2">
                  <button
                    onClick={() => setSelectedOptionIndex(index)}
                    className={cn(
                      "mt-0.5 rounded-full border p-1 transition-colors",
                      selectedOptionIndex === index
                        ? "border-amber-500 bg-amber-100 text-amber-600"
                        : "border-slate-300 text-slate-400",
                    )}
                  >
                    <CheckCircle2 className="h-4 w-4" />
                  </button>
                  <input
                    value={option}
                    onChange={(event) => updateOption(index, event.target.value)}
                    placeholder={`方案 ${index + 1}`}
                    className="flex-1 rounded-xl border border-slate-200 px-3 py-2 text-sm text-slate-700 outline-none transition-colors focus:border-amber-400"
                  />
                </div>
              ))}
            </div>
          </section>
        ) : null}

        {step === 3 ? (
          <section className="space-y-4 rounded-2xl bg-white p-4 shadow-sm">
            <h3 className="text-base font-semibold text-slate-800">4. 锁定 24 小时第一步</h3>
            <div>
              <label className="mb-1 block text-sm font-medium text-slate-600">我马上要做的第一步</label>
              <input
                value={firstAction}
                onChange={(event) => setFirstAction(event.target.value)}
                placeholder="例：打开文档并写出3条一级标题。"
                className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm text-slate-700 outline-none transition-colors focus:border-amber-400"
              />
            </div>
            <div>
              <label className="mb-1 block text-sm font-medium text-slate-600">执行时间</label>
              <select
                value={actionTime}
                onChange={(event) => setActionTime(event.target.value)}
                className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm text-slate-700 outline-none transition-colors focus:border-amber-400"
              >
                <option>今天下午</option>
                <option>今天晚上</option>
                <option>明天上午</option>
                <option>明天下午</option>
              </select>
            </div>
            <div>
              <label className="mb-1 block text-sm font-medium text-slate-600">如果卡住了，我的备选动作</label>
              <textarea
                value={backupPlan}
                onChange={(event) => setBackupPlan(event.target.value)}
                rows={3}
                placeholder="例：先做5分钟版本，只整理材料不写内容。"
                className="w-full resize-none rounded-xl border border-slate-200 px-3 py-2 text-sm text-slate-700 outline-none transition-colors focus:border-amber-400"
              />
            </div>
          </section>
        ) : null}
      </div>

      <div className="border-t border-slate-100 bg-white/80 px-5 py-4">
        {step < TOTAL_STEPS - 1 ? (
          <button
            onClick={nextStep}
            disabled={!canNext}
            className="w-full rounded-xl bg-amber-500 px-4 py-3 text-sm font-semibold text-white transition-colors disabled:bg-slate-300"
          >
            下一步
          </button>
        ) : (
          <button
            onClick={finish}
            disabled={!canNext}
            className="w-full rounded-xl bg-amber-500 px-4 py-3 text-sm font-semibold text-white transition-colors disabled:bg-slate-300"
          >
            完成并返回对话
          </button>
        )}
      </div>
    </div>
  );
}
