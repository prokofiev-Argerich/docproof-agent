"use client";

import { useState } from "react";
import { createTask } from "@/lib/api";

interface ReviewConfigFormProps {
  documentId: string;
  filename: string;
  onTaskCreated: (taskId: string) => void;
}

const REVIEW_MODES = [
  { value: "combined", label: "综合审校" },
  { value: "format_only", label: "仅格式" },
  { value: "language_only", label: "仅语言" },
];

const REVIEW_STRENGTHS = [
  { value: "mild", label: "温和" },
  { value: "standard", label: "标准" },
  { value: "strict", label: "严格" },
];

export default function ReviewConfigForm({
  documentId,
  filename,
  onTaskCreated,
}: ReviewConfigFormProps) {
  const [reviewMode, setReviewMode] = useState("combined");
  const [reviewStrength, setReviewStrength] = useState("standard");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      const resp = await createTask({
        document_id: documentId,
        review_mode: reviewMode,
        review_strength: reviewStrength,
      });
      onTaskCreated(resp.task_id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "创建任务失败");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="w-full space-y-4">
      <div className="bg-gray-50 rounded-lg px-4 py-3 text-sm">
        <span className="text-gray-500">已上传文件：</span>
        <span className="font-medium text-gray-900">{filename}</span>
      </div>

      <div className="grid grid-cols-2 gap-4">
        <div>
          <label
            htmlFor="reviewMode"
            className="block text-sm font-medium text-gray-700 mb-1"
          >
            审校模式
          </label>
          <select
            id="reviewMode"
            value={reviewMode}
            onChange={(e) => setReviewMode(e.target.value)}
            className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500"
          >
            {REVIEW_MODES.map((m) => (
              <option key={m.value} value={m.value}>
                {m.label}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label
            htmlFor="reviewStrength"
            className="block text-sm font-medium text-gray-700 mb-1"
          >
            审校力度
          </label>
          <select
            id="reviewStrength"
            value={reviewStrength}
            onChange={(e) => setReviewStrength(e.target.value)}
            className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500"
          >
            {REVIEW_STRENGTHS.map((s) => (
              <option key={s.value} value={s.value}>
                {s.label}
              </option>
            ))}
          </select>
        </div>
      </div>

      <button
        type="submit"
        disabled={submitting}
        className="w-full px-4 py-2 bg-blue-600 text-white text-sm rounded-lg hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed"
      >
        {submitting ? "提交中..." : "开始审校"}
      </button>

      {error && (
        <div className="text-sm text-red-600 bg-red-50 rounded-lg px-4 py-2">
          {error}
        </div>
      )}
    </form>
  );
}
