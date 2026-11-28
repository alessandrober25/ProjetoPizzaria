from fastapi import FastAPI
from fastapi.responses import FileResponse, Response
from fastapi import Form
from pydantic import BaseModel
from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain.agents import create_agent
from core.atendente import consultar_cardapio
from psycopg.rows import dict_row
import psycopg
import os

load_dotenv()
app = FastAPI(title="Senac Pizza Bot")

class MessageRequest(BaseModel):
    message: str

historico = []
agent = None

@app.on_event("startup")
async def iniciar():
    global agent
    llm = ChatGoogleGenerativeAI(model="gemini-3.5-flash-lite")
    client = MultiServerMCPClient({
        "pizzaria": {
            "command": "python",
            "args": ["core/servidor_mcp.py"],
            "transport": "stdio",
        }
    })
    ferramentas_mcp = await client.get_tools()
    agent = create_agent(
        model = llm,
        tools = [consultar_cardapio] +ferramentas_mcp,
        system_prompt = "Você é o atendente virtual da pizzaria. Ajude os clientes apenas com "
            "dúvidas sobre o cardápio, preços, prazos e gerenciamento de pedidos "
            "(registrar, consultar, atualizar ou cancelar). Recuse educadamente "
            "assuntos fora da pizzaria."
            "Sempre que o cliente perguntar sobre prazo ou finalizar um pedido," 
            "chame consultar_prazo_estimado() para informar o tempo atualizado conforme a fila da cozinha."
    )

def get_db_connection():
     return psycopg.connect(os.getenv("DATABASE_URL"), row_factory=dict_row)

# == get endpoint

@app.get("/")
async def pagina_inicial():
    return FileResponse("static/index.html")

@app.get("/pedidos")
def listar_pedidos():
    with get_db_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute("""
                SELECT id, cliente, sabor, tamanho, valor_total, quantidade, status, criado_em
                FROM pedidos
                WHERE status NOT IN ('Entregue', 'Cancelado', 'Pronto p/ Entrega')
                ORDER BY id ASC
            """)
            pedidos = cursor.fetchall()

            qtd_fila = len(pedidos)
            preparo_min = 15 + max(0, qtd_fila - 1) * 3
            return {
                "pedidos": pedidos,
                "tempo_limite_segundos": preparo_min * 60
            }

@app.get("/cozinha")
async def pagina_cozinha():
    return FileResponse("static/cozinha.html")

# == post endpoint

@app.post("/chat")
async def chat(dados: MessageRequest):
    global historico
    historico.append(("user", dados.message))
    resposta = await agent.ainvoke({"messages": historico})
    historico = resposta["messages"]
    return {"response": resposta["messages"][-1].text}

@app.post("/limpar_historico")
async def limpar_historico():
    historico.clear()
    return {"message": "Histórico limpo."}

@app.post("/pedidos/{pedido_id}/atualizar_status")
async def atualizar_status_pedido(pedido_id: int, novo_status: str = Form(...)):
    with get_db_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                "UPDATE pedidos SET status = %s WHERE id = %s",
                (novo_status, pedido_id)
            )
            if cursor.rowcount == 0:
                return Response(content=f"Pedido #{pedido_id} não encontrado.", status_code=404)
            conn.commit()
    return {"message": f"Status do pedido #{pedido_id} atualizado para '{novo_status}'."}