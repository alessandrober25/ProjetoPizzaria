import os
from dotenv import load_dotenv
from langchain.chat_models import init_chat_model
from langchain_google_genai import ChatGoogleGenerativeAI

load_dotenv

llm = ChatGoogleGenerativeAI(
    model="gemini-3.5-flash-lite",
    temperature = 0.2
)

resposta = llm.invoke("Qual a cor de gato mais predominante?")


print(resposta.content)