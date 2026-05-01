import os

class Config:
    """基本配置"""
    SECRET_KEY = 'gagaxin_secret_key_for_session'
    
    # 数据库配置
    SQLALCHEMY_DATABASE_URI = 'mssql+pyodbc://sa:123456@localhost/GagaxinDB?driver=ODBC+Driver+17+for+SQL+Server'
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_COMMIT_ON_TEARDOWN = True
    
    # 其他配置项
    UPLOAD_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'uploads')
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 文件上传大小限制为16MB
    
    # 初始管理员账号
    ADMIN_USERNAME = 'admin'
    ADMIN_PASSWORD = 'admin123'
    
    @staticmethod
    def init_app(app):
        # 确保上传目录存在
        if not os.path.exists(Config.UPLOAD_FOLDER):
            os.makedirs(Config.UPLOAD_FOLDER)

class DevelopmentConfig(Config):
    """开发环境配置"""
    DEBUG = True
    
class ProductionConfig(Config):
    """生产环境配置"""
    DEBUG = False
    # 生产环境可以使用环境变量获取数据库连接字符串
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or Config.SQLALCHEMY_DATABASE_URI

# 配置字典
config = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'default': DevelopmentConfig
} 