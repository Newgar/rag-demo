import os
import re
from typing import List, Tuple

from loaders.base import BaseDocumentLoader, DocumentItem
from utils.id_utils import build_stable_document_id

try:
    from pypdf import PdfReader
except ImportError:
    PdfReader = None

try:
    from llama_index.core.node_parser import SentenceSplitter
    from llama_index.core import Document as LlamaDocument
except ImportError:
    SentenceSplitter = None
    LlamaDocument = None

QUESTION_PATTERNS = [
    r"^问题[：:]\s*",
    r"^问[：:]\s*",
    r"^Q[：:]\s*",
    r"^q[：:]\s*",
    r"^Q&A[：:]\s*",
    r"^Q\s",
]
ANSWER_PATTERNS = [
    r"^答案[：:]\s*",
    r"^答[：:]\s*",
    r"^A[：:]\s*",
    r"^a[：:]\s*",
    r"^A\s",
]
SECTION_PATTERNS = [
    r"^第[一二三四五六七八九十百千\d]+部分[：:]\s*",
    r"^第[一二三四五六七八九十百千\d]+章[：:]\s*",
    r"^第[一二三四五六七八九十百千\d]+节[：:]\s*",
    r"^附录[：:]?[ABCDEF]?\s*",
    r"^目录[：:]$",
    r"^摘要[：:]$",
    r"^结论[：:]$",
    r"^参考文献$",
    r"^[一二三四五六七八九十]+、\s+",  # 一、二、三、 章节标题
]


