import re

VISIBLE_DIGITS = 4
ACCOUNT_ID = re.compile(r"(?<![0-9A-Za-z])\d{12}(?![0-9A-Za-z])")
ACCESS_KEY = re.compile(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b")
RESOURCE_ID = re.compile(r"\b(i|vol|sg|vpc|subnet|eni)-[0-9a-f]{8,17}\b")
IP_ADDRESS = re.compile(r"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.])")
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")


def mask_account(account: str) -> str:
    return "*" * (len(account) - VISIBLE_DIGITS) + account[-VISIBLE_DIGITS:]


def redact(text: str) -> str:
    text = ACCOUNT_ID.sub(lambda match: mask_account(match.group()), text)
    text = ACCESS_KEY.sub("<access-key>", text)
    text = RESOURCE_ID.sub(lambda match: f"{match.group(1)}-****{match.group()[-VISIBLE_DIGITS:]}", text)
    text = IP_ADDRESS.sub("<ip>", text)
    return EMAIL.sub("<email>", text)
