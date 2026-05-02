// TODO: 第 7 轮实现 API 类型定义

export interface UploadResponse {
  document_id: string;
  filename: string;
  file_size: number;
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
