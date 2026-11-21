from dotenv import load_dotenv
from pathlib import Path
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.documents import Document
from langchain_core.vectorstores import InMemoryVectorStore
from langchain_google_genai import GoogleGenerativeAIEmbeddings

load_dotenv()

caminho = Path("cardapio.txt")
carregarRAG= caminho.read_text(encoding="utf-8")

documento = [
    Document(
        page_content=carregarRAG,
        metadata={"source": str(caminho)}
    )
]

splitter = RecursiveCharacterTextSplitter(
    chunk_size = 200,
    chunk_overlap = 30
)

pedacos = splitter.split_documents(documento)


print(len(pedacos))


embeddings = GoogleGenerativeAIEmbeddings(
    model ="models/gemini-embedding-001"
)

vector_store = InMemoryVectorStore.from_documents(pedacos, embeddings)

def busca_no_cardapio(pergunta: str) -> str:
    resultados = vector_store.similarity_search(pergunta, k=2) 
    for doc in resultados:
        return "\n".join([doc.page_content for doc in resultados])

