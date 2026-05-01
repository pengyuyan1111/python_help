#!/usr/bin/env python
from app import app, db
from models import Account
import json
from datetime import datetime

def test_account_creation():
    """测试账户创建和字段保存功能"""
    with app.app_context():
        try:
            # 模拟表单数据
            test_data = {
                "name": "测试用户",
                "phone": "13800138000",
                "address": {
                    "province": "广东省",
                    "city": "深圳市",
                    "district": "南山区",
                    "detail": "科技园路10号"
                },
                "roomType": "bedroom",
                "roomArea": 20.5,
                "roomLength": 5.2,
                "roomWidth": 4.0,
                "roomHeight": 2.8,
                "roomPhotos": ["photo1.jpg", "photo2.jpg"],
                "roomRequirements": "需要更换地板和墙面",
                "serviceType": "适老化改造",
                "serviceNeed": "老人行动不便，需要适合老人的设施",
                "elderlyInfo": "老人今年75岁，有轻微腿脚不便问题"
            }
            
            # 创建账户实例
            print("\n===== 开始创建测试账户 =====")
            print(f"测试数据: {json.dumps(test_data, ensure_ascii=False, indent=2)}")
            
            new_account = Account(
                name=test_data.get("name"),
                phone=test_data.get("phone"),
                address_province=test_data.get("address", {}).get("province"),
                address_city=test_data.get("address", {}).get("city"),
                address_district=test_data.get("address", {}).get("district"),
                address_detail=test_data.get("address", {}).get("detail"),
                # 添加房间相关信息
                room_type=test_data.get("roomType"),
                room_area=test_data.get("roomArea"),
                room_length=test_data.get("roomLength"),
                room_width=test_data.get("roomWidth"),
                room_height=test_data.get("roomHeight"),
                room_photos=','.join(test_data.get("roomPhotos", [])) if isinstance(test_data.get("roomPhotos"), list) else test_data.get("roomPhotos"),
                room_requirements=test_data.get("roomRequirements"),
                service_type=test_data.get("serviceType"),
                service_need=test_data.get("serviceNeed"),
                elderly_info=test_data.get("elderlyInfo"),
                status='pending'
            )
            
            # 打印对象属性
            print("\n创建的账户对象属性:")
            account_attrs = [attr for attr in dir(new_account) if not attr.startswith('_') and attr != 'to_dict']
            for attr in account_attrs:
                if not callable(getattr(new_account, attr)):
                    print(f"  {attr}: {getattr(new_account, attr)}")
                    
            # 保存到数据库
            db.session.add(new_account)
            db.session.commit()
            print(f"\n账户已保存到数据库，ID: {new_account.id}")
            
            # 从数据库重新获取并打印数据
            print("\n从数据库重新获取账户数据:")
            saved_account = Account.query.get(new_account.id)
            
            if saved_account:
                print(f"  id: {saved_account.id}")
                print(f"  name: {saved_account.name}")
                print(f"  room_type: {saved_account.room_type}")
                print(f"  room_area: {saved_account.room_area}")
                print(f"  room_length: {saved_account.room_length}")
                print(f"  room_width: {saved_account.room_width}")
                print(f"  room_height: {saved_account.room_height}")
                print(f"  room_photos: {saved_account.room_photos}")
                print(f"  room_requirements: {saved_account.room_requirements}")
                
                # 打印完整字典表示
                account_dict = saved_account.to_dict()
                print("\n账户数据完整字典表示:")
                print(json.dumps(account_dict, ensure_ascii=False, indent=2))
            else:
                print("无法从数据库检索账户数据！")
                
            return True
            
        except Exception as e:
            print(f"\n测试过程中出现错误: {str(e)}")
            import traceback
            print(traceback.format_exc())
            db.session.rollback()
            return False

def check_db_schema():
    """检查数据库表结构"""
    with app.app_context():
        try:
            from sqlalchemy import inspect
            inspector = inspect(db.engine)
            
            print("\n===== 检查数据库表结构 =====")
            
            # 检查accounts表是否存在
            if 'accounts' in inspector.get_table_names():
                print("accounts表存在")
                
                # 获取列信息
                columns = inspector.get_columns('accounts')
                print("\naccounts表列结构:")
                for col in columns:
                    print(f"  {col['name']}: {col['type']}")
                
                # 特别检查我们关心的字段
                column_names = [col['name'] for col in columns]
                fields_to_check = [
                    'room_type', 'room_area', 'room_length', 'room_width', 
                    'room_height', 'room_photos', 'room_requirements'
                ]
                
                print("\n关键字段检查:")
                for field in fields_to_check:
                    if field in column_names:
                        print(f"  ✓ {field} 字段存在")
                    else:
                        print(f"  ✗ {field} 字段不存在！")
            else:
                print("accounts表不存在！")
                
            return True
            
        except Exception as e:
            print(f"\n检查数据库结构时出错: {str(e)}")
            import traceback
            print(traceback.format_exc())
            return False

def count_and_list_recent_accounts():
    """统计账户数量并列出最近的账户"""
    with app.app_context():
        try:
            # 获取账户总数
            account_count = Account.query.count()
            print(f"\n===== 数据库中共有 {account_count} 个账户 =====")
            
            # 获取最近5个账户
            recent_accounts = Account.query.order_by(Account.create_time.desc()).limit(5).all()
            
            print("\n最近5个账户信息:")
            for i, account in enumerate(recent_accounts, 1):
                print(f"\n账户 {i}:")
                print(f"  ID: {account.id}")
                print(f"  姓名: {account.name}")
                print(f"  电话: {account.phone}")
                print(f"  创建时间: {account.create_time}")
                print(f"  房间类型: {account.room_type}")
                print(f"  房间面积: {account.room_area}")
                print(f"  房间长度: {account.room_length}")
                print(f"  房间宽度: {account.room_width}")
                print(f"  房间高度: {account.room_height}")
                print(f"  房间照片: {account.room_photos}")
                
            return True
            
        except Exception as e:
            print(f"\n检索账户信息时出错: {str(e)}")
            import traceback
            print(traceback.format_exc())
            return False

if __name__ == "__main__":
    print("\n======================================")
    print("开始账户数据保存测试")
    print("======================================")
    
    # 检查数据库结构
    check_db_schema()
    
    # 列出现有账户
    count_and_list_recent_accounts()
    
    # 测试创建账户
    user_choice = input("\n是否要创建测试账户？(y/n): ")
    if user_choice.lower() == 'y':
        test_account_creation()
        
        # 再次列出账户，查看新增的账户
        count_and_list_recent_accounts()
    
    print("\n======================================")
    print("测试完成")
    print("======================================") 