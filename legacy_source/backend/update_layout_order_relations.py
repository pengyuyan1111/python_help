"""
更新订单与布局选择的关系，设置layout_selection的order_id字段
"""
from app import db, app
from models import Order, LayoutSelection
import traceback
from sqlalchemy.orm import aliased
from sqlalchemy import and_, text

def update_layout_order_relations():
    """更新订单与布局选择的关系"""
    print("开始更新订单与布局选择的关系...")
    
    with app.app_context():
        try:
            # 使用原生SQL查询，避免模型关系带来的问题
            print("使用SQL方式直接更新布局选择的order_id...")
            
            # 1. 查找所有有layout_selection_id但layout_selection没有设置order_id的订单
            query = text("""
                SELECT o.id, o.layout_selection_id 
                FROM orders o
                JOIN layout_selections ls ON o.layout_selection_id = ls.id
                WHERE o.layout_selection_id IS NOT NULL
                  AND (ls.order_id IS NULL OR ls.order_id != o.id)
            """)
            result = db.session.execute(query)
            orders_with_layout = [(row.id, row.layout_selection_id) for row in result]
            
            print(f"找到 {len(orders_with_layout)} 条有布局选择ID的订单")
            
            # 2. 使用SQL更新布局选择的order_id
            updated_count = 0
            for order_id, layout_id in orders_with_layout:
                update_query = text("""
                    UPDATE layout_selections
                    SET order_id = :order_id
                    WHERE id = :layout_id
                """)
                db.session.execute(update_query, {'order_id': order_id, 'layout_id': layout_id})
                print(f"设置布局选择 {layout_id} 的order_id为 {order_id}")
                updated_count += 1
            
            # 3. 提交更改
            if updated_count > 0:
                db.session.commit()
                print(f"成功更新了 {updated_count} 条布局选择的order_id")
            else:
                print("没有需要更新的布局选择")
            
            # 4. 检查是否有layout_selection.related_order_id不为空但order_id为空的记录
            related_query = text("""
                SELECT id, related_order_id 
                FROM layout_selections
                WHERE related_order_id IS NOT NULL
                  AND order_id IS NULL
            """)
            result = db.session.execute(related_query)
            layouts_with_related_id = [(row.id, row.related_order_id) for row in result]
            
            print(f"找到 {len(layouts_with_related_id)} 条有related_order_id但没有order_id的布局选择")
            
            # 5. 尝试将related_order_id转换为order_id
            updated_count = 0
            for layout_id, related_order_id in layouts_with_related_id:
                try:
                    # 尝试将related_order_id转换为整数
                    if related_order_id and related_order_id.isdigit():
                        order_id = int(related_order_id)
                        
                        # 检查订单是否存在
                        check_order_query = text("""
                            SELECT COUNT(*) AS count FROM orders WHERE id = :order_id
                        """)
                        order_exists = db.session.execute(check_order_query, {'order_id': order_id}).scalar() > 0
                        
                        if order_exists:
                            update_query = text("""
                                UPDATE layout_selections
                                SET order_id = :order_id
                                WHERE id = :layout_id
                            """)
                            db.session.execute(update_query, {'order_id': order_id, 'layout_id': layout_id})
                            print(f"从related_order_id '{related_order_id}' 更新布局选择 {layout_id} 的order_id为 {order_id}")
                            updated_count += 1
                except (ValueError, TypeError) as e:
                    print(f"转换布局选择 {layout_id} 的related_order_id '{related_order_id}' 失败: {str(e)}")
            
            # 6. 提交更改
            if updated_count > 0:
                db.session.commit()
                print(f"从related_order_id成功更新了 {updated_count} 条布局选择的order_id")
            else:
                print("没有从related_order_id可以更新的布局选择")
            
            return True
        
        except Exception as e:
            print(f"更新关系失败: {str(e)}")
            print(traceback.format_exc())
            db.session.rollback()
            return False

if __name__ == "__main__":
    update_layout_order_relations()
    print("更新完成！") 