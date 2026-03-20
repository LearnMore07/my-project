import { useEffect, useMemo, useState } from "react";
import {
  Calendar as CalendarIcon,
  Star,
  X,
} from "lucide-react";
import { cn } from "../../utils";
import { createCounselingBooking, fetchCounselingBookings } from "../../api";

interface CounselingProps {
  onClose: () => void;
  userId: string;
  onBooked?: () => void;
  embedded?: boolean;
}

const COUNSELORS = [
  {
    id: 1,
    name: "王老师",
    title: "资深心理咨询师",
    tags: ["情绪管理", "人际关系", "学业压力"],
    rating: 4.9,
    reviews: 128,
    avatar: "🧑‍⚕️",
  },
  {
    id: 2,
    name: "李老师",
    title: "心理学博士",
    tags: ["恋爱心理", "职业规划", "自我探索"],
    rating: 4.8,
    reviews: 96,
    avatar: "👩‍⚕️",
  },
];

const SLOT_DAYS = ["周一", "周二", "周三", "周四", "周五"];
const SLOT_TIMES = ["09:00", "10:30", "14:00", "15:30", "16:30"];

function generateSlotOptions(): string[] {
  const options: string[] = [];
  for (const day of SLOT_DAYS) {
    for (const time of SLOT_TIMES) {
      options.push(`${day} ${time}`);
    }
  }
  return options;
}

