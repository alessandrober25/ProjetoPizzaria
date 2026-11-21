import asyncio
from dotenv import load_dotenv
from langchain_core.tools import tool
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain.agents import create_agent
from rag_cardapio import busca_no_cardapio

load_dotenv()

@tool
def consultar_cardapio(pergunta: str) -> str:
    """Consulta sabores, ingredientes, preços e taxas no cardápio da pizzaria."""
    resultados = busca_no_cardapio(pergunta)
    return resultados

async def main():
    llm = ChatGoogleGenerativeAI(model="gemini-3.5-flash-lite")

    client = MultiServerMCPClient({
        "pizzaria": {
            "command": "python",
            "args": ["servidor_mcp.py"],
            "transport": "stdio", 
        }
    })

    ferramentas_mcp = await client.get_tools()
    todas_ferramentas = [consultar_cardapio] + ferramentas_mcp

    agent = create_agent(
        model=llm,
        tools=todas_ferramentas,
        system_prompt= "Você é o atendente virtual da pizzaria. Ajude os clientes apenas com "
            "dúvidas sobre o cardápio, preços, prazos e gerenciamento de pedidos "
            "(registrar, consultar, atualizar ou cancelar). Recuse educadamente "
            "assuntos fora da pizzaria."
        )

    historico = []
    print("Atendente virtual da pizzaria. Digite 'sair' para encerrar.\n")

    while True:
        pergunta = input("Você: ")
        if pergunta.lower() == "sair":
            print("Encerrando o atendimento. Até logo!")
            break

        historico.append(("user", pergunta))
        resposta = await agent.ainvoke({"messages": historico})
        historico = resposta["messages"]

        print(f"Atendente: {resposta['messages'][-1].text}")

if __name__ == "__main__":
    asyncio.run(main())