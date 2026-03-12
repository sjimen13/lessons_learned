from pydantic import BaseModel


class Chapter(BaseModel):
    """
    A chapter is a single chapter from the book.
    It contains the following information:
    - Id: The id of the chapter
    - Name: The name of the chapter
    """

    id: str
    name: str
