from pydantic import BaseModel, Field

from extract.models.lesson import Lesson


class LessonEmbedded(BaseModel):
    lesson: Lesson = Field(description="the whole original lesson object")
    lesson_embed: str = Field(description="the text string for the vector DB")
