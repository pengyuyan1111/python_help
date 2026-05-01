"""
修复多图片上传路径保存问题，支持在LayoutSelection表中保存多个图片路径
"""
from app import db, app
from models import LayoutSelection, Image, RecognitionRecord, Order
import traceback
import os

def fix_multi_image_upload():
    """修复多图片上传路径问题，支持将多个路径保存为逗号分隔的字符串"""
    print("开始修复多图片上传路径保存问题...")
    
    with app.app_context():
        try:
            # 1. 获取所有布局选择记录
            all_layouts = LayoutSelection.query.all()
            print(f"找到 {len(all_layouts)} 条布局选择记录")
            
            # 计数器
            updated_count = 0
            
            # 2. 处理每个布局选择记录
            for layout in all_layouts:
                # 查找与该布局关联的所有图片记录
                images = Image.query.filter_by(layout_selection_id=layout.id).all()
                
                if images:
                    # 收集所有图片路径
                    image_paths = [img.file_path for img in images if img.file_path]
                    
                    # 如果找到了图片路径
                    if image_paths:
                        # 以逗号分隔拼接多个路径
                        path_string = ','.join(image_paths)
                        
                        # 如果现有路径不同，则更新
                        if layout.original_image_path != path_string:
                            print(f"更新布局 {layout.id} 的图片路径:")
                            print(f"原路径: {layout.original_image_path}")
                            print(f"新路径: {path_string}")
                            
                            layout.original_image_path = path_string
                            db.session.add(layout)
                            updated_count += 1
                else:
                    # 从识别记录中查找图片路径
                    records = RecognitionRecord.query.filter_by(layout_selection_id=layout.id).all()
                    
                    if records:
                        image_paths = [rec.image_path for rec in records if rec.image_path]
                        
                        if image_paths:
                            path_string = ','.join(image_paths)
                            
                            if layout.original_image_path != path_string:
                                print(f"从识别记录更新布局 {layout.id} 的图片路径:")
                                print(f"原路径: {layout.original_image_path}")
                                print(f"新路径: {path_string}")
                                
                                layout.original_image_path = path_string
                                db.session.add(layout)
                                updated_count += 1
            
            # 3. 尝试查找图片目录中的文件
            if updated_count == 0:
                print("尝试从图片目录直接查找关联...")
                upload_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'static', 'uploads')
                
                if os.path.exists(upload_dir):
                    # 获取该目录下所有图片文件
                    all_files = os.listdir(upload_dir)
                    
                    # 按时间戳分组，将同时间上传的多张图片关联到同一布局
                    time_groups = {}
                    for filename in all_files:
                        if filename.startswith('recognized_'):
                            # 尝试从文件名提取时间戳
                            parts = filename.split('_')
                            if len(parts) > 1:
                                timestamp = parts[1]
                                if timestamp not in time_groups:
                                    time_groups[timestamp] = []
                                time_groups[timestamp].append(os.path.join('/static', 'uploads', filename))
                    
                    # 对于每个没有图片的布局，尝试关联时间相近的图片
                    # 这里改用Python逻辑而不是SQL来处理
                    layouts_without_images = []
                    for layout in all_layouts:
                        if not layout.original_image_path or layout.original_image_path.strip() == '':
                            layouts_without_images.append(layout)
                    
                    print(f"找到 {len(layouts_without_images)} 条缺少图片路径的记录")
                    
                    for layout in layouts_without_images:
                        # 使用该布局的创建时间尝试匹配
                        if layout.create_time:
                            timestamp_str = str(int(layout.create_time.timestamp()))
                            
                            # 查找最接近的时间戳
                            closest_timestamp = None
                            min_diff = float('inf')
                            
                            for ts in time_groups.keys():
                                if ts.isdigit():
                                    diff = abs(int(ts) - int(timestamp_str))
                                    if diff < min_diff and diff < 3600:  # 1小时内的时间差
                                        min_diff = diff
                                        closest_timestamp = ts
                            
                            if closest_timestamp:
                                paths = time_groups[closest_timestamp]
                                if paths:
                                    path_string = ','.join(paths)
                                    print(f"基于时间戳为布局 {layout.id} 关联图片:")
                                    print(f"布局时间: {layout.create_time}")
                                    print(f"图片时间戳: {closest_timestamp}")
                                    print(f"图片路径: {path_string}")
                                    
                                    layout.original_image_path = path_string
                                    db.session.add(layout)
                                    updated_count += 1
            
            # 提交更改
            if updated_count > 0:
                db.session.commit()
                print(f"成功更新了 {updated_count} 条记录的图片路径")
            else:
                print("没有找到需要更新的记录")
            
            return True
        
        except Exception as e:
            print(f"修复多图片上传路径失败: {str(e)}")
            print(traceback.format_exc())
            db.session.rollback()
            return False

