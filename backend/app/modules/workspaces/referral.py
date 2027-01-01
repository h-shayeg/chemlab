import re

# Telegram allows A-Z a-z 0-9 _ - and at most 64 characters in a start parameter.
_START_PARAM = re.compile(r"ref_([A-Za-z0-9_-]{1,60})")
# A team invite: the token is secrets.token_urlsafe(24).
_INVITE_PARAM = re.compile(r"inv_([A-Za-z0-9_-]{32})")


def parse_ref_code(start_param: str | None) -> str | None:
    match = _START_PARAM.fullmatch(start_param or "")
    return match.group(1) if match else None


def parse_invite_token(start_param: str | None) -> str | None:
    match = _INVITE_PARAM.fullmatch(start_param or "")
    return match.group(1) if match else None
