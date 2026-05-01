"""
修复缺少layout_selection_ids的订单
"""
from app import app, db
from models import Order, LayoutSelection
import traceback

def update_missing_layout_selection_ids():
    """将缺少layout_selection_ids的订单进行更新"""
    print("开始修复缺少layout_selection_ids的订单...")
    
    with app.app_context():
        try:
            print("1. 检查数据库连接...")
            # 检查数据库连接
            db_ok = False
            try:
                # 尝试执行一个简单查询
                count = Order.query.count()
                print(f"数据库连接正常，总订单数: {count}")
                db_ok = True
            except Exception as db_err:
                print(f"数据库连接错误: {str(db_err)}")
                traceback.print_exc()
                return False
                
            if not db_ok:
                return False
                
            print("2. 查找需要更新的订单...")
            # 查找有layout_selection_id但没有layout_selection_ids的订单
            orders = Order.query.filter(
                Order.layout_selection_id.isnot(None),
                (Order.layout_selection_ids.is_(None) | (Order.layout_selection_ids == ''))
            ).all()
            
            print(f"找到 {len(orders)} 条缺少layout_selection_ids的订单")
            
            if len(orders) == 0:
                print("没有需要更新的订单，检查所有订单的layout_selection_ids字段:")
                sample_orders = Order.query.limit(5).all()
                for order in sample_orders:
                    print(f"订单ID: {order.id}, layout_selection_id: {order.layout_selection_id}, layout_selection_ids: {order.layout_selection_ids}")
                return True
                
            # 更新这些订单，将layout_selection_id添加到layout_selection_ids
            updated_count = 0
            for order in orders:
                order.layout_selection_ids = str(order.layout_selection_id)
                db.session.add(order)
                updated_count += 1
                print(f"更新订单 {order.id}: layout_selection_id={order.layout_selection_id} -> layout_selection_ids='{order.layout_selection_ids}'")
            
            # 提交事务
            db.session.commit()
            print(f"成功更新 {updated_count} 条订单")
            
            return True
        
        except Exception as e:
            print(f"更新订单失败: {str(e)}")
            print(traceback.format_exc())
            db.session.rollback()
            return False
            
if __name__ == '__main__':
    update_missing_layout_selection_ids() 