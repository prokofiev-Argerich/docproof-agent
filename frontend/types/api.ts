export interface UploadResponse {
  document_id: string;
  filename: string;
  file_size: number;
}

export interface TaskCreateParams {
  document_id: string;
  review_mode?: string;
  review_strength?: string;
}

export interface TaskCreateResponse {
  task_id: string;
  status: string;
}

export interface TaskStatusResponse {
  task_id: string;
  status: string;
  total_paragraphs: number;
  processed_paragraphs: number;
  skipped_paragraphs: number;
  failed_paragraphs: number;
  progress: number;
}

export interface DownloadFile {
  type: string;
  filename: string;
  download_url: string;
}

export interface DownloadsResponse {
  files: DownloadFile[];
}

export const TASK_STATUS_LABELS: Record<string, string> = {
  created: "已创建",
  queued: "排队中",
  parsing: "解析文档中",
  classifying: "段落分类中",
  checking_format: "格式检查中",
  reviewing_language: "语言审校中",
  generating_outputs: "生成输出文件中",
  completed: "已完成",
  failed: "失败",
  cancelled: "已取消",
  partial_completed: "部分完成",
  paused: "已暂停",
};

export const FILE_TYPE_LABELS: Record<string, string> = {
  review_docx: "审阅文档 (.docx)",
  review_table: "审校对照表 (.xlsx)",
  report: "审校报告 (.html)",
};
