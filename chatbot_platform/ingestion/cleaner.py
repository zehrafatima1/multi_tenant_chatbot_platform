import re

class Cleaner:
    @staticmethod
    def clean(text: str) -> str:
        # Remove extra whitespace/newlines
        text = re.sub(r'\s+', ' ', text)
        # Remove non-printable characters
        text = re.sub(r'[^\x20-\x7E]', '', text)
        return text.strip()