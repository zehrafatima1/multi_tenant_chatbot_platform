import httpx
from bs4 import BeautifulSoup
from ingestion.sources.base_source import BaseSource

class WebsiteSource(BaseSource):
    def __init__(self, tenant_id: str, url: str):
        super().__init__(tenant_id)
        self.url = url

    async def load(self):
        async with httpx.AsyncClient() as client:
            response = await client.get(self.url, timeout=10.0)
            response.raise_for_status()
        
        soup = BeautifulSoup(response.text, "html.parser")
        
        # Remove noise
        for script in soup(["script", "style", "nav", "footer"]):
            script.decompose()
            
        text = soup.get_text(separator=" ", strip=True)
        return [{"text": text, "source_name": self.url, "source_type": "website"}]