#!/usr/bin/env python
from app import app
from models import db, Image

def check_images():
    """检查数据库中的图片记录"""
    with app.app_context():
        # 获取记录总数
        count = Image.query.count()
        print(f"图片数据库记录总数: {count}")
        
        # 如果有记录，显示前10条记录的信息
        if count > 0:
            images = Image.query.limit(10).all()
            print("\n前10条图片记录信息:")
            for img in images:
                print(f"ID: {img.id}, 文件名: {img.file_name}, 类型: {img.file_type}, 大小: {img.file_size}字节, 路径: {img.file_path}")
                print(f"  上传时间: {img.upload_time}")
                print(f"  关联识别记录ID: {img.recognition_record_id}")
                print(f"  图片数据长度: {len(img.data) if img.data else 0} 字节")
                print("-" * 80)
        else:
            print("\n数据库中没有图片记录。")
            
            # 检查表是否存在
            from sqlalchemy import inspect
            inspector = inspect(db.engine)
            tables = inspector.get_table_names()
            print(f"\n数据库中的所有表: {tables}")
            if 'images' in tables:
                print("'images'表存在，但没有记录。")
            else:
                print("'images'表不存在。")

if __name__ == "__main__":
    check_images() 