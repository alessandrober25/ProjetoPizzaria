import os
import re
import sys
from html import escape
import psycopg
from psycopg.rows import dict_row
from dotenv import load_dotenv
from fastapi import FastAPI, Form
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel
from langchain.agents import create_agent
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_mcp_adapters.client import MultiServerMCPClient
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, ContextTypes, filters
from core.atendente import consultar_cardapio

load_dotenv()
app = FastAPI(title="Senac Pizza Bot")

class MessageRequest(BaseModel):
    message: str

historicos_whatsapp = {}
historicos_telegram = {}
historico = []
agent = None
tg_app = None

# == Handlers do Telegram ==

async def tg_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    historicos_telegram[chat_id] = []
    await update.message.reply_text("Olá! Bem-vindo à Senac Pizzaria 🍕\nComo posso ajudar com seu pedido hoje?")

async def tg_responder(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    texto = update.message.text.strip()

    if chat_id not in historicos_telegram:
        historicos_telegram[chat_id] = []

    if texto.lower() in ("nova conversa", "reiniciar", "limpar"):
        historicos_telegram[chat_id].clear()
        await update.message.reply_text("Conversa reiniciada! Como posso ajudar?")
        return

    historicos_telegram[chat_id].append(("user", texto))
    resposta = await agent.ainvoke({"messages": historicos_telegram[chat_id]})
    historicos_telegram[chat_id] = resposta["messages"]

    texto_bruto = resposta["messages"][-1].text
    texto_html = re.sub(r"\*\*(.*?)\*\*", r"<b>\1</b>", escape(texto_bruto))
    await update.message.reply_text(texto_html, parse_mode="HTML")

# == Ciclo de vida do FastAPI (Agente MCP + Telegram) ==

@app.on_event("startup")
async def iniciar():
    global agent, tg_app
    llm = ChatGoogleGenerativeAI(model="gemini-3.5-flash-lite")
    client = MultiServerMCPClient({
        "pizzaria": {
            "command": sys.executable,
            "args": ["core/servidor_mcp.py"],
            "transport": "stdio",
            "env": os.environ.copy(),
        }
    })
    ferramentas_mcp = await client.get_tools()
    agent = create_agent(
        model=llm,
        tools=[consultar_cardapio] + ferramentas_mcp,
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

    token_tg = os.getenv("TELEGRAM_BOT_TOKEN")
    if token_tg:
        try:
            tg_app = ApplicationBuilder().token(token_tg).build()
            tg_app.add_handler(CommandHandler("start", tg_start))
            tg_app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, tg_responder))
            await tg_app.initialize()
            await tg_app.start()
            await tg_app.updater.start_polling(drop_pending_updates=True)
        except Exception as e:
            print(f"Aviso ao iniciar Telegram: {e}")
            tg_app = None

@app.on_event("shutdown")
async def encerrar():
    if tg_app:
        await tg_app.updater.stop()
        await tg_app.stop()
        await tg_app.shutdown()

def get_db_connection():
    return psycopg.connect(os.getenv("DATABASE_URL"), row_factory=dict_row)

# == GET endpoints ==

@app.get("/")
async def pagina_inicial():
    return FileResponse("static/index.html")

@app.get("/pedidos")
def listar_pedidos():
    with get_db_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute("""
                SELECT id, cliente, sabor, tamanho, valor_total, quantidade,
                       COALESCE(status, 'Recebido') AS status,
                       COALESCE(observacoes, '') AS observacoes,
                       criado_em
                FROM pedidos
                WHERE COALESCE(status, 'Recebido') NOT IN ('Entregue', 'Cancelado', 'Pronto p/ Entrega')
                ORDER BY id ASC
            """)
            pedidos = cursor.fetchall()

            total_pizzas = sum(p["quantidade"] for p in pedidos)
            preparo_min = 15 + max(0, total_pizzas - 1) * 3
            return {
                "pedidos": pedidos,
                "tempo_limite_segundos": preparo_min * 60
            }

@app.get("/cozinha")
async def pagina_cozinha():
    return FileResponse("static/cozinha.html")

# == POST endpoints ==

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

@app.post("/whatsapp")
async def whatsapp_webhook(Body: str = Form(...), From: str = Form(...)):
    if From not in historicos_whatsapp:
        historicos_whatsapp[From] = []

    if Body.strip().lower() in ("nova conversa", "reiniciar", "limpar"):
        historicos_whatsapp[From].clear()
        xml_limpo = "<Response><Message>Conversa reiniciada! Como posso ajudar com seu pedido hoje?</Message></Response>"
        return Response(content=xml_limpo, media_type="application/xml")

    historicos_whatsapp[From].append(("user", Body))

    resposta = await agent.ainvoke({"messages": historicos_whatsapp[From]})
    historicos_whatsapp[From] = resposta["messages"]

    texto_final = resposta["messages"][-1].text.replace("**", "*")
    xml_resposta = f"<Response><Message>{escape(texto_final)}</Message></Response>"
    return Response(content=xml_resposta, media_type="application/xml")