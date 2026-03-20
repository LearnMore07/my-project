import { useEffect, useState } from "react";
import { BookOpen, FileText, X } from "lucide-react";
import { fetchGuideNode, type Guide } from "../../api";

interface GuideReaderProps {
  guide: Guide;
  initialPage?: number;
  nodeId?: string;
  onClose: () => void;
}

export function GuideReader({ guide, initialPage, nodeId, onClose }: GuideReaderProps) {
  const [nodeContent, setNodeContent] = useState<string>("");
  const [loadingNode, setLoadingNode] = useState(false);

  useEffect(() => {
    let cancelled = false;
    async function loadNode() {
      if (!nodeId) {
        setNodeContent("");
        return;
      }
      setLoadingNode(true);
      try {
        const node = await fetchGuideNode(guide.id, nodeId);
        if (!cancelled) {
          setNodeContent(node.content);
        }
      } catch {
        if (!cancelled) {
          setNodeContent("当前引用节点加载失败，请稍后重试。");
        }
      } finally {
        if (!cancelled) {
          setLoadingNode(false);
        }
      }
    }
    loadNode();
    return () => {
      cancelled = true;
    };
  }, [guide.id, nodeId]);

  const page = initialPage && initialPage > 0 ? initialPage : 1;
  const iframeUrl = `${guide.file_url}#page=${page}`;

  return (
    <div className="flex h-full flex-col bg-slate-50">
      <div className="sticky top-0 z-10 flex items-center justify-between border-b border-slate-100 bg-slate-50 px-5 pb-4">
        <h2 className="flex items-center gap-2 text-xl font-bold text-slate-800">
          <BookOpen className="h-5 w-5 text-indigo-500" />
          心理指南阅读
        </h2>
        <button
          onClick={onClose}
          className="-mr-2 rounded-full p-2 text-slate-400 transition-colors hover:bg-slate-200"
        >
          <X className="h-5 w-5" />
        </button>
      </div>

      <div className="flex flex-1 flex-col gap-3 overflow-y-auto px-5 pb-6">
        <div className="rounded-2xl border border-slate-100 bg-white p-4 shadow-sm">
          <div className="mb-1 text-base font-semibold text-slate-800">{guide.title}</div>
          <div className="text-xs text-slate-500">{guide.category ?? "心理指南"} · 定位到第 {page} 页</div>
        </div>

        {nodeId ? (
          <div className="rounded-2xl border border-emerald-100 bg-emerald-50/70 p-4 text-sm text-emerald-900">
            <div className="mb-1 flex items-center gap-2 font-medium">
              <FileText className="h-4 w-4" />
              本次聊天引用节点
            </div>
            <div className="whitespace-pre-wrap text-xs leading-relaxed text-emerald-800">
              {loadingNode ? "正在加载引用内容..." : nodeContent}
            </div>
          </div>
        ) : null}

        <div className="h-[56vh] overflow-hidden rounded-2xl border border-slate-200 bg-white">
          <iframe title={guide.title} src={iframeUrl} className="h-full w-full" />
        </div>
      </div>
    </div>
  );
}
