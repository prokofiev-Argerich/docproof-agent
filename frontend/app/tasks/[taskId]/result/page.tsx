"use client";

import { useParams } from "next/navigation";
import Link from "next/link";
import ResultTabs from "@/components/ResultTabs";

export default function ResultPage() {
  const params = useParams<{ taskId: string }>();
  const taskId = params.taskId;

  return (
    <div className="space-y-6">
      <section className="bg-white rounded-xl shadow-sm border p-6">
        <h2 className="text-base font-medium mb-4">审校结果</h2>
        <ResultTabs taskId={taskId} />
      </section>

      <div className="text-center">
        <Link
          href="/"
          className="text-sm text-blue-600 hover:text-blue-700 hover:underline"
        >
          返回首页，审校新文档
        </Link>
      </div>
    </div>
  );
}
