import os
import time
import unittest

os.environ['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
os.environ['DATABASE_URL'] = 'sqlite:///:memory:'

from app import create_app
from app.infra.db import db
from app.models import SmsVerificationCode, User
import app.domains.auth.controller as auth_controller


class ResetPasswordFlowTest(unittest.TestCase):
    def setUp(self):
        class FakeSender:
            def __init__(self, endpoint, **kwargs):
                pass

            def send(self, phone, message, code, number):
                pass

        self.original_sender = auth_controller.SpugSmsSender
        auth_controller.SpugSmsSender = FakeSender
        self.app = create_app('testing')
        self.client = self.app.test_client()
        suffix = str(int(time.time() * 1000))[-8:]
        self.phone = f"139{suffix}"
        self.username = f"reset_user_{suffix}"
        with self.app.app_context():
            user = User(username=self.username, phone=self.phone, role='user', status=1)
            user.set_password('oldpass123')
            db.session.add(user)
            db.session.commit()

    def tearDown(self):
        auth_controller.SpugSmsSender = self.original_sender
        with self.app.app_context():
            SmsVerificationCode.query.filter_by(phone=self.phone).delete()
            User.query.filter_by(phone=self.phone).delete()
            db.session.commit()

    def test_reset_password_requires_sms_code_and_updates_login_password(self):
        response = self.client.post('/api/send_password_reset_code', json={'phone': self.phone})
        self.assertEqual(response.status_code, 200)

        with self.app.app_context():
            code = SmsVerificationCode.query.filter_by(phone=self.phone, used_at=None).first().code

        response = self.client.post('/api/reset-password', json={
            'phone': self.phone,
            'code': code,
            'password': 'newpass123',
        })
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.get_json()['success'])

        old_login = self.client.post('/api/login', json={'username': self.phone, 'password': 'oldpass123'})
        self.assertEqual(old_login.status_code, 401)

        new_login = self.client.post('/api/login', json={'username': self.phone, 'password': 'newpass123'})
        self.assertEqual(new_login.status_code, 200)
        self.assertTrue(new_login.get_json()['success'])


if __name__ == '__main__':
    unittest.main()
