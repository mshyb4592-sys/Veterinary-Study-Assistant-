import os
import tempfile
from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
)
from google import genai

BOT_TOKEN = os.environ["BOT_TOKEN"]
GEMINI_API_KEY = os.environ["GEMINI_API_KEY"]
MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

ai = genai.Client(api_key=GEMINI_API_KEY)

SYSTEM_PROMPT = """
You are Veterinary Study Assistant.
Act as a professional veterinary medicine professor.
Explain in simple Egyptian Arabic.
Include English scientific terminology and Arabic meanings.
Focus on high-yield exam points.
Create MCQs with answers and explanations.
Never invent facts. Mention uncertainty when needed.
"""

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "أهلاً بيك في Veterinary Study Assistant 🩺\n\n"
        "أنا مساعدك في دراسة الطب البيطري.\n"
        "ابعت سؤالك أو محاضرتك PDF وابدأ المذاكرة!"
    )

async def answer(update: Update, context: ContextTypes.DEFAULT_TYPE):
    question = update.message.text
    try:
        result = ai.models.generate_content(
            model=MODEL,
            contents=SYSTEM_PROMPT + "\n\n" + question
        )
        await update.message.reply_text(
            result.text or "لم أتمكن من إنشاء إجابة."
        )
    except Exception:
        await update.message.reply_text(
            "حصل خطأ أثناء الاتصال بالذكاء الاصطناعي. حاول لاحقاً."
        )

async def pdf_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    document = update.message.document

    if document.mime_type != "application/pdf":
        await update.message.reply_text("من فضلك أرسل ملف PDF.")
        return

    if document.file_size > 15 * 1024 * 1024:
        await update.message.reply_text("حجم الملف أكبر من 15 ميجابايت.")
        return

    path = None
    try:
        with tempfile.NamedTemporaryFile(
            suffix=".pdf", delete=False
        ) as temp:
            path = temp.name

        file = await context.bot.get_file(document.file_id)
        await file.download_to_drive(path)

        uploaded = ai.files.upload(file=path)
        question = (
            update.message.caption
            or "اشرح المحاضرة بالمصري، ولخص أهم النقاط "
               "وأنشئ أسئلة MCQ بالإجابات."
        )

        result = ai.models.generate_content(
            model=MODEL,
            contents=[
                SYSTEM_PROMPT,
                uploaded,
                question
            ]
        )

        await update.message.reply_text(
            result.text or "لم أتمكن من تحليل الملف."
        )

    except Exception:
        await update.message.reply_text(
            "حصل خطأ أثناء قراءة الملف. حاول مرة أخرى."
        )
    finally:
        if path and os.path.exists(path):
            os.remove(path)

def main():
    base_url = os.environ["RENDER_EXTERNAL_URL"].rstrip("/")
    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", start))
    app.add_handler(
        MessageHandler(filters.Document.PDF, pdf_handler)
    )
    app.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, answer)
    )

    app.run_webhook(
        listen="0.0.0.0",
        port=int(os.environ.get("PORT", 10000)),
        url_path=BOT_TOKEN,
        webhook_url=f"{base_url}/{BOT_TOKEN}",
        secret_token=os.environ.get("WEBHOOK_SECRET"),
    )

if __name__ == "__main__":
    main()
