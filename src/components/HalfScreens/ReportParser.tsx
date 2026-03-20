import { useState } from "react";
import { FileText, UploadCloud, CheckCircle2, X } from "lucide-react";
import { uploadReport } from "../../api";

interface ReportParserProps {
  onClose: () => void;
  userId: string;
  onComplete?: (summary: string) => void;
}

export function ReportParser({ onClose, userId, onComplete }: ReportParserProps) {
  const [status, setStatus] = useState<"idle" | "uploading" | "parsing" | "done" | "failed">("idle");
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [summary, setSummary] = useState("");
  const [error, setError] = useState("");

  const handleUpload = async () => {
    if (!selectedFile) {
      return;
    }
    setError("");
    setStatus("uploading");
    try {
      setStatus("parsing");
      const result = await uploadReport(userId, selectedFile.name, selectedFile);
      const parsedSummary = String(result.parsed_summary ?? "报告解析完成。");
      setSummary(parsedSummary);
      setStatus("done");
    } catch {
      setStatus("failed");
      setError("上传或解析失败，请检查后端与 PocketBase 配置");
    }
  };

  const handleComplete = () => {
    if (onComplete) {
      onComplete(summary || "完成一次报告解析。");
      return;
    }
    onClose();
  };

  return (
    <div className="flex flex-col h-full bg-slate-50">
      <div className="px-5 pb-4 flex items-center justify-between sticky top-0 bg-slate-50 z-10">
        <h2 className="text-xl font-bold flex items-center gap-2 text-slate-800">
          <FileText className="w-5 h-5 text-purple-500" />
          报告解析器
        </h2>
        <button
          onClick={onClose}
          className="p-2 -mr-2 text-slate-400 hover:bg-slate-200 rounded-full transition-colors"
        >
          <X className="w-5 h-5" />
        </button>
      </div>

      <div className="px-5 pb-8 flex-1 flex flex-col items-center justify-center">
        {status === "idle" && (
          <div className="w-full max-w-sm space-y-4">
            <label className="w-full aspect-video bg-white rounded-3xl border-2 border-dashed border-slate-200 hover:border-purple-400 hover:bg-purple-50 transition-all flex flex-col items-center justify-center cursor-pointer group">
              <div className="w-16 h-16 bg-purple-100 text-purple-500 rounded-full flex items-center justify-center mb-4 group-hover:scale-110 transition-transform">
                <UploadCloud className="w-8 h-8" />
              </div>
              <p className="font-semibold text-slate-700 mb-1">点击选择心理量表/诊断书</p>
              <p className="text-xs text-slate-400">支持 JPG, PNG, PDF, TXT</p>
              <input
                type="file"
                accept=".pdf,.txt,.png,.jpg,.jpeg"
                className="hidden"
                onChange={(e) => {
                  const file = e.target.files?.[0] ?? null;
                  setSelectedFile(file);
                }}
              />
            </label>
            {selectedFile ? (
              <div className="rounded-xl bg-white border border-slate-200 px-3 py-2 text-sm text-slate-600">
                已选择：{selectedFile.name}
              </div>
            ) : null}
            <button
              onClick={handleUpload}
              disabled={!selectedFile}
              className="w-full rounded-2xl bg-purple-500 px-4 py-3 text-sm font-semibold text-white disabled:bg-slate-300"
            >
              上传并解析
            </button>
          </div>
        )}

        {(status === "uploading" || status === "parsing") && (
          <div className="flex flex-col items-center animate-in fade-in zoom-in duration-500">
            <div className="relative w-32 h-32 flex items-center justify-center mb-6">
              <div className="absolute inset-0 border-4 border-slate-100 rounded-full" />
              <div className="absolute inset-0 border-4 border-purple-500 rounded-full border-t-transparent animate-spin" />
              <FileText className="w-10 h-10 text-purple-500 animate-pulse" />
            </div>
            <h3 className="text-xl font-bold text-slate-800 mb-2">AI 正在解析报告...</h3>
            <p className="text-sm text-slate-500 text-center max-w-xs">正在将专业名词转化为大白话，马上就好</p>
          </div>
        )}

        {status === "failed" && (
          <div className="w-full max-w-sm rounded-2xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-600">
            {error || "解析失败"}
          </div>
        )}

        {status === "done" && (
          <div className="flex w-full max-w-sm flex-col items-center animate-in fade-in zoom-in duration-500">
            <div className="w-24 h-24 bg-emerald-100 text-emerald-500 rounded-full flex items-center justify-center mb-6 shadow-lg shadow-emerald-500/20">
              <CheckCircle2 className="w-12 h-12" />
            </div>
            <h3 className="text-xl font-bold text-slate-800 mb-2">解析完成！</h3>
            <div className="w-full rounded-xl border border-slate-200 bg-white px-4 py-3 text-sm text-slate-600 whitespace-pre-wrap">
              {summary || "报告解析完成。"}
            </div>
            <button
              onClick={handleComplete}
              className="mt-6 w-full rounded-xl bg-purple-500 px-4 py-3 text-sm font-semibold text-white transition-colors hover:bg-purple-600"
            >
              完成并返回对话
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