def verify_multi_image_paths():
    """验证多图片路径的存储和访问"""
    print("正在验证多图片路径的存储和访问...")
    
    with app.app_context():
        try:
            # 找几个有多图片的布局
            # 避免使用SQL过滤器，改用Python循环
            layouts_with_images = []
            count = 0
            
            for layout in LayoutSelection.query.all():
                if layout.original_image_path and ',' in layout.original_image_path:
                    layouts_with_images.append(layout)
                    count += 1
                    if count >= 5:  # 只取前5个
                        break
            
            if not layouts_with_images:
                print("未找到包含多图片的布局记录")
                return
            
            for layout in layouts_with_images:
                print(f"\n布局ID: {layout.id}")
                print(f"路径字段数据类型: {type(layout.original_image_path).__name__}")
                print(f"原始路径字符串: {layout.original_image_path}")
                
                if layout.original_image_path:
                    # 分割路径并验证每个路径
                    paths = layout.original_image_path.split(',')
                    print(f"共有 {len(paths)} 张图片:")
                    
                    for i, path in enumerate(paths):
                        print(f"  图片 {i+1}: {path}")
                        # 检查文件是否存在
                        if path.startswith('/'):
                            full_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), path[1:])
                            exists = os.path.exists(full_path)
                            print(f"  文件存在: {exists}")
            
            print("\n验证完成")
        
        except Exception as e:
            print(f"验证多图片路径失败: {str(e)}")
            print(traceback.format_exc())

def fix_order_layout_relations():
    """修复订单与布局选择的关联关系"""
    print("开始修复订单与布局选择的关联关系...")
    
    with app.app_context():
        try:
            # 1. 查找所有有layout_selection_id但layout_selection的order_id未正确设置的订单
            orders_with_layout = Order.query.filter(Order.layout_selection_id.isnot(None)).all()
            print(f"找到 {len(orders_with_layout)} 条有布局选择ID的订单")
            
            updated_count = 0
            for order in orders_with_layout:
                layout = LayoutSelection.query.get(order.layout_selection_id)
                if layout and layout.order_id != order.id:
                    layout.order_id = order.id
                    print(f"设置布局选择 {layout.id} 的order_id为 {order.id}")
                    db.session.add(layout)
                    updated_count += 1
            
            # 2. 提交更改
            if updated_count > 0:
                db.session.commit()
                print(f"成功更新了 {updated_count} 条布局选择的order_id")
            else:
                print("没有需要更新的布局选择")
            
            # 3. 更新订单中的原始图片路径
            orders_without_images = Order.query.filter(
                (Order.original_images.is_(None)) | 
                (Order.original_images == '')
            ).all()
            
            print(f"找到 {len(orders_without_images)} 条缺少图片路径的订单")
            
            updated_count = 0
            for order in orders_without_images:
                if order.layout_selection_id:
                    layout = LayoutSelection.query.get(order.layout_selection_id)
                    if layout and layout.original_image_path:
                        order.original_images = layout.original_image_path
                        print(f"从布局选择更新订单 {order.id} 的图片路径: {order.original_images}")
                        db.session.add(order)
                        updated_count += 1
            
            # 4. 提交更改
            if updated_count > 0:
                db.session.commit()
                print(f"成功更新了 {updated_count} 条订单的图片路径")
            else:
                print("没有需要更新的订单图片路径")
                
            return True
            
        except Exception as e:
            print(f"修复订单关系失败: {str(e)}")
            print(traceback.format_exc())
            db.session.rollback()
            return False

if __name__ == "__main__":
    fix_multi_image_upload()
    verify_multi_image_paths()
    fix_order_layout_relations()
    print("脚本执行完毕！") 