# 1.Load documents
# 2.Split documents in chunks if is necessary
# 3.Create embeddings
# 4.Create the vector store
# 5.Store in ChromaDB

import json

from dotenv import load_dotenv
from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_openai import OpenAIEmbeddings

from embedding.embeddings import create_lesson_embedded
from extract.models.lesson import Lesson

load_dotenv()


with open("data/lessons.json", "r", encoding="utf-8") as file:
    data = json.load(file)

document_lessons = []

for lesson in data:
    lesson = Lesson(**lesson)
    embedded_lesson = create_lesson_embedded(lesson)
    document_lesson = Document(
        page_content=embedded_lesson.lesson_embed,
        metadata={
            "leccion_id": lesson.leccion,
            "date_year": lesson.año,
            "project_name": lesson.obra,
            "chapter_name": lesson.chapter.name if lesson.chapter else None,
        },
    )
    document_lessons.append(document_lesson)

## Create the embeddings for the lesson
huggingface_embeddings = HuggingFaceEmbeddings(
    model_name="sentence-transformers/paraphrase-multilingual-mpnet-base-v2"
)

openai_embeddings = OpenAIEmbeddings(model="text-embedding-3-small")

# Create the vector store
huggingface_vector_store = Chroma.from_documents(
    documents=document_lessons,
    embedding=huggingface_embeddings,
    persist_directory="local_db/chroma-huggingface",
)


# Create the vector store
openai_vector_store = Chroma.from_documents(
    documents=document_lessons,
    embedding=openai_embeddings,
    persist_directory="local_db/chroma-openai",
)

print(huggingface_vector_store._collection.count())
print(openai_vector_store._collection.count())
