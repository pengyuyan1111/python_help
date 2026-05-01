import pyodbc
import sys
import os

print("=== 开始创建数据库 ===")

try:
    # 连接到SQL Server的master数据库
    conn = pyodbc.connect(
        'DRIVER={ODBC Driver 17 for SQL Server};'
        'SERVER=QQQ;'
        'DATABASE=master;'
        'UID=sa;'
        'PWD=123456'
    )
    
    cursor = conn.cursor()
    
    # 检查数据库是否已存在
    cursor.execute("SELECT name FROM master.dbo.sysdatabases WHERE name = N'GagaxinDB'")
    result = cursor.fetchone()
    
    if result:
        print("数据库 GagaxinDB 已存在，无需创建")
    else:
        # 创建数据库
        cursor.execute("CREATE DATABASE GagaxinDB")
        conn.commit()
        print("成功创建数据库 GagaxinDB")
    
    cursor.close()
    conn.close()
    
    # 创建成功后，导入模型并创建表结构
    from config import config
    from flask import Flask
    from models import db, User, Account, Order, OrderProgress
    
    print("=== 开始创建表结构 ===")
    
    # 创建应用实例
    app = Flask(__name__)
    app.config.from_object(config['development'])
    db.init_app(app)
    
    with app.app_context():
        # 创建所有表
        db.create_all()
        print("成功创建所有数据表")
        
        # 检查是否需要创建管理员账号
        admin = User.query.filter_by(username=app.config['ADMIN_USERNAME']).first()
        if not admin:
            admin = User(
                username=app.config['ADMIN_USERNAME'],
                phone='admin',
                role='admin',
                status=1
            )
            admin.set_password(app.config['ADMIN_PASSWORD'])
            db.session.add(admin)
            db.session.commit()
            print(f"已创建默认管理员账户: {app.config['ADMIN_USERNAME']}")
        else:
            print("管理员账户已存在，无需创建")
    
    print("=== 数据库初始化完成 ===")
    sys.exit(0)

except Exception as e:
    print(f"错误: {str(e)}")
    sys.exit(1) 