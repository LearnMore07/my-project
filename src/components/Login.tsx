import { useState } from "react";
import type { FormEvent } from "react";
import { Lock, UserRound } from "lucide-react";

interface LoginProps {
  onLogin: (studentId: string) => void;
}

const DEFAULT_STUDENT_ID = "2301410114";
const VALID_PASSWORD = "123456";
const VALID_STUDENT_IDS = new Set(["2301410114", "2308451077"]);

export function Login({ onLogin }: LoginProps) {
  const [studentId, setStudentId] = useState(DEFAULT_STUDENT_ID);
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault();
    const normalizedStudentId = studentId.trim();
    if (!VALID_STUDENT_IDS.has(normalizedStudentId) || password !== VALID_PASSWORD) {
      setError("学号或密码不正确");
      return;
    }
    setError("");
    onLogin(normalizedStudentId);
  };

  return (
    <div className="fixed inset-0 flex items-center justify-center bg-[#F8EFE5] px-5 font-sans text-slate-800">
      <div className="absolute inset-0 bg-[radial-gradient(circle_at_top_left,rgba(217,119,87,0.20),transparent_32%),radial-gradient(circle_at_bottom_right,rgba(59,130,246,0.14),transparent_30%)]" />
      <form
        onSubmit={handleSubmit}
        className="relative w-full max-w-sm rounded-[8px] border border-white/70 bg-white/78 p-6 shadow-2xl backdrop-blur-xl"
      >
        <div className="mb-7">
          <p className="text-sm font-semibold text-[#D97757]">学生登录</p>
          <h1 className="mt-2 text-2xl font-bold tracking-normal text-slate-900">心灵陪伴平台</h1>
        </div>

        <label className="mb-4 block">
          <span className="mb-2 block text-sm font-semibold text-slate-700">学号</span>
          <div className="flex items-center gap-3 rounded-[8px] border border-slate-200 bg-white px-3 py-3 shadow-sm">
            <UserRound className="h-5 w-5 text-slate-400" />
            <input
              value={studentId}
              onChange={(event) => setStudentId(event.target.value)}
              className="min-w-0 flex-1 bg-transparent text-base outline-none"
              inputMode="numeric"
              autoComplete="username"
            />
          </div>
        </label>

        <label className="mb-3 block">
          <span className="mb-2 block text-sm font-semibold text-slate-700">密码</span>
          <div className="flex items-center gap-3 rounded-[8px] border border-slate-200 bg-white px-3 py-3 shadow-sm">
            <Lock className="h-5 w-5 text-slate-400" />
            <input
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              className="min-w-0 flex-1 bg-transparent text-base outline-none"
              type="password"
              autoComplete="current-password"
              autoFocus
            />
          </div>
        </label>

        <div className="min-h-6 text-sm font-medium text-rose-600">{error}</div>

        <button
          type="submit"
          className="mt-2 w-full rounded-[8px] bg-[#D97757] px-4 py-3 font-semibold text-white shadow-lg shadow-[#D97757]/25 transition-colors hover:bg-[#C26344]"
        >
          登录
        </button>
      </form>
    </div>
  );
}
