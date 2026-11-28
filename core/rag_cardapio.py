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

_vector_store = None
_cardapio_completo = ""

def _obter_vector_store():
    global _vector_store, _cardapio_completo
    if _vector_store is not None:
        return _vector_store

    documentos = []
    for caminho_str, categoria in ARQUIVOS:
        caminho = Path(caminho_str)
        if not caminho.exists():
            continue
        conteudo = caminho.read_text(encoding="utf-8")
        if categoria == "cardapio":
            _cardapio_completo = conteudo
        documentos.append(
            Document(
                page_content=conteudo,
                metadata={"source": caminho_str, "categoria": categoria}
            )
        )

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=800,
        chunk_overlap=100,
    )

    pedacos = splitter.split_documents(documentos)

    embeddings = GoogleGenerativeAIEmbeddings(
        model="models/gemini-embedding-001"
    )

    _vector_store = InMemoryVectorStore.from_documents(pedacos, embeddings)
    return _vector_store

def busca_no_cardapio(pergunta: str, k: int = 4) -> str:
    """Busca semântica nos documentos da pizzaria (cardápio, FAQ, entrega e promoções)."""
    store = _obter_vector_store()

    gatilhos_completos = ("cardapio completo", "cardápio completo", "todos os sabores", "todo o cardápio", "todo o cardapio")
    if _cardapio_completo and any(g in pergunta.lower() for g in gatilhos_completos):
        return _cardapio_completo

    resultados = store.similarity_search(pergunta, k=k)
    return "\n\n".join(
        f"[{doc.metadata.get('categoria', '').upper()}]\n{doc.page_content}"
        for doc in resultados
    )