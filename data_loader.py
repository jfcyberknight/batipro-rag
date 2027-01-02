import os

from dotenv import load_dotenv
from google import genai
from google.genai import types
from llama_index.core.node_parser import SentenceSplitter
from llama_index.readers.file import PDFReader

from custom_types import DocumentChunk

load_dotenv()

EMBED_MODEL = os.getenv("GEMINI_EMBED_MODEL", "gemini-embedding-001")
EMBED_DIM = int(os.getenv("GEMINI_EMBED_DIM", "3072"))
_EMBED_BATCH_SIZE = 100

_splitter = SentenceSplitter(chunk_size=1000, chunk_overlap=200)
_client: genai.Client | None = None


def get_gemini_client() -> genai.Client:
    """Return a lazily initialized Gemini API client using GEMINI_API_KEY or GOOGLE_API_KEY."""
    global _client
    if _client is None:
        api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
        if not api_key:
            raise RuntimeError(
                "Clé API Gemini manquante : définissez GEMINI_API_KEY (ou GOOGLE_API_KEY) "
                "via Doppler (`doppler run -- ...`) ou dans `.env`."
            )
        _client = genai.Client(api_key=api_key)
    return _client


def load_and_chunk_pdf_with_pages(path: str) -> list[DocumentChunk]:
    """Load a PDF file and split its text into overlapping chunks with page labels."""
    docs = PDFReader().load_data(file=path)
    chunks: list[DocumentChunk] = []
    for doc in docs:
        text = getattr(doc, "text", None)
        if not text:
            continue
        metadata = getattr(doc, "metadata", None) or {}
        raw_page = metadata.get("page_label")
        page_label = str(raw_page) if raw_page is not None else None
        for piece in _splitter.split_text(text):
            chunks.append(DocumentChunk(text=piece, page_label=page_label))
    return chunks


def load_and_chunk_pdf(path: str) -> list[str]:
    """Load a PDF file and split its text into overlapping text chunks."""
    return [chunk.text for chunk in load_and_chunk_pdf_with_pages(path)]


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Generate embeddings for a list of text chunks using the Gemini API."""
    if not texts:
        return []
    client = get_gemini_client()
    vectors: list[list[float]] = []
    for start in range(0, len(texts), _EMBED_BATCH_SIZE):
        batch = texts[start : start + _EMBED_BATCH_SIZE]
        response = client.models.embed_content(
            model=EMBED_MODEL,
            contents=batch,
            config=types.EmbedContentConfig(output_dimensionality=EMBED_DIM),
        )
        vectors.extend(list(item.values) for item in response.embeddings)
    return vectors
