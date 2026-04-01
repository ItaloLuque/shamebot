import os
import logging
from datetime import date
from dotenv import load_dotenv

load_dotenv()

from telegram import Update, ReplyKeyboardMarkup, ReplyKeyboardRemove
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ConversationHandler,
    ContextTypes,
    filters,
)
from telegram.constants import ParseMode

import storage
import ai

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

# Conversation states for /start onboarding
ASK_GOAL_1, ASK_GOAL_2, ASK_GOAL_3, ASK_TIME, CONFIRM = range(5)

# Conversation state for /checkin
CHECKIN_REPORT = 10

# Conversation state for /resetar
CONFIRM_RESET = 20


# ─── /start onboarding ────────────────────────────────────────────────────────

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    user = update.effective_user
    existing = storage.get_user(user.id)

    if existing:
        await update.message.reply_text(
            f"Você já tem um perfil, {user.first_name}! "
            "Use /metas para ver suas metas, /checkin para registrar o dia, "
            "ou /resetar para começar do zero."
        )
        return ConversationHandler.END

    context.user_data.clear()
    await update.message.reply_text(
        f"Olá, {user.first_name}! 👊 Bem-vindo ao *ShameBot*.\n\n"
        "Vou te ajudar a manter o foco nas suas metas com uma dose saudável de "
        "responsabilidade.\n\n"
        "Vamos configurar seu perfil. Primeiro: qual é a sua *Meta 1*?\n"
        "_(Ex: Treinar 3x por semana, Ler 20 minutos por dia, etc.)_",
        parse_mode=ParseMode.MARKDOWN,
    )
    return ASK_GOAL_1


