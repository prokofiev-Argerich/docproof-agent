"use client";

import { useState, useEffect, useRef } from "react";
import type { TaskStatusResponse } from "@/types/api";
import { TASK_STATUS_LABELS } from "@/types/api";
import { getTaskStatus } from "@/lib/api";

interface TaskProgressProps {
  taskId: string;
  onCompleted: () => void;
  onFailed: (status: string) => void;
}

const TERMINAL = ["completed", "partial_completed", "failed", "cancelled"];
const SUCCESS = ["completed", "partial_completed"];
const POLL_MS = 3000;

export default function TaskProgress({
  taskId,
  onCompleted,
  onFailed,
}: TaskProgressProps) {
  const [task, setTask] = useState<TaskStatusResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const timerRef = useRef<ReturnType<typeof setInterval> | null>(null);

  useEffect(() => {
    let stop = false;

    async function poll() {
      try {
        const d = await getTaskStatus(taskId);
        if (stop) return;
        setTask(d);
        setError(null);
        if (TERMINAL.includes(d.status)) {
          if (timerRef.current) clearInterval(timerRef.current);
          SUCCESS.includes(d.status) ? onCompleted() : onFailed(d.status);
        }
      } catch (e) {
        if (!stop) setError(e instanceof Error ? e.message : "获取状态失败");
      }
    }

    poll();
    timerRef.current = setInterval(poll, POLL_MS);
    return () => {
      stop = true;
      if (timerRef.current) clearInterval(timerRef.current);
    };
  }, [taskId, onCompleted, onFailed]);

  const label = task ? (TASK_STATUS_LABELS[task.status] ?? task.status) : "加载中...";
  const pct = task ? Math.round(task.progress * 100) : 0;
  const done = task ? TERMINAL.includes(task.status) : false;
  const bad = task?.status === "failed" || task?.status === "cancelled";

  return (
    <div className="w-full space-y-4">
      <div className="flex items-center justify-between text-sm">
        <span className="text-gray-700">
          状态：
          <span className={`font-medium ${bad ? "text-red-600" : "text-blue-600"}`}>
            {label}
          </span>
        </span>
        <span className="text-gray-500">{pct}%</span>
      </div>

      <div className="w-full bg-gray-200 rounded-full h-2.5">
        <div
          className={`h-2.5 rounded-full transition-all duration-500 ${bad ? "bg-red-500" : "bg-blue-600"}`}
          style={{ width: `${pct}%` }}
          role="progressbar"
          aria-valuenow={pct}
          aria-valuemin={0}
          aria-valuemax={100}
        />
      </div>

      {task && task.total_paragraphs > 0 && (
        <p className="text-xs text-gray-500 text-center">
          已处理 {task.processed_paragraphs} / {task.total_paragraphs} 段
          {task.skipped_paragraphs > 0 && `，跳过 ${task.skipped_paragraphs}`}
          {task.failed_paragraphs > 0 && `，失败 ${task.failed_paragraphs}`}
        </p>
      )}

      {!done && !error && (
        <p className="text-xs text-gray-400 text-center">每 3 秒自动刷新</p>
      )}

      {error && (
        <div className="text-sm text-red-600 bg-red-50 rounded-lg px-4 py-2">
          {error}
        </div>
      )}
    </div>
  );
}
