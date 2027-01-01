import secrets
import uuid

from uuid_utils.compat import uuid7


def new_id() -> uuid.UUID:
    return uuid7()


# Lowercase letters and digits without the look-alikes (0/o, 1/l/i).
_REF_CODE_ALPHABET = "23456789abcdefghjkmnpqrstuvwxyz"


def new_ref_code() -> str:
    return "".join(secrets.choice(_REF_CODE_ALPHABET) for _ in range(10))
