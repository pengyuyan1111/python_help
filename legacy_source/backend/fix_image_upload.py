"""
验证图片上传流程，确保图片数据正确保存到数据库
"""
from app import db, app
from models import Image, RecognitionRecord, LayoutSelection
import os
import traceback
from datetime import datetime

def verify_image_upload_process():
    """验证图片上传流程并修复问题"""
    print("开始验证图片上传流程...")
    
    with app.app_context():
        try:
            # 1. 检查uploads目录是否存在
            uploads_dir = os.path.join(os.path.dirname(__file__), 'static', 'uploads')
            if not os.path.exists(uploads_dir):
                os.makedirs(uploads_dir)
                print(f"创建了上传目录: {uploads_dir}")
            else:
                print(f"上传目录: {uploads_dir}")
            
            # 2. 获取数据库中的图片记录数
            image_count = Image.query.count()
            print(f"数据库中共有 {image_count} 条图片记录")
            
            # 3. 获取识别记录数
            record_count = RecognitionRecord.query.count()
            print(f"数据库中共有 {record_count} 条识别记录")
            
            # 4. 获取布局选择数
            layout_count = LayoutSelection.query.count()
            print(f"数据库中共有 {layout_count} 条布局选择记录")
            
            # 5. 验证文件系统与数据库的一致性
            images_in_fs = set()
            for filename in os.listdir(uploads_dir):
                if filename.endswith(('.jpg', '.jpeg', '.png')):
                    images_in_fs.add(filename)
            
            print(f"文件系统中有 {len(images_in_fs)} 张图片")
            
            # 6. 检查数据库中的图片记录是否有对应的文件
            images_with_missing_files = 0
            for img in Image.query.all():
                if img.file_path:
                    file_path = img.file_path.lstrip('/')  # 移除开头的/
                    abs_path = os.path.join(os.path.dirname(__file__), file_path)
                    if not os.path.exists(abs_path):
                        images_with_missing_files += 1
                        print(f"警告: 图片ID {img.id} 的文件不存在: {abs_path}")
            
            print(f"有 {images_with_missing_files} 张图片在数据库中有记录但文件不存在")
            
            # 7. 确保Image表中的layout_selection_id字段正确设置
            images_without_layout = Image.query.filter(
                (Image.layout_selection_id.is_(None)) & 
                (Image.recognition_record_id.isnot(None))
            ).all()
            
            updated_count = 0
            for img in images_without_layout:
                # 通过recognition_record找到layout_selection
                record = RecognitionRecord.query.get(img.recognition_record_id)
                if record and record.layout_selection_id:
                    img.layout_selection_id = record.layout_selection_id
                    db.session.add(img)
                    updated_count += 1
            
            if updated_count > 0:
                db.session.commit()
                print(f"更新了 {updated_count} 条图片记录的布局选择ID")
            
            # 8. 确保RecognitionRecord的image_path正确设置
            records_without_image = RecognitionRecord.query.filter(
                (RecognitionRecord.image_path.is_(None)) | 
                (RecognitionRecord.image_path == '')
            ).all()
            
            updated_count = 0
            for record in records_without_image:
                # 查找对应的图片
                img = Image.query.filter_by(recognition_record_id=record.id).first()
                if img and img.file_path:
                    record.image_path = img.file_path
                    db.session.add(record)
                    updated_count += 1
            
            if updated_count > 0:
                db.session.commit()
                print(f"更新了 {updated_count} 条识别记录的图片路径")
            
            # 9. 更新系统路径信息
            print("\n系统路径信息:")
            print(f"当前工作目录: {os.getcwd()}")
            print(f"应用根目录: {os.path.dirname(__file__)}")
            print(f"图片存储目录: {uploads_dir}")
            
            return True
        
        except Exception as e:
            print(f"验证失败: {str(e)}")
            print(traceback.format_exc())
            db.session.rollback()
            return False

if __name__ == "__main__":
    verify_image_upload_process()
    print("验证完成！") 