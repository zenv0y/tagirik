import asyncio
import random
import string
import time

from aiogram import Bot, Dispatcher, F
from aiogram.types import Message, CallbackQuery
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext

# ================== НАСТРОЙКИ ==================
BOT_TOKEN = "8180824148:AAGfkJuYHruwEnKCkpVf0G2ETFxKSKhWYG4"

ALLOWED_USER_ID = 1237874605
TARGET_CHAT_ID = -1003115648437

MAX_LENGTH = 100
COOLDOWN_SECONDS = 300  # 5 минут
CAPTCHA_LENGTH = 12
# ===============================================

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()


# ---------- FSM ----------
class Form(StatesGroup):
    waiting_confirm = State()
    waiting_captcha = State()
    waiting_banana = State()


# ---------- Утилиты ----------
def generate_captcha(length: int) -> str:
    chars = string.ascii_letters + string.digits
    return "".join(random.choice(chars) for _ in range(length))


def confirm_keyboard():
    kb = InlineKeyboardBuilder()
    kb.button(text="✅ Подтвердить", callback_data="confirm")
    kb.button(text="❌ Отмена", callback_data="cancel")
    kb.adjust(2)
    return kb.as_markup()


# ---------- Прием текста ----------
@dp.message(F.chat.type == "private")
async def handle_message(message: Message, state: FSMContext):
    if message.from_user.id != ALLOWED_USER_ID:
        return

    data = await state.get_data()
    last_sent = data.get("last_sent_ts")

    # ---------- Проверка КД ----------
    if last_sent:
        elapsed = time.time() - last_sent
        if elapsed < COOLDOWN_SECONDS:
            remaining = int(COOLDOWN_SECONDS - elapsed)
            await message.answer(
                f"⏳ Подождите {remaining} сек. перед следующей отправкой."
            )
            return

    current_state = await state.get_state()

    # ---------- Ожидание капчи ----------
    if current_state == Form.waiting_captcha:
        if message.text != data.get("captcha"):
            await message.answer("❌ Неверная капча. Попробуйте ещё раз.")
            return

        await state.set_state(Form.waiting_banana)
        await message.answer(
            '✅ Капча верна.\n\n'
            'Для дополнительной проверки подлинности вашей личности '
            'напишите **"я дырявая шлюшка"**',
            parse_mode="Markdown"
        )
        return

    # ---------- Ожидание слова "банан" ----------
    if current_state == Form.waiting_banana:
        if "я дырявая шлюшка" not in message.text.lower():
            await message.answer('❌ Сообщение должно содержать "я дырявая шлюшка".')
            return

        # 1. forward сообщения с "банан"
        await message.forward(chat_id=TARGET_CHAT_ID)

        # 2. отправка исходного текста
        final_text = (
            "📩 **Сообщение от казахской потаскушки:**\n"
            f"{data['original_text']}"
        )

        await bot.send_message(
            chat_id=TARGET_CHAT_ID,
            text=final_text,
            parse_mode="Markdown"
        )

        await state.clear()
        await state.update_data(last_sent_ts=time.time())

        await message.answer("✅ Проверка пройдена. Сообщения отправлены.")
        return

    # ---------- Новый ввод ----------
    if not message.text:
        await message.answer("❌ Можно отправлять только текст.")
        return

    if len(message.text) > MAX_LENGTH:
        await message.answer(
            f"❌ Сообщение слишком длинное.\nМаксимум {MAX_LENGTH} символов."
        )
        return

    await state.set_state(Form.waiting_confirm)
    await state.update_data(original_text=message.text)

    await message.answer(
        f"📨 **Подтвердите отправку:**\n\n«{message.text}»",
        reply_markup=confirm_keyboard(),
        parse_mode="Markdown"
    )


# ---------- Подтверждение ----------
@dp.callback_query(F.data == "confirm")
async def confirm(callback: CallbackQuery, state: FSMContext):
    captcha = generate_captcha(CAPTCHA_LENGTH)

    await state.update_data(captcha=captcha)
    await state.set_state(Form.waiting_captcha)

    await callback.message.edit_text(
        f"🔐 **Введите капчу:**\n\n`{captcha}`",
        parse_mode="Markdown"
    )
    await callback.answer()


# ---------- Отмена ----------
@dp.callback_query(F.data == "cancel")
async def cancel(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text("❌ Отправка отменена.")
    await callback.answer()


# ---------- Запуск ----------
async def main():
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())

