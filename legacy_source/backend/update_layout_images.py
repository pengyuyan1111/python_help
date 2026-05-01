"""
更新layout_selection表中的original_image_path字段，关联image表中的记录
"""
from app import db, app
from models import LayoutSelection, Image, RecognitionRecord
import traceback

def update_layout_images():
    """更新layout_selection表中的图片路径"""
    print("开始更新layout_selection表中的图片路径...")
    
    with app.app_context():
        try:
            # 1. 查找所有没有图片路径的layout_selection记录
            layouts_without_images = LayoutSelection.query.filter(
                (LayoutSelection.original_image_path.is_(None)) | 
                (LayoutSelection.original_image_path == '')
            ).all()
            
            print(f"找到 {len(layouts_without_images)} 条缺少图片路径的记录")
            
            updated_count = 0
            
            # 2. 查找与layout_selection关联的recognition_record
            for layout in layouts_without_images:
                # 方法1: 通过layout_selection_id查找recognition_record
                records = RecognitionRecord.query.filter_by(
                    layout_selection_id=layout.id
                ).all()
                
                if records:
                    for record in records:
                        if record.image_path:
                            print(f"为layout {layout.id} 找到关联的recognition_record，图片路径: {record.image_path}")
                            layout.original_image_path = record.image_path
                            db.session.add(layout)
                            updated_count += 1
                            break
                else:
                    # 找不到关联记录，尝试查找与layout关联的image记录
                    images = Image.query.filter_by(
                        layout_selection_id=layout.id
                    ).all()
                    
                    if images:
                        layout.original_image_path = images[0].file_path
                        print(f"为layout {layout.id} 找到关联图片: {layout.original_image_path}")
                        db.session.add(layout)
                        updated_count += 1
            
            # 3. 直接关联没有使用的图片，查询所有图片
            if updated_count == 0:
                print("尝试从全部图片中关联...")
                all_images = Image.query.order_by(Image.upload_time.desc()).all()
                
                image_index = 0
                for layout in layouts_without_images:
                    if image_index < len(all_images):
                        layout.original_image_path = all_images[image_index].file_path
                        print(f"将layout {layout.id} 关联到图片: {layout.original_image_path}")
                        db.session.add(layout)
                        updated_count += 1
                        image_index += 1
            
            # 提交更改
            db.session.commit()
            print(f"成功更新了 {updated_count} 条记录的图片路径")
            
            # 4. 检查images表中的图片路径是否以/static开头
            images_with_wrong_path = Image.query.filter(
                ~Image.file_path.startswith('/static')
            ).all()
            
            if images_with_wrong_path:
                print(f"发现 {len(images_with_wrong_path)} 条图片记录路径格式不正确，开始修复...")
                
                for img in images_with_wrong_path:
                    if img.file_path and not img.file_path.startswith('/static'):
                        if img.file_path.startswith('static'):
                            img.file_path = '/' + img.file_path
                        elif not img.file_path.startswith('/'):
                            img.file_path = '/static/uploads/' + img.file_path
                        
                        print(f"修复图片 {img.id} 路径为: {img.file_path}")
                        db.session.add(img)
                
                db.session.commit()
                print("完成图片路径格式修复")
            
            return True
        
        except Exception as e:
            print(f"更新失败: {str(e)}")
            print(traceback.format_exc())
            db.session.rollback()
            return False

if __name__ == "__main__":
    update_layout_images()
    print("更新完成！") 