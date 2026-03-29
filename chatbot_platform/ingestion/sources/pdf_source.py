import io
from pypdf import PdfReader
from ingestion.sources.base_source import BaseSource

class PDFSource(BaseSource):
    def __init__(self, tenant_id: str, file_bytes: bytes, filename: str):
        super().__init__(tenant_id)
        self.file_bytes = file_bytes
        self.filename = filename

    async def load(self):
        reader = PdfReader(io.BytesIO(self.file_bytes))
        text = ""
        for page in reader.pages:
            content = page.extract_text()
            if content:
                text += content + "\n"
        
        return [{"text": text, "source_name": self.filename, "source_type": "pdf"}]