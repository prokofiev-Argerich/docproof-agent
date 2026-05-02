# DocProof Agent — API 文档

## 基础信息

- Base URL: `http://localhost:8000/api`
- 格式: JSON

## 端点

### 健康检查

```
GET /api/health
```

响应: `{"status": "ok", "service": "docproof-agent"}`

### 上传文件（第 6 轮实现）

```
POST /api/files/upload
```

### 创建任务（第 6 轮实现）

```
POST /api/tasks
```

### 查询任务状态（第 6 轮实现）

```
GET /api/tasks/{task_id}
```

### 查询问题列表（第 6 轮实现）

```
GET /api/tasks/{task_id}/issues
```

### 查询下载文件（第 6 轮实现）

```
GET /api/tasks/{task_id}/downloads
```

详细请求/响应格式见 CLAUDE.md 第 14 节。
