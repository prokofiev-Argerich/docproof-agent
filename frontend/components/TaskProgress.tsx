"use client";

import { useState, useEffect, useRef } from "react";
import type { TaskStatusResponse } from "@/types/api";
import { TASK_STATUS_LABELS } from "@/types/api";
import {
  cancelTask,
  getTaskStatus,
  pauseTask,
  resumeTask,
} from "@/lib/api";

interface TaskProgressProps {
  taskId: string;
  onCompleted: () => void;
  onFailed: (status: string) => void;
}

const TERMINAL = ["completed", "partial_completed", "failed", "cancelled"];
const SUCCESS = ["completed", "partial_completed"];
const PAUSEABLE = [
  "queued",
  "parsing",
  "classifying",
  "checking_format",
  "reviewing_language",
];
const POLL_MS = 3000;

type Action = "pause" | "resume" | "cancel";

export default function TaskProgress({
  taskId,
  onCompleted,
  onFailed,
}: TaskProgressProps) {
  const [task, setTask] = useState<TaskStatusResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busyAction, setBusyAction] = useState<Action | null>(null);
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

  async function handleAction(action: Action) {
    if (busyAction) return;
    setBusyAction(action);
    setError(null);
    try {
      let updated: TaskStatusResponse;
      if (action === "pause") {
        updated = await pauseTask(taskId);
      } else if (action === "resume") {
        updated = await resumeTask(taskId);
      } else {
        updated = await cancelTask(taskId);
      }
      setTask(updated);
    } catch (e) {
      setError(e instanceof Error ? e.message : "操作失败");
    } finally {
      setBusyAction(null);
    }
  }

  const status = task?.status ?? "";
  const label = task ? (TASK_STATUS_LABELS[task.status] ?? task.status) : "加载中...";
  const pct = task ? Math.round(task.progress * 100) : 0;
  const done = task ? TERMINAL.includes(task.status) : false;
  const bad = status === "failed" || status === "cancelled";
  const isPaused = status === "paused";
  const isGenerating = status === "generating_outputs";
  const showPause = PAUSEABLE.includes(status);
  const showResume = isPaused;
  const showCancel = !done;
  const showAnyButton = showPause || showResume || showCancel;

  return (
    <div className="w-full space-y-4">
      <div className="flex items-center justify-between text-sm">
        <span className="text-gray-700">
          状态：
          <span className={`font-medium ${bad ? "text-red-600" : isPaused ? "text-yellow-600" : "text-blue-600"}`}>
            {label}
          </span>
        </span>
        <span className="text-gray-500">{pct}%</span>
      </div>

      <div className="w-full bg-gray-200 rounded-full h-2.5">
        <div
          className={`h-2.5 rounded-full transition-all duration-500 ${bad ? "bg-red-500" : isPaused ? "bg-yellow-500" : "bg-blue-600"}`}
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

      {showAnyButton && (
        <div className="flex flex-wrap items-center justify-center gap-2 pt-1">
          {showPause && (
            <button
              type="button"
              onClick={() => handleAction("pause")}
              disabled={busyAction !== null}
              className="px-4 py-1.5 rounded-md bg-yellow-500 text-white text-sm hover:bg-yellow-600 disabled:opacity-50 disabled:cursor-not-allowed"
            >
              {busyAction === "pause" ? "正在暂停..." : "暂停"}
            </button>
          )}
          {showResume && (
            <button
              type="button"
              onClick={() => handleAction("resume")}
              disabled={busyAction !== null}
              className="px-4 py-1.5 rounded-md bg-blue-600 text-white text-sm hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed"
            >
              {busyAction === "resume" ? "正在恢复..." : "继续"}
            </button>
          )}
          {showCancel && (
            <button
              type="button"
              onClick={() => handleAction("cancel")}
              disabled={busyAction !== null}
              className="px-4 py-1.5 rounded-md bg-red-500 text-white text-sm hover:bg-red-600 disabled:opacity-50 disabled:cursor-not-allowed"
            >
              {busyAction === "cancel" ? "正在取消..." : "取消"}
            </button>
          )}
        </div>
      )}

      {(showPause || showResume || isGenerating) && !done && (
        <p className="text-xs text-gray-400 text-center">
          暂停 / 取消会在当前段落处理完成后生效。
        </p>
      )}

      {error && (
        <div className="text-sm text-red-600 bg-red-50 rounded-lg px-4 py-2">
          {error}
        </div>
      )}
    </div>
  );
}
