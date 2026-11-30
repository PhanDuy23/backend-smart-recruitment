"""Stable Gmail plus addresses for recruitment sessions."""

import re

from modules.recruitment_sessions.service import JdError


def build_application_email(mailbox: str, code: str) -> str:
    mailbox = mailbox.strip().lower()
    local, separator, domain = mailbox.partition('@')
    if (
        not separator
        or domain not in ('gmail.com', 'googlemail.com')
        or not re.fullmatch(r'[a-z0-9.]+', local)
        or not re.fullmatch(r'[a-z0-9][a-z0-9_-]{1,39}', code)
        or len(local + '+' + code) > 64
    ):
        raise JdError(
            409,
            'Cần cấu hình Gmail tuyển dụng hợp lệ trước khi mở phiên; địa chỉ và mã phiên phải đủ ngắn.',
        )
    return f'{local}+{code}@{domain}'
