from __future__ import annotations

import asyncio
import logging
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters

from app.config import get_settings
from app.datetime_utils import ensure_local, format_for_user
from app.db import BookingRepository
from app.nlu import extract_appointment_intent


logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)


async def start_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "Hola, soy tu asistente de barberia. "
        "Escribeme algo como: 'Necesito un corte de cabello manana a las 12:00pm'."
    )


async def message_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    settings = context.application.bot_data["settings"]
    repo: BookingRepository = context.application.bot_data["repo"]

    text = (update.message.text or "").strip()
    if not text:
        await update.message.reply_text("No pude leer tu mensaje. Intenta de nuevo.")
        return

    intent = extract_appointment_intent(text, settings)
    if intent.requested_at is None:
        await update.message.reply_text(
            "No logre identificar bien la fecha/hora. "
            "Podrias intentar asi: 'corte de cabello manana a las 3:00pm'?"
        )
        return

    start_dt = ensure_local(intent.requested_at, settings.timezone)
    try:
        available = repo.is_slot_available(
            start_dt=start_dt,
            duration_minutes=settings.default_service_duration_minutes,
            site_id=settings.default_site_id,
            employee_id=settings.default_employee_id,
        )
        if not available:
            await update.message.reply_text(
                "Ese horario ya no esta disponible. "
                "Por favor elige otro horario y con gusto te ayudo."
            )
            return

        appointment = repo.create_appointment(
            start_dt=start_dt,
            service_name=intent.service_name,
            site_id=settings.default_site_id,
            employee_id=settings.default_employee_id,
            customer_id=settings.default_customer_id,
            state=settings.appointment_default_state,
        )
        when_human = format_for_user(start_dt, settings.timezone)
        appointment_id = appointment.get("id")
        suffix = f" (id: {appointment_id})" if appointment_id else ""
        await update.message.reply_text(
            f"Claro, ya estas agendado para {when_human}{suffix}. Con mucho gusto!"
        )
    except Exception:
        logger.exception("Error procesando mensaje de agendamiento")
        await update.message.reply_text(
            "Tuve un problema al agendar en este momento. "
            "Intenta de nuevo en unos segundos, por favor."
        )


async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    logger.exception("Excepcion no controlada en Telegram", exc_info=context.error)
    if isinstance(update, Update) and update.effective_message:
        try:
            await update.effective_message.reply_text(
                "Ocurrio un error interno. Ya puedes intentar nuevamente."
            )
        except Exception:
            logger.exception("No se pudo notificar error al usuario en Telegram")


def main() -> None:
    # Python 3.14 ya no garantiza loop actual en MainThread.
    # Este set evita RuntimeError en librerias que usan get_event_loop().
    try:
        asyncio.get_event_loop()
    except RuntimeError:
        asyncio.set_event_loop(asyncio.new_event_loop())

    settings = get_settings()
    repo = BookingRepository(settings)
    app = Application.builder().token(settings.telegram_bot_token).build()

    app.bot_data["settings"] = settings
    app.bot_data["repo"] = repo

    app.add_handler(CommandHandler("start", start_handler))
    app.add_handler(MessageHandler(filters.TEXT & (~filters.COMMAND), message_handler))
    app.add_error_handler(error_handler)

    logger.info("Bot iniciado.")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()

