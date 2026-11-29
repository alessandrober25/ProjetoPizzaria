import os
import re
from html import escape
import psycopg
from psycopg.rows import dict_row
from dotenv import load_dotenv
from fastapi import FastAPI, Form
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, ContextTypes, filters
from core.atendente import criar_agente_pizzaria

load_dotenv()
app = FastAPI(title="Senac Pizza Bot")


class MessageRequest(BaseModel):
    message: str
    session_id: str = "default"


class ClearRequest(BaseModel):
    session_id: str = "default"


historicos_whatsapp = {}
historicos_telegram = {}
historicos_web = {}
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
    agent = await criar_agente_pizzaria()

    token_tg = os.getenv("TELEGRAM_BOT_TOKEN")
    ativar_tg = os.getenv("ATIVAR_TELEGRAM", "true").lower() == "true"

    if token_tg and ativar_tg:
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
    sid = dados.session_id
    if sid not in historicos_web:
        historicos_web[sid] = []

    historicos_web[sid].append(("user", dados.message))
    resposta = await agent.ainvoke({"messages": historicos_web[sid]})
    historicos_web[sid] = resposta["messages"]
    return {"response": resposta["messages"][-1].text}


@app.post("/limpar_historico")
async def limpar_historico(dados: ClearRequest | None = None):
    if dados and dados.session_id in historicos_web:
        historicos_web[dados.session_id].clear()
    else:
        historicos_web.clear()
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