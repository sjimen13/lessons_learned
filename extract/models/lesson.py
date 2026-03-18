from pydantic import BaseModel

from extract.models.chapter import Chapter
from extract.models.image_info import ImageInfo


class Lesson(BaseModel):
    obra: str
    año: str
    leccion: str
    titulo: str
    problema: list[str]
    causas: list[str]
    mandamiento: str
    como: str
    chapter: Chapter | None = None
    images: list[ImageInfo] = []
