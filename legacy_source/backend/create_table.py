from app import db, app
import traceback

def add_buju_column():
    """添加buju列到accounts表"""
    print("正在尝试添加buju列到accounts表...")
    try:
        with app.app_context():
            # 检查列是否已存在
            try:
                from sqlalchemy import inspect, text
                inspector = inspect(db.engine)
                columns = [c['name'] for c in inspector.get_columns('accounts')]
                
                if 'buju' in columns:
                    print("buju列已存在，无需添加")
                    return True
                    
                # 添加列
                db.session.execute(text("ALTER TABLE accounts ADD COLUMN buju VARCHAR(50)"))
                db.session.commit()
                print("成功添加buju列到accounts表")
                return True
            except Exception as e:
                print(f"添加列时出错: {str(e)}")
                print(traceback.format_exc())
                return False
    except Exception as e:
        print(f"数据库访问错误: {str(e)}")
        print(traceback.format_exc())
        return False

def add_room_fields_to_orders():
    """添加房间相关字段到orders表"""
    print("正在添加房间相关字段到orders表...")
    try:
        with app.app_context():
            # 检查列是否已存在
            try:
                from sqlalchemy import inspect, text
                inspector = inspect(db.engine)
                columns = [c['name'] for c in inspector.get_columns('orders')]
                
                # 添加房间类型字段
                if 'room_type' not in columns:
                    db.session.execute(text("ALTER TABLE orders ADD room_type VARCHAR(50) NULL"))
                    db.session.commit()
                    print("成功添加room_type字段")
                else:
                    print("room_type字段已存在")
                
                # 添加房间布局字段
                if 'room_layout' not in columns:
                    db.session.execute(text("ALTER TABLE orders ADD room_layout VARCHAR(50) NULL"))
                    db.session.commit()
                    print("成功添加room_layout字段")
                else:
                    print("room_layout字段已存在")
                
                # 添加房间风格字段
                if 'room_style' not in columns:
                    db.session.execute(text("ALTER TABLE orders ADD room_style VARCHAR(50) NULL"))
                    db.session.commit()
                    print("成功添加room_style字段")
                else:
                    print("room_style字段已存在")
                
                # 添加原始图片字段
                if 'original_images' not in columns:
                    # SQL Server中不推荐使用TEXT类型，使用NVARCHAR(MAX)代替
                    db.session.execute(text("ALTER TABLE orders ADD original_images NVARCHAR(MAX) NULL"))
                    db.session.commit()
                    print("成功添加original_images字段")
                else:
                    print("original_images字段已存在")
                
                # 添加布局选择ID字段
                if 'layout_selection_id' not in columns:
                    db.session.execute(text("ALTER TABLE orders ADD layout_selection_id INT NULL"))
                    db.session.commit()
                    print("成功添加layout_selection_id字段")
                else:
                    print("layout_selection_id字段已存在")
                
                # 添加账户ID字段
                if 'account_id' not in columns:
                    db.session.execute(text("ALTER TABLE orders ADD account_id INT NULL"))
                    db.session.commit()
                    print("成功添加account_id字段")
                else:
                    print("account_id字段已存在")
                
                # 检查外键是否已存在
                constraints = [c['name'] for c in inspector.get_foreign_keys('orders') if 'name' in c]
                
                # 添加外键约束 - 布局选择
                if 'fk_orders_layout_selection' not in constraints:
                    try:
                        db.session.execute(text("""
                            ALTER TABLE orders 
                            ADD CONSTRAINT fk_orders_layout_selection 
                            FOREIGN KEY (layout_selection_id) 
                            REFERENCES layout_selections(id) 
                            ON DELETE SET NULL
                        """))
                        db.session.commit()
                        print("成功添加fk_orders_layout_selection外键约束")
                    except Exception as e:
                        print(f"添加fk_orders_layout_selection外键约束时出错: {str(e)}")
                else:
                    print("fk_orders_layout_selection外键约束已存在")
                
                # 添加外键约束 - 账户
                if 'fk_orders_account' not in constraints:
                    try:
                        db.session.execute(text("""
                            ALTER TABLE orders 
                            ADD CONSTRAINT fk_orders_account 
                            FOREIGN KEY (account_id) 
                            REFERENCES accounts(id) 
                            ON DELETE SET NULL
                        """))
                        db.session.commit()
                        print("成功添加fk_orders_account外键约束")
                    except Exception as e:
                        print(f"添加fk_orders_account外键约束时出错: {str(e)}")
                else:
                    print("fk_orders_account外键约束已存在")
                
                print("所有房间字段迁移操作已完成!")
                return True
                
            except Exception as e:
                print(f"添加字段时出错: {str(e)}")
                print(traceback.format_exc())
                return False
    except Exception as e:
        print(f"数据库访问错误: {str(e)}")
        print(traceback.format_exc())
        return False

if __name__ == "__main__":
    # add_buju_column()
    add_room_fields_to_orders()
    print("操作完成") 