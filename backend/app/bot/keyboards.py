from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo

START_BUTTON_TEXT = "باز کردن ChemLab"


def start_keyboard(webapp_url: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=START_BUTTON_TEXT,
                    web_app=WebAppInfo(url=webapp_url),
                )
            ]
        ]
    )
