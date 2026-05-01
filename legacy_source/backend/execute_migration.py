"""
执行SQL迁移脚本，添加订单表中的房间相关字段
"""
import os
import sys
from flask import Flask
from config import config
from models import db

def execute_sql_file(filename):
    """执行SQL文件"""
    print(f"正在执行SQL文件: {filename}")
    
    # 读取SQL文件内容
    with open(filename, 'r', encoding='utf-8') as f:
        sql_statements = f.read()
    
    # 分割多条SQL语句（按分号分割）
    statements = [stmt.strip() for stmt in sql_statements.split(';') if stmt.strip()]
    
    # 创建Flask应用上下文
    app = Flask(__name__)
    app.config.from_object(config['development'])
    db.init_app(app)
    
    with app.app_context():
        # 获取数据库连接
        connection = db.engine.raw_connection()
        cursor = connection.cursor()
        
        try:
            # 执行每条SQL语句
            for statement in statements:
                if statement:
                    print(f"执行语句: {statement[:100]}...")  # 只打印前100个字符
                    cursor.execute(statement)
            
            # 提交事务
            connection.commit()
            print("SQL迁移执行成功！")
            
        except Exception as e:
            connection.rollback()
            print(f"SQL迁移执行失败: {str(e)}")
            sys.exit(1)
        finally:
            cursor.close()
            connection.close()

if __name__ == "__main__":
    # 获取项目根目录的绝对路径
    current_dir = os.path.dirname(os.path.abspath(__file__))
    project_root = os.path.dirname(current_dir)
    
    # SQL迁移文件路径
    migration_file = os.path.join(project_root, "add_order_room_fields.sql")
    
    # 检查文件是否存在
    if not os.path.exists(migration_file):
        print(f"错误: 迁移文件 {migration_file} 不存在")
        sys.exit(1)
    
    # 执行SQL迁移
    execute_sql_file(migration_file)
    sys.exit(0) 