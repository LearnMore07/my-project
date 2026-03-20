import { useState } from "react";
import { ChevronDown, ChevronUp, FileText, Loader2, UserCircle } from "lucide-react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { ActionCard, Message, RetrievedDoc } from "../App";

interface AgentMessageBubbleProps {
  message: Message;
  onOpenGuide?: (doc: RetrievedDoc) => void;
  onStartActionCard?: (card: ActionCard) => void;
  onSkipActionCard?: (card: ActionCard) => void;
}

export function AgentMessageBubble({
  message,
  onOpenGuide,
  onStartActionCard,
  onSkipActionCard,
}: AgentMessageBubbleProps) {
  const [showProfile, setShowProfile] = useState(false);
  const [showDocs, setShowDocs] = useState(false);

  if (message.kind === "node") {
    const hasProfile = Boolean(message.profileRef?.content);
    const hasDocs = Boolean(message.retrievedDocs && message.retrievedDocs.length > 0);
    const expandable = hasProfile || hasDocs;
    const expanded = hasProfile ? showProfile : showDocs;
    const toggle = hasProfile ? () => setShowProfile(!showProfile) : () => setShowDocs(!showDocs);
    return (
      <div className="animate-in slide-in-from-bottom-2 fade-in flex max-w-[85%] flex-col gap-2 self-start duration-300">
        <div className="overflow-hidden rounded-2xl border border-slate-200/80 bg-white/80 shadow-sm backdrop-blur-sm">
          <button
            onClick={expandable ? toggle : undefined}
            className="flex w-full items-center justify-between px-3 py-2.5 text-left text-sm text-slate-700"
          >
            <div className="flex items-center gap-2">
              {message.nodeType === "profile_read" ? (
                <UserCircle className="h-4 w-4 text-slate-500" />
              ) : (
                <FileText className="h-4 w-4 text-slate-500" />
              )}
              <span>{message.content}</span>
              {message.nodeStatus === "running" && (
                <Loader2 className="h-3.5 w-3.5 animate-spin text-slate-400" />
              )}
            </div>
            {expandable ? (
              expanded ? (
                <ChevronUp className="h-3.5 w-3.5 text-slate-400" />
              ) : (
                <ChevronDown className="h-3.5 w-3.5 text-slate-400" />
              )
            ) : null}
          </button>
          {hasProfile && showProfile && (
            <div className="whitespace-pre-wrap border-t border-slate-100 px-3 pb-3 pt-2 text-xs leading-relaxed text-slate-600">
              {message.profileRef?.content}
            </div>
          )}
          {hasDocs && showDocs && (
            <div className="flex flex-col gap-2 border-t border-slate-100 px-3 pb-3 pt-2">
              {message.retrievedDocs?.map((doc) => (
                <button
                  key={doc.id}
                  onClick={() => onOpenGuide?.(doc)}
                  className="rounded-lg bg-slate-50 px-2.5 py-2 text-left text-xs text-slate-700 transition-colors hover:bg-slate-100"
                >
                  <div className="font-medium">{doc.title}</div>
                  {doc.snippet ? <div className="mt-0.5 text-slate-500">{doc.snippet}</div> : null}
                </button>
              ))}
            </div>
          )}
        </div>
      </div>
    );
  }

  const card = message.actionCard;
  const cardStatus = card?.status ?? "pending";
  const canAct = Boolean(card) && (cardStatus === "pending" || cardStatus === "in_progress");

  return (
    <div className="animate-in slide-in-from-bottom-2 fade-in flex max-w-[85%] flex-col gap-2 self-start duration-300">
      <div className="rounded-2xl rounded-bl-sm border border-white/50 bg-white/70 px-4 py-3 text-[15px] leading-relaxed text-slate-700 shadow-sm">
        <ReactMarkdown
          remarkPlugins={[remarkGfm]}
          components={{
            p: ({ children }) => <p className="mb-2 last:mb-0">{children}</p>,
            h3: ({ children }) => <h3 className="mb-2 mt-1 text-base font-semibold">{children}</h3>,
            h4: ({ children }) => <h4 className="mb-2 mt-1 text-[15px] font-semibold">{children}</h4>,
            ul: ({ children }) => <ul className="mb-2 list-disc space-y-1 pl-5">{children}</ul>,
            ol: ({ children }) => <ol className="mb-2 list-decimal space-y-1 pl-5">{children}</ol>,
            li: ({ children }) => <li>{children}</li>,
            strong: ({ children }) => <strong className="font-semibold text-slate-800">{children}</strong>,
            code: ({ children }) => (
              <code className="rounded bg-slate-100 px-1 py-0.5 text-[13px] text-slate-800">{children}</code>
            ),
          }}
        >
          {message.content || (message.statusText ? "" : "...")}
        </ReactMarkdown>
        {message.statusText ? (
          <div className="mt-2 flex items-center gap-2 text-xs text-slate-500">
            <span className="inline-block h-1.5 w-1.5 rounded-full bg-slate-400 animate-pulse" />
            <span>{message.statusText}</span>
          </div>
        ) : null}

        {card && (
          <div className="mt-3 rounded-2xl border border-amber-200/90 bg-amber-50/80 p-3">
            <div className="mb-1 text-sm font-semibold text-amber-900">{card.title}</div>
            <div className="mb-2 text-sm leading-relaxed text-amber-800">{card.description}</div>
            <div className="mb-2 text-xs text-amber-700/90">
              {cardStatus === "pending" && "状态：待执行"}
              {cardStatus === "in_progress" && "状态：进行中"}
              {cardStatus === "completed" && `状态：已完成${card.resultSummary ? `（${card.resultSummary}）` : ""}`}
              {cardStatus === "skipped" && "状态：已跳过"}
            </div>
            {canAct && (
              <div className="flex items-center gap-2">
                <button
                  onClick={() => onStartActionCard?.(card)}
                  className="rounded-lg bg-amber-500 px-3 py-1.5 text-xs font-medium text-white transition-colors hover:bg-amber-600"
                >
                  {card.primaryLabel}
                </button>
                <button
                  onClick={() => onSkipActionCard?.(card)}
                  className="text-xs text-amber-900/75 underline transition-colors hover:text-amber-900"
                >
                  {card.secondaryLabel}
                </button>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
