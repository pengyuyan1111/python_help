import os
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[2]
STORAGE_DIR = BASE_DIR / "storage"
TEMP_UPLOAD_DIR = STORAGE_DIR / "temp" / "recognitions"
FINAL_UPLOAD_DIR = STORAGE_DIR / "final" / "orders"
MODEL_DIR = BASE_DIR / "models"
MODEL_PATH = MODEL_DIR / "best-model.pth"


class BaseConfig:
    SECRET_KEY = "replace-me"
    MYSQL_HOST = os.getenv("MYSQL_HOST", "127.0.0.1")
    MYSQL_PORT = int(os.getenv("MYSQL_PORT", "3306"))
    MYSQL_USER = os.getenv("MYSQL_USER", "root")
    MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD", "123456")
    MYSQL_DATABASE = os.getenv("MYSQL_DATABASE", "help_old_man")
    SQLALCHEMY_DATABASE_URI = (
        os.getenv("DATABASE_URL")
        or os.getenv("SQLALCHEMY_DATABASE_URI")
        or (
            f"mysql+pymysql://{MYSQL_USER}:{MYSQL_PASSWORD}@"
            f"{MYSQL_HOST}:{MYSQL_PORT}/{MYSQL_DATABASE}?charset=utf8mb4"
        )
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    JSON_AS_ASCII = False
    TEMP_UPLOAD_DIR = str(TEMP_UPLOAD_DIR)
    FINAL_UPLOAD_DIR = str(FINAL_UPLOAD_DIR)
    MODEL_PATH = str(MODEL_PATH)
    RECOGNITION_LABELS = ["bathroom", "bedroom", "kitchen"]
    PRODUCT_DB_DRIVER = os.getenv("PRODUCT_DB_DRIVER", "SQL Server")
    PRODUCT_DB_SERVER = os.getenv("PRODUCT_DB_SERVER", "localhost")
    PRODUCT_DB_NAME = os.getenv("PRODUCT_DB_NAME", "GagaxinDB")
    PRODUCT_DB_TRUSTED_CONNECTION = os.getenv("PRODUCT_DB_TRUSTED_CONNECTION", "yes")
    MAX_CONTENT_LENGTH = 10 * 1024 * 1024
    SMS_API_URL = os.getenv("SMS_API_URL", "https://push.spug.cc/send/Dn6ywmOw7wm17lod")
    SMS_CODE_EXPIRE_MINUTES = int(os.getenv("SMS_CODE_EXPIRE_MINUTES", "5"))
    SMS_CODE_TEMPLATE = os.getenv("SMS_CODE_TEMPLATE", "您的验证码是${code}，${number}分钟内有效，如非本人操作请忽略。")
    SMS_PLATFORM_NAME = os.getenv("SMS_PLATFORM_NAME", "适老化无障碍平台")
    ORDER_UNPAID_TIMEOUT_MINUTES = int(os.getenv("ORDER_UNPAID_TIMEOUT_MINUTES", "30"))


class DevelopmentConfig(BaseConfig):
    DEBUG = True


class TestingConfig(BaseConfig):
    TESTING = True


class ProductionConfig(BaseConfig):
    DEBUG = False


CONFIG_MAP = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}


def get_config(name: str):
    return CONFIG_MAP.get(name, DevelopmentConfig)
