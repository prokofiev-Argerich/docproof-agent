# DocProof Agent -- API 文档

## 基础信息

- Base URL: `http://localhost:8000/api`
- 格式: JSON

## 端点

### 健康检查

```
GET /api/health
```

响应: `{"status": "ok", "service": "docproof-agent"}`

### 上传文件

```
POST /api/files/upload
```

Content-Type: `multipart/form-data`

### 创建任务

```
POST /api/tasks
```

请求体: `TaskCreateRequest`

### 查询任务状态

```
GET /api/tasks/{task_id}
```

响应: `TaskStatusResponse`

### 查询下载文件

```
GET /api/tasks/{task_id}/downloads
```

响应: `DownloadsResponse`

### 下载结果文件

```
GET /api/files/download/{file_id}
```

返回: `FileResponse`（根据扩展名设置 media_type）

### 暂停任务

```
POST /api/tasks/{task_id}/pause
```

- 只允许状态：queued / parsing / classifying / checking_format / reviewing_language
- 写入 `previous_status = 当前状态`
- 写入 `status = paused`
- 响应: `TaskStatusResponse`

### 恢复任务

```
POST /api/tasks/{task_id}/resume
```

- 只允许状态：paused
- 恢复为 `previous_status`（或 reviewing_language）
- 清空 `previous_status`
- 响应: `TaskStatusResponse`

### 取消任务

```
POST /api/tasks/{task_id}/cancel
```

- 允许状态：queued / parsing / classifying / checking_format / reviewing_language / generating_outputs / paused
- 写入 `status = cancelled`
- 写入 `finished_at`
- 响应: `TaskStatusResponse`

## 请求/响应格式

详细字段定义见 CLAUDE.md 第 14 节（API 固定契约）。