class PdfLoader(BaseDocumentLoader):
    """
    PDF文档加载器，支持任意格式的PDF文件分块
    分块策略与DocxLoader一致，确保QA对不被分开，章节分割正确
    """

    def __init__(self, max_chunk_size: int = 500, min_chunk_size: int = 50):
        """
        初始化分块器

        Args:
            max_chunk_size: 最大块大小（字符数）
            min_chunk_size: 最小块大小（字符数）
        """
        self.max_chunk_size = max_chunk_size
        self.min_chunk_size = min_chunk_size

        self.splitter = None
        self._compile_patterns()

    def _compile_patterns(self):
        self._question_patterns = [re.compile(p) for p in QUESTION_PATTERNS]
        self._answer_patterns = [re.compile(p) for p in ANSWER_PATTERNS]
        self._section_patterns = [re.compile(p) for p in SECTION_PATTERNS]

    def load(self, file_path: str, user_id: str) -> list[DocumentItem]:
        """
        加载PDF文件并进行智能分块

        Args:
            file_path: PDF文件路径
            user_id: 用户ID

        Returns:
            文档项列表
        """
        if PdfReader is None:
            raise ImportError("请先安装 pypdf: pip install pypdf")

        source_name = os.path.basename(file_path)
        reader = PdfReader(file_path)
        items: list[DocumentItem] = []

        # 提取所有页面文本
        paragraphs = []
        for page_num, page in enumerate(reader.pages):
            text = page.extract_text()
            if not text:
                continue
            # 按行分割，保留行信息
            for line in text.split('\n'):
                line = line.strip()
                if line:
                    paragraphs.append({
                        "text": line,
                        "page": page_num + 1,
                        "style": "Normal"
                    })

        # 尝试识别QA格式
        qa_pairs = self._parse_qa_pairs(paragraphs)

        if qa_pairs:
            for qa in qa_pairs:
                text = f"q:{qa['question']}\na:{qa['answer']}"
                doc_id = build_stable_document_id(user_id, source_name, text)
                metadata = {
                    "source": source_name,
                    "format": "pdf",
                    "userId": user_id,
                    "title": qa["question"][:50] if len(qa["question"]) > 50 else qa["question"],
                    "level": 9,
                }
                items.append(DocumentItem(
                    id=doc_id,
                    text=text,
                    source=source_name,
                    metadata=metadata
                ))
        else:
            # 非QA格式，使用智能分块
            para_data = []
            for p in paragraphs:
                text = p["text"]
                style = p.get("style", "Normal")
                level = self._get_paragraph_level(style, text)
                para_data.append((text, style, level))

            chunks = self._smart_chunking(para_data, source_name)
            for chunk in chunks:
                items.append(self._build_document_item(chunk, user_id, source_name))

        return items

    def _parse_qa_pairs(self, paragraphs: list) -> list:
        """解析文档中的QA对"""
        qa_pairs = []
        current_question = None
        current_answer = []

        for para in paragraphs:
            text = para["text"]
            is_question, q_content = self._match_question(text)
            is_answer, a_content = self._match_answer(text)

            if is_question:
                if current_question and current_answer:
                    qa_pairs.append({
                        "question": current_question,
                        "answer": "\n".join(current_answer).strip()
                    })
                current_question = q_content or text
                current_answer = []
            elif is_answer:
                current_answer.append(a_content or text)
            elif current_answer:
                current_answer.append(text)
            elif current_question:
                current_answer.append(text)

        if current_question and current_answer:
            qa_pairs.append({
                "question": current_question,
                "answer": "\n".join(current_answer).strip()
            })

        return qa_pairs

    def _match_question(self, text: str) -> Tuple[bool, str]:
        """检查文本是否符合问题格式"""
        for pattern in self._question_patterns:
            match = pattern.match(text)
            if match:
                content = text[match.end():].strip()
                return True, content if content else text
        return False, ""

    def _match_answer(self, text: str) -> Tuple[bool, str]:
        """检查文本是否符合答案格式"""
        for pattern in self._answer_patterns:
            match = pattern.match(text)
            if match:
                content = text[match.end():].strip()
                return True, content if content else text
        return False, ""

    def _get_paragraph_level(self, style_name: str, text: str = "") -> int:
        """根据样式和文本内容判断段落级别"""
        heading_patterns = [
            (r'Heading\s*1', 0),
            (r'Heading\s*2', 1),
            (r'Heading\s*3', 2),
            (r'Heading\s*4', 3),
            (r'Heading\s*5', 4),
            (r'Heading\s*6', 5),
            (r'Title', 0),
            (r'Subtitle', 1),
        ]

        for pattern, level in heading_patterns:
            if re.search(pattern, style_name, re.IGNORECASE):
                return level

        if text:
            # Check section patterns
            for pattern in self._section_patterns:
                if pattern.match(text):
                    return 0
            
            # Also check for Chinese numeral pattern (一、二、三、...)
            if text.startswith('一、') or text.startswith('二、') or text.startswith('三、') or \
               text.startswith('四、') or text.startswith('五、') or text.startswith('六、') or \
               text.startswith('七、') or text.startswith('八、') or text.startswith('九、') or text.startswith('十、'):
                return 0

        return 9

    def _smart_chunking(self, paragraphs: List[Tuple[str, str, int]], source_name: str) -> List[dict]:
        """智能分块算法"""
        if not paragraphs:
            return []

        chunks = []
        current_chunk = {
            "text": "",
            "title": "",
            "level": 9,
            "paragraphs": [],
            "start_index": 0,
            "end_index": 0
        }

        for i, (text, style, level) in enumerate(paragraphs):
            if level < 9:
                if current_chunk["text"]:
                    chunks.append(current_chunk.copy())

                current_chunk = {
                    "text": text,
                    "title": text,
                    "level": level,
                    "paragraphs": [text],
                    "start_index": i,
                    "end_index": i
                }
            else:
                if current_chunk["text"]:
                    current_chunk["text"] += "\n" + text
                else:
                    current_chunk["text"] = text
                current_chunk["paragraphs"].append(text)
                current_chunk["end_index"] = i

                if len(current_chunk["text"]) > self.max_chunk_size:
                    sentences = self._split_into_sentences(current_chunk["text"])
                    if len(sentences) > 1:
                        chunks.extend(self._create_chunks_from_sentences(sentences, current_chunk, source_name))
                        current_chunk = {
                            "text": "",
                            "title": current_chunk["title"],
                            "level": current_chunk["level"],
                            "paragraphs": [],
                            "start_index": i + 1,
                            "end_index": i + 1
                        }
                    else:
                        chunks.append(current_chunk.copy())
                        current_chunk = {
                            "text": "",
                            "title": current_chunk["title"],
                            "level": current_chunk["level"],
                            "paragraphs": [],
                            "start_index": i + 1,
                            "end_index": i + 1
                        }

        if current_chunk["text"]:
            chunks.append(current_chunk)

        return chunks

    def _split_into_sentences(self, text: str) -> List[str]:
        """将文本分割成句子"""
        sentences = re.split(r'[。！？.!?]', text)
        sentences = [s.strip() for s in sentences if s.strip()]
        return sentences

    def _create_chunks_from_sentences(self, sentences: List[str], chunk_info: dict, source_name: str) -> List[dict]:
        """从句子创建多个块"""
        chunks = []
        current_text = ""

        for sentence in sentences:
            if len(current_text) + len(sentence) + 1 > self.max_chunk_size and current_text:
                chunks.append({
                    "text": current_text,
                    "title": chunk_info["title"],
                    "level": chunk_info["level"],
                    "paragraphs": [current_text],
                    "start_index": chunk_info["start_index"],
                    "end_index": chunk_info["end_index"]
                })
                current_text = sentence
            else:
                current_text += " " + sentence if current_text else sentence

        if current_text:
            chunks.append({
                "text": current_text,
                "title": chunk_info["title"],
                "level": chunk_info["level"],
                "paragraphs": [current_text],
                "start_index": chunk_info["start_index"],
                "end_index": chunk_info["end_index"]
            })

        return chunks

    def _build_document_item(self, chunk: dict, user_id: str, source_name: str) -> DocumentItem:
        """构建文档项"""
        if chunk["title"] and chunk["title"] != chunk["text"][:len(chunk["title"])]:
            block_text = f"标题: {chunk['title']}\n内容: {chunk['text']}"
        else:
            block_text = chunk["text"]

        doc_id = build_stable_document_id(user_id, source_name, block_text)

        metadata = {
            "source": source_name,
            "format": "pdf",
            "userId": user_id,
            "title": chunk["title"],
            "level": chunk["level"],
            "start_index": chunk["start_index"],
            "end_index": chunk["end_index"],
            "paragraph_count": len(chunk["paragraphs"])
        }

        return DocumentItem(
            id=doc_id,
            text=block_text,
            source=source_name,
            metadata=metadata
        )