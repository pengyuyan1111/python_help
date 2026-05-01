#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
更新示例产品的3D模型路径
"""

import pyodbc
from config import DATABASE_CONFIG

def update_sample_models():
    """更新示例产品的3D模型路径"""
    try:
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
        
        # 示例产品3D模型映射
        sample_models = [
            # 护理床相关产品
            {
                'table': 'dbo.护理床',
                'name_pattern': '%护理床%',
                'model_url': '/static/models/chair.glb'
            },
            {
                'table': 'dbo.hulichuang',
                'name_pattern': '%护理床%',
                'model_url': '/static/models/chair.glb'
            },
            
            # 轮椅相关产品
            {
                'table': 'dbo.轮椅',
                'name_pattern': '%轮椅%',
                'model_url': '/static/models/1.glb'
            },
            
            # 家具相关产品
            {
                'table': 'dbo.jiaju',
                'name_pattern': '%床%',
                'model_url': '/static/models/卧室.glb'
            },
            {
                'table': 'dbo.jiaju',
                'name_pattern': '%桌%',
                'model_url': '/static/models/1.glb'
            },
            
            # 厨房相关产品
            {
                'table': 'dbo.jiaju',
                'name_pattern': '%厨房%',
                'model_url': '/static/models/厨房.glb'
            },
            
            # 卫生间相关产品
            {
                'table': 'dbo.fushou',
                'name_pattern': '%扶手%',
                'model_url': '/static/models/卫生间.glb'
            },
            {
                'table': 'dbo.818fushouzuhe',
                'name_pattern': '%扶手%',
                'model_url': '/static/models/卫生间.glb'
            },
            
            # 坡道相关产品
            {
                'table': 'dbo.podao',
                'name_pattern': '%坡道%',
                'model_url': '/static/models/1.glb'
            },
            
            # 防滑垫相关产品
            {
                'table': 'dbo.fanghuadian',
                'name_pattern': '%防滑%',
                'model_url': '/static/models/1.glb'
            },
            
            # 紧急呼叫相关产品
            {
                'table': 'dbo.jinjihujiao',
                'name_pattern': '%呼叫%',
                'model_url': '/static/models/1.glb'
            },
            
            # 助听器相关产品
            {
                'table': 'dbo.助听器$',
                'name_pattern': '%助听器%',
                'model_url': '/static/models/1.glb'
            }
        ]
        
        print("开始更新示例产品的3D模型路径...")
        print()
        
        total_updated = 0
        
        for model_config in sample_models:
            table_name = model_config['table']
            name_pattern = model_config['name_pattern']
            model_url = model_config['model_url']
            
            try:
                # 检查表是否存在
                cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
                count = cursor.fetchone()[0]
                
                if count > 0:
                    # 更新匹配的产品
                    update_query = f"""
                        UPDATE {table_name} 
                        SET [model_url] = ? 
                        WHERE [产品名称] LIKE ?
                    """
                    
                    cursor.execute(update_query, (model_url, name_pattern))
                    rows_affected = cursor.rowcount
                    
                    if rows_affected > 0:
                        print(f"✓ {table_name}: 更新了 {rows_affected} 个产品")
                        print(f"  模式: {name_pattern}")
                        print(f"  模型: {model_url}")
                        total_updated += rows_affected
                    else:
                        print(f"- {table_name}: 没有找到匹配的产品")
                else:
                    print(f"- {table_name}: 表为空")
                    
            except Exception as e:
                print(f"✗ {table_name}: 更新失败 - {e}")
            
            print()
        
        # 提交更改
        conn.commit()
        print(f"更新完成！总共更新了 {total_updated} 个产品")
        
        # 显示更新后的统计信息
        print()
        print("更新后的统计信息:")
        for model_config in sample_models:
            table_name = model_config['table']
            try:
                cursor.execute(f"""
                    SELECT COUNT(*) 
                    FROM {table_name} 
                    WHERE [model_url] IS NOT NULL AND [model_url] != ''
                """)
                count = cursor.fetchone()[0]
                print(f"  {table_name}: {count} 个产品已配置3D模型")
            except Exception as e:
                print(f"  {table_name}: 查询失败 - {e}")
        
        cursor.close()
        conn.close()
        
    except Exception as e:
        print(f"数据库连接或操作失败: {e}")
        return False
    
    return True

def main():
    """主函数"""
    print("=" * 60)
    print("示例产品3D模型路径更新工具")
    print("=" * 60)
    print()
    
    print("此工具将为示例产品自动配置3D模型路径")
    print("请确保：")
    print("1. 数据库连接配置正确")
    print("2. 已运行 add_model_url_field.sql 脚本添加字段")
    print("3. 3D模型文件已放置在 static/models/ 目录")
    print()
    
    confirm = input("是否继续？(y/N): ").strip().lower()
    if confirm in ['y', 'yes']:
        success = update_sample_models()
        if success:
            print()
            print("✓ 更新成功！")
            print()
            print("下一步：")
            print("1. 重启应用")
            print("2. 访问产品选择页面")
            print("3. 检查3D模型是否正常显示")
        else:
            print()
            print("✗ 更新失败，请检查错误信息")
    else:
        print("操作已取消")

if __name__ == "__main__":
    main()


