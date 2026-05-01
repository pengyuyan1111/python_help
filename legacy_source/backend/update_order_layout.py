"""
更新订单表，确保与布局选择表正确关联，并且包含原始图片路径
"""
from app import db, app
from models import Order, LayoutSelection
import traceback

def update_order_layout_info():
    """更新订单表中的布局选择ID和原始图片字段"""
    print("开始更新订单表中的布局选择信息和图片路径...")
    
    with app.app_context():
        try:
            # 1. 查找所有缺少原始图片路径的订单
            orders_without_images = Order.query.filter(
                (Order.original_images.is_(None)) | 
                (Order.original_images == '')
            ).all()
            
            print(f"找到 {len(orders_without_images)} 条缺少图片路径的订单")
            
            updated_count = 0
            
            # 2. 对每个订单，如果有layout_selection_id，使用其原始图片
            for order in orders_without_images:
                if order.layout_selection_id:
                    layout = LayoutSelection.query.get(order.layout_selection_id)
                    if layout and layout.original_image_path:
                        order.original_images = layout.original_image_path
                        print(f"从layout_selection {order.layout_selection_id} 更新订单 {order.id} 的图片路径: {order.original_images}")
                        
                        # 同时更新房间类型信息（如果尚未设置）
                        if not order.room_type and layout.recognition_type:
                            order.room_type = layout.recognition_type
                            print(f"更新订单 {order.id} 的房间类型: {order.room_type}")
                            
                        # 更新房间布局信息
                        if not order.room_layout and layout.layout_type:
                            order.room_layout = layout.layout_type
                            print(f"更新订单 {order.id} 的房间布局: {order.room_layout}")
                            
                        # 更新房间风格信息
                        if not order.room_style and layout.layout_style:
                            order.room_style = layout.layout_style
                            print(f"更新订单 {order.id} 的房间风格: {order.room_style}")
                            
                        db.session.add(order)
                        updated_count += 1
            
            # 3. 反过来，找到所有没有layout_selection_id的订单，但有account_id的
            orders_without_layout = Order.query.filter(
                Order.layout_selection_id.is_(None),
                Order.account_id.is_not(None)
            ).all()
            
            print(f"找到 {len(orders_without_layout)} 条缺少布局选择ID的订单")
            
            # 4. 尝试通过account_id关联到layout_selection
            for order in orders_without_layout:
                # 查找该账户的最新一条布局选择
                layout = LayoutSelection.query.filter_by(
                    related_account_id=order.account_id
                ).order_by(LayoutSelection.create_time.desc()).first()
                
                if layout:
                    order.layout_selection_id = layout.id
                    print(f"为订单 {order.id} 关联布局选择ID: {layout.id}")
                    
                    # 更新图片和房间信息
                    if layout.original_image_path:
                        order.original_images = layout.original_image_path
                        print(f"同时更新图片路径: {order.original_images}")
                    
                    if not order.room_type and layout.recognition_type:
                        order.room_type = layout.recognition_type
                    
                    if not order.room_layout and layout.layout_type:
                        order.room_layout = layout.layout_type
                    
                    if not order.room_style and layout.layout_style:
                        order.room_style = layout.layout_style
                    
                    db.session.add(order)
                    updated_count += 1
            
            # 5. 提交更改
            if updated_count > 0:
                db.session.commit()
                print(f"成功更新了 {updated_count} 条订单记录")
            else:
                print("没有找到需要更新的订单记录")
            
            return True
        
        except Exception as e:
            print(f"更新失败: {str(e)}")
            print(traceback.format_exc())
            db.session.rollback()
            return False

if __name__ == "__main__":
    update_order_layout_info()
    print("更新完成！") 