import asyncio
import sys
from dotenv import load_dotenv
from langchain_core.tools import tool
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain.agents import create_agent
from core.rag_cardapio import busca_no_cardapio

load_dotenv()

@tool
def consultar_cardapio(pergunta: str) -> str:
    """Consulta o cardápio (sabores, ingredientes, preços), promoções ativas, áreas/taxas de entrega e perguntas frequentes (FAQ) da pizzaria via RAG."""
    return busca_no_cardapio(pergunta)

async def main():
    llm = ChatGoogleGenerativeAI(model="gemini-3.5-flash-lite")

    client = MultiServerMCPClient({
        "pizzaria": {
            "command": sys.executable,
            "args": ["core/servidor_mcp.py"],
            "transport": "stdio",
        }
    })

    ferramentas_mcp = await client.get_tools()
    todas_ferramentas = [consultar_cardapio] + ferramentas_mcp

    agent = create_agent(
        model=llm,
        tools=todas_ferramentas,
        system_prompt=(
            "Você é o atendente virtual da Senac Pizzaria. Ajude os clientes apenas com "
            "dúvidas sobre o cardápio, promoções, áreas e taxas de entrega, horário/FAQ e "
            "gerenciamento de pedidos (registrar, consultar, atualizar ou cancelar). "
            "Use sempre a ferramenta consultar_cardapio para verificar sabores, preços, "
            "promoções vigentes, bairros atendidos e regras da pizzaria antes de responder. "
            "Recuse educadamente assuntos fora da pizzaria. "
            "Sempre que o cliente perguntar sobre prazo ou finalizar um pedido, "
            "chame consultar_prazo_estimado() para informar o tempo atualizado conforme a fila da cozinha."
        )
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