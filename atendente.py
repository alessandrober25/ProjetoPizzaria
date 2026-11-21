import asyncio
from dotenv import load_dotenv
from langchain_core.tools import tool
from langchain_mcp_adapters.client import MultiServerMCPClient
from rag_cardapio import busca_no_cardapio

load_dotenv()

@tool
def consultar_cardapio(pergunta: str) -> str:
    """Consulta sabores, ingredientes, preços e taxas no cardápio da pizzaria."""
    resultados = busca_no_cardapio(pergunta)
    return resultados