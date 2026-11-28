import os
from dotenv import load_dotenv
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, ContextTypes, filters
import api
import re
from html import escape

load_dotenv()

historicos_telegram = {}

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    historicos_telegram[chat_id] = []
    await update.message.reply_text("Olá! Bem-vindo à Senac Pizzaria 🍕\nComo posso ajudar com seu pedido hoje?")

async def responder(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    texto = update.message.text.strip()

    if chat_id not in historicos_telegram:
        historicos_telegram[chat_id] = []

    if texto.lower() in ("nova conversa", "reiniciar", "limpar"):
        historicos_telegram[chat_id].clear()
        await update.message.reply_text("Conversa reiniciada! Como posso ajudar?")
        return

    historicos_telegram[chat_id].append(("user", texto))
    resposta = await api.agent.ainvoke({"messages": historicos_telegram[chat_id]})
    historicos_telegram[chat_id] = resposta["messages"]

    texto_bruto = resposta["messages"][-1].text
    texto_html = re.sub(r"\*\*(.*?)\*\*", r"<b>\1</b>", escape(texto_bruto))
    await update.message.reply_text(texto_html, parse_mode="HTML")

async def pos_inicializacao(application):
    await api.iniciar()

if __name__ == "__main__":
    app_tg = (
        ApplicationBuilder()
        .token(os.getenv("TELEGRAM_BOT_TOKEN"))
        .post_init(pos_inicializacao)
        .build()
    )
    app_tg.add_handler(CommandHandler("start", start))
    app_tg.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, responder))
    print("Bot do Telegram rodando...")
    app_tg.run_polling()