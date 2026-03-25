from pydantic import BaseModel, Field

from extract.models.chapter import Chapter
from extract.models.image_info import ImageInfo


class Lesson(BaseModel):
    obra: str = Field(description="the name of the project of the company")
    año: str = Field(description="the year of the project")
    leccion: str = Field(description="the lesson number")
    titulo: str = Field(description="the title of the lesson")
    problema: list[str] = Field(
        default_factory=list, description="the problems of the lesson"
    )
    causas: list[str] = Field(
        default_factory=list, description="the causes of the lesson"
    )
    mandamiento: str = Field(description="the mandate of the lesson")
    como: str = Field(description="the how to of the lesson")
    chapter: Chapter | None = Field(
        default=None, description="the chapter of the lesson"
    )
    images: list[ImageInfo] = Field(
        default_factory=list, description="the images of the lesson"
    )
