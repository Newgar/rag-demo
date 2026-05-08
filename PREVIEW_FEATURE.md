# 文件分块预览功能

## 功能概述

新增的文件分块预览功能允许用户在上传文件后先预览系统如何分块，确认后再存入数据库。这提供了更好的用户体验和数据控制。

## 实现的功能

### 1. 后端API

#### 预览接口
- **路径**: `POST /api/v1/rag/preview`
- **功能**: 分析上传的文件并返回分块预览
- **返回**: 文件分块的详细预览信息

#### 导入接口
- **路径**: `POST /api/v1/rag/import`
- **功能**: 将文件导入到向量数据库（保持原有功能）

### 2. 前端界面

#### 预览按钮
- **功能**: 点击后分析文件并显示分块预览
- **状态**: 预览加载中时禁用

#### 确认导入按钮
- **功能**: 只有在预览后才能点击导入
- **状态**: 未预览时禁用

#### 预览区域
- **显示内容**:
  - 文件名
  - 总块数
  - 每个块的详细信息：
    - 块编号
    - 标题（如果有）
    - 内容预览（前200字符）
    - 字符数
    - 段落数
    - 标题级别

## 使用流程

### 1. 选择文件
用户通过文件选择器选择CSV或DOCX文件

### 2. 预览分块
点击"预览分块"按钮，系统会：
1. 分析文件内容
2. 应用智能分块算法
3. 显示分块预览

### 3. 确认导入
查看预览后，如果满意可以点击"确认导入"按钮：
1. 系统将文件导入到向量数据库
2. 显示导入结果

### 4. 查看统计
可以随时查看当前用户的文档数量

## 技术实现

### 后端实现

#### 1. 新增预览服务方法
```python
def preview_file(self, user_id: str, filename: str, content: bytes) -> list[dict]:
    """
    预览文件分块结果
    """
    # 创建临时文件
    # 使用加载器分析文件
    # 返回分块预览数据
```

#### 2. 新增预览API
```python
@app.post("/api/v1/rag/preview", response_model=PreviewResponse)
async def preview_documents(file: UploadFile, user_id: str):
    """预览文件分块结果"""
    # 验证文件
    # 调用预览服务
    # 返回预览结果
```

### 前端实现

#### 1. 新增预览状态
```javascript
const previewResult = ref(null);
const previewLoading = ref(false);
const showPreview = ref(false);
```

#### 2. 新增预览函数
```javascript
async function previewFile() {
  // 调用预览API
  // 显示预览结果
}
```

#### 3. 新增预览界面
- 预览按钮
- 确认导入按钮（需要预览后才能使用）
- 预览区域显示分块详情

## 数据模型

### 预览响应模型
```python
class DocumentChunkPreview(BaseModel):
    id: str
    title: Optional[str] = None
    level: Optional[int] = None
    text_preview: str
    text_length: int
    paragraph_count: int
    source: str
```

### 预览响应格式
```json
{
  "code": "00000",
  "message": "预览成功",
  "data": {
    "source": "文件名.docx",
    "chunks": [
      {
        "id": "doc_xxx",
        "title": "章节标题",
        "level": 1,
        "text_preview": "内容预览...",
        "text_length": 200,
        "paragraph_count": 3,
        "source": "文件名.docx"
      }
    ],
    "totalChunks": 5,
    "userId": "用户ID"
  }
}
```

## 用户体验改进

### 1. 更好的控制
- 用户可以查看系统如何分块
- 确认后再导入，避免意外导入

### 2. 透明度
- 显示分块逻辑和结果
- 用户了解数据如何被处理

### 3. 错误预防
- 预览时可以发现文件格式问题
- 避免导入错误格式的文件

## 配置说明

### 文件大小限制
- 最大上传文件大小：10MB（`MAX_UPLOAD_BYTES`）
- 支持文件格式：CSV、DOCX（`ALLOWED_EXTENSIONS`）

### 分块参数
- 最大块大小：300字符（可在`DocxLoader`中调整）
- 最小块大小：50字符（可在`DocxLoader`中调整）

## 注意事项

### 1. 环境要求
- 必须使用conda虚拟环境 `faiss_env`
- 需要先激活环境：`conda activate faiss_env`

### 2. 性能考虑
- 预览功能会创建临时文件
- 大文件预览可能需要较长时间
- 预览结果不会保存到数据库

### 3. 安全考虑
- 预览功能不会修改数据库
- 临时文件会在预览后自动删除
- 用户只能预览自己上传的文件

## 测试验证

### 功能测试
1. 选择CSV文件 → 预览 → 确认导入
2. 选择DOCX文件 → 预览 → 确认导入
3. 验证预览显示的分块信息是否准确

### 边界测试
1. 空文件预览
2. 超大文件预览
3. 格式错误的文件预览

## 未来改进

1. **分块调整**：允许用户调整分块参数
2. **批量预览**：支持多个文件同时预览
3. **分块编辑**：允许用户手动调整分块结果
4. **预览历史**：保存预览历史记录