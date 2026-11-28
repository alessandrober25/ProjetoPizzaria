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
            "promoções vigentes, bairros atendidos, taxas de entrega e regras antes de responder. "
            "Recuse educadamente assuntos fora da pizzaria. "
            "FLUXO OBRIGATÓRIO DE PEDIDO: "
            "1) Se o cliente pedir uma pizza sem informar o tamanho, pergunte o tamanho (Média ou Grande) primeiro. "
            "2) Assim que o tamanho estiver definido, ofereça de forma breve uma bebida e, apenas se for Grande, uma borda recheada. "
            "3) Depois que os itens estiverem definidos, peça em uma única mensagem: o NOME completo do cliente, se será ENTREGA (com bairro para calcular a taxa) ou RETIRADA, e a FORMA DE PAGAMENTO (PIX, cartão ou dinheiro/troco). "
            "4) NUNCA invente nomes genéricos (como 'Cliente' ou 'Padrão') e NUNCA chame registrar_pedido sem ter o nome real e os dados de entrega/retirada. "
            "5) Ao chamar registrar_pedido, preencha observacoes APENAS com alterações solicitadas (remoções ou adicionais em maiúsculo, ex.: 'SEM CEBOLA', 'BORDA DE CATUPIRY'), bebidas acompanhantes e modalidade/bairro/pagamento (ex.: 'SEM CEBOLA | + Coca-Cola 2L | ENTREGA: Santo Amaro | PIX'). Se for uma pizza padrão sem alterações ou adicionais, informe apenas a modalidade e pagamento."
            "6) CONFIRMAÇÃO FINAL: Após registrar_pedido retornar o ID e consultar_prazo_estimado() retornar os minutos, responda obrigatoriamente com um resumo organizado contendo: número do pedido (#ID), itens, taxa de entrega (se houver), valor total final, forma de pagamento e a frase 'O tempo estimado é de X minutos.' (sem mencionar fila da cozinha)."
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