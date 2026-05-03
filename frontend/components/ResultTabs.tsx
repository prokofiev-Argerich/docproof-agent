"use client";

import { useState, useEffect } from "react";
import type { DownloadFile } from "@/types/api";
import { getDownloads } from "@/lib/api";
import DownloadPanel from "./DownloadPanel";

interface ResultTabsProps {
  taskId: string;
}

export default function ResultTabs({ taskId }: ResultTabsProps) {
  const [files, setFiles] = useState<DownloadFile[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    async function load() {
      try {
        const data = await getDownloads(taskId);
        setFiles(data.files);
      } catch (err) {
        setError(err instanceof Error ? err.message : "获取下载列表失败");
      } finally {
        setLoading(false);
      }
    }
    load();
  }, [taskId]);

  if (loading) {
    return (
      <div className="text-sm text-gray-500 text-center py-8">
        加载下载列表...
      </div>
    );
  }

  if (error) {
    return (
      <div className="text-sm text-red-600 bg-red-50 rounded-lg px-4 py-2">
        {error}
      </div>
    );
  }

  return (
    <div className="w-full">
      <h3 className="text-sm font-medium text-gray-700 mb-3">审校结果文件</h3>
      <DownloadPanel files={files} />
    </div>
  );
}
