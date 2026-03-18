from pydantic import BaseModel


class ImageInfo(BaseModel):
    filename: str
    seq: int
    anchor: str | None = None
    format: str
