from pydantic import BaseModel
from typing import List, Optional


class DocumentChunkPreview(BaseModel):
    """文档分块预览模型"""
    id: str
    title: Optional[str] = None
    level: Optional[int] = None
    text_preview: str
    text_length: int
    paragraph_count: int
    source: str


class PreviewResponse(BaseModel):
    """文件预览响应模型"""
    code: str = "00000"
    message: str = "预览成功"
    data: dict


class ImportResponse(BaseModel):
    code: str = "00000"
    message: str = "导入成功"
    data: dict


class CountResponse(BaseModel):
    code: str = "00000"
    message: str = "查询成功"
    data: dict
