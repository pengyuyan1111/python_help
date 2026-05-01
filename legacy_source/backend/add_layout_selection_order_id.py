"""
为layout_selections表添加order_id字段，实现通过order_id关联订单
"""
from app import db, app
from sqlalchemy import text
import traceback

def add_order_id_to_layout_selections():
    """将layout_selections表添加order_id字段"""
    print("开始为layout_selections表添加order_id字段...")
    
    with app.app_context():
        try:
            # 1. 检查字段是否已存在
            check_sql = text("SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_NAME = 'layout_selections' AND COLUMN_NAME = 'order_id'")
            result = db.session.execute(check_sql).scalar()
            
            if result > 0:
                print("order_id字段已存在，无需添加")
                return True
            
            # 2. 添加order_id字段
            alter_sql = text("ALTER TABLE layout_selections ADD order_id INTEGER")
            db.session.execute(alter_sql)
            
            # 3. 填充order_id字段的值（从Order表中使用layout_selection_id反查）
            # 这需要先在orders表中找到layout_selection_id字段值非空的记录
            # 然后更新layout_selections表中对应记录的order_id字段
            update_sql = text("""
                UPDATE layout_selections
                SET order_id = o.id
                FROM orders o
                WHERE o.layout_selection_id = layout_selections.id
            """)
            
            try:
                db.session.execute(update_sql)
            except Exception as e:
                # SQL Server语法可能不同，尝试另一种方式
                print(f"第一种更新方式失败: {str(e)}")
                
                # 尝试使用JOIN语法
                update_sql2 = text("""
                    UPDATE ls
                    SET ls.order_id = o.id
                    FROM layout_selections ls
                    INNER JOIN orders o ON o.layout_selection_id = ls.id
                """)
                
                try:
                    db.session.execute(update_sql2)
                except Exception as e2:
                    print(f"第二种更新方式也失败: {str(e2)}")
                    
                    # 使用Python代码更新
                    from models import Order, LayoutSelection
                    
                    print("使用Python代码更新order_id...")
                    orders = Order.query.filter(Order.layout_selection_id.isnot(None)).all()
                    update_count = 0
                    
                    for order in orders:
                        layout = LayoutSelection.query.get(order.layout_selection_id)
                        if layout:
                            layout.order_id = order.id
                            db.session.add(layout)
                            update_count += 1
                    
                    print(f"通过Python代码更新了 {update_count} 条记录")
            
            # 4. 将相关的布局选择记录从related_order_id更新到order_id
            # related_order_id是字符串类型，可能不能直接当作外键使用
            # 但我们仍然迁移这些值到数字类型的order_id字段
            migrate_sql = text("""
                UPDATE layout_selections
                SET order_id = o.id
                FROM orders o
                WHERE o.id = CAST(layout_selections.related_order_id AS INTEGER)
                AND layout_selections.order_id IS NULL
            """)
            
            try:
                db.session.execute(migrate_sql)
            except Exception as e:
                print(f"从related_order_id迁移数据失败: {str(e)}")
                print("使用Python代码迁移related_order_id数据...")
                
                # 通过Python代码更新
                from models import Order, LayoutSelection
                
                layouts_with_related_id = LayoutSelection.query.filter(
                    LayoutSelection.related_order_id.isnot(None),
                    LayoutSelection.order_id.is_(None)
                ).all()
                
                update_count = 0
                for layout in layouts_with_related_id:
                    try:
                        # 尝试将related_order_id转换为整数并查找对应订单
                        order_id = int(layout.related_order_id) if layout.related_order_id.isdigit() else None
                        if order_id:
                            order = Order.query.get(order_id)
                            if order:
                                layout.order_id = order.id
                                db.session.add(layout)
                                update_count += 1
                    except (ValueError, TypeError) as e:
                        # 忽略转换错误
                        pass
                
                print(f"通过Python代码从related_order_id迁移了 {update_count} 条记录")
            
            # 提交所有修改
            db.session.commit()
            print("成功添加并填充order_id字段")
            
            return True
        
        except Exception as e:
            print(f"添加order_id字段失败: {str(e)}")
            print(traceback.format_exc())
            db.session.rollback()
            return False

if __name__ == "__main__":
    add_order_id_to_layout_selections()
    print("迁移完成！") 