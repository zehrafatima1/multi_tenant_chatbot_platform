class Chunker:
    def __init__(self, chunk_size: int = 600, overlap: int = 100):
        self.chunk_size = chunk_size
        self.overlap = overlap

    def split(self, text: str) -> list[str]:
        # Simple character-based overlap for MVP (Approx 4 chars per token)
        # For production, use tiktoken for exact token counts
        chunks = []
        start = 0
        while start < len(text):
            end = start + (self.chunk_size * 4)
            chunks.append(text[start:end])
            start += (self.chunk_size * 4) - (self.overlap * 4)
        return chunks