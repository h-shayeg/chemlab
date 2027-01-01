"""Texts, buttons and button data of Quick Capture (a file sent to the bot).

The worker sends the first list of buttons and the bot answers the taps.
"""

import base64
from dataclasses import dataclass
from typing import Literal
from uuid import UUID

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo

from app.core.config import get_settings
from app.core.context import WorkspaceCtx
from app.core.uow import UnitOfWork
from app.modules.lab import sample_service, test_type_service
from app.modules.lab.run_schemas import RunOut
from app.modules.lab.schemas import SampleOut

# getFile of the public Bot API refuses anything larger.
MAX_BOT_FILE_BYTES = 20 * 1024 * 1024
RECENT_SAMPLES = 5
RECENT_RUNS = 5
CALLBACK_PREFIX = "qc:"

RECEIVED_TEXT = "دریافت شد. دارم ذخیره‌اش می‌کنم…"
TOO_BIG_TEXT = (
    "این فایل بزرگ‌تر از ۲۰ مگابایته و ربات تلگرام نمی‌تونه دریافتش کنه. "
    "برنامه رو باز کن، برو توی نمونه یا آزمایش و از اونجا آپلودش کن."
)
EMPTY_TEXT = "این فایل خالیه."
FAILED_TEXT = "ذخیره‌ی فایل انجام نشد. چند دقیقه‌ی دیگه دوباره بفرستش."
DUPLICATE_TEXT = "این فایل قبلاً دریافت شده."
QUOTA_TEXT = "فضای فایل‌هات پر شده. چند فایل رو از برنامه پاک کن و دوباره بفرست."
NO_STORAGE_TEXT = "ذخیره‌ی فایل هنوز روی سرور فعال نشده."
BLOCKED_TEXT = "دسترسی تو به ChemLab بسته شده."
JOIN_TEXT = "اول عضو کانال شو، بعد فایل رو دوباره بفرست. {url}"
KEPT_TEXT = "«{name}» توی صندوق ورودی ذخیره موند. هر وقت خواستی از برنامه وصلش کن."
ATTACHED_TEXT = "«{name}» به {target} وصل شد."
PICK_SAMPLE_TEXT = "«{name}» ذخیره شد. به کدوم نمونه وصلش کنم؟"
PICK_RUN_TEXT = "«{name}»: به خود نمونه‌ی {code} وصل بشه یا به یکی از آزمایش‌هاش؟"
NO_SAMPLE_TEXT = "«{name}» توی صندوق ورودی ذخیره شد. هنوز نمونه‌ای نداری که بشه بهش وصلش کرد."
GONE_TEXT = "این مورد پیدا نشد."
ALREADY_TEXT = "این فایل قبلاً وصل شده."
ARCHIVED_TEXT = "این پروژه بایگانی شده و نمی‌شه چیزی بهش اضافه کرد."
NOT_ALLOWED_TEXT = "اجازه‌ی این کار رو نداری."
KEEP_BUTTON = "📥 فعلاً وصل نکن"
SAMPLE_ITSELF_BUTTON = "🧪 خود نمونه"
BACK_BUTTON = "↩️ برگشت"
OPEN_INBOX_BUTTON = "📂 باز کردن صندوق ورودی"

# s: a sample was picked, a: attach to the sample, r: attach to a run,
# k: keep in the Inbox, l: back to the sample list.
Action = Literal["s", "a", "r", "k", "l"]
_WITH_TARGET = ("s", "a", "r")


@dataclass(frozen=True)
class Choice:
    action: Action
    file_id: UUID
    target_id: UUID | None = None


def _pack_id(value: UUID) -> str:
    return base64.urlsafe_b64encode(value.bytes).decode().rstrip("=")


def _unpack_id(value: str) -> UUID:
    return UUID(bytes=base64.urlsafe_b64decode(value + "=="))


def pack(choice: Choice) -> str:
    """At most 50 bytes; Telegram allows 64."""
    parts = [choice.action, _pack_id(choice.file_id)]
    if choice.target_id is not None:
        parts.append(_pack_id(choice.target_id))
    return CALLBACK_PREFIX + ":".join(parts)


def unpack(data: str) -> Choice | None:
    if not data.startswith(CALLBACK_PREFIX):
        return None
    action, *ids = data.removeprefix(CALLBACK_PREFIX).split(":")
    if action not in ("s", "a", "r", "k", "l") or len(ids) != (2 if action in _WITH_TARGET else 1):
        return None
    try:
        values = [_unpack_id(value) for value in ids]
    except ValueError:
        return None
    return Choice(action, values[0], values[1] if len(values) > 1 else None)  # type: ignore[arg-type]


def _button(text: str, choice: Choice) -> InlineKeyboardButton:
    return InlineKeyboardButton(text=text, callback_data=pack(choice))


def sample_keyboard(file_id: UUID, samples: list[SampleOut]) -> InlineKeyboardMarkup:
    rows = [
        [_button(f"{s.code} · {s.material_name[:30]}", Choice("s", file_id, s.id))] for s in samples
    ]
    rows.append([_button(KEEP_BUTTON, Choice("k", file_id))])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def inbox_keyboard() -> InlineKeyboardMarkup:
    url = f"{get_settings().webapp_url_resolved.rstrip('/')}/inbox"
    button = InlineKeyboardButton(text=OPEN_INBOX_BUTTON, web_app=WebAppInfo(url=url))
    return InlineKeyboardMarkup(inline_keyboard=[[button]])


async def run_keyboard(
    uow: UnitOfWork,
    file_id: UUID,
    sample_id: UUID,
    runs: list[RunOut],
) -> InlineKeyboardMarkup:
    names = {t.code: t.name_fa for t in await test_type_service.list_test_types(uow)}
    rows = [[_button(SAMPLE_ITSELF_BUTTON, Choice("a", file_id, sample_id))]]
    rows += [
        [
            _button(
                f"{names.get(run.test_type_code, run.test_type_code)} · "
                f"{run.run_at:%Y-%m-%d} · #{run.attempt_no}",
                Choice("r", file_id, run.id),
            )
        ]
        for run in runs
    ]
    rows.append([_button(BACK_BUTTON, Choice("l", file_id))])
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def sample_prompt(
    uow: UnitOfWork,
    ctx: WorkspaceCtx,
    file_id: UUID,
    name: str,
) -> tuple[str, InlineKeyboardMarkup | None]:
    samples = await sample_service.list_recent_samples(uow, ctx, RECENT_SAMPLES)
    if not samples:
        return NO_SAMPLE_TEXT.format(name=name), inbox_keyboard()
    return PICK_SAMPLE_TEXT.format(name=name), sample_keyboard(file_id, samples)