export function Counseling({ onClose, userId, onBooked, embedded }: CounselingProps) {
  const [selectedCounselor, setSelectedCounselor] = useState(COUNSELORS[0].id);
  const [selectedSlot, setSelectedSlot] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [bookings, setBookings] = useState<Array<Record<string, unknown>>>([]);
  const [error, setError] = useState("");

  const slotOptions = useMemo(() => generateSlotOptions(), []);

  const loadBookings = async () => {
    try {
      const items = await fetchCounselingBookings(userId);
      setBookings(items);
    } catch {
      setBookings([]);
    }
  };

  useEffect(() => {
    void loadBookings();
  }, [userId]);

  const bookedSlots = new Set(
    bookings
      .map((item) => (typeof item.slot === "string" ? item.slot : ""))
      .filter((slot) => slot),
  );

  const handleBook = async () => {
    if (!selectedSlot) {
      return;
    }
    const counselor = COUNSELORS.find((item) => item.id === selectedCounselor);
    if (!counselor) {
      return;
    }
    setSaving(true);
    setError("");
    try {
      const resp = await createCounselingBooking({
        user_id: userId,
        counselor_name: counselor.name,
        slot: selectedSlot,
        note: "来自演示前端预约",
      });
      if (!resp.ok) {
        throw new Error("booking failed");
      }
      await loadBookings();
      onBooked?.();
      setTimeout(() => {
        onClose();
      }, 300);
    } catch {
      setError("预约失败，请检查后端和 PocketBase 配置");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className={cn("flex flex-col", embedded ? "gap-6 animate-in fade-in slide-in-from-right-4 duration-300" : "h-full bg-slate-50")}>
      {!embedded && (
        <div className="px-5 pb-4 flex items-center justify-between sticky top-0 bg-slate-50 z-10">
          <h2 className="text-xl font-bold flex items-center gap-2 text-slate-800">
            <CalendarIcon className="w-5 h-5 text-blue-500" />
            专业咨询预约
          </h2>
          <button
            onClick={onClose}
            className="p-2 -mr-2 text-slate-400 hover:bg-slate-200 rounded-full transition-colors"
          >
            <X className="w-5 h-5" />
          </button>
        </div>
      )}

      <div className={cn(embedded ? "space-y-6" : "px-5 pb-24 space-y-6 overflow-y-auto")}>
        <section>
          <h3 className="font-semibold text-slate-700 mb-3">推荐咨询师</h3>
          <div className="flex gap-3 overflow-x-auto pb-2 scrollbar-hide -mx-5 px-5">
            {COUNSELORS.map((c) => (
              <button
                key={c.id}
                onClick={() => setSelectedCounselor(c.id)}
                className={cn(
                  "w-64 shrink-0 bg-white rounded-2xl p-4 text-left transition-all duration-300 border",
                  selectedCounselor === c.id
                    ? "border-blue-500 shadow-md ring-1 ring-blue-500/20"
                    : "border-slate-100 shadow-sm opacity-70 hover:opacity-100",
                )}
              >
                <div className="flex items-start gap-3 mb-3">
                  <div className="w-12 h-12 rounded-full bg-blue-50 text-xl flex items-center justify-center">
                    {c.avatar}
                  </div>
                  <div>
                    <h4 className="font-bold text-slate-800">{c.name}</h4>
                    <p className="text-xs text-slate-500">{c.title}</p>
                    <div className="flex items-center gap-1 mt-1 text-xs font-medium text-amber-500">
                      <Star className="w-3 h-3 fill-current" />
                      {c.rating}
                      <span className="text-slate-400 font-normal">({c.reviews}条评价)</span>
                    </div>
                  </div>
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {c.tags.map((tag) => (
                    <span
                      key={tag}
                      className="px-2 py-0.5 bg-slate-50 text-slate-600 rounded-md text-[10px] border border-slate-100"
                    >
                      {tag}
                    </span>
                  ))}
                </div>
              </button>
            ))}
          </div>
        </section>

        <section>
          <h3 className="font-semibold text-slate-700 mb-3">可预约时段（真实占用）</h3>
          <div className="grid grid-cols-2 gap-2">
            {slotOptions.map((slot) => {
              const isBooked = bookedSlots.has(slot);
              const isSelected = selectedSlot === slot;
              return (
                <button
                  key={slot}
                  disabled={isBooked}
                  onClick={() => setSelectedSlot(slot)}
                  className={cn(
                    "rounded-xl px-3 py-2 text-sm border transition-colors",
                    isBooked
                      ? "bg-slate-100 text-slate-400 border-slate-200 cursor-not-allowed"
                      : isSelected
                        ? "bg-blue-500 text-white border-blue-500"
                        : "bg-white text-slate-700 border-slate-200 hover:border-blue-300",
                  )}
                >
                  {slot}
                </button>
              );
            })}
          </div>
        </section>

        <section>
          <h3 className="font-semibold text-slate-700 mb-3">我的预约记录</h3>
          {bookings.length === 0 ? (
            <div className="rounded-xl border border-slate-200 bg-white px-4 py-3 text-sm text-slate-500">
              暂无预约记录
            </div>
          ) : (
            <div className="space-y-2">
              {bookings.slice(0, 6).map((booking) => (
                <div
                  key={String(booking.id)}
                  className="rounded-xl border border-slate-100 bg-white px-3 py-2 text-sm"
                >
                  <div className="font-medium text-slate-700">
                    {String(booking.counselor_name ?? "咨询师")}
                  </div>
                  <div className="text-xs text-slate-500 mt-1">{String(booking.slot ?? "")}</div>
                </div>
              ))}
            </div>
          )}
        </section>
      </div>

      <div className={cn(
        "bg-white p-4",
        embedded 
          ? "rounded-2xl border border-slate-100 shadow-sm mt-2" 
          : "absolute bottom-0 left-0 right-0 border-t border-slate-100 shadow-[0_-10px_20px_rgba(0,0,0,0.05)]"
      )}>
        {error ? <div className="mb-2 text-xs text-rose-500">{error}</div> : null}
        <button
          disabled={!selectedSlot || saving}
          onClick={handleBook}
          className={cn(
            "w-full py-3.5 rounded-2xl font-bold text-lg transition-all",
            selectedSlot && !saving
              ? "bg-blue-600 text-white shadow-lg shadow-blue-600/20 hover:bg-blue-700"
              : "bg-slate-100 text-slate-400 cursor-not-allowed",
          )}
        >
          {saving ? "提交中..." : selectedSlot ? `确认预约 ${selectedSlot}` : "请选择预约时间"}
        </button>
      </div>
    </div>
  );
}
