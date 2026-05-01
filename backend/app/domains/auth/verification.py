from __future__ import annotations

import json
import random
import re
from datetime import datetime, timedelta
from typing import Optional
from urllib import request as urlrequest
from urllib.error import URLError

from ...infra.db import db
from ...models import SmsVerificationCode


PHONE_PATTERN = re.compile(r"^1[3-9]\d{9}$")


class SmsSendError(RuntimeError):
    pass


class SpugSmsSender:
    def __init__(self, endpoint: str, timeout_seconds: int = 4, platform_name: str = "适老化无障碍平台"):
        self.endpoint = endpoint
        self.timeout_seconds = timeout_seconds
        self.platform_name = platform_name

    def send(self, phone: str, message: str, code: str, number: int) -> None:
        payload = json.dumps(
            {
                "code": code,
                "name": self.platform_name,
                "number": str(number),
                "targets": phone,
            },
            ensure_ascii=False,
        ).encode("utf-8")
        request = urlrequest.Request(
            self.endpoint,
            data=payload,
            headers={"Content-Type": "application/json; charset=utf-8"},
            method="POST",
        )
        try:
            with urlrequest.urlopen(request, timeout=self.timeout_seconds) as response:
                if response.status >= 400:
                    raise SmsSendError(f"sms api returned status {response.status}")
        except URLError as exc:
            raise SmsSendError(str(exc)) from exc


class VerificationCodeRepository:
    def delete_codes_for_phone(self, phone: str) -> None:
        SmsVerificationCode.query.filter_by(phone=phone, used_at=None).delete()
        db.session.commit()

    def save_code(self, phone: str, code: str, expires_at: datetime) -> SmsVerificationCode:
        record = SmsVerificationCode(phone=phone, code=code, expires_at=expires_at)
        db.session.add(record)
        db.session.commit()
        return record

    def get_latest_code(self, phone: str) -> Optional[SmsVerificationCode]:
        return (
            SmsVerificationCode.query.filter_by(phone=phone, used_at=None)
            .order_by(SmsVerificationCode.created_at.desc(), SmsVerificationCode.id.desc())
            .first()
        )

    def delete_code(self, record: SmsVerificationCode) -> None:
        record.used_at = datetime.utcnow()
        db.session.add(record)
        db.session.commit()


class VerificationCodeService:
    def __init__(
        self,
        repository: Optional[VerificationCodeRepository] = None,
        sender: Optional[SpugSmsSender] = None,
        expiry_minutes: int = 5,
        template: str = "您的验证码是${code}，${number}分钟内有效，如非本人操作请忽略。",
    ):
        self.repository = repository or VerificationCodeRepository()
        self.sender = sender
        self.expiry_minutes = expiry_minutes
        self.template = template

    def send_code(self, phone: str) -> dict:
        self._validate_phone(phone)
        code = f"{random.randint(0, 999999):06d}"
        expires_at = datetime.utcnow() + timedelta(minutes=self.expiry_minutes)
        message = self.template.replace("${code}", code).replace("${number}", str(self.expiry_minutes))

        self.repository.delete_codes_for_phone(phone)
        record = self.repository.save_code(phone, code, expires_at)
        if self.sender is not None:
            try:
                self.sender.send(phone, message, code=code, number=self.expiry_minutes)
            except Exception:
                self.repository.delete_codes_for_phone(phone)
                raise

        return {
            "success": True,
            "phone": self._mask_phone(phone),
            "expires_in_minutes": self.expiry_minutes,
            "expires_at": self._read_field(record, "expires_at").strftime("%Y-%m-%d %H:%M:%S"),
        }

    def verify_code(self, phone: str, code: str) -> bool:
        if not phone or not code:
            return False
        record = self.repository.get_latest_code(phone)
        if record is None:
            return False
        if self._read_field(record, "code") != code:
            return False
        if self._read_field(record, "expires_at") < datetime.utcnow():
            return False
        self.repository.delete_code(record)
        return True

    def _validate_phone(self, phone: str) -> None:
        if not PHONE_PATTERN.match(phone):
            raise ValueError("请输入正确的手机号")

    def _mask_phone(self, phone: str) -> str:
        return f"{phone[:3]}****{phone[-4:]}"

    def _read_field(self, record, field: str):
        if isinstance(record, dict):
            return record[field]
        return getattr(record, field)
