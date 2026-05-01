import unittest
from datetime import datetime, timedelta

from app.domains.auth.verification import SpugSmsSender, VerificationCodeService
from app.domains.order.service import OrderService


class FakeVerificationRepository:
    def __init__(self):
        self.saved = []
        self.deleted = []
        self.latest = None

    def delete_codes_for_phone(self, phone):
        self.deleted.append(phone)

    def save_code(self, phone, code, expires_at):
        self.latest = {"phone": phone, "code": code, "expires_at": expires_at}
        self.saved.append(self.latest)
        return self.latest

    def get_latest_code(self, phone):
        return self.latest if self.latest and self.latest["phone"] == phone else None

    def delete_code(self, record):
        self.latest = None


class FakeSender:
    def __init__(self):
        self.messages = []

    def send(self, phone, message, code, number):
        self.messages.append((phone, message, code, number))


class FakeOrderRepository:
    def __init__(self):
        self.cutoffs = []

    def delete_expired_pending_orders(self, cutoff):
        self.cutoffs.append(cutoff)
        return 3


class VerificationCodeServiceTest(unittest.TestCase):
    def test_send_code_generates_message_with_code_and_expiry_minutes(self):
        repository = FakeVerificationRepository()
        sender = FakeSender()
        service = VerificationCodeService(repository=repository, sender=sender, expiry_minutes=5)

        result = service.send_code("13800138001")

        self.assertTrue(result["success"])
        self.assertEqual(result["expires_in_minutes"], 5)
        self.assertRegex(repository.latest["code"], r"^\d{6}$")
        sent_phone, sent_message, sent_code, sent_number = sender.messages[0]
        self.assertEqual(sent_phone, "13800138001")
        self.assertIn(repository.latest["code"], sent_message)
        self.assertIn("5分钟内有效", sent_message)
        self.assertEqual(sent_code, repository.latest["code"])
        self.assertEqual(sent_number, 5)

    def test_spug_sender_includes_platform_name_variable(self):
        captured = {}

        class FakeResponse:
            status = 200

            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc, tb):
                return False

        def fake_urlopen(request, timeout):
            import json

            captured["payload"] = json.loads(request.data.decode("utf-8"))
            captured["timeout"] = timeout
            return FakeResponse()

        from app.domains.auth import verification

        original_urlopen = verification.urlrequest.urlopen
        verification.urlrequest.urlopen = fake_urlopen
        try:
            SpugSmsSender("https://example.test/send").send(
                "13800138001",
                "??????123456?5????????????????",
                code="123456",
                number=5,
            )
        finally:
            verification.urlrequest.urlopen = original_urlopen

        self.assertEqual(captured["payload"]["targets"], "13800138001")
        self.assertEqual(captured["payload"]["code"], "123456")
        self.assertEqual(captured["payload"]["number"], "5")
        self.assertEqual(captured["payload"]["name"], "\u9002\u8001\u5316\u65e0\u969c\u788d\u5e73\u53f0")

    def test_verify_code_rejects_expired_code(self):
        repository = FakeVerificationRepository()
        sender = FakeSender()
        service = VerificationCodeService(repository=repository, sender=sender, expiry_minutes=5)
        repository.latest = {
            "phone": "13800138001",
            "code": "123456",
            "expires_at": datetime.utcnow() - timedelta(seconds=1),
        }

        self.assertFalse(service.verify_code("13800138001", "123456"))


class OrderCleanupTest(unittest.TestCase):
    def test_cleanup_expired_pending_orders_uses_30_minute_cutoff(self):
        repository = FakeOrderRepository()
        service = OrderService(repository=repository)

        deleted_count = service.cleanup_expired_pending_orders(timeout_minutes=30)

        self.assertEqual(deleted_count, 3)
        age_seconds = (datetime.utcnow() - repository.cutoffs[0]).total_seconds()
        self.assertGreaterEqual(age_seconds, 29 * 60)
        self.assertLessEqual(age_seconds, 31 * 60)


if __name__ == "__main__":
    unittest.main()
