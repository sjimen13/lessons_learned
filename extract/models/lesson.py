from pydantic import BaseModel

from extract.models.chapter import Chapter


class Lesson(BaseModel):
    """
    A lesson is a single lesson from a chapter.
    It contains the following information:
    - Obra: The name of the obra
    - Año: The year of the lesson
    - Leccion: The lesson number
    - Titulo: The title of the lesson
    - Problema: The problem of the lesson
    - Causas: The causes of the lesson
    - Mandamiento: The mandamiento of the lesson
    - Como: The how of the lesson
    - Chapter: The chapter of the lesson
    """

    obra: str
    año: str
    leccion: str
    titulo: str
    problema: list[str]
    causas: list[str]
    mandamiento: str
    como: str
    chapter: Chapter | None = None
