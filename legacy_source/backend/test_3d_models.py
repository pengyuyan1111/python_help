#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试3D模型加载功能
"""

import os
import json

def test_model_files():
    """测试静态模型文件是否存在"""
    static_models_dir = "static/models"
    model_files = [
        "卧室.glb",
        "厨房.glb", 
        "卫生间.glb",
        "house.glb",
        "chair.glb",
        "1.glb",
        "gun.glb"
    ]
    
    print("检查静态模型文件:")
    for model_file in model_files:
        file_path = os.path.join(static_models_dir, model_file)
        if os.path.exists(file_path):
            file_size = os.path.getsize(file_path)
            print(f"✓ {model_file} - {file_size / (1024*1024):.1f} MB")
        else:
            print(f"✗ {model_file} - 文件不存在")
    
    print()

def test_database_connection():
    """测试数据库连接和产品数据"""
    try:
        import pyodbc
        from config import DATABASE_CONFIG
        
        # 连接数据库
        conn_str = (
            f"DRIVER={{ODBC Driver 17 for SQL Server}};"
            f"SERVER={DATABASE_CONFIG['server']};"
            f"DATABASE={DATABASE_CONFIG['database']};"
            f"UID={DATABASE_CONFIG['username']};"
            f"PWD={DATABASE_CONFIG['password']};"
        )
        
        conn = pyodbc.connect(conn_str)
        cursor = conn.cursor()
        
        # 检查产品表结构
        tables = [
            'dbo.助听器$',
            'dbo.护理床',
            'dbo.fushou',
            'dbo.轮椅',
            'dbo.fanghuadian',
            'dbo.jiaju',
            'dbo.jinjihujiao',
            'dbo.818fushouzuhe',
            'dbo.podao',
            'dbo.hulichuang',
            'dbo.qita'
        ]
        
        print("检查数据库表结构:")
        for table_name in tables:
            try:
                # 检查表是否存在
                cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
                count = cursor.fetchone()[0]
                print(f"✓ {table_name} - {count} 条记录")
                
                # 检查是否有model_url字段
                try:
                    cursor.execute(f"SELECT TOP 1 * FROM {table_name}")
                    columns = [column[0] for column in cursor.description]
                    if 'model_url' in columns:
                        print(f"  ✓ 包含 model_url 字段")
                    else:
                        print(f"  ✗ 不包含 model_url 字段")
                except Exception as e:
                    print(f"  ? 无法检查字段: {e}")
                    
            except Exception as e:
                print(f"✗ {table_name} - 错误: {e}")
        
        cursor.close()
        conn.close()
        
    except ImportError:
        print("✗ 无法导入 pyodbc 模块")
    except Exception as e:
        print(f"✗ 数据库连接错误: {e}")
    
    print()

def generate_sample_data():
    """生成示例数据用于测试"""
    print("生成示例产品数据:")
    
    sample_products = [
        {
            "unique_id": "test-1",
            "name": "测试护理床",
            "image": "/static/images/placeholder.jpg",
            "model_url": "/static/models/chair.glb",
            "unit": "张",
            "unit_price": 1500.0,
            "parameter": "标准尺寸",
            "remark": "测试产品"
        },
        {
            "unique_id": "test-2", 
            "name": "测试轮椅",
            "image": "/static/images/placeholder.jpg",
            "model_url": "/static/models/1.glb",
            "unit": "辆",
            "unit_price": 800.0,
            "parameter": "可折叠",
            "remark": "测试产品"
        }
    ]
    
    # 保存到文件
    with open("sample_products.json", "w", encoding="utf-8") as f:
        json.dump(sample_products, f, ensure_ascii=False, indent=2)
    
    print("✓ 示例数据已保存到 sample_products.json")
    print()

def main():
    """主函数"""
    print("=" * 50)
    print("3D模型加载功能测试")
    print("=" * 50)
    print()
    
    test_model_files()
    test_database_connection()
    generate_sample_data()
    
    print("测试完成！")
    print()
    print("下一步:")
    print("1. 确保数据库表中有 model_url 字段")
    print("2. 在 model_url 字段中填入对应的 .glb 文件路径")
    print("3. 重启应用并测试产品选择页面")
    print("4. 检查浏览器控制台是否有错误信息")

if __name__ == "__main__":
    main()


