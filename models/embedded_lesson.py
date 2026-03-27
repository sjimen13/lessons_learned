from pydantic import BaseModel

from extract.models.lesson import Lesson


class EmbeddedLesson(BaseModel):
    lesson: Lesson
    embedding: str
