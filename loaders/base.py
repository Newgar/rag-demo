from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass
class DocumentItem:
    id: str
    text: str
    source: str
    metadata: dict = field(default_factory=dict)


class BaseDocumentLoader(ABC):
    @abstractmethod
    def load(self, file_path: str, user_id: str) -> list[DocumentItem]:
        """Load external file and return normalized document items."""
        raise NotImplementedError
