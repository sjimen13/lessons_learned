from operator import itemgetter

from dotenv import load_dotenv
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnablePassthrough
from langchain_openai import ChatOpenAI

from retriever.retriever import huggingface_retriver, openai_retriver

load_dotenv()

prompt = ChatPromptTemplate.from_template(
    """
    Eres un ingeniero civil experto en construccion de edificios.
    Tu objetivo es analizar las lecciones aprendidas basadas en un contexto de experiencias previas

    contexto: {context}

    pregunta: {question}

    Responde la pregunta basada en el contexto proporcionado. Si no hay suficiente información,
    responde "No se puede responder la pregunta basada en el contexto proporcionado."
    Si la respuesta tiene multiples partes responde con bullet points para que a la persona que esta leyendo
    le sea mas claro saber a que tiene que prestar atencion.

    Respuesta:
  
    """
)


retriver_huggingface = huggingface_retriver
retriver_openai = openai_retriver

llm_openai = ChatOpenAI(model="gpt-4o-mini", temperature=0, top_p=0.9)


def format_docs(docs):
    """
    Format the documents to be used in the prompt.
    """
    print("docs: ", docs)
    return "\n\n".join(doc.page_content for doc in docs)


# def retrieval_docs_huggingface():
#     """
#     Create a retrieval chain using the huggingface retriever.
#     """

#     docs = RunnablePassthrough.assign(
#         docs=itemgetter("question") | retriver_huggingface,
#     )

#     return docs


def retrieval_chain_huggingface():
    """
    Create a retrieval chain using the huggingface retriever.
    """

    retrieval_chain = (
        RunnablePassthrough.assign(
            context=itemgetter("question") | retriver_huggingface | format_docs,
        )
        | prompt
        | llm_openai
        | StrOutputParser()
    )

    return retrieval_chain


def retrieval_chain_openai():
    """
    Create a retrieval chain using the openai retriever.
    """

    retrieval_chain = (
        RunnablePassthrough.assign(
            context=itemgetter("question") | retriver_openai | format_docs,
        )
        | prompt
        | llm_openai
        | StrOutputParser()
    )

    return retrieval_chain


def main():
    print("Starting RAG Udemy Lessons Learned retriever...")

    question = "Que debo tener encuenta para humedades en apartamentos"

    chain_huggingface = retrieval_chain_huggingface()
    response_huggingface = chain_huggingface.invoke({"question": question})

    chain_openai = retrieval_chain_openai()
    response_openai = chain_openai.invoke({"question": question})
    print("#" * 100 + "\n")
    print("response_huggingface: ", response_huggingface)
    print("#" * 100 + "\n")
    print("response_openai: ", response_openai)
    print("#" * 100 + "\n")


if __name__ == "__main__":
    main()
