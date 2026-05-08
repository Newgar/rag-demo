import os
import re
import tempfile
from dataclasses import dataclass
from typing import Iterable

import chromadb
from chromadb import Documents, EmbeddingFunction, Embeddings
from openai import OpenAI

from loaders.base import DocumentItem
from loaders.csv_loader import CsvQaLoader
from loaders.docx_loader import DocxLoader
from loaders.pdf_loader import PdfLoader


DB_PATH = "./chroma_db_openai_ollama"
COLLECTION_NAME = "rag_qwen3_bge_openai_compat"
EMBEDDING_MODEL = "quentinz/bge-small-zh-v1.5:latest"
LLM_MODEL = "qwen3:8b"
OLLAMA_BASE_URL = "http://localhost:11434/v1"


def sanitize_user_id(value: str) -> str:
    clean = re.sub(r"[^a-zA-Z0-9_-]", "_", value.strip())
    return clean or "default"


def build_user_collection_name(base_collection: str, user_id: str) -> str:
    return f"{base_collection}__{sanitize_user_id(user_id)}"


def create_loader_for_file(file_path: str):
    extension = os.path.splitext(file_path)[1].lower()
    if extension == ".csv":
        return CsvQaLoader()
    if extension == ".docx":
        return DocxLoader()
    if extension == ".pdf":
        return PdfLoader()
    raise ValueError(f"暂不支持该文件格式: {extension}")


class OllamaEmbeddingFunction(EmbeddingFunction):
    def __init__(self, client: OpenAI, model_name: str):
        super().__init__()
        self.client = client
        self.model_name = model_name

    def __call__(self, input: Documents) -> Embeddings:
        all_embeddings = []
        for text in input:
            response = self.client.embeddings.create(
                input=[text],
                model=self.model_name,
            )
            all_embeddings.append(response.data[0].embedding)
        return all_embeddings


@dataclass
class ImportResult:
    source: str
    total: int
    added: int
    skipped: int


class RagService:
    def __init__(self):
        self.client = OpenAI(base_url=OLLAMA_BASE_URL, api_key="ollama")
        self.client.models.list()
        self.chroma_client = chromadb.PersistentClient(path=DB_PATH)
        self.embedding_func = OllamaEmbeddingFunction(self.client, EMBEDDING_MODEL)
        self.collection_cache = {}

    def get_user_collection(self, user_id: str):
        safe_user_id = sanitize_user_id(user_id)
        if safe_user_id in self.collection_cache:
            return self.collection_cache[safe_user_id]
        collection = self.chroma_client.get_or_create_collection(
            name=build_user_collection_name(COLLECTION_NAME, safe_user_id),
            embedding_function=self.embedding_func,
        )
        self.collection_cache[safe_user_id] = collection
        return collection

    def count(self, user_id: str) -> int:
        return self.get_user_collection(user_id).count()

    def add_documents(self, user_id: str, items: list[DocumentItem]) -> ImportResult:
        if not items:
            return ImportResult(source="", total=0, added=0, skipped=0)

        collection = self.get_user_collection(user_id)
        ids = [item.id for item in items]
        existing_ids = set(collection.get(ids=ids)["ids"])

        new_docs = []
        new_ids = []
        new_metas = []
        for item in items:
            if item.id in existing_ids:
                continue
            new_docs.append(item.text)
            new_ids.append(item.id)
            metadata = dict(item.metadata)
            metadata["userId"] = user_id
            metadata["source"] = item.source
            new_metas.append(metadata)

        if new_docs:
            collection.add(documents=new_docs, ids=new_ids, metadatas=new_metas)

        source = items[0].source
        total = len(items)
        added = len(new_docs)
        return ImportResult(source=source, total=total, added=added, skipped=total - added)

    def import_file(self, user_id: str, file_path: str) -> ImportResult:
        loader = create_loader_for_file(file_path)
        items = loader.load(file_path=file_path, user_id=user_id)
        return self.add_documents(user_id=user_id, items=items)

    def preview_file(self, user_id: str, filename: str, content: bytes) -> list[dict]:
        """
        预览文件分块结果
        
        Args:
            user_id: 用户ID
            filename: 文件名
            content: 文件内容
            
        Returns:
            分块预览列表
        """
        extension = os.path.splitext(filename)[1]
        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as temp_file:
            temp_file.write(content)
            temp_path = temp_file.name
        
        try:
            loader = create_loader_for_file(temp_path)
            items = loader.load(file_path=temp_path, user_id=user_id)
            
            # 构建预览数据
            preview_items = []
            for item in items:
                preview_items.append({
                    "id": item.id,
                    "title": item.metadata.get("title"),
                    "level": item.metadata.get("level"),
                    "text_preview": item.text,
                    "text_length": len(item.text),
                    "paragraph_count": item.metadata.get("paragraph_count", 0),
                    "source": item.source
                })
            
            return preview_items
        finally:
            if os.path.exists(temp_path):
                os.remove(temp_path)

    def import_bytes(self, user_id: str, filename: str, content: bytes) -> ImportResult:
        extension = os.path.splitext(filename)[1]
        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as temp_file:
            temp_file.write(content)
            temp_path = temp_file.name
        try:
            result = self.import_file(user_id=user_id, file_path=temp_path)
            if not result.source:
                result.source = filename
            return result
        finally:
            if os.path.exists(temp_path):
                os.remove(temp_path)

    def retrieve_context(self, user_id: str, query: str, n_results: int = 3) -> list[dict]:
        collection = self.get_user_collection(user_id)
        if collection.count() == 0:
            return []
        results = collection.query(
            query_texts=[query],
            n_results=n_results,
            include=["documents", "metadatas"],
        )
        docs = results["documents"][0]
        metas = results["metadatas"][0]
        context = []
        for i, doc in enumerate(docs):
            context.append(
                {
                    "index": i + 1,
                    "source": metas[i].get("source", "unknown"),
                    "content": doc,
                }
            )
        return context

    def _build_prompt(self, question: str, context: list[dict], history: list[dict]) -> str:
        history_lines = []
        for turn in history:
            history_lines.append(f"用户: {turn['question']}")
            history_lines.append(f"助手: {turn['answer']}")
        history_text = "\n".join(history_lines)

        context_lines = []
        for item in context:
            context_lines.append(f"[{item['index']}] 来源: {item['source']}\n内容: {item['content']}")
        context_text = "\n\n".join(context_lines)

        return (
            "你是一个智能助手。请根据参考信息回答问题；如果没有答案就回答“不知道”。\n\n"
            f"历史对话:\n{history_text if history_text else '无'}\n\n"
            f"参考信息:\n{context_text if context_text else '无'}\n\n"
            f"用户问题: {question}\n回答:"
        )

    def stream_answer(self, question: str, context: list[dict], history: list[dict]) -> Iterable[str]:
        prompt = self._build_prompt(question=question, context=context, history=history)
        stream = self.client.chat.completions.create(
            model=LLM_MODEL,
            messages=[{"role": "user", "content": prompt}],
            extra_body={"chat_template_kwargs": {"enable_thinking": False}},
            stream=True,
        )
        for chunk in stream:
            token = chunk.choices[0].delta.content
            if token:
                yield token