async def ask_goal_1(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data["goal_1"] = update.message.text.strip()
    await update.message.reply_text(
        "Boa! Agora a *Meta 2*:", parse_mode=ParseMode.MARKDOWN
    )
    return ASK_GOAL_2


async def ask_goal_2(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data["goal_2"] = update.message.text.strip()
    await update.message.reply_text(
        "Quase lá! A *Meta 3*:", parse_mode=ParseMode.MARKDOWN
    )
    return ASK_GOAL_3


async def ask_goal_3(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data["goal_3"] = update.message.text.strip()

    keyboard = [["08:00", "12:00", "18:00", "21:00", "22:00"]]
    await update.message.reply_text(
        "Perfeito! Que horas você prefere fazer seu check-in diário?\n"
        "_(Apenas para referência — o bot não manda notificações automáticas ainda)_",
        reply_markup=ReplyKeyboardMarkup(keyboard, one_time_keyboard=True, resize_keyboard=True),
        parse_mode=ParseMode.MARKDOWN,
    )
    return ASK_TIME


async def ask_time(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data["checkin_time"] = update.message.text.strip()
    goals = [
        context.user_data["goal_1"],
        context.user_data["goal_2"],
        context.user_data["goal_3"],
    ]
    time_pref = context.user_data["checkin_time"]

    summary = "\n".join(f"{i+1}. {g}" for i, g in enumerate(goals))
    keyboard = [["✅ Confirmar", "❌ Recomeçar"]]
    await update.message.reply_text(
        f"Ótimo! Aqui está seu perfil:\n\n"
        f"*Metas:*\n{summary}\n\n"
        f"*Horário de check-in:* {time_pref}\n\n"
        f"Confirma?",
        reply_markup=ReplyKeyboardMarkup(keyboard, one_time_keyboard=True, resize_keyboard=True),
        parse_mode=ParseMode.MARKDOWN,
    )
    return CONFIRM


async def confirm_setup(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    choice = update.message.text.strip()
    user = update.effective_user

    if "Confirmar" in choice:
        goals = [
            context.user_data["goal_1"],
            context.user_data["goal_2"],
            context.user_data["goal_3"],
        ]
        profile = storage.new_user_profile(goals, context.user_data["checkin_time"])
        storage.save_user(user.id, profile)

        await update.message.reply_text(
            "Perfil criado! 🔥\n\n"
            "Agora use /checkin para registrar seu dia e começar sua streak.\n"
            "Comandos disponíveis:\n"
            "• /checkin — Relatar o dia\n"
            "• /metas — Ver metas e progresso\n"
            "• /semana — Relatório semanal\n"
            "• /resetar — Apagar perfil",
            reply_markup=ReplyKeyboardRemove(),
        )
        return ConversationHandler.END
    else:
        context.user_data.clear()
        await update.message.reply_text(
            "Tudo bem! Vamos recomeçar. Qual é a sua *Meta 1*?",
            reply_markup=ReplyKeyboardRemove(),
            parse_mode=ParseMode.MARKDOWN,
        )
        return ASK_GOAL_1


# ─── /checkin ─────────────────────────────────────────────────────────────────

async def checkin_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    user = update.effective_user
    profile = storage.get_user(user.id)

    if not profile:
        await update.message.reply_text(
            "Você ainda não tem um perfil! Use /start para configurar."
        )
        return ConversationHandler.END

    today_str = date.today().isoformat()
    if profile.get("last_checkin_date") == today_str:
        await update.message.reply_text(
            "Você já fez o check-in hoje! Volte amanhã. 💪"
        )
        return ConversationHandler.END

    await update.message.reply_text(
        "Como foi seu dia? Fala tudo — o que fez, o que não fez, como tá se sentindo. "
        "Sem julgamento... por enquanto. 😏\n\n_(Digite seu relato abaixo)_",
        parse_mode=ParseMode.MARKDOWN,
    )
    return CHECKIN_REPORT


async def checkin_receive(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    user = update.effective_user
    report = update.message.text.strip()
    profile = storage.get_user(user.id)

    await update.message.reply_text("Analisando seu relato... ⚙️")

    profile, missed = storage.update_streak(profile)
    personality_index = storage.get_current_personality_index(profile)
    recent = storage.get_recent_checkins(profile, 3)

    try:
        response = ai.analyze_checkin(
            user_name=user.first_name,
            goals=profile["goals"],
            report=report,
            streak=profile["streak"],
            missed_days=missed,
            personality_index=personality_index,
            recent_checkins=recent,
        )
    except Exception as e:
        logger.error(f"AI error: {e}")
        response = "Houve um erro ao processar sua análise. Mas o check-in foi salvo!"

    # Save check-in entry
    profile.setdefault("checkins", []).append({
        "date": date.today().isoformat(),
        "report": report,
        "response": response,
    })
    storage.save_user(user.id, profile)

    await update.message.reply_text(
        response,
        parse_mode=ParseMode.MARKDOWN,
    )

    streak_msg = f"\n\n🔥 Streak: *{profile['streak']} dia(s)* consecutivo(s)!"
    await update.message.reply_text(streak_msg, parse_mode=ParseMode.MARKDOWN)

    return ConversationHandler.END


# ─── /metas ───────────────────────────────────────────────────────────────────

async def metas(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    profile = storage.get_user(user.id)

    if not profile:
        await update.message.reply_text("Sem perfil. Use /start para começar.")
        return

    goals = profile.get("goals", [])
    goals_text = "\n".join(f"{i+1}. {g}" for i, g in enumerate(goals))

    missed = storage.compute_missed_days(profile.get("last_checkin_date"))
    total_missed = profile.get("missed_days", 0) + missed

    personality_names = [p["name"] for p in ai.PERSONALITIES]
    current_personality = personality_names[storage.get_current_personality_index(profile)]

    checkins_until_change = 7 - (profile.get("total_checkins", 0) % 7)

    msg = (
        f"*📋 Suas Metas*\n{goals_text}\n\n"
        f"*📊 Estatísticas*\n"
        f"• Streak atual: *{profile.get('streak', 0)} dia(s)* 🔥\n"
        f"• Total de check-ins: *{profile.get('total_checkins', 0)}*\n"
        f"• Dias ignorados: *{total_missed}*\n"
        f"• Horário preferido: {profile.get('checkin_time', 'não definido')}\n\n"
        f"*🎭 Personalidade atual:* {current_personality}\n"
        f"_(muda em {checkins_until_change} check-in(s))_"
    )

    await update.message.reply_text(msg, parse_mode=ParseMode.MARKDOWN)


# ─── /semana ──────────────────────────────────────────────────────────────────

async def semana(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    profile = storage.get_user(user.id)

    if not profile:
        await update.message.reply_text("Sem perfil. Use /start para começar.")
        return

    recent = storage.get_recent_checkins(profile, 7)
    if not recent:
        await update.message.reply_text(
            "Ainda não há check-ins suficientes para um relatório semanal. "
            "Faça pelo menos um /checkin primeiro!"
        )
        return

    await update.message.reply_text("Gerando relatório semanal... 📊")

    personality_index = storage.get_current_personality_index(profile)

    try:
        report = ai.generate_weekly_report(
            user_name=user.first_name,
            goals=profile["goals"],
            streak=profile["streak"],
            total_checkins=profile.get("total_checkins", 0),
            missed_days=profile.get("missed_days", 0),
            recent_checkins=recent,
            personality_index=personality_index,
        )
    except Exception as e:
        logger.error(f"AI weekly error: {e}")
        report = "Erro ao gerar relatório. Tente novamente mais tarde."

    await update.message.reply_text(report, parse_mode=ParseMode.MARKDOWN)


# ─── /resetar ─────────────────────────────────────────────────────────────────

async def resetar_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    user = update.effective_user
    profile = storage.get_user(user.id)

    if not profile:
        await update.message.reply_text("Você não tem perfil para resetar.")
        return ConversationHandler.END

    keyboard = [["🗑️ Sim, apagar tudo", "❌ Cancelar"]]
    await update.message.reply_text(
        "⚠️ *Isso vai apagar seu perfil, metas, streak e histórico de check-ins.*\n\n"
        "Tem certeza?",
        reply_markup=ReplyKeyboardMarkup(keyboard, one_time_keyboard=True, resize_keyboard=True),
        parse_mode=ParseMode.MARKDOWN,
    )
    return CONFIRM_RESET


async def resetar_confirm(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    user = update.effective_user
    choice = update.message.text.strip()

    if "Sim" in choice:
        storage.delete_user(user.id)
        await update.message.reply_text(
            "Perfil apagado. Página em branco. 🗑️\n"
            "Use /start para começar do zero.",
            reply_markup=ReplyKeyboardRemove(),
        )
    else:
        await update.message.reply_text(
            "Cancelado. Seus dados estão seguros. ✅",
            reply_markup=ReplyKeyboardRemove(),
        )

    return ConversationHandler.END


# ─── Cancel handler ───────────────────────────────────────────────────────────

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.message.reply_text(
        "Operação cancelada.", reply_markup=ReplyKeyboardRemove()
    )
    return ConversationHandler.END


# ─── Main ─────────────────────────────────────────────────────────────────────

def main():
    token = os.getenv("TELEGRAM_TOKEN")
    if not token:
        raise ValueError("TELEGRAM_TOKEN não encontrado no .env")

    app = Application.builder().token(token).build()

    # Onboarding conversation
    onboarding = ConversationHandler(
        entry_points=[CommandHandler("start", start)],
        states={
            ASK_GOAL_1: [MessageHandler(filters.TEXT & ~filters.COMMAND, ask_goal_1)],
            ASK_GOAL_2: [MessageHandler(filters.TEXT & ~filters.COMMAND, ask_goal_2)],
            ASK_GOAL_3: [MessageHandler(filters.TEXT & ~filters.COMMAND, ask_goal_3)],
            ASK_TIME:   [MessageHandler(filters.TEXT & ~filters.COMMAND, ask_time)],
            CONFIRM:    [MessageHandler(filters.TEXT & ~filters.COMMAND, confirm_setup)],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
    )

    # Check-in conversation
    checkin_conv = ConversationHandler(
        entry_points=[CommandHandler("checkin", checkin_start)],
        states={
            CHECKIN_REPORT: [MessageHandler(filters.TEXT & ~filters.COMMAND, checkin_receive)],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
    )

    # Reset conversation
    reset_conv = ConversationHandler(
        entry_points=[CommandHandler("resetar", resetar_start)],
        states={
            CONFIRM_RESET: [MessageHandler(filters.TEXT & ~filters.COMMAND, resetar_confirm)],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
    )

    app.add_handler(onboarding)
    app.add_handler(checkin_conv)
    app.add_handler(reset_conv)
    app.add_handler(CommandHandler("metas", metas))
    app.add_handler(CommandHandler("semana", semana))

    logger.info("ShameBot iniciando...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
