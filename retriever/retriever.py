from pathlib import Path

from dotenv import load_dotenv
from langchain_chroma import Chroma
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_openai import OpenAIEmbeddings

# Project root (parent of retriever/)
_ROOT = Path(__file__).resolve().parent.parent

LOCAL_DB = _ROOT / "local_db"
CHROMA_HUGGINGFACE_DIR = LOCAL_DB / "chroma-huggingface"
CHROMA_OPENAI_DIR = LOCAL_DB / "chroma-openai"

_HF_MODEL = "sentence-transformers/paraphrase-multilingual-mpnet-base-v2"
_OPENAI_MODEL = "text-embedding-3-small"

load_dotenv()

huggingface_embeddings = HuggingFaceEmbeddings(model_name=_HF_MODEL)

# Load persisted store; embedding model must match ingestion (injestion/injestion.py).
huggingface_vector_store = Chroma(
    persist_directory=str(CHROMA_HUGGINGFACE_DIR),
    embedding_function=huggingface_embeddings,
)

openai_embeddings = OpenAIEmbeddings(model="text-embedding-3-small")

openai_vector_store = Chroma(
    persist_directory=str(CHROMA_OPENAI_DIR),
    embedding_function=openai_embeddings,
)

openai_retriver = openai_vector_store.as_retriever(search_kwargs={"k": 5})
huggingface_retriver = huggingface_vector_store.as_retriever(search_kwargs={"k": 5})
