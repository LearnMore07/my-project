import { ArrowLeft } from "lucide-react";

interface StudentProfileFrameProps {
  closeProfile: () => void;
  studentId: string;
}

const PROFILE_PATHS: Record<string, string> = {
  "2301410114": "/student-profile-2301410114.html",
  "2308451077": "/student-profile-2308451077.html",
};

export function StudentProfileFrame({ closeProfile, studentId }: StudentProfileFrameProps) {
  const profilePath = PROFILE_PATHS[studentId] ?? PROFILE_PATHS["2301410114"];

  return (
    <div className="flex h-full w-full flex-col bg-[#f4f7fb]">
      <div className="flex h-14 shrink-0 items-center gap-3 border-b border-slate-200 bg-white/90 px-4 shadow-sm backdrop-blur">
        <button
          onClick={closeProfile}
          className="flex h-9 w-9 items-center justify-center rounded-[8px] text-slate-600 transition-colors hover:bg-slate-100"
          aria-label="返回对话"
        >
          <ArrowLeft className="h-5 w-5" />
        </button>
        <h1 className="text-base font-bold text-slate-900">心灵档案</h1>
      </div>
      <iframe
        title="心灵档案"
        src={profilePath}
        className="h-full w-full flex-1 border-0"
      />
    </div>
  );
}
