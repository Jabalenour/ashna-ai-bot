"""
main.py — Ashna AI Telegram Bot
চ্যাট + ভিশন (ছবি বুঝা) + ছবি জেনারেশন + মেমোরি + মডেল/স্টাইল সিলেক্ট।
হোস্টিং: polling (Render Web Service বা Background Worker) অথবা webhook।
"""
from __future__ import annotations

import html
import io
import logging
import re

from telegram import (
    BotCommand,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Update,
)
from telegram.constants import ChatAction, ParseMode
from telegram.error import BadRequest, TelegramError
from telegram.ext import (
    Application,
    ApplicationBuilder,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from ai import AIClient, AIError
from config import MODELS, STYLES, load_settings, system_prompt
from storage import Storage

logging.basicConfig(
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s", level=logging.INFO
)
logging.getLogger("httpx").setLevel(logging.WARNING)
log = logging.getLogger("ashna-bot")

S = load_settings()
DB = Storage(S.db_path)
AI = AIClient(
    S.gemini_keys, S.text_model, S.image_model, S.temp, S.max_output_tokens
)

BOT_NAME = "Ashna AI"
TG_LIMIT = 3800  # Telegram-এর 4096 লিমিটের নিরাপদ সীমা

WELCOME = (
    f"👋 <b>স্বাগতম {BOT_NAME}-তে!</b>\n\n"
    "আমি একটি স্মার্ট AI — ChatGPT-এর মতো কথা বলতে পারি, ছবি বুঝতে পারি, নতুন ছবিও বানাতে পারি।\n\n"
    "<b>যা যা করতে পারি:</b>\n"
    "💬 যেকোনো প্রশ্নের উত্তর (বাংলা / English / Banglish)\n"
    "🖼 ছবি পাঠান → আমি বুঝে বর্ণনা/উত্তর দেব\n"
    "🎨 <code>/img একটি ভবিষ্যতের শহর</code> → ছবি বানাব\n"
    "🧠 <code>/model</code> → AI মডেল বদলান\n"
    "🎭 <code>/style</code> → ব্যক্তিত্ব বদলান (কোডার/শিক্ষক/রাইটার)\n"
    "🗑 <code>/clear</code> → চ্যাট মেমোরি মুছুন\n\n"
    "শুধু লিখে শুরু করুন 👇"
)

HELP = (
    "<b>📖 কমান্ড তালিকা</b>\n\n"
    "/start — শুরু\n"
    "/help — এই সাহায্য\n"
    "/img &lt;বর্ণনা&gt; — ছবি তৈরি\n"
    "/model — AI মডেল বাছুন\n"
    "/style — ব্যক্তিত্ব বাছুন\n"
    "/clear — মেমোরি মুছুন\n"
    "/id — আপনার Telegram ID\n\n"
    "<i>টিপস:</i> ছবিতে ক্যাপশন দিলে সেই অনুযায়ী প্রশ্ন করব।"
)


# --------------------------------------------------------------------- helpers
def split_message(text: str, limit: int = TG_LIMIT) -> list[str]:
    if len(text) <= limit:
        return [text]
    chunks, buf = [], ""
    for line in text.splitlines(keepends=True):
        if len(buf) + len(line) > limit:
            if buf:
                chunks.append(buf)
            buf = line
        else:
            buf += line
    if buf:
        chunks.append(buf)
    return chunks


async def reply_text_safe(message, text: str) -> None:
    """Markdown-এ এরর হলে plain টেক্সটে ফলব্যাক করে পাঠায়।"""
    for chunk in split_message(text):
        try:
            await message.reply_text(chunk, parse_mode=ParseMode.MARKDOWN)
        except (BadRequest, TelegramError):
            await message.reply_text(chunk, disable_web_page_preview=True)


def ai_keyboard(user_id: int) -> InlineKeyboardMarkup:
    prefs = DB.get_prefs(user_id)
    rows = []
    for mid, meta in MODELS.items():
        mark = "✅ " if mid == prefs.get("model") else ""
        rows.append([InlineKeyboardButton(mark + meta["label"], callback_data=f"model|{mid}")])
    return InlineKeyboardMarkup(rows)


def style_keyboard(user_id: int) -> InlineKeyboardMarkup:
    prefs = DB.get_prefs(user_id)
    rows, row = [], []
    for sid, meta in STYLES.items():
        mark = "✅ " if sid == prefs.get("style") else ""
        row.append(InlineKeyboardButton(mark + meta["label"], callback_data=f"style|{sid}"))
        if len(row) == 2:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    return InlineKeyboardMarkup(rows)


# ------------------------------------------------------------------- commands
async def cmd_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    DB.touch_user(update.effective_user.id)
    await update.effective_message.reply_text(
        WELCOME, parse_mode=ParseMode.HTML, disable_web_page_preview=True
    )


async def cmd_help(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    await update.effective_message.reply_text(HELP, parse_mode=ParseMode.HTML)


async def cmd_id(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    u = update.effective_user
    await update.effective_message.reply_text(
        f"🆔 আপনার ID: <code>{u.id}</code>\n👤 নাম: {html.escape(u.full_name or '')}",
        parse_mode=ParseMode.HTML,
    )


async def cmd_clear(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    n = DB.clear(update.effective_user.id)
    await update.effective_message.reply_text(f"🧹 মেমোরি মুছে ফেলা হয়েছে ({n} মেসেজ)। নতুন করে শুরু করুন!")


async def cmd_model(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    uid = update.effective_user.id
    DB.touch_user(uid)
    await update.effective_message.reply_text(
        "🧠 <b>AI মডেল বাছুন:</b>", parse_mode=ParseMode.HTML,
        reply_markup=ai_keyboard(uid),
    )


async def cmd_style(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    uid = update.effective_user.id
    DB.touch_user(uid)
    await update.effective_message.reply_text(
        "🎭 <b>বটের ব্যক্তিত্ব বাছুন:</b>", parse_mode=ParseMode.HTML,
        reply_markup=style_keyboard(uid),
    )


async def on_callback(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    await q.answer()
    uid = q.from_user.id
    try:
        kind, value = q.data.split("|", 1)
    except ValueError:
        return
    if kind == "model" and value in MODELS:
        DB.set_pref(uid, "model", value)
        await q.edit_message_text(
            f"✅ মডেল সেট: <b>{MODELS[value]['label']}</b>", parse_mode=ParseMode.HTML,
            reply_markup=ai_keyboard(uid),
        )
    elif kind == "style" and value in STYLES:
        DB.set_pref(uid, "style", value)
        await q.edit_message_text(
            f"✅ ব্যক্তিত্ব সেট: <b>{STYLES[value]['label']}</b>", parse_mode=ParseMode.HTML,
            reply_markup=style_keyboard(uid),
        )


# ---------------------------------------------------------------- image flow
async def do_generate_image(update: Update, prompt: str) -> None:
    msg = update.effective_message
    prompt = prompt.strip()
    if not prompt:
        await msg.reply_text("ছবি কীসের হবে? লিখুন: /img একটি সোনালি বিড়াল")
        return
    await msg.chat.send_action(ChatAction.UPLOAD_PHOTO)
    status = await msg.reply_text("🎨 ছবি তৈরি হচ্ছে… একটু অপেক্ষা করুন ⏳")
    try:
        data, note = await AI.generate_image(prompt)
        await status.delete()
        await msg.reply_photo(
            photo=io.BytesIO(data),
            caption=f"✨ <b>{html.escape(prompt[:900])}</b>",
            parse_mode=ParseMode.HTML,
        )
        if note:
            await msg.reply_text(f"ℹ️ {note}")
    except AIError as exc:
        await status.edit_text(f"❌ {exc}")
    except Exception as exc:  # noqa: BLE001
        log.exception("image failed")
        await status.edit_text(f"❌ ছবি তৈরি করা যায়নি: {exc}")


async def cmd_image(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    prompt = " ".join(ctx.args) if ctx.args else ""
    # "/img একটি বিড়াল" — কমান্ড ছাড়া বাকি অংশ
    if not prompt:
        text = update.effective_message.text or ""
        prompt = re.sub(r"^/[a-zA-Z]+(@\w+)?\s*", "", text).strip()
    await do_generate_image(update, prompt)


# -------------------------------------------------------------- text chat flow
async def on_text(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    msg = update.effective_message
    user = update.effective_user
    text = (msg.text or "").strip()
    if not text:
        return
    uid = user.id
    DB.touch_user(uid)

    # গ্রুপে বটকে মেনশন/রিপ্লাই না করলে চুপ থাকুক (প্রাইভেসিতে সব কাজ)
    if msg.chat.type in ("group", "supergroup") and not S.allow_groups:
        return

    # ইনলাইন ছবি চাওয়ার শর্টকাট: "img একটি বিড়াল" / "ছবি বানাও ..."
    low = text.lower()
    inline_img = re.match(r"^(img|image|imagine|draw|picture|ছবি)\s+(.+)", low, re.S)
    if inline_img and not msg.reply_to_message:
        await do_generate_image(update, inline_img.group(2))
        return

    prefs = DB.get_prefs(uid)
    model = prefs.get("model") or S.text_model
    style = prefs.get("style") or "assistant"
    prompt_lock = system_prompt(style, BOT_NAME)

    history = DB.history(uid, S.history_limit)
    history.append({"role": "user", "text": text})

    await msg.chat.send_action(ChatAction.TYPING)
    placeholder = await msg.reply_text("🤔 ভাবছি…")

    # পছন্দের মডেল সাময়িকভাবে প্রয়োগ
    old_model = AI.text_model
    AI.text_model = model if model in MODELS else old_model
    try:
        answer = await AI.chat(prompt_lock, history)
        DB.add_message(uid, "user", text, msg.chat_id)
        DB.add_message(uid, "model", answer, msg.chat_id)
        await placeholder.delete()
        await reply_text_safe(msg, answer)
    except AIError as exc:
        await placeholder.edit_text(f"❌ {exc}")
    except Exception as exc:  # noqa: BLE001
        log.exception("chat failed")
        await placeholder.edit_text(f"❌ সমস্যা হয়েছে: {exc}")
    finally:
        AI.text_model = old_model


async def on_photo(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    msg = update.effective_message
    user = update.effective_user
    DB.touch_user(user.id)
    await msg.chat.send_action(ChatAction.TYPING)
    status = await msg.reply_text("🖼 ছবিটা দেখছি… একটু সময় দিন 👀")

    try:
        tg_file = await ctx.bot.get_file(msg.photo[-1].file_id)
        raw = bytes(await tg_file.download_as_bytearray())
        caption = (msg.caption or "").strip()
        prompt = caption or (
            "এই ছবিটি খুব ভালোভাবে বিশ্লেষণ করুন: কী আছে, বিস্তারিত বর্ণনা, "
            "লেখা থাকলে পড়ে দিন, এবং গুরুত্বপূর্ণ পর্যবেক্ষণ দিন। ব্যবহারকারীর ভাষায় উত্তর দিন।"
        )
        prefs = DB.get_prefs(user.id)
        answer = await AI.vision(
            raw, "image/jpeg", prompt, system_prompt(prefs.get("style") or "assistant", BOT_NAME)
        )
        DB.add_message(user.id, "user", f"[photo] {prompt}", msg.chat_id)
        DB.add_message(user.id, "model", answer, msg.chat_id)
        await status.delete()
        await reply_text_safe(msg, answer)
    except AIError as exc:
        await status.edit_text(f"❌ {exc}")
    except Exception as exc:  # noqa: BLE001
        log.exception("vision failed")
        await status.edit_text(f"❌ ছবি বিশ্লেষণ ব্যর্থ: {exc}")


async def on_error(update: object, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    log.error("Update error: %s", ctx.error)


# ------------------------------------------------------------------------- app
async def post_init(app: Application) -> None:
    cmds = [
        BotCommand("start", "শুরু করুন"),
        BotCommand("img", "ছবি তৈরি করুন"),
        BotCommand("model", "AI মডেল বদলান"),
        BotCommand("style", "ব্যক্তিত্ব বদলান"),
        BotCommand("clear", "মেমোরি মুছুন"),
        BotCommand("id", "আপনার ID"),
        BotCommand("help", "সাহায্য"),
    ]
    try:
        await app.bot.set_my_commands(cmds)
        me = await app.bot.get_me()
        setattr(AI, "_username", me.username)
        log.info("Bot @%s ready ✅", me.username)
    except TelegramError as exc:
        log.warning("post_init: %s", exc)


def build_app() -> Application:
    app = ApplicationBuilder().token(S.bot_token).post_init(post_init).build()
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("help", cmd_help))
    app.add_handler(CommandHandler("id", cmd_id))
    app.add_handler(CommandHandler("clear", cmd_clear))
    app.add_handler(CommandHandler("model", cmd_model))
    app.add_handler(CommandHandler("style", cmd_style))
    app.add_handler(CommandHandler("img", cmd_image))
    app.add_handler(CommandHandler("image", cmd_image))
    app.add_handler(CommandHandler("imagine", cmd_image))
    app.add_handler(CallbackQueryHandler(on_callback))
    app.add_handler(MessageHandler(filters.PHOTO, on_photo))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
    app.add_error_handler(on_error)
    return app


def main() -> None:
    if not S.bot_token or not S.gemini_keys:
        raise SystemExit("❌ TELEGRAM_BOT_TOKEN ও GEMINI_API_KEY .env-এ সেট করুন।")
    app = build_app()
    if S.webhook_url:
        log.info("Starting in WEBHOOK mode on port %s", S.port)
        app.run_webhook(
            listen="0.0.0.0", port=S.port, url_path=S.bot_token,
            webhook_url=S.webhook_url, drop_pending_updates=True,
            allowed_updates=Update.ALL_TYPES,
        )
    else:
        log.info("Starting in POLLING mode")
        app.run_polling(allowed_updates=Update.ALL_TYPES, drop_pending_updates=True)


if __name__ == "__main__":
    main()
