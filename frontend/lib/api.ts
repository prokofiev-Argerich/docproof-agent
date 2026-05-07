import type {
  UploadResponse,
  TaskCreateParams,
  TaskCreateResponse,
  TaskStatusResponse,
  DownloadsResponse,
} from "@/types/api";

const API_ORIGIN =
  process.env.NEXT_PUBLIC_API_ORIGIN ?? "http://localhost:8000";
const API_BASE = `${API_ORIGIN}/api`;

async function handleResponse<T>(response: Response): Promise<T> {
  if (!response.ok) {
    let detail = `请求失败 (${response.status})`;
    try {
      const body = await response.json();
      if (body.detail) {
        detail = body.detail;
      }
    } catch {
      // ignore parse error
    }
    throw new Error(detail);
  }
  return response.json();
}

export async function uploadFile(file: File): Promise<UploadResponse> {
  const formData = new FormData();
  formData.append("file", file);
  const response = await fetch(`${API_BASE}/files/upload`, {
    method: "POST",
    body: formData,
  });
  return handleResponse<UploadResponse>(response);
}

export async function createTask(
  params: TaskCreateParams
): Promise<TaskCreateResponse> {
  const response = await fetch(`${API_BASE}/tasks`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      document_id: params.document_id,
      review_mode: params.review_mode ?? "combined",
      review_strength: params.review_strength ?? "standard",
      split_mode: "paragraph",
      formula_mode: "skip",
      output_mode: "appendix",
    }),
  });
  return handleResponse<TaskCreateResponse>(response);
}

export async function getTaskStatus(
  taskId: string
): Promise<TaskStatusResponse> {
  const response = await fetch(`${API_BASE}/tasks/${taskId}`);
  return handleResponse<TaskStatusResponse>(response);
}

export async function getDownloads(
  taskId: string
): Promise<DownloadsResponse> {
  const response = await fetch(`${API_BASE}/tasks/${taskId}/downloads`);
  return handleResponse<DownloadsResponse>(response);
}

export async function cancelTask(
  taskId: string
): Promise<TaskStatusResponse> {
  const response = await fetch(`${API_BASE}/tasks/${taskId}/cancel`, {
    method: "POST",
  });
  return handleResponse<TaskStatusResponse>(response);
}

export async function pauseTask(
  taskId: string
): Promise<TaskStatusResponse> {
  const response = await fetch(`${API_BASE}/tasks/${taskId}/pause`, {
    method: "POST",
  });
  return handleResponse<TaskStatusResponse>(response);
}

export async function resumeTask(
  taskId: string
): Promise<TaskStatusResponse> {
  const response = await fetch(`${API_BASE}/tasks/${taskId}/resume`, {
    method: "POST",
  });
  return handleResponse<TaskStatusResponse>(response);
}

export function getDownloadUrl(downloadUrl: string): string {
  return `${API_ORIGIN}${downloadUrl}`;
}
