import csv
import os

from loaders.base import BaseDocumentLoader, DocumentItem
from utils.id_utils import build_stable_document_id


class CsvQaLoader(BaseDocumentLoader):
    QUESTION_KEYS = ("question", "q", "问题")
    ANSWER_KEYS = ("answer", "a", "答案")

    def load(self, file_path: str, user_id: str) -> list[DocumentItem]:
        source_name = os.path.basename(file_path)
        items: list[DocumentItem] = []

        with open(file_path, "r", encoding="utf-8-sig", newline="") as csv_file:
            reader = csv.DictReader(csv_file)
            if not reader.fieldnames:
                return items

            for row in reader:
                question = self._pick_value(row, self.QUESTION_KEYS)
                answer = self._pick_value(row, self.ANSWER_KEYS)
                if not question or not answer:
                    continue

                text = f"q:{question}\na:{answer}"
                doc_id = build_stable_document_id(user_id, source_name, text)
                metadata = {"source": source_name, "format": "csv", "userId": user_id}
                items.append(DocumentItem(id=doc_id, text=text, source=source_name, metadata=metadata))

        return items

    @staticmethod
    def _pick_value(row: dict, aliases: tuple[str, ...]) -> str:
        lowered = {str(key).strip().lower(): value for key, value in row.items()}
        for key in aliases:
            value = lowered.get(key.lower())
            if value is not None and str(value).strip():
                return str(value).strip()
        return ""
