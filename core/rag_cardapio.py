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


def _buscar_por_categoria(pergunta: str, categoria: str, k: int = 4) -> str:
    store = _obter_vector_store()
    resultados = store.similarity_search(
        pergunta,
        k=k,
        filter=lambda doc: doc.metadata.get("categoria") == categoria,
    )
    if not resultados:
        return f"Nenhuma informação encontrada na base de {categoria}."
    return "\n\n".join(
        f"[{doc.metadata.get('categoria', '').upper()}]\n{doc.page_content}"
        for doc in resultados
    )


def busca_no_cardapio(pergunta: str, k: int = 4) -> str:
    """Busca semântica exclusivamente no cardápio (sabores, ingredientes, tamanhos, bordas e bebidas)."""
    _obter_vector_store()
    gatilhos_completos = (
        "cardapio completo", "cardápio completo",
        "todos os sabores", "todo o cardápio", "todo o cardapio"
    )
    if _cardapio_completo and any(g in pergunta.lower() for g in gatilhos_completos):
        return _cardapio_completo
    return _buscar_por_categoria(pergunta, "cardapio", k=k)


def busca_entregas(pergunta: str, k: int = 3) -> str:
    """Busca semântica sobre bairros atendidos, taxas de entrega e regras de retirada."""
    return _buscar_por_categoria(pergunta, "entrega", k=k)


def busca_promocoes(pergunta: str, k: int = 3) -> str:
    """Busca semântica sobre promoções, combos vigentes e descontos."""
    return _buscar_por_categoria(pergunta, "promocoes", k=k)


def busca_faq(pergunta: str, k: int = 3) -> str:
    """Busca semântica no FAQ (horário de funcionamento, formas de pagamento e políticas gerais)."""
    return _buscar_por_categoria(pergunta, "faq", k=k)