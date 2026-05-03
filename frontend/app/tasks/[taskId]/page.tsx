"use client";

import { useCallback } from "react";
import { useParams, useRouter } from "next/navigation";
import TaskProgress from "@/components/TaskProgress";

export default function TaskPage() {
  const params = useParams<{ taskId: string }>();
  const router = useRouter();
  const taskId = params.taskId;

  const handleCompleted = useCallback(() => {
    router.push(`/tasks/${taskId}/result`);
  }, [router, taskId]);

  const handleFailed = useCallback(
    (status: string) => {
      console.error("Task failed with status:", status);
    },
    []
  );

  return (
    <div className="space-y-6">
      <section className="bg-white rounded-xl shadow-sm border p-6">
        <h2 className="text-base font-medium mb-4">审校进度</h2>
        <TaskProgress
          taskId={taskId}
          onCompleted={handleCompleted}
          onFailed={handleFailed}
        />
      </section>
    </div>
  );
}
