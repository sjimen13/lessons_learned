import re

from embedding.model.lesson_embedded import LessonEmbedded
from extract.models.lesson import Lesson

# with open("data/lessons.json", "r", encoding="utf-8") as file:
#     data = json.load(file)


def embed_lesson(lesson: Lesson) -> str:
    """
    Combines the lesson title, problem, causes, mandate, and how to into a single string. to be used for embedding.
    """

    return f"""
    Título: {lesson.titulo}
    Problema: {join_list_to_string(lesson.problema)}
    Causas: {join_list_to_string(lesson.causas)}
    Mandamiento: {lesson.mandamiento}
    Como: {lesson.como}
    """


def join_list_to_string(list: list[str]) -> str:
    return ". ".join(list)


def clean_embed_text(text: str) -> str:
    # 1. lowercase
    text = text.lower()

    # 2. remove escaped quotes
    text = text.replace('\\"', "")

    # 3. replace bullet dashes (dash at start of word boundary)
    text = re.sub(r"\s*-\s+", " ", text)

    # 4. collapse multiple spaces/tabs into one
    text = re.sub(r"[ \t]+", " ", text)

    # 5. remove repeated punctuation (e.g. ". ." or ".. ")
    text = re.sub(r"[.]{2,}", ".", text)

    # 6. strip
    return text.strip()


def embed_lesson_cleaned(lesson: Lesson) -> str:
    embed = embed_lesson(lesson)
    return clean_embed_text(embed)


def create_lesson_embedded(lesson: Lesson) -> LessonEmbedded:
    return LessonEmbedded(lesson=lesson, lesson_embed=embed_lesson_cleaned(lesson))


# if __name__ == "__main__":
#     for lesson in data:
#         lessonEmbedded = create_lesson_embedded(Lesson(**lesson))
#         print(lessonEmbedded.lesson_embed)
