from abc import ABC, abstractmethod
from typing import List, Dict

class BaseSource(ABC):
    def __init__(self, tenant_id: str):
        self.tenant_id = tenant_id

    @abstractmethod
    async def load(self) -> List[Dict[str, str]]:
        """
        Returns list of dicts:
        [
            {
                "text": str,
                "source_name": str,
                "source_type": str
            }
        ]
        """
        pass