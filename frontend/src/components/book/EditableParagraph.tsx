"use client";

import { useEffect, useRef, useState } from "react";
import { Check, Loader2, X } from "lucide-react";
import type { WordAnnotation } from "@/lib/types";
import { renderHighlightedText } from "@/lib/vocab-highlight";

export type EditableParagraphProps = {
  text: string;
  annotations: WordAnnotation[];
  vocabHighlight: boolean;
  className?: string;
  onSave: (next: string) => Promise<void> | void;
};

/**
 * Double-click to edit a paragraph inline; Save calls rewrite API (or stub).
 */
export function EditableParagraph({
  text,
  annotations,
  vocabHighlight,
  className = "",
  onSave,
}: EditableParagraphProps) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(text);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const areaRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    setDraft(text);
  }, [text]);

  useEffect(() => {
    if (editing) {
      areaRef.current?.focus();
      areaRef.current?.select();
    }
  }, [editing]);

  async function handleSave() {
    const next = draft.trim();
    if (!next || next === text) {
      setEditing(false);
      setDraft(text);
      return;
    }
    setSaving(true);
    setError(null);
    try {
      await onSave(next);
      setEditing(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "保存失败");
    } finally {
      setSaving(false);
    }
  }

  if (editing) {
    return (
      <div className="rounded-xl border border-moss/30 bg-paper-raised p-3 shadow-sm ring-1 ring-moss/10">
        <textarea
          ref={areaRef}
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          rows={Math.min(10, Math.max(3, draft.split("\n").length + 2))}
          className="w-full resize-y rounded-lg border border-paper-line bg-paper px-3 py-2 font-reading text-base leading-7 text-ink outline-none focus:border-moss/50 focus:ring-2 focus:ring-moss/20"
          disabled={saving}
          onKeyDown={(e) => {
            if (e.key === "Escape") {
              setEditing(false);
              setDraft(text);
              setError(null);
            }
            if ((e.metaKey || e.ctrlKey) && e.key === "Enter") {
              e.preventDefault();
              void handleSave();
            }
          }}
        />
        <div className="mt-2 flex flex-wrap items-center gap-2">
          <button
            type="button"
            className="btn-primary !px-3 !py-1.5 text-xs"
            disabled={saving}
            onClick={() => void handleSave()}
          >
            {saving ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <Check className="h-3.5 w-3.5" />
            )}
            保存
          </button>
          <button
            type="button"
            className="btn-ghost !px-3 !py-1.5 text-xs"
            disabled={saving}
            onClick={() => {
              setEditing(false);
              setDraft(text);
              setError(null);
            }}
          >
            <X className="h-3.5 w-3.5" />
            取消
          </button>
          <span className="text-[11px] text-ink-muted">
            ⌘/Ctrl+Enter 保存 · Esc 取消
          </span>
          {error ? (
            <span className="w-full text-xs text-amber-700">{error}</span>
          ) : null}
        </div>
      </div>
    );
  }

  return (
    <p
      className={`cursor-text rounded-lg transition hover:bg-moss-mist/40 ${className}`}
      onDoubleClick={() => setEditing(true)}
      title="双击编辑本段"
    >
      {renderHighlightedText(text, annotations, vocabHighlight)}
    </p>
  );
}
