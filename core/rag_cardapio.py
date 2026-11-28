from dotenv import load_dotenv
from pathlib import Path
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.documents import Document
from langchain_core.vectorstores import InMemoryVectorStore
from langchain_google_genai import GoogleGenerativeAIEmbeddings

load_dotenv()

ARQUIVOS = [
    ("data/cardapio.txt",       "cardapio"),
    ("data/faq.txt",            "faq"),
    ("data/areas_entrega.txt",  "entrega"),
    ("data/promocoes.txt",      "promocoes"),
]

documentos = []
cardapio_completo = ""

for caminho_str, categoria in ARQUIVOS:
    caminho = Path(caminho_str)
    if not caminho.exists():
        continue
    conteudo = caminho.read_text(encoding="utf-8")
    if categoria == "cardapio":
        cardapio_completo = conteudo
    documentos.append(
        Document(
            page_content=conteudo,
            metadata={"source": caminho_str, "categoria": categoria}
        )
    )

splitter = RecursiveCharacterTextSplitter(
    chunk_size=300,
    chunk_overlap=50,
)

pedacos = splitter.split_documents(documentos)

embeddings = GoogleGenerativeAIEmbeddings(
    model="models/gemini-embedding-001"
)

vector_store = InMemoryVectorStore.from_documents(pedacos, embeddings)

def busca_no_cardapio(pergunta: str, k: int = 4) -> str:
    """Busca semântica nos documentos da pizzaria (cardápio, FAQ, entrega e promoções)."""
    gatilhos_completos = ("cardapio completo", "cardápio completo", "todos os sabores", "todo o cardápio", "todo o cardapio")
    if cardapio_completo and any(g in pergunta.lower() for g in gatilhos_completos):
        return cardapio_completo

    resultados = vector_store.similarity_search(pergunta, k=k)
    return "\n\n".join(
        f"[{doc.metadata.get('categoria', '').upper()}]\n{doc.page_content}"
        for doc in resultados
    )