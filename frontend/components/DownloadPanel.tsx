"use client";

import type { DownloadFile } from "@/types/api";
import { FILE_TYPE_LABELS } from "@/types/api";
import { getDownloadUrl } from "@/lib/api";

interface DownloadPanelProps {
  files: DownloadFile[];
}

export default function DownloadPanel({ files }: DownloadPanelProps) {
  if (files.length === 0) {
    return (
      <p className="text-sm text-gray-500 text-center py-4">
        暂无可下载的文件
      </p>
    );
  }

  return (
    <div className="space-y-3">
      {files.map((file) => (
        <div
          key={file.download_url}
          className="flex items-center justify-between bg-gray-50 rounded-lg px-4 py-3"
        >
          <div className="text-sm">
            <p className="font-medium text-gray-900">
              {FILE_TYPE_LABELS[file.type] || file.type}
            </p>
            <p className="text-gray-500">{file.filename}</p>
          </div>
          <a
            href={getDownloadUrl(file.download_url)}
            download={file.filename}
            className="px-4 py-2 bg-blue-600 text-white text-sm rounded-lg hover:bg-blue-700"
          >
            下载
          </a>
        </div>
      ))}
    </div>
  );
}
