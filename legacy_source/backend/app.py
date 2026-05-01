from flask import Flask, request, jsonify, render_template, session, redirect, url_for, flash, send_from_directory, send_file, abort, make_response, current_app
from flask_cors import CORS
from flask import Blueprint, jsonify
import torch
from torchvision import models, transforms
from PIL import Image as PILImage
import time
import uuid
import traceback
import json
import re
import os
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, timedelta
import io
import random
# 导入后台管理蓝图
from admin import admin_bp
# 导入产品API蓝图
from product_api import product_api
# 导入数据库和配置
from models import db, User, Order, OrderProgress, Account, LayoutSelection, RecognitionRecord, Image, LayoutSolution, Favorite, OrderItem, Product
from config import config
import sys
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from sqlalchemy import inspect
from werkzeug.utils import secure_filename
from flask import render_template
import utils
import pyodbc
from flask import Blueprint, jsonify
from flask_migrate import Migrate # Added import for Migrate
from sqlalchemy.orm import joinedload

# 创建 Flask 应用
app = Flask(__name__, 
            static_folder='static',
            template_folder='templates')
# 加载配置
app.config.from_object(config['development'])
# 初始化应用
config['development'].init_app(app)

# 配置会话cookie
app.config['SESSION_COOKIE_SECURE'] = False  # 在开发环境设为False，生产环境应为True
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config['PERMANENT_SESSION_LIFETIME'] = 86400 * 30  # 延长到30天
app.config['REMEMBER_COOKIE_DURATION'] = 3600 * 24 * 30  # 记住我 cookie 持续时间（30天）

# Set maximum content length for uploads (e.g., 50MB)
app.config['MAX_CONTENT_LENGTH'] = 50 * 1024 * 1024

# 初始化数据库
db.init_app(app)
migrate = Migrate(app, db)

# 启用 CORS，解决跨域问题
# 修改CORS配置，确保正确处理cookie
CORS(app, 
     supports_credentials=True,  # 允许跨域请求携带凭据
     origins=["http://localhost:8080", "http://127.0.0.1:8080"],  # 允许的源
     allow_headers=["Content-Type", "Authorization", "X-Requested-With"],
     methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"])

# 初始化 Flask-Login
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'  # 这里需要匹配一个实际的路由

# 修改会话配置，使其更持久
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'  # 保持不变
app.config['PERMANENT_SESSION_LIFETIME'] = 86400 * 30  # 延长到30天
app.config['REMEMBER_COOKIE_DURATION'] = 3600 * 24 * 30  # 记住我 cookie 持续时间（30天）

# 添加请求前置处理器，确保会话正常工作
@app.before_request
def before_request():
    # 如果用户已通过Flask-Login验证，但session中没有用户信息，则更新session
    if current_user.is_authenticated and ('logged_in' not in session or not session.get('logged_in')):
        session['logged_in'] = True
        session['user_id'] = current_user.id
        session['username'] = current_user.username
        session['role'] = current_user.role
        session['is_admin'] = (current_user.role == 'admin')
        # 确保会话是永久的
        session.permanent = True
        print(f"会话已更新: 用户 {current_user.username}")

# 用户加载函数
@login_manager.user_loader
def load_user(user_id):
    user = User.query.get(int(user_id))
    if user:
        # 设置管理员属性
        user.is_admin = (user.role == 'admin')
    return user

# 注册后台管理蓝图
app.register_blueprint(admin_bp)
# 注册产品API蓝图
app.register_blueprint(product_api)

# 设置模型文件路径
current_dir = os.path.dirname(os.path.abspath(__file__))
model_path = os.path.join(current_dir, 'models', 'best-model.pth')

# 确保上传目录存在
upload_dir = os.path.join(current_dir, 'static', 'uploads')
os.makedirs(upload_dir, exist_ok=True)
print(f"上传目录: {upload_dir}")

# 全局变量存储模型
model = None

# 存储验证码的字典，格式：{手机号: {'code': '验证码', 'expire_time': 过期时间}}
verification_codes = {}

# 使用SQLAlchemy获取数据库结构信息
def inspect_schema():
    """获取数据库结构的检查器"""
    return inspect(db.engine)

# 初始化数据库表结构和默认数据
def initialize_database():
    """初始化数据库表结构和默认数据"""
    with app.app_context():
        # 创建所有数据库表
        db.create_all()
        
        # 检查是否需要创建默认管理员用户
        admin = User.query.filter_by(username=app.config['ADMIN_USERNAME']).first()
        if not admin:
            admin = User(
                username=app.config['ADMIN_USERNAME'],
                phone='admin',
                role='admin',
                status=1
            )
            admin.set_password(app.config['ADMIN_PASSWORD'])
            db.session.add(admin)
            db.session.commit()
            print(f"已创建默认管理员账户: {app.config['ADMIN_USERNAME']}")
        
        # 检查是否有新表需要创建或更新
        # 这是一个简化的迁移方法，可以后续改进为使用Alembic等专业迁移工具
        try:
            # 检查并创建Image表（如果不存在）
            inspect = inspect_schema()
            if not inspect.has_table('images'):
                print("创建新表：Image（存储图片数据）")
                
                # 反映数据模型到数据库
                db.metadata.tables['images'].create(db.engine)
                print("成功创建Image表")
                
                # 更新RecognitionRecord表，添加image_id列
                if 'recognition_records' in inspect.get_table_names():
                    # 检查列是否存在
                    columns = [col['name'] for col in inspect.get_columns('recognition_records')]
                    if 'image_id' not in columns:
                        # 添加列
                        db.engine.execute('ALTER TABLE recognition_records ADD COLUMN image_id INTEGER')
                        print("已添加image_id列到RecognitionRecord表")
                
                # 更新LayoutSelection表，添加图片相关列
                if 'layout_selections' in inspect.get_table_names():
                    columns = [col['name'] for col in inspect.get_columns('layout_selections')]
                    
                    if 'original_image_id' not in columns:
                        db.engine.execute('ALTER TABLE layout_selections ADD COLUMN original_image_id INTEGER')
                        print("已添加original_image_id列到LayoutSelection表")
                    
                    if 'layout_image_path' not in columns:
                        db.engine.execute('ALTER TABLE layout_selections ADD COLUMN layout_image_path VARCHAR(255)')
                        print("已添加layout_image_path列到LayoutSelection表")
                    
                    if 'layout_image_id' not in columns:
                        db.engine.execute('ALTER TABLE layout_selections ADD COLUMN layout_image_id INTEGER')
                        print("已添加layout_image_id列到LayoutSelection表")
        except Exception as e:
            print(f"数据库表更新出错: {str(e)}")
            print(traceback.format_exc())

def load_model():
    global model
    try:
        print("正在加载模型...")
        print(f"模型路径: {model_path}")
        
        # 检查模型文件是否存在
        if not os.path.exists(model_path):
            print(f"错误: 模型文件不存在! 路径: {model_path}")
            return False
            
        # 1. 创建 ResNet50 模型架构
        model = models.resnet50(pretrained=False)
        
        # 2. 修改最后的全连接层以匹配您的类别数
        num_features = model.fc.in_features
        model.fc = torch.nn.Linear(num_features, 3)  # 3个类别：卫生间、卧室和厨房
        
        # 3. 加载模型权重 - 使用安全的加载模式
        try:
            state_dict = torch.load(model_path, map_location=torch.device('cpu'))
            print(f"成功加载模型文件，类型: {type(state_dict)}")
            
            # 4. 如果保存的是整个模型而不是状态字典，需要获取状态字典
            if hasattr(state_dict, 'state_dict'):
                print("检测到完整模型对象，提取状态字典...")
                state_dict = state_dict.state_dict()
            
            # 打印状态字典的键，用于调试
            print(f"状态字典包含以下键: {list(state_dict.keys())[:5]}... (等共{len(state_dict)}个键)")
            
            # 5. 加载权重到模型 - 添加严格=False以允许部分匹配
            model.load_state_dict(state_dict, strict=False)
            
            # 6. 设置为评估模式
            model.eval()
            
            print("模型加载成功！")
            return True
        except Exception as load_err:
            print(f"加载模型权重失败: {str(load_err)}")
            print(traceback.format_exc())
            return False
            
    except Exception as e:
        print(f"模型加载失败：{str(e)}")
        print(f"错误详情：")
        print(traceback.format_exc())
        return False

# 图片预处理函数
def preprocess_image(image):
    transform = transforms.Compose([
        transforms.Resize(256),
        transforms.CenterCrop(224),  # ResNet50 需要 224x224 的输入
        transforms.ToTensor(),
        transforms.Normalize(
            mean=[0.485, 0.456, 0.406],  # ImageNet 标准化参数
            std=[0.229, 0.224, 0.225]
        )
    ])
    return transform(image).unsqueeze(0)

# 首页路由
@app.route('/')
def index():
    return render_template('index.html')

# 每日热点列表页路由
@app.route('/news')
def news_list():
    # 暂时渲染一个简单的模板，后续可以传递新闻数据
    return render_template('news_list.html')

# 添加一个兼容性路由，将/recognize重定向到/api/recognize
@app.route('/recognize', methods=['GET', 'POST'])
def recognize_redirect():
    """将老路径/recognize重定向到新路径/api/recognize"""
    print("\n====== 检测到对/recognize的请求，重定向到/api/recognize ======")
    print(f"请求方法: {request.method}")
    print(f"请求头: {dict(request.headers)}")
    
    if request.method == 'POST':
        # 对于POST请求，我们直接处理而不是重定向
        # 这是因为重定向会导致POST数据丢失
        print("POST请求，调用recognize_image函数处理")
        return recognize_image()
    else:
        # 对于GET请求，重定向到API端点
        print("GET请求，重定向到/api/recognize")
        return redirect(url_for('recognize_image'))

# 定义识别接口
@app.route('/api/recognize', methods=['POST'])
def recognize_image():
    try:
        # 检查是否有文件上传
        if 'image' not in request.files and not any(key.startswith('image') for key in request.files.keys()):
            return jsonify({'success': False, 'error': '未检测到上传的图片'}), 400
        
        # 获取当前用户（如果已登录）
        user_id = None
        user_info = {}
        if current_user.is_authenticated:
            user_id = current_user.id
            user_info = {
                'user_id': user_id,
                'user_name': current_user.real_name or current_user.username,
                'phone': current_user.phone
            }
        
        # 创建上传目录
        upload_dir = os.path.join(current_dir, 'static', 'uploads')
        print(f"上传目录: {upload_dir}")
        os.makedirs(upload_dir, exist_ok=True)
        
        # 获取所有上传的图片文件
        image_files = []
        if 'image' in request.files:
            image_files.append(request.files['image'])
        else:
            # 处理多张图片的情况，文件名可能是image0, image1, image2...
            for key in request.files.keys():
                if key.startswith('image'):
                    image_files.append(request.files[key])
        
        print(f"共收到 {len(image_files)} 张图片")
        
        # 存储所有识别的结果
        recognition_results = []
        saved_image_paths = []
        recognition_record_ids = []
        
        # 处理每张图片
        for image_file in image_files:
            if image_file.filename == '':
                continue
                
            print(f"处理图片: {image_file.filename}, 类型: {image_file.content_type}, 大小: {image_file.content_length or '未知'}字节")
            
            # 检查文件类型
            if image_file.filename == '':
                print("错误: 文件名为空")
                continue
                
            if not image_file.filename.lower().endswith(('.png', '.jpg', '.jpeg')):
                print(f"不支持的图片格式: {image_file.filename}")
                continue

            # 打开并预处理图片
            try:
                print("开始处理图片...")
                image = PILImage.open(image_file).convert('RGB')  # 确保图片是 RGB 格式
                print(f"图片尺寸: {image.size}")
                
                # 检查图片尺寸
                if image.size[0] < 224 or image.size[1] < 224:
                    print(f"图片尺寸过小: {image.size}")
                    continue
                
                print("开始预处理图像...")
                image_tensor = preprocess_image(image)
                print("图片预处理完成，张量形状:", image_tensor.shape)
            except Exception as e:
                print(f"图片处理错误: {str(e)}")
                print("错误详情:")
                print(traceback.format_exc())
                continue
            
            # 使用模型进行预测
            try:
                print("开始模型预测...")
                if model is None:
                    print("错误: 尝试预测时模型为None，重新尝试加载...")
                    load_model()
                    if model is None:
                        raise Exception("模型加载失败，无法进行预测")
                        
                with torch.no_grad():
                    try:
                        # 输出张量形状，用于调试
                        print(f"输入张量形状: {image_tensor.shape}")
                        
                        # 执行模型推理
                        output = model(image_tensor)
                        print(f"模型输出形状: {output.shape}")
                        
                        # 计算概率并获取预测类别
                        probabilities = torch.nn.functional.softmax(output, dim=1)
                        print(f"概率值: {probabilities}")
                        
                        _, predicted = torch.max(output, 1)
                        predicted_idx = predicted.item()
                        print(f"预测索引: {predicted_idx}")
                        
                    except Exception as pred_err:
                        print(f"模型推理时出错: {str(pred_err)}")
                        print(traceback.format_exc())
                        continue
                
                # 确保索引在有效范围内
                categories = ['卫生间', '卧室', '厨房']
                print(f"可用类别: {categories}")
                if predicted_idx < 0 or predicted_idx >= len(categories):
                    print(f"警告: 预测索引 {predicted_idx} 超出类别范围, 使用默认类别 '卫生间'")
                    result = categories[0]
                    confidence = 0.5  # 默认置信度
                else:
                    result = categories[predicted_idx]
                    confidence = probabilities[0][predicted_idx].item()
                
                print(f"识别结果: {result}, 置信度: {confidence:.2%}")
                
                # 保存图片到静态文件夹
                image_filename = f"recognized_{int(time.time())}_{uuid.uuid4().hex[:8]}.jpg"
                image_path = os.path.join('static', 'uploads', image_filename)
                abs_image_path = os.path.join(os.path.dirname(__file__), image_path)
                
                print(f"准备保存图片到: {abs_image_path}")
                # 确保目录存在
                os.makedirs(os.path.dirname(abs_image_path), exist_ok=True)
                
                # 保存图片到文件系统
                image.save(abs_image_path)
                print(f"图片已保存到文件系统: {abs_image_path}")
                
                # 同时保存图片到数据库
                db_image = None
                try:
                    # 获取图片二进制数据
                    image_file.seek(0)  # 重置文件指针到开始位置
                    image_data = image_file.read()
                    file_size = len(image_data)
                    print(f"读取到图片二进制数据: {file_size} 字节")
                    
                    # 创建图片记录
                    db_image = Image(
                        data=image_data,
                        file_name=image_file.filename,
                        file_type=image_file.content_type or 'image/jpeg',
                        file_size=file_size,
                        file_path='/' + image_path,  # 保存文件系统路径作为备份
                        width=image.width,
                        height=image.height,
                        upload_time=datetime.now()
                    )
                    
                    # 先保存图片到数据库
                    db.session.add(db_image)
                    db.session.flush()  # 获取图片ID但不提交事务
                    
                    # 立即提交图片保存，确保无论后续操作如何，图片数据都被保存
                    db.session.commit()
                    
                    print(f"图片已保存到数据库，ID: {db_image.id}")
                except Exception as img_err:
                    print(f"保存图片到数据库失败: {str(img_err)}")
                    print(traceback.format_exc())
                    # 继续处理，不阻断主流程
                
                # 根据识别结果返回不同的重定向URL 和 设置识别状态
                redirect_url = None
                is_success = True
                if confidence <= 0.80: # Changed threshold from 0.85 to 0.80
                    status = 'failed'
                    result = '识别失败' # Update result to indicate failure
                    is_success = False
                    redirect_url = None # No specific redirect on failure
                else:
                    status = 'success'
                    # Set redirect URL only on successful recognition above threshold
                    if result == '卫生间':
                        redirect_url = '/bathroom'
                    elif result == '卧室':
                        redirect_url = '/bedroom'
                    elif result == '厨房':
                        redirect_url = '/kitchen'
                
                # 创建识别记录并保存到数据库
                try:
                    # 开始一个新的数据库事务
                    db.session.begin_nested()
                    
                    # 获取设备信息
                    user_agent = request.headers.get('User-Agent', '')
                    ip_address = request.remote_addr
                    
                    # 尝试获取当前登录用户ID（如果适用）
                    current_user_id = None
                    if hasattr(current_user, 'is_authenticated') and current_user.is_authenticated:
                        current_user_id = current_user.id
                    
                    # 创建识别记录对象
                    recognition_record = RecognitionRecord(
                        user_id=current_user_id,
                        category=result, # Will be '识别失败' if confidence < 0.80
                        confidence=confidence,
                        image_path='/' + image_path,
                        status=status, # Will be 'failed' if confidence < 0.80
                        device=user_agent[:100] if user_agent else None,  # 限制长度
                        ip_address=ip_address,
                        recognized_at=datetime.now()
                    )
                    
                    # 保存到数据库
                    db.session.add(recognition_record)
                    db.session.commit()
                    
                    print(f"识别记录已保存，ID: {recognition_record.id}")
                    
                    # --- MODIFICATION START: Append to current request results --- 
                    # Add to results for THIS request
                    recognition_results.append({
                        'success': is_success, # Reflects the confidence threshold check
                        'category': result,
                        'confidence': confidence,
                        'redirect_url': redirect_url, 
                        'image_path': '/' + image_path
                    })
                    # --- MODIFICATION END ---
                    
                    # 保存所有的图片路径和识别记录ID
                    saved_image_paths.append('/' + image_path)
                    recognition_record_ids.append(recognition_record.id)
                    
                except Exception as db_err:
                    print(f"保存识别记录失败: {str(db_err)}")
                    print(traceback.format_exc())
                    db.session.rollback()
                    continue
                    
            except Exception as e:
                print(f"模型预测错误: {str(e)}")
                print("错误详情:")
                print(traceback.format_exc())
                continue
        
        # --- MODIFICATION START: Use only current results and save to session --- 
        if not recognition_results:
            # Handle case where the current upload failed
            return jsonify({
                'error': '所有图片处理失败'
            }), 400
            
        # Combine previous results with results from the current request 
        # all_results = previous_results + current_request_results # REMOVED combining
        all_results = recognition_results # Use only current results
        print(f"本次请求结果数量: {len(all_results)}")
        
        # Save the combined list back to the session
        session['recognition_results'] = all_results
        # Ensure session is saved
        session.modified = True 
        # --- MODIFICATION END ---

        # 将结果编码为URL参数
        results_json = json.dumps(all_results) # Use combined results
        results_url = url_for('recognition_results', results=results_json)
        
        # 如果有多张图片但都是同一类型，返回一个重定向URL
        if len(recognition_results) > 0:
            categories = set([result.get('category') for result in recognition_results])
            if len(categories) == 1:
                category = next(iter(categories))
                if category == 'bathroom':
                    return jsonify({
                        'success': True,
                        'results': all_results,
                        'recognition_record_ids': recognition_record_ids,
                        'redirect_url': url_for('bathroom', 
                                              image_paths=','.join(saved_image_paths),
                                              recognition_ids=','.join(map(str, recognition_record_ids)))
                    })
                elif category == 'bedroom':
                    return jsonify({
                        'success': True,
                        'results': all_results,
                        'recognition_record_ids': recognition_record_ids,
                        'redirect_url': url_for('bedroom', 
                                              image_paths=','.join(saved_image_paths),
                                              recognition_ids=','.join(map(str, recognition_record_ids)))
                    })
                elif category == 'kitchen':
                    return jsonify({
                        'success': True,
                        'results': all_results,
                        'recognition_record_ids': recognition_record_ids,
                        'redirect_url': url_for('kitchen', 
                                              image_paths=','.join(saved_image_paths),
                                              recognition_ids=','.join(map(str, recognition_record_ids)))
                    })
        
        return jsonify({
            'success': True,
            'results': all_results, # Return combined results
            'recognition_record_ids': recognition_record_ids,
            'redirect_url': results_url
        })
            
    except Exception as e:
        print(f"发生未知错误: {str(e)}")
        print("错误详情:")
        print(traceback.format_exc())
        return jsonify({
            'error': f'处理失败: {str(e)}'
        }), 500

# 添加卫生间页面路由
@app.route('/bathroom')
def bathroom():
    """浴室介绍页面"""
    # 检查是否是直接访问还是重定向
    if request.headers.get('Accept', '').find('application/json') >= 0 or request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        # AJAX请求，返回JSON
        return jsonify({
            'success': True,
            'category': '卫生间',
            'message': '浴室信息加载成功',
            'image_path': request.args.get('image_path', '')
        })
    # 普通页面访问，返回模板
    return render_template('bathroom.html')

# 添加卧室页面路由
@app.route('/bedroom')
def bedroom():
    """卧室介绍页面"""
    # 检查是否是直接访问还是重定向
    if request.headers.get('Accept', '').find('application/json') >= 0 or request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        # AJAX请求，返回JSON
        return jsonify({
            'success': True,
            'category': '卧室',
            'message': '卧室信息加载成功',
            'image_path': request.args.get('image_path', '')
        })
    # 普通页面访问，返回模板
    return render_template('bedroom.html')

# 添加厨房页面路由
@app.route('/kitchen')
def kitchen():
    """厨房介绍页面"""
    # 检查是否是直接访问还是重定向
    if request.headers.get('Accept', '').find('application/json') >= 0 or request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        # AJAX请求，返回JSON
        return jsonify({
            'success': True,
            'category': '厨房',
            'message': '厨房信息加载成功',
            'image_path': request.args.get('image_path', '')
        })
    # 普通页面访问，返回模板
    return render_template('kitchen.html')

# 更新表单提交接口
@app.route('/api/submit', methods=['POST'])
def submit_form():
    data = request.get_json()
    if not data:
        return jsonify({'success': False, 'error': '无效的请求数据 (No JSON data received)'}), 400

    print(f"DEBUG: --- /api/submit START ---")
    print(f"DEBUG: Raw data received: {data}") # 已有此行，但重复强调其重要性

    # --- 1. 数据提取 ---
    user_name = data.get('name')
    user_phone = data.get('phone')
    address_info = data.get('address', {})
    
    selected_solution_ids = data.get('selectedSolutions', [])
    cart_products_data = data.get('cartProducts', [])
    service_type = data.get('serviceType')

    print(f"DEBUG: Extracted selected_solution_ids: {selected_solution_ids}")
    print(f"DEBUG: Extracted cart_products_data: {cart_products_data}")
    print(f"DEBUG: Extracted service_type: {service_type}")
    
    # 生成一个请求唯一标识符，用于防止重复提交
    request_id = f"{user_name}_{user_phone}_{datetime.utcnow().strftime('%Y%m%d%H%M%S')}"

    # --- 2. 数据处理与验证 ---
    address_province = address_info.get('province')
    address_city = address_info.get('city')
    address_district = address_info.get('district')
    address_detail = address_info.get('detail')

    if user_phone and not re.match(r"^1[3-9]\d{9}$", user_phone):
         return jsonify({'success': False, 'error': '无效的手机号码格式'}), 400

    # --- 修改：布局选择记录处理逻辑 ---
    layout_id_to_return = None
    layout_selection = None

    try:
        # 检查是否是空间设计服务（卫生间、厨房、卧室）
        if service_type and service_type in ['卫生间定制改造', '厨房定制改造', '卧室定制改造']:
            # 提取布局和尺寸信息
            layout_type = data.get('layout')
            style = data.get('style')
            length = data.get('length')
            width = data.get('width')
            height = data.get('height')
            area = data.get('area')
            
            # 确定房间类型
            recognition_type_value = None
            if service_type == '卫生间定制改造':
                recognition_type_value = 'bathroom'
            elif service_type == '厨房定制改造':
                recognition_type_value = 'kitchen'
            elif service_type == '卧室定制改造':
                recognition_type_value = 'bedroom'
            
            # 创建LayoutSelection记录，但不创建订单
            if layout_type and length is not None and width is not None:
                layout_selection = LayoutSelection(
                    recognition_type=recognition_type_value,
                    layout_type=layout_type,
                    layout_style=style,
                    room_length=length,
                    room_width=width,
                    room_height=height,
                    room_area=area,
                )
                
                if current_user.is_authenticated:
                    layout_selection.user_id = current_user.id
                
                db.session.add(layout_selection)
                db.session.flush()
                layout_id_to_return = layout_selection.id
                print(f"DEBUG: 创建了布局选择记录 ID={layout_id_to_return} (服务类型: '{service_type}')")
            else:
                print(f"警告: 服务类型 '{service_type}' 提交时缺少必要的布局或尺寸信息。")
                return jsonify({'success': False, 'error': '缺少必要的布局或尺寸信息'}), 400

            # 提交数据库更改
            db.session.commit()
            
            # 返回成功响应，但不包含订单信息
            response_data = {
                'success': True,
                'message': '布局选择已保存，可继续选择设计方案',
                'layout_id': layout_id_to_return
            }
            return jsonify(response_data)

        # --- 以下是处理普通商品订单的逻辑，保持不变 ---
        # 如果有方案或产品，则创建订单
        current_order_total_amount = 0.0
        order_items_for_db = []

        # 检查在过去30秒内是否有相同的订单提交（防止重复）
        if user_name and user_phone:
            thirty_seconds_ago = datetime.utcnow() - timedelta(seconds=30)
            recent_orders = Order.query.filter(
                Order.name == user_name,
                Order.phone == user_phone,
                Order.created_at >= thirty_seconds_ago
            ).count()
            
            if recent_orders > 0:
                print(f"DEBUG: 检测到可能的重复提交。用户 {user_name} 在过去30秒内已提交过订单。")
                return jsonify({
                    'success': True,
                    'message': '订单提交成功！（注：检测到可能重复提交，请勿重复点击）',
                    'is_duplicate': True
                })

        # a. 处理方案 (selectedSolutions)
        if selected_solution_ids:
            print(f"DEBUG: Processing selected_solution_ids...")
            for sol_id_str in selected_solution_ids:
                try:
                    solution_id = int(sol_id_str)
                    print(f"DEBUG: Looking up layout solution with ID: {solution_id}")
                    solution = LayoutSolution.query.get(solution_id)
                    
                    if solution and hasattr(solution, 'price') and hasattr(solution, 'title'):
                        item_price = float(solution.price)
                        item_name = solution.title
                        quantity = 1
                        subtotal = item_price * quantity
                        current_order_total_amount += subtotal

                        order_item = OrderItem(
                            item_type='solution',
                            item_id=solution.id,
                            item_name=item_name,
                            quantity=quantity,
                            price=item_price,
                            subtotal=subtotal
                        )
                        order_items_for_db.append(order_item)
                        print(f"DEBUG: Added layout solution item to order_items_for_db: {item_name}")
                    else:
                        print(f"DEBUG: LayoutSolution ID {solution_id} not found or missing required attributes (price, title). Solution object: {solution}")
                except ValueError:
                    print(f"DEBUG: Invalid solution ID format '{sol_id_str}', skipped.")
                    continue
        else:
            print(f"DEBUG: No selected_solution_ids to process.")
        
        # b. 处理购物车产品 (cartProducts)
        if cart_products_data:
            print(f"DEBUG: Processing cart_products_data directly from frontend...")
            for product_entry in cart_products_data:
                prod_id_str = product_entry.get('id')
                quantity = int(product_entry.get('quantity', 1))
                item_name = product_entry.get('name')
                item_price_str = product_entry.get('price')
                print(f"DEBUG: Processing product entry from cart: ID='{prod_id_str}', Name='{item_name}', Qty={quantity}, Price='{item_price_str}'")

                if not item_name or item_price_str is None or quantity <= 0:
                    print(f"DEBUG: Invalid product entry data from cart {product_entry}, missing name/price or invalid quantity. Skipped.")
                    continue
                
                try:
                    item_price = float(item_price_str)
                except (ValueError, TypeError):
                    print(f"DEBUG: Invalid price format '{item_price_str}' for item '{item_name}', skipped.")
                    continue
                
                item_id_for_db = 0
                if prod_id_str and isinstance(prod_id_str, str) and '-' in prod_id_str:
                    try:
                        item_id_for_db = int(prod_id_str.split('-')[0])
                    except ValueError:
                        print(f"DEBUG: Could not parse integer ID from '{prod_id_str}'. Using default 0.")
                        item_id_for_db = 0
                elif prod_id_str:
                    try:
                        item_id_for_db = int(prod_id_str)
                    except ValueError:
                         print(f"DEBUG: Could not parse integer ID from '{prod_id_str}'. Using default 0.")
                         item_id_for_db = 0
                
                print(f"DEBUG: Using item_id {item_id_for_db} for database entry.")
                
                subtotal = item_price * quantity
                current_order_total_amount += subtotal

                order_item = OrderItem(
                    item_type='product',
                    item_id=item_id_for_db,
                    item_name=item_name,
                    quantity=quantity,
                    price=item_price,
                    subtotal=subtotal
                )
                order_items_for_db.append(order_item)
                print(f"DEBUG: Added product item '{item_name}' to order_items_for_db from cart data.")
        else:
            print(f"DEBUG: No cart_products_data to process.")

        # 检查是否有订单项
        if not order_items_for_db:
            print(f"DEBUG: Early exit: order_items_for_db is empty")
            return jsonify({'success': False, 'error': '未能处理任何有效的订单项目。'}), 400

        # c. 创建Order实例
        new_order = Order(
            name=user_name,
            phone=user_phone,
            address_province=address_province,
            address_city=address_city,
            address_district=address_district,
            address_detail=address_detail,
            service_type=service_type,
            total_amount=round(current_order_total_amount, 2),
            status='pending',
            created_at=datetime.utcnow()
        )

        # 处理识别记录ID
        recognition_record_ids = data.get('recognition_record_ids')
        if recognition_record_ids:
            new_order.recognition_record_ids = recognition_record_ids
            print(f"DEBUG: 添加识别记录ID到订单: {recognition_record_ids}")

        # 增强订单与用户关联逻辑
        user_for_order = None
        
        # 1. 如果当前用户已登录，优先关联到当前用户
        if current_user.is_authenticated:
            user_for_order = current_user
            new_order.user_id = current_user.id
            print(f"DEBUG: 关联订单到已登录用户ID: {current_user.id}, 用户名: {current_user.username}")
        # 2. 如果未登录但提供了手机号，尝试通过手机号查找用户
        elif user_phone:
            user_by_phone = User.query.filter_by(phone=user_phone).first()
            if user_by_phone:
                user_for_order = user_by_phone
                new_order.user_id = user_by_phone.id
                print(f"DEBUG: 通过手机号关联订单到用户ID: {user_by_phone.id}, 用户名: {user_by_phone.username}")
        # 3. 如果手机号无匹配但提供了姓名，尝试通过姓名查找用户
        if not user_for_order and user_name:
            # 先尝试匹配真实姓名
            user_by_name = User.query.filter_by(real_name=user_name).first()
            # 如果没有匹配，尝试匹配用户名
            if not user_by_name:
                user_by_name = User.query.filter_by(username=user_name).first()
            
            if user_by_name:
                user_for_order = user_by_name
                new_order.user_id = user_by_name.id
                print(f"DEBUG: 通过姓名关联订单到用户ID: {user_by_name.id}, 用户名: {user_by_name.username}")
        
        db.session.add(new_order)
        print(f"DEBUG: Added new_order to session. Order UserID: {new_order.user_id}, Name: {new_order.name}")

        # 关联所有订单项到当前订单
        for item_idx, item in enumerate(order_items_for_db):
            item.order = new_order
            db.session.add(item)
            print(f"DEBUG: Item {item_idx+1}/{len(order_items_for_db)} ('{item.item_name}') added to session and linked to order.")
        
        print(f"DEBUG: BEFORE commit. Number of items in order_items_for_db: {len(order_items_for_db)}")
        db.session.commit()
        print(f"DEBUG: AFTER commit. Order ID: {new_order.id if hasattr(new_order, 'id') else 'N/A'}")
        
        response_data = {
            'success': True,
            'message': '订单提交成功！', 
            'order_id': new_order.id
        }
            
        return jsonify(response_data)

    except Exception as e:
        db.session.rollback()
        print(f"DEBUG: --- ERROR IN SUBMIT_FORM ---")
        print(f"DEBUG: Exception occurred: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({'success': False, 'error': f'服务器处理请求时发生内部错误: {str(e)}'}), 500

# 获取账户信息列表API
@app.route('/api/accounts', methods=['GET'])
def get_accounts():
    try:
        # 获取分页参数
        page = int(request.args.get('page', 1))
        per_page = int(request.args.get('per_page', 10))
        
        # 获取筛选参数
        status = request.args.get('status')
        keyword = request.args.get('keyword')
        
        # 构建查询
        query = Account.query
        
        # 应用筛选条件
        if status:
            query = query.filter(Account.status == status)
        
        if keyword:
            query = query.filter(
                (Account.name.like(f'%{keyword}%')) |
                (Account.phone.like(f'%{keyword}%')) |
                (Account.address_detail.like(f'%{keyword}%'))
            )
        
        # 执行查询
        pagination = query.order_by(Account.create_time.desc()).paginate(page=page, per_page=per_page)
        accounts = [account.to_dict() for account in pagination.items]
        
        return jsonify({
            'success': True,
            'total': pagination.total,
            'page': page,
            'per_page': per_page,
            'accounts': accounts
        })
    except Exception as e:
        print(f"获取账户列表错误: {str(e)}")
        return jsonify({
            'success': False,
            'error': f'获取账户列表失败: {str(e)}'
        }), 500

# 获取单个账户信息API
@app.route('/api/accounts/<int:account_id>', methods=['GET'])
def get_account(account_id):
    try:
        account = Account.query.get(account_id)
        if not account:
            return jsonify({
                'success': False,
                'error': '账户不存在'
            }), 404
        
        return jsonify({
            'success': True,
            'account': account.to_dict()
        })
    except Exception as e:
        print(f"获取账户信息错误: {str(e)}")
        return jsonify({
            'success': False,
            'error': f'获取账户信息失败: {str(e)}'
        }), 500

# 更新账户状态API
@app.route('/api/accounts/<int:account_id>/status', methods=['PUT'])
def update_account_status(account_id):
    try:
        data = request.get_json()
        new_status = data.get('status')
        
        if not new_status:
            return jsonify({
                'success': False,
                'error': '缺少状态参数'
            }), 400
        
        # 验证状态值
        valid_statuses = ['pending', 'processed', 'cancelled']
        if new_status not in valid_statuses:
            return jsonify({
                'success': False,
                'error': '无效的状态值'
            }), 400
        
        # 查询账户
        account = Account.query.get(account_id)
        if not account:
            return jsonify({
                'success': False,
                'error': '账户不存在'
            }), 404
        
        # 更新状态
        account.status = new_status
        account.update_time = datetime.now()
        
        # 如果有备注，也更新备注
        if 'remark' in data:
            account.remark = data['remark']
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': '账户状态更新成功',
            'account': account.to_dict()
        })
    except Exception as e:
        print(f"更新账户状态错误: {str(e)}")
        db.session.rollback()
        return jsonify({
            'success': False,
            'error': f'更新账户状态失败: {str(e)}'
        }), 500

# 发送验证码接口
@app.route('/api/send_verification_code', methods=['POST'])
def send_verification_code():
    try:
        data = request.get_json()
        phone = data.get('phone')
        
        if not phone:
            return jsonify({
                'error': '请提供手机号码'
            }), 400
            
        # 验证手机号格式
        if not phone.isdigit() or len(phone) != 11:
            return jsonify({
                'error': '无效的手机号码'
            }), 400
            
        # 检查是否频繁发送
        current_time = datetime.now()
        if phone in verification_codes:
            last_time = verification_codes[phone].get('send_time')
            if last_time and (current_time - last_time).total_seconds() < 60:
                return jsonify({
                    'error': '请求过于频繁，请稍后再试'
                }), 429
        
        # 生成6位随机验证码
        code = ''.join(random.choices('0123456789', k=6))
        expire_time = current_time + timedelta(minutes=5)  # 5分钟后过期
        
        # 存储验证码
        verification_codes[phone] = {
            'code': code,
            'expire_time': expire_time,
            'send_time': current_time
        }
        
        print(f"向手机号 {phone} 发送验证码: {code}")
        # 这里应该有真实的发送短信的逻辑，例如调用短信API
        # 这里仅做模拟
        
        return jsonify({
            'success': True,
            'message': '验证码发送成功'
        })
    except Exception as e:
        print(f"发送验证码错误: {str(e)}")
        return jsonify({
            'error': f'发送验证码失败: {str(e)}'
        }), 500

# 验证码校验接口
@app.route('/api/verify_code', methods=['POST'])
def verify_code():
    try:
        data = request.get_json()
        phone = data.get('phone')
        code = data.get('code')
        
        if not phone or not code:
            return jsonify({
                'error': '请提供手机号和验证码'
            }), 400
            
        # 检查验证码是否存在
        if phone not in verification_codes:
            return jsonify({
                'error': '验证码无效或已过期'
            }), 400
            
        stored_code_data = verification_codes[phone]
        stored_code = stored_code_data.get('code')
        expire_time = stored_code_data.get('expire_time')
        
        # 检查验证码是否过期
        if datetime.now() > expire_time:
            # 清除过期验证码
            del verification_codes[phone]
            return jsonify({
                'error': '验证码已过期'
            }), 400
            
        # 检查验证码是否匹配
        if code != stored_code:
            return jsonify({
                'error': '验证码错误'
            }), 400
            
        # 验证成功，清除验证码
        del verification_codes[phone]
        
        return jsonify({
            'success': True,
            'message': '验证码验证成功'
        })
    except Exception as e:
        print(f"验证码校验错误: {str(e)}")
        return jsonify({
            'error': f'验证码校验失败: {str(e)}'
        }), 500

# 用户注册接口
@app.route('/api/register', methods=['POST'])
def register():
    try:
        data = request.get_json()
        phone = data.get('phone')
        code = data.get('code')
        password = data.get('password')
        username = data.get('username', phone)  # 默认使用手机号作为用户名
        
        if not phone or not code or not password:
            return jsonify({
                'error': '请提供完整的注册信息'
            }), 400
            
        # 验证手机号格式
        if not phone.isdigit() or len(phone) != 11:
            return jsonify({
                'error': '无效的手机号码'
            }), 400
            
        # 验证密码格式
        if len(password) < 6:
            return jsonify({
                'error': '密码长度必须至少为6位'
            }), 400
            
        # 验证验证码
        # 检查验证码是否存在
        if phone not in verification_codes:
            return jsonify({
                'error': '验证码无效或已过期'
            }), 400
            
        stored_code_data = verification_codes[phone]
        stored_code = stored_code_data.get('code')
        expire_time = stored_code_data.get('expire_time')
        
        # 检查验证码是否过期
        if datetime.now() > expire_time:
            # 清除过期验证码
            del verification_codes[phone]
            return jsonify({
                'error': '验证码已过期'
            }), 400
            
        # 检查验证码是否匹配
        if code != stored_code:
            return jsonify({
                'error': '验证码错误'
            }), 400
            
        # 验证成功，清除验证码
        del verification_codes[phone]
        
        # 检查用户是否已存在
        exist_user = User.query.filter_by(phone=phone).first()
        if exist_user:
            return jsonify({
                'error': '该手机号已注册'
            }), 400
            
        # 创建新用户
        new_user = User(
            username=username,
            phone=phone,
            role='user',
            status=1
        )
        new_user.set_password(password)
        
        # 保存到数据库
        db.session.add(new_user)
        db.session.commit()
        
        print(f"用户注册成功: {phone}")
        
        return jsonify({
            'success': True,
            'message': '注册成功',
            'user_id': new_user.id
        })
    except Exception as e:
        print(f"用户注册错误: {str(e)}")
        db.session.rollback()  # 发生错误时回滚事务
        return jsonify({
            'error': f'注册失败: {str(e)}'
        }), 500

# 用户登录接口
@app.route('/api/login', methods=['POST'])
def api_login():
    try:
        data = request.get_json()
        username = data.get('username')  # 可以是用户名或手机号
        password = data.get('password')
        remember = data.get('remember', True)  # 默认记住登录状态
        
        if not username or not password:
            return jsonify({
                'error': '请提供用户名和密码'
            }), 400
        
        # 查询用户（支持用户名或手机号登录）
        user = User.query.filter((User.username == username) | (User.phone == username)).first()
        
        # 检查用户是否存在
        if not user:
            return jsonify({
                'error': '用户不存在或密码错误'
            }), 401
            
        # 验证密码
        if not user.check_password(password):
            return jsonify({
                'error': '用户不存在或密码错误'
            }), 401
        
        # 检查用户状态
        if user.status != 1:
            return jsonify({
                'error': '账号已被禁用，请联系管理员'
            }), 403
            
        # 更新最后登录时间
        user.last_login = datetime.now()
        db.session.commit()
        
        print(f"用户登录成功: {username}")
        
        # 设置会话为永久性
        session.permanent = True
        
        # 使用Flask-Login登录用户
        login_user(user, remember=remember)
        
        # 设置是否是管理员的属性
        user.is_admin = (user.role == 'admin')
        
        # 将登录信息存入会话
        session['logged_in'] = True
        session['user_id'] = user.id
        session['username'] = user.username
        session['role'] = user.role
        session['is_admin'] = (user.role == 'admin')  # 添加is_admin到会话
        
        return jsonify({
            'success': True,
            'message': '登录成功',
            'user': {
                'id': user.id,
                'username': user.username,
                'role': user.role
            }
        })
    except Exception as e:
        print(f"用户登录错误: {str(e)}")
        return jsonify({
            'error': f'登录失败: {str(e)}'
        }), 500

# 用户退出接口
@app.route('/api/logout', methods=['POST'])
def logout():
    try:
        # 使用Flask-Login登出用户
        logout_user()
        
        # 清除会话数据
        session.pop('logged_in', None)
        session.pop('user_id', None)
        session.pop('username', None)
        session.pop('role', None)
        
        return jsonify({
            'success': True,
            'message': '退出登录成功'
        })
    except Exception as e:
        print(f"退出登录错误: {str(e)}")
        return jsonify({
            'error': f'退出登录失败: {str(e)}'
        }), 500

# 添加一个测试路由
@app.route('/test', methods=['GET'])
def test():
    """测试API，检查服务器是否正常运行"""
    return jsonify({
        'status': 'success',
        'message': 'Flask 服务器运行正常！'
    })

# 添加3D测试页面路由
@app.route('/test-3d')
def test_3d():
    """3D效果图测试页面"""
    return render_template('test_3d.html')

# 初始化测试数据
def initialize_test_data():
    """初始化测试数据，确保系统中有基本的测试数据"""
    print("\n===== 开始初始化测试数据 =====")
    try:
        # 检查是否有订单数据
        orders_count = Order.query.count()
        print(f"当前系统中订单数量: {orders_count}")
        
        if orders_count == 0:
            print("系统中没有订单数据，开始创建测试订单...")
            
            # 检查是否有账户数据
            accounts_count = Account.query.count()
            print(f"当前系统中账户数量: {accounts_count}")
            
            if accounts_count == 0:
                # 创建测试账户
                print("系统中没有账户数据，开始创建测试账户...")
                test_account = Account(
                    name="测试用户",
                    phone="13812345678",
                    address_province="北京市",
                    address_city="北京市",
                    address_district="海淀区",
                    address_detail="中关村大街1号",
                    service_type="适老化改造评估",
                    service_need="需要对家中卫生间进行无障碍改造",
                    status="pending"
                )
                db.session.add(test_account)
                db.session.commit()
                account_id = test_account.id
                print(f"创建测试账户成功，ID: {account_id}")
            else:
                # 获取第一个账户
                account = Account.query.first()
                account_id = account.id
                print(f"使用已有账户创建测试订单，账户ID: {account_id}")
            
            # 创建多个测试订单，确保数据库中有足够的测试数据
            import random
            
            # 检查是否有用户
            admin_user = User.query.filter_by(username='admin').first()
            user_id = admin_user.id if admin_user else None
            
            for i in range(3):  # 创建3个测试订单
                # 随机选择状态
                status_options = ["pending", "completed", "cancelled"]
                status = status_options[random.randint(0, 2)]
                
                # 随机选择服务
                service_options = [
                    "适老化改造评估", 
                    "卫生间适老化改造", 
                    "厨房适老化改造",
                    "卧室适老化改造",
                    "全屋适老化改造"
                ]
                service_type = service_options[random.randint(0, len(service_options)-1)]
                
                # 随机金额 (1000-10000)
                amount = random.randint(1000, 10000)
                
                # 创建测试订单 - 使用正确的字段
                new_order = Order(
                    name="测试用户",
                    phone="13812345678",
                    user_id=user_id,  # 关联到管理员用户
                    address_province="北京市",
                    address_city="海淀区",
                    address_district="中关村",
                    address_detail="中关村大街1号",
                    service_type=service_type,
                    total_amount=amount,
                    status=status,
                    created_at=datetime.now() - timedelta(days=i)  # 不同创建时间
                )
                db.session.add(new_order)
                db.session.flush()  # 获取数据库分配的ID
                
                # 添加订单项目
                order_item = OrderItem(
                    order_id=new_order.id,
                    item_type='product',
                    item_id=1,
                    item_name=f"{service_type} 服务项目",
                    quantity=1,
                    price=amount,
                    subtotal=amount
                )
                db.session.add(order_item)
                
                # 添加订单进度
                progress = OrderProgress(
                    order_id=new_order.id,
                    content="创建订单"
                )
                db.session.add(progress)
                
                # 如果是已完成状态，增加进度记录
                if status == "completed":
                    progress2 = OrderProgress(
                        order_id=new_order.id,
                        content="订单已完成",
                        time=datetime.now() - timedelta(days=i, hours=random.randint(1, 12))
                    )
                    db.session.add(progress2)
                
                # 如果是已取消状态，增加取消记录
                if status == "cancelled":
                    progress2 = OrderProgress(
                        order_id=new_order.id,
                        content="订单已取消",
                        time=datetime.now() - timedelta(days=i, hours=random.randint(1, 12))
                    )
                    db.session.add(progress2)
                
                print(f"准备创建测试订单 {i+1}，状态: {status}")
            
            # 提交所有更改
            db.session.commit()
            
            # 验证创建结果
            new_orders_count = Order.query.count()
            order_items_count = OrderItem.query.count()
            print(f"成功创建测试订单，当前系统共有 {new_orders_count} 条订单数据，{order_items_count} 个订单项目")
            
            # 输出所有订单ID用于调试
            all_orders = Order.query.all()
            for order in all_orders:
                print(f"订单ID: {order.id}, 用户: {order.name}, 状态: {order.status}, 金额: {order.total_amount}")
                # 输出订单项目
                for item in order.items:
                    print(f"  - 订单项目: {item.item_name}, 数量: {item.quantity}, 价格: {item.price}")
        else:
            print(f"系统中已有 {orders_count} 条订单数据，无需创建测试订单")
            # 输出现有订单信息用于调试
            all_orders = Order.query.all()
            for order in all_orders:
                print(f"订单ID: {order.id}, 用户: {order.name}, 状态: {order.status}")
        
        print("===== 测试数据初始化完成 =====\n")
    except Exception as e:
        print(f"创建测试数据时出错: {str(e)}")
        print(traceback.format_exc())
        db.session.rollback()

# 订单管理页面
@app.route('/admin/orders')
def admin_orders():
    """订单管理页面"""
    return render_template('admin/orders.html')

# 订单API - 获取订单列表
@app.route('/api/orders', methods=['GET'])
def get_orders():
    """获取订单列表数据"""
    print("======= API调用: /api/orders =======")
    print("请求参数:", request.args)
    try:
        # 从数据库获取订单数据
        # 支持分页
        page = int(request.args.get('page', 1))
        per_page = int(request.args.get('pageSize', 10))
        
        print(f"查询参数: page={page}, per_page={per_page}")
        
        # 构建查询 - 添加与User表的连接以获取用户信息
        try:
            query = Order.query.outerjoin(User, Order.user_id == User.id).options(joinedload(Order.items))
            total = query.count()
            print(f"查询前订单总数: {total}")
        except Exception as query_err:
            print(f"构建查询出错: {str(query_err)}")
            print(traceback.format_exc())
            # 尝试简单查询
            query = Order.query
            total = query.count()
            print(f"使用简单查询，订单总数: {total}")
        
        # 如果总数为0，直接返回空结果
        if total == 0:
            print("查询结果为空，返回空列表")
            return jsonify({
                'success': True,
                'total': 0,
                'orders': []
            })
        
        # 支持筛选功能
        status = request.args.get('status')
        if status and status != 'all':
            query = query.filter(Order.status == status)
            print(f"按状态筛选: {status}")
            
        # 支持搜索功能 - 同时搜索用户名和订单相关字段
        keyword = request.args.get('keyword')
        if keyword:
            try:
                query = query.filter(
                    (Order.id.like(f'%{keyword}%')) |
                    (Order.name.like(f'%{keyword}%')) |
                    (User.username.like(f'%{keyword}%')) |  # 添加对用户名的搜索
                    (Order.service_type.like(f'%{keyword}%')) |
                    (Order.phone.like(f'%{keyword}%'))
                )
                print(f"按关键字筛选: {keyword}")
            except Exception as keyword_err:
                print(f"关键字筛选出错: {str(keyword_err)}")
                # 回退到简单搜索
                query = query.filter(Order.name.like(f'%{keyword}%'))
        
        # 关联账户数据
        account_id = request.args.get('account_id')
        if account_id:
            try:
                account_id_int = int(account_id)
                query = query.filter(Order.account_id == account_id_int)
                print(f"按账户ID筛选: {account_id_int}")
            except ValueError:
                print(f"账户ID转换失败: {account_id} 不是有效的整数")
            except Exception as account_err:
                print(f"账户筛选出错: {str(account_err)}")
        
        # 执行最终查询
        try:
            # 执行分页查询
            if hasattr(query, 'paginate'):
                try:
                    # 尝试使用标准分页
                    pagination = query.order_by(Order.created_at.desc()).paginate(page=page, per_page=per_page)
                    items = pagination.items
                    total = pagination.total
                except Exception as e:
                    print(f"标准分页查询出错: {str(e)}")
                    # 回退到手动分页
                    all_items = query.order_by(Order.created_at.desc()).all()
                    total = len(all_items)
                    start = (page - 1) * per_page
                    end = start + per_page
                    items = all_items[start:end] if start < total else []
            else:
                # 手动分页
                all_items = query.order_by(Order.created_at.desc()).all()
                total = len(all_items)
                start = (page - 1) * per_page
                end = start + per_page
                items = all_items[start:end] if start < total else []
            
            print(f"最终查询结果: 总数={total}, 当前页项目数={len(items)}")
        except Exception as e:
            print(f"执行最终查询出错: {str(e)}")
            print(traceback.format_exc())
            # 直接获取所有数据
            items = Order.query.all()
            total = len(items)
            print(f"改为获取所有数据: 总数={total}")
        
        # 处理订单数据，添加关联信息
        orders = []
        for order in items:
            try:
                order_dict = order.to_dict()
                
                # 确保用户信息正确设置
                if order.user_id:
                    try:
                        # 查询用户详细信息
                        user = User.query.get(order.user_id)
                        if user:
                            # 添加用户完整信息
                            order_dict['user'] = {
                                'id': user.id,
                                'username': user.username,
                                'role': user.role,
                                'avatar': user.avatar
                            }
                    except Exception as user_err:
                        print(f"获取用户信息出错: {str(user_err)}")
                
                # 如果有关联账户ID，获取账户信息
                if hasattr(order, 'account_id') and order.account_id:
                    try:
                        account = Account.query.get(order.account_id)
                        if account:
                            order_dict['account'] = {
                                'id': account.id,
                                'name': account.name,
                                'phone': account.phone,
                                'address': {
                                    'province': account.address_province or '',
                                    'city': account.address_city or '',
                                    'district': account.address_district or '',
                                    'detail': account.address_detail or ''
                                },
                                'service_type': account.service_type or '',
                                'service_need': account.service_need or '',
                                'elderly_info': account.elderly_info or '',
                                'status': account.status or 'pending',
                                'create_time': account.create_time.strftime('%Y-%m-%d %H:%M:%S') if account.create_time else ''
                            }
                    except Exception as account_err:
                        print(f"获取账户信息出错: {str(account_err)}")
                
                # 如果有关联布局选择ID，获取布局选择信息
                if order.layout_selection_id:
                    layout_selection = LayoutSelection.query.get(order.layout_selection_id)
                    if layout_selection:
                        order_dict['layout_selection'] = layout_selection.to_dict()
                
                orders.append(order_dict)
            except Exception as e:
                print(f"处理订单数据出错: {str(e)}")
                print(traceback.format_exc())
                # 尝试添加最小的订单信息
                try:
                    minimal_order = {
                        'id': getattr(order, 'id', 'unknown'),
                        'name': getattr(order, 'name', 'unknown'),
                        'status': getattr(order, 'status', 'unknown')
                    }
                    orders.append(minimal_order)
                except:
                    continue
        
        print(f"成功获取订单列表，共 {len(orders)} 条数据")
        response_data = {
            'success': True,
            'total': total,
            'orders': orders
        }
        return jsonify(response_data)
        
    except Exception as e:
        print(f"获取订单列表出错: {str(e)}")
        print(traceback.format_exc())
        return jsonify({
            'success': False,
            'message': f'获取订单列表失败: {str(e)}'
        }), 500

# 订单API - 更新订单状态
@app.route('/api/orders/update-status', methods=['POST'])
def update_order_status():
    """更新订单状态"""
    try:
        data = request.get_json()
        order_id = data.get('order_id')
        new_status = data.get('status')
        
        if not order_id or not new_status:
            return jsonify({
                'error': '请提供订单ID和新状态'
            }), 400
            
        # 验证状态值是否有效
        valid_statuses = ['pending', 'processing', 'completed', 'cancelled']
        if new_status not in valid_statuses:
            return jsonify({
                'error': '无效的状态值'
            }), 400
            
        # 查询订单是否存在
        order = Order.query.get(order_id)
        if not order:
            return jsonify({
                'error': '订单不存在'
            }), 404
            
        # 更新订单状态
        order.status = new_status
        order.update_time = datetime.now()
        
        # 状态映射
        status_map = {
            "pending": "待处理",
            "processing": "处理中",
            "completed": "已完成", 
            "cancelled": "已取消"
        }
        
        # 添加订单进度记录
        progress = OrderProgress(
            order_id=order_id,
            content=f'订单状态更新为: {status_map[new_status]}'
        )
        
        # 提交到数据库
        db.session.add(progress)
        db.session.commit()
        
        print(f"订单 {order_id} 状态已更新为 {new_status}")
        
        # 返回更新进度信息
        progress_item = progress.to_dict()
        
        return jsonify({
            'success': True,
            'message': '订单状态更新成功',
            'order_id': order_id,
            'new_status': new_status,
            'progress_item': progress_item
        })
    except Exception as e:
        print(f"更新订单状态错误: {str(e)}")
        db.session.rollback()  # 发生错误时回滚事务
        return jsonify({
            'error': f'更新订单状态失败: {str(e)}'
        }), 500

# 订单API - 从账户创建订单
@app.route('/api/accounts/<int:account_id>/create-order', methods=['POST'])
def create_order_from_account(account_id):
    """从账户创建新订单"""
    try:
        # 查询账户是否存在
        account = Account.query.get(account_id)
        if not account:
            return jsonify({
                'success': False,
                'error': '账户不存在'
            }), 404
        
        data = request.get_json()
        
        # 验证必填字段
        required_fields = ['service', 'amount']
        for field in required_fields:
            if field not in data:
                return jsonify({
                    'success': False,
                    'error': f'缺少必填字段: {field}'
                }), 400
        
        # 设置用户关联信息
        user_id = None
        admin_user = None
        
        # 1. 如果请求中提供了user_id，优先使用
        if 'user_id' in data and data['user_id']:
            user_id = data['user_id']
            admin_user = User.query.get(user_id)
        # 2. 如果当前用户已登录且是管理员，则关联到当前管理员
        elif current_user.is_authenticated and current_user.role == 'admin':
            user_id = current_user.id
            admin_user = current_user
        # 3. 检查该账户电话是否匹配某个用户
        elif account.phone:
            matching_user = User.query.filter_by(phone=account.phone).first()
            if matching_user:
                user_id = matching_user.id
                admin_user = matching_user
        # 4. 检查该账户姓名是否匹配某个用户
        elif account.name:
            # 先尝试匹配真实姓名
            matching_user = User.query.filter_by(real_name=account.name).first()
            # 如果没有匹配，尝试匹配用户名
            if not matching_user:
                matching_user = User.query.filter_by(username=account.name).first()
            if matching_user:
                user_id = matching_user.id
                admin_user = matching_user
        
        # 记录日志
        if admin_user:
            app.logger.info(f"从账户 {account_id} 创建订单，关联到用户 {admin_user.username} (ID: {user_id})")
        else:
            app.logger.info(f"从账户 {account_id} 创建订单，无关联用户")
            
        # 生成订单ID
        order_id = f"ORD{datetime.now().strftime('%Y%m%d%H%M%S')}{random.randint(100, 999)}"
        
        # 创建订单对象
        new_order = Order(
            id=order_id,
            user_id=user_id,  # 使用上面确定的user_id
            name=account.name,  # 使用账户姓名作为订单姓名
            phone=account.phone,  # 使用账户电话作为联系电话
            address_province=account.address_province,
            address_city=account.address_city,
            address_district=account.address_district,
            address_detail=account.address_detail,
            service_type=data['service'],
            total_amount=data['amount'],
            status='pending',
            account_id=account_id,  # 关联账户ID
            created_at=datetime.now(),
            # 添加房间相关信息
            room_type=account.room_type,
            room_layout=account.buju,  # 账户的buju字段存储了布局信息
            original_images=account.room_photos,  # 账户中存储的房间照片
        )
        
        # 添加订单进度记录
        progress = OrderProgress(
            order_id=order_id,
            content='从账户创建订单'
        )
        
        # 保存到数据库
        db.session.add(new_order)
        db.session.add(progress)
        db.session.commit()
        
        print(f"从账户 {account_id} 创建了新订单: {order_id}")
        
        # 构造用户信息，使前端显示更加完整
        order_dict = new_order.to_dict()
        if user_id and admin_user:
            order_dict['user'] = {
                'id': admin_user.id,
                'username': admin_user.username,
                'role': admin_user.role
            }
        
        return jsonify({
            'success': True,
            'message': '订单创建成功',
            'order_id': order_id,
            'order': order_dict
        })
    except Exception as e:
        print(f"创建订单错误: {str(e)}")
        db.session.rollback()  # 发生错误时回滚事务
        return jsonify({
            'success': False,
            'error': f'创建订单失败: {str(e)}'
        }), 500

# 订单API - 获取订单详情
@app.route('/api/orders/<order_id>', methods=['GET'])
def get_order_detail(order_id):
    """获取订单详情"""
    try:
        # 查询订单，同时加载items
        order = Order.query.options(joinedload(Order.items)).get(order_id)
        if not order:
            return jsonify({
                'success': False,
                'error': '订单不存在'
            }), 404
            
        # 查询订单进度
        progress_list = OrderProgress.query.filter_by(order_id=order_id).order_by(OrderProgress.time.asc()).all()
        
        # 格式化结果
        order_data = order.to_dict()
        
        # 如果有关联布局选择ID，获取布局选择信息
        if order.layout_selection_id:
            layout_selection = LayoutSelection.query.get(order.layout_selection_id)
            if layout_selection:
                order_data['layout_selection'] = layout_selection.to_dict()
        
        # 处理多个布局选择ID（如果有）
        if hasattr(order, 'layout_selection_ids') and order.layout_selection_ids:
            try:
                # 解析存储的布局选择ID字符串为ID列表
                layout_ids = [int(id.strip()) for id in order.layout_selection_ids.split(',') if id.strip()]
                if layout_ids:
                    # 直接查询布局选择记录
                    layout_selections = LayoutSelection.query.filter(LayoutSelection.id.in_(layout_ids)).all()
                    if layout_selections:
                        # 将布局选择记录添加到订单数据中
                        order_data['layout_selections'] = [layout.to_dict() for layout in layout_selections]
                        print(f"订单 {order_id} 成功加载 {len(layout_selections)} 条关联的布局选择记录")
            except Exception as layout_err:
                print(f"加载订单关联的布局选择记录出错: {str(layout_err)}")
                print(f"错误详情: {layout_err.__class__.__name__}: {str(layout_err)}")
                import traceback
                traceback.print_exc()
        
        # 如果有关联账户ID，获取账户信息
        if order.account_id:
            account = Account.query.get(order.account_id)
            if account:
                order_data['account'] = {
                    'id': account.id,
                    'name': account.name,
                    'phone': account.phone,
                    'address': {
                        'province': account.address_province or '',
                        'city': account.address_city or '',
                        'district': account.address_district or '',
                        'detail': account.address_detail or ''
                    },
                    'service_type': account.service_type or '',
                    'service_need': account.service_need or '',
                    'elderly_info': account.elderly_info or '',
                    'status': account.status or 'pending',
                    'create_time': account.create_time.strftime('%Y-%m-%d %H:%M:%S') if account.create_time else ''
                }
        
        # 如果有关联用户ID，确保包含用户信息
        if order.user_id:
            user = User.query.get(order.user_id)
            if user:
                order_data['user'] = {
                    'id': user.id,
                    'username': user.username,
                    'phone': user.phone,
                    'role': user.role,
                    'email': user.email
                }
        
        # 处理识别记录ID的关联
        if hasattr(order, 'recognition_record_ids') and order.recognition_record_ids:
            try:
                # 解析存储的识别记录ID字符串为ID列表
                record_ids = [int(id.strip()) for id in order.recognition_record_ids.split(',') if id.strip()]
                if record_ids:
                    # 直接查询识别记录
                    records = RecognitionRecord.query.filter(RecognitionRecord.id.in_(record_ids)).all()
                    if records:
                        # 将识别记录添加到订单数据中
                        order_data['recognition_records'] = [record.to_dict() for record in records]
                        print(f"订单 {order_id} 成功加载 {len(records)} 条关联的识别记录")
                        
                        # Initialize a new list for recognition image paths
                        order_data['recognition_image_paths'] = []
                        for record_obj in records: # Iterate over actual RecognitionRecord objects
                            if record_obj.image_path and record_obj.image_path.strip():
                                order_data['recognition_image_paths'].append(record_obj.image_path)
                        
                        # The existing logic that merged recognition images into 'original_images' is now removed 
                        # as 'recognition_image_paths' provides these explicitly.
                        # 'original_images' will now only contain images from other sources (e.g., layout.original_image_path via order.original_images).

            except Exception as record_err:
                print(f"加载订单关联的识别记录出错: {str(record_err)}")
                print(f"错误详情: {record_err.__class__.__name__}: {str(record_err)}")
                import traceback
                traceback.print_exc()
        
        progress_data = [p.to_dict() for p in progress_list]
        
        return jsonify({
            'success': True,
            'order': order_data,
            'progress': progress_data
        })
    except Exception as e:
        print(f"获取订单详情错误: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({
            'success': False,
            'error': f'获取订单详情失败: {str(e)}'
        }), 500

# 账户管理页面
@app.route('/admin/accounts')
def admin_accounts():
    """账户管理页面"""
    return render_template('admin/accounts.html')

# 模型信息API - 提供模型详细信息
@app.route('/admin/api/model-info', methods=['GET'])
def get_model_info():
    """返回模型详细信息的API
    在实际应用中，应该从数据库或模型管理系统中获取这些信息
    """
    # 获取模型id参数，如果没有提供则默认为当前使用的模型
    model_id = request.args.get('model_id', 'current')
    
    # 这里应该从数据库或配置文件中获取模型信息
    # 以下是模拟数据
    current_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    
    model_info = {
        'name': 'ResNet50',
        'version': 'v2.5.0',
        'size': '98.7 MB',
        'status': 'online',
        'accuracy': '96.8%',
        'avg_recognition_time': '0.82s',
        'online_time': current_time,  # 使用当前时间作为上线时间
        'features': [
            '改进的卫生间识别精度',
            '优化的边缘场景处理',
            '减少厨房误识别率',
            '提高整体识别速度'
        ],
        'performance_metrics': {
            'precision': '0.968',
            'recall': '0.952',
            'f1_score': '0.960'
        }
    }
    
    return jsonify({
        'success': True,
        'model_info': model_info
    })

# 用户管理页面
@app.route('/admin/users')
def admin_users():
    """用户管理页面"""
    return render_template('admin/users.html')

# 用户API - 获取用户列表
@app.route('/api/users', methods=['GET'])
def get_users():
    """获取用户列表数据"""
    try:
        # 获取分页参数
        page = int(request.args.get('page', 1))
        per_page = int(request.args.get('per_page', 10))
        
        # 获取筛选参数
        role = request.args.get('role')
        status = request.args.get('status')
        keyword = request.args.get('keyword')
        
        # 构建查询
        query = User.query
        
        # 应用筛选条件
        if role:
            query = query.filter(User.role == role)
            
        if status:
            query = query.filter(User.status == int(status))
        
        if keyword:
            query = query.filter(
                (User.username.like(f'%{keyword}%')) |
                (User.phone.like(f'%{keyword}%')) |
                (User.email.like(f'%{keyword}%')) |
                (User.real_name.like(f'%{keyword}%'))
            )
        
        # 执行查询
        pagination = query.order_by(User.create_time.desc()).paginate(page=page, per_page=per_page)
        users = [user.to_dict() for user in pagination.items]
        
        return jsonify({
            'success': True,
            'total': pagination.total,
            'page': page,
            'per_page': per_page,
            'users': users
        })
    except Exception as e:
        print(f"获取用户列表错误: {str(e)}")
        return jsonify({
            'success': False,
            'error': f'获取用户列表失败: {str(e)}'
        }), 500

# 用户API - 获取单个用户详情
@app.route('/api/users/<int:user_id>', methods=['GET'])
def get_user_detail(user_id):
    """获取单个用户详情"""
    try:
        user = User.query.get(user_id)
        if not user:
            return jsonify({
                'success': False,
                'error': '用户不存在'
            }), 404
            
        return jsonify({
            'success': True,
            'user': user.to_dict()
        })
    except Exception as e:
        print(f"获取用户详情错误: {str(e)}")
        return jsonify({
            'success': False,
            'error': f'获取用户详情失败: {str(e)}'
        }), 500

# 用户API - 创建用户
@app.route('/api/users', methods=['POST'])
def create_user():
    """创建新用户"""
    try:
        data = request.get_json()
        
        # 验证必填字段
        required_fields = ['username', 'password', 'phone', 'role']
        for field in required_fields:
            if not data.get(field):
                return jsonify({
                    'success': False,
                    'error': f'缺少必填字段: {field}'
                }), 400
                
        # 检查用户名和手机号是否已存在
        if User.query.filter_by(username=data['username']).first():
            return jsonify({
                'success': False,
                'error': '用户名已存在'
            }), 400
            
        if User.query.filter_by(phone=data['phone']).first():
            return jsonify({
                'success': False,
                'error': '手机号已注册'
            }), 400
            
        # 创建新用户
        new_user = User(
            username=data['username'],
            phone=data['phone'],
            role=data['role'],
            email=data.get('email'),
            real_name=data.get('real_name'),
            status=int(data.get('status', 1))
        )
        new_user.set_password(data['password'])
        
        # 保存到数据库
        db.session.add(new_user)
        db.session.commit()
        
        print(f"新用户创建成功: {new_user.id}")
        
        return jsonify({
            'success': True,
            'message': '用户创建成功',
            'user_id': new_user.id,
            'user': new_user.to_dict()
        })
    except Exception as e:
        print(f"创建用户错误: {str(e)}")
        db.session.rollback()  # 发生错误时回滚事务
        return jsonify({
            'success': False,
            'error': f'创建用户失败: {str(e)}'
        }), 500
@app.route('/combined-solutions')
def combined_solutions_view():
    """
    Renders the page that displays combined solutions using data from localStorage.
    """
    # 清除旧的 localStorage 数据可能在这里做更合适，但这取决于具体需求
    # session.pop('combinedResults', None) # 如果使用 session
    return render_template('combined_solutions.html')

# 用户API - 更新用户信息
@app.route('/api/users/<int:user_id>', methods=['PUT'])
def update_user(user_id):
    """更新用户信息"""
    try:
        data = request.get_json()
        
        # 查询用户是否存在
        user = User.query.get(user_id)
        if not user:
            return jsonify({
                'success': False,
                'error': '用户不存在'
            }), 404
            
        # 检查用户名是否已被其他用户使用
        if 'username' in data and data['username'] != user.username:
            if User.query.filter_by(username=data['username']).first():
                return jsonify({
                    'success': False,
                    'error': '用户名已存在'
                }), 400
                
        # 检查手机号是否已被其他用户使用
        if 'phone' in data and data['phone'] != user.phone:
            if User.query.filter_by(phone=data['phone']).first():
                return jsonify({
                    'success': False,
                    'error': '手机号已注册'
                }), 400
                
        # 更新用户信息
        if 'username' in data:
            user.username = data['username']
        if 'phone' in data:
            user.phone = data['phone']
        if 'email' in data:
            user.email = data['email']
        if 'real_name' in data:
            user.real_name = data['real_name']
        if 'role' in data:
            user.role = data['role']
        if 'status' in data:
            user.status = int(data['status'])
        if 'password' in data and data['password'].strip():
            user.set_password(data['password'])
            
        # 提交更新
        db.session.commit()
        
        print(f"用户信息已更新: {user_id}")
        
        return jsonify({
            'success': True,
            'message': '用户信息更新成功',
            'user': user.to_dict()
        })
    except Exception as e:
        print(f"更新用户信息错误: {str(e)}")
        db.session.rollback()  # 发生错误时回滚事务
        return jsonify({
            'success': False,
            'error': f'更新用户信息失败: {str(e)}'
        }), 500

# 用户API - 删除用户
@app.route('/api/users/<int:user_id>', methods=['DELETE'])
def delete_user(user_id):
    """删除用户"""
    try:
        # 检查用户是否存在
        user = User.query.get(user_id)
        if not user:
            return jsonify({
                'success': False,
                'error': '用户不存在'
            }), 404
            
        # 检查是否为管理员账户，禁止删除
        if user.role == 'admin' and user.username == app.config['ADMIN_USERNAME']:
            return jsonify({
                'success': False,
                'error': '无法删除系统管理员账户'
            }), 403
            
        # 删除用户
        db.session.delete(user)
        db.session.commit()
        
        print(f"用户已删除: {user_id}")
        
        return jsonify({
            'success': True,
            'message': '用户删除成功'
        })
    except Exception as e:
        print(f"删除用户错误: {str(e)}")
        db.session.rollback()  # 发生错误时回滚事务
        return jsonify({
            'success': False,
            'error': f'删除用户失败: {str(e)}'
        }), 500

# 用户API - 更新用户状态
@app.route('/api/users/<int:user_id>/status', methods=['PUT'])
def update_user_status(user_id):
    """更新用户状态"""
    try:
        data = request.get_json()
        new_status = data.get('status')
        
        if new_status is None:
            return jsonify({
                'success': False,
                'error': '缺少状态参数'
            }), 400
            
        # 验证状态值是否有效
        if new_status not in [0, 1]:
            return jsonify({
                'success': False,
                'error': '无效的状态值'
            }), 400
            
        # 查询用户是否存在
        user = User.query.get(user_id)
        if not user:
            return jsonify({
                'success': False,
                'error': '用户不存在'
            }), 404
            
        # 检查是否为管理员账户，禁止禁用
        if user.role == 'admin' and user.username == app.config['ADMIN_USERNAME'] and new_status == 0:
            return jsonify({
                'success': False,
                'error': '无法禁用系统管理员账户'
            }), 403
            
        # 更新用户状态
        user.status = new_status
        db.session.commit()
        
        print(f"用户 {user_id} 状态已更新为 {new_status}")
        
        return jsonify({
            'success': True,
            'message': '用户状态更新成功',
            'user_id': user_id,
            'new_status': new_status
        })
    except Exception as e:
        print(f"更新用户状态错误: {str(e)}")
        db.session.rollback()
        return jsonify({
            'success': False,
            'error': f'更新用户状态失败: {str(e)}'
        }), 500

# 用户API - 批量删除用户
@app.route('/api/users/batch-delete', methods=['POST'])
def batch_delete_users():
    """批量删除用户"""
    try:
        data = request.get_json()
        user_ids = data.get('user_ids', [])
        
        if not user_ids:
            return jsonify({
                'success': False,
                'error': '未提供用户ID列表'
            }), 400
            
        # 查询要删除的用户
        users = User.query.filter(User.id.in_(user_ids)).all()
        
        # 检查是否包含管理员账户
        admin_username = app.config['ADMIN_USERNAME']
        admin_users = [user for user in users if user.role == 'admin' and user.username == admin_username]
        if admin_users:
            return jsonify({
                'success': False,
                'error': '无法删除系统管理员账户'
            }), 403
            
        # 删除用户
        for user in users:
            db.session.delete(user)
        
        db.session.commit()
        
        print(f"批量删除用户成功: {user_ids}")
        
        return jsonify({
            'success': True,
            'message': f'成功删除 {len(users)} 个用户',
            'deleted_count': len(users)
        })
    except Exception as e:
        print(f"批量删除用户错误: {str(e)}")
        db.session.rollback()
        return jsonify({
            'success': False,
            'error': f'批量删除用户失败: {str(e)}'
        }), 500

# Layout Selection APIs
@app.route('/api/layout-selections', methods=['POST'])
def save_layout_selection():
    """保存用户识别后的布局选择(修改后直接保存到accounts表)"""
    try:
        print("\n===== 开始处理布局选择保存请求 =====")
        
        # 验证请求体是否为JSON
        if not request.is_json:
            print("错误: 请求不是JSON格式")
            return jsonify({
                'success': False,
                'message': '请求必须是JSON格式'
            }), 400
            
        data = request.json
        print(f"收到布局选择数据: {data}")
        
        # 验证必填字段
        required_fields = ['recognition_type', 'layout_type']
        missing_fields = [field for field in required_fields if field not in data or not data.get(field)]
        
        if missing_fields:
            print(f"错误: 缺少必填字段: {missing_fields}")
            return jsonify({
                'success': False,
                'message': f'缺少必填字段: {", ".join(missing_fields)}'
            }), 400
            
        # 获取用户ID（如果已登录）
        user_id = None
        if hasattr(current_user, 'is_authenticated') and current_user.is_authenticated:
            user_id = current_user.id
            print(f"当前登录用户ID: {user_id}")
        else:
            print("当前用户未登录")
            
        # 处理数值类型字段，确保它们是正确的类型
        for field in ['room_length', 'room_width', 'room_height', 'room_area', 'budget', 'recognition_confidence']:
            if field in data and data[field] is not None:
                try:
                    if isinstance(data[field], str) and data[field].strip():
                        data[field] = float(data[field])
                    elif not isinstance(data[field], (int, float)):
                        print(f"警告: 字段 {field} 的值 '{data[field]}' 不是数值类型")
                        data[field] = None
                except (ValueError, TypeError) as e:
                    print(f"警告: 字段 {field} 的值 '{data[field]}' 无法转换为数值类型: {str(e)}")
                    data[field] = None
        
        # 如果数据中包含多个图片路径，确保正确处理
        original_image_paths = data.get('original_image_paths', [])
        original_image_path = data.get('original_image_path')
        
        # 如果有多个图片路径，将它们以逗号分隔拼接
        if original_image_paths and isinstance(original_image_paths, list):
            final_image_path = ','.join(original_image_paths)
        elif original_image_path:
            final_image_path = original_image_path
        else:
            final_image_path = None
        
        # 创建新的账户记录
        try:
            # 创建布局选择记录，不创建账户记录
            new_layout = LayoutSelection(
                recognition_type=data.get('recognition_type'),
                recognition_confidence=data.get('recognition_confidence'),
                original_image_path=final_image_path,
                layout_type=data.get('layout_type'),
                layout_style=data.get('layout_style'),
                layout_color=data.get('layout_color'),
                room_length=data.get('room_length'),
                room_width=data.get('room_width'),
                room_height=data.get('room_height'),
                room_area=data.get('room_area'),
                special_requirements=data.get('special_requirements'),
                budget=data.get('budget'),
                user_id=user_id  # 设置用户ID（如果已登录）
            )
            
            db.session.add(new_layout)
            db.session.flush()  # 获取new_layout.id
            
            print(f"创建新的布局选择记录ID: {new_layout.id}")
            
        except Exception as e:
            print(f"创建布局选择记录时出错: {str(e)}")
            print(traceback.format_exc())
            return jsonify({
                'success': False,
                'message': f'创建布局选择记录失败: {str(e)}'
            }), 500
            
        # 如果有识别记录ID，更新识别记录的关联信息
        recognition_record_id = data.get('recognition_record_id')
        if recognition_record_id:
            try:
                recognition_record = RecognitionRecord.query.get(recognition_record_id)
                if recognition_record:
                    recognition_record.layout_selection_id = new_layout.id
                    recognition_record.has_layout_selection = True
                    print(f"识别记录 {recognition_record_id} 已关联到布局选择 {new_layout.id}")
                else:
                    print(f"未找到ID为 {recognition_record_id} 的识别记录")
            except Exception as e:
                print(f"更新识别记录关联信息失败: {str(e)}")
                print(traceback.format_exc())
                
        # 提交所有变更
        try:
            db.session.commit()
            print(f"所有变更已提交到数据库")
        except Exception as e:
            db.session.rollback()
            print(f"提交数据库变更时出错: {str(e)}")
            print(traceback.format_exc())
            return jsonify({
                'success': False,
                'message': f'保存数据失败: {str(e)}'
            }), 500
            
        # 返回新创建的记录ID和其他信息
        response_data = {
            'success': True,
            'layout_id': new_layout.id,  # 添加布局ID
            'redirect_url': url_for('layout_solutions_view', layout_id=new_layout.id, new_submission='true'),  # 添加重定向URL
            'message': '布局选择信息已保存'
        }
        
        # 添加关联的识别记录ID（如果有）
        if recognition_record_id:
            response_data['recognition_record_id'] = recognition_record_id
            
        print(f"返回响应: {response_data}")
        return jsonify(response_data), 201
        
    except Exception as e:
        print(f"处理布局选择保存请求时发生未捕获的异常: {str(e)}")
        print(traceback.format_exc())
        return jsonify({
            'success': False,
            'message': f'服务器错误: {str(e)}'
        }), 500

@app.route('/api/layout-selections/<int:layout_id>', methods=['GET'])
def get_layout_selection(layout_id):
    """获取特定的布局选择信息"""
    layout = LayoutSelection.query.get(layout_id)
    
    if not layout:
        return jsonify({
            'success': False,
            'message': '未找到指定的布局选择'
        }), 404
    
    # 检查权限（如果有用户ID，则需要权限验证）
    if layout.user_id and current_user.is_authenticated and layout.user_id != current_user.id:
        # 检查是否为管理员
        if not current_user.is_admin:
            return jsonify({
                'success': False,
                'message': '没有权限访问此布局选择'
            }), 403
    
    return jsonify({
        'success': True,
        'data': layout.to_dict()
    }), 200

@app.route('/api/layout-selections/<int:layout_id>', methods=['PUT'])
def update_layout_selection(layout_id):
    """更新布局选择信息"""
    layout = LayoutSelection.query.get(layout_id)
    
    if not layout:
        return jsonify({
            'success': False,
            'message': '未找到指定的布局选择'
        }), 404
    
    # 检查权限
    if layout.user_id and current_user.is_authenticated and layout.user_id != current_user.id:
        if not current_user.is_admin:
            return jsonify({
                'success': False,
                'message': '没有权限更新此布局选择'
            }), 403
    
    data = request.json
    
    # 更新布局选择记录的字段
    for key, value in data.items():
        if key in ['layout_type', 'layout_style', 'layout_color', 
                   'room_length', 'room_width', 'room_height', 'room_area',
                   'special_requirements', 'budget', 'preferred_materials']:
            setattr(layout, key, value)
        elif key == 'target_completion_date' and value:
            layout.target_completion_date = datetime.strptime(value, '%Y-%m-%d')
    
    layout.update_time = datetime.now()
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': '布局选择已更新',
        'data': layout.to_dict()
    }), 200

@app.route('/api/layout-selections/convert-to-order/<int:layout_id>', methods=['POST'])
@login_required
def convert_layout_to_order(layout_id):
    """将布局选择转换为订单"""
    try:
        # 查找布局选择
        layout = LayoutSelection.query.get(layout_id)
        if not layout:
            return jsonify({
                'success': False,
                'message': '未找到指定的布局选择'
            }), 404
        
        # 检查是否已转换为订单
        if layout.is_converted and layout.order_id:
            # 直接返回已有订单ID
            return jsonify({
                'success': True,
                'message': '此布局选择已转换为订单',
                'order_id': layout.order_id
            }), 200
            
        # 获取当前用户信息
        user_id = current_user.id
        
        # 获取POST数据（如果有）
        data = request.get_json()
        address_province = data.get('address_province', '')
        address_city = data.get('address_city', '')
        address_district = data.get('address_district', '')
        address_detail = data.get('address_detail', '')
        phone = data.get('phone', current_user.phone)
        name = data.get('name', current_user.real_name or current_user.username)
        
        # 获取关联的账户ID（如果有）
        account_id = layout.related_account_id
        
        # 创建订单
        order = Order(
            user_id=user_id,
            name=name,
            phone=phone,
            address_province=address_province,
            address_city=address_city,
            address_district=address_district,
            address_detail=address_detail,
            service_type='布局定制',
            total_amount=0.0,  # 初始金额为0
            status='pending',  # 初始状态为等待处理
            room_type=layout.recognition_type,
            room_layout=layout.layout_type,
            room_style=layout.layout_style,
            original_images=layout.original_image_path,  # 使用布局选择的图片
            layout_selection_id=layout.id,
            account_id=account_id
        )
        
        # 添加订单到数据库
        db.session.add(order)
        db.session.flush()  # 获取新生成的订单ID
        
        # 更新布局选择状态和关联订单ID
        layout.is_converted = True
        layout.order_id = order.id  # 设置布局选择的order_id字段
        db.session.add(layout)
        
        # 提交数据库
        db.session.commit()
        
        # 返回成功信息和订单ID
        return jsonify({
            'success': True,
            'message': '布局选择已成功转换为订单',
            'order_id': order.id,
            'account_id': account_id
        }), 201
    except Exception as e:
        print(f"创建订单错误: {str(e)}")
        db.session.rollback()
        return jsonify({
            'success': False,
            'error': f'创建订单失败: {str(e)}'
        }), 500

@app.route('/api/layout-selections/by-user', methods=['GET'])
@login_required
def get_user_layout_selections():
    """获取当前用户的所有布局选择"""
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 10, type=int)
    
    # 查询当前用户的布局选择
    query = LayoutSelection.query.filter_by(user_id=current_user.id)
    
    # 按创建时间降序排序
    query = query.order_by(LayoutSelection.create_time.desc())
    
    # 分页
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)
    layouts = pagination.items
    
    return jsonify({
        'success': True,
        'data': {
            'items': [layout.to_dict() for layout in layouts],
            'total': pagination.total,
            'pages': pagination.pages,
            'page': page,
            'per_page': per_page
        }
    }), 200

@app.route('/api/admin/layout-selections', methods=['GET'])
@login_required
def admin_get_layout_selections():
    """管理员获取所有布局选择（带分页和筛选）"""
    # 检查是否为管理员
    if not current_user.is_admin:
        return jsonify({
            'success': False,
            'message': '没有管理员权限'
        }), 403
    
    # 分页参数
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 10, type=int)
    
    # 筛选参数
    recognition_type = request.args.get('recognition_type')
    layout_type = request.args.get('layout_type')
    converted = request.args.get('converted')
    user_id = request.args.get('user_id', type=int)
    
    # 构建查询 - 使用join预加载关联数据
    query = LayoutSelection.query\
        .outerjoin(LayoutSelection.account)\
        .outerjoin(LayoutSelection.order)\
        .outerjoin(LayoutSelection.user)\
        .options(db.joinedload(LayoutSelection.account))\
        .options(db.joinedload(LayoutSelection.order))\
        .options(db.joinedload(LayoutSelection.user))
    
    if recognition_type:
        query = query.filter(LayoutSelection.recognition_type == recognition_type)
    if layout_type:
        query = query.filter(LayoutSelection.layout_type == layout_type)
    if converted is not None:
        is_converted = converted.lower() == 'true'
        query = query.filter(LayoutSelection.is_converted == is_converted)
    if user_id:
        query = query.filter(LayoutSelection.user_id == user_id)
    
    # 按创建时间降序排序
    query = query.order_by(LayoutSelection.create_time.desc())
    
    # 分页
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)
    layouts = pagination.items
    
    return jsonify({
        'success': True,
        'data': {
            'items': [layout.to_dict() for layout in layouts],
            'total': pagination.total,
            'pages': pagination.pages,
            'page': page,
            'per_page': per_page
        }
    }), 200

# 增加管理员页面路由
@app.route('/admin/layout-selections')
@login_required
def admin_layout_selections_page():
    """渲染布局选择管理页面"""
    # 检查是否为管理员
    if not current_user.is_admin:
        flash('没有访问权限', 'error')
        return redirect(url_for('index'))
    
    return render_template('admin/layout_selections.html')

# 账户订单API - 获取账户关联的订单列表
@app.route('/api/accounts/<int:account_id>/orders', methods=['GET'])
def get_account_orders(account_id):
    """获取指定账户的订单列表"""
    try:
        # 检查账户是否存在
        account = Account.query.get(account_id)
        if not account:
            return jsonify({
                'success': False,
                'error': '账户不存在'
            }), 404
        
        # 获取分页参数
        page = int(request.args.get('page', 1))
        per_page = int(request.args.get('per_page', 10))
        
        # 获取筛选参数
        status = request.args.get('status')
        
        # 构建查询
        query = Order.query.filter_by(account_id=account_id)
            
        # 应用筛选条件
        if status:
            query = query.filter(Order.status == status)
        
        # 执行查询
        pagination = query.order_by(Order.create_time.desc()).paginate(page=page, per_page=per_page)
        orders = [order.to_dict() for order in pagination.items]
        
        return jsonify({
            'success': True,
            'total': pagination.total,
            'page': page,
            'per_page': per_page,
            'orders': orders,
            'account': account.to_dict()
        })
    except Exception as e:
        print(f"获取账户订单错误: {str(e)}")
        return jsonify({
            'success': False,
            'error': f'获取账户订单失败: {str(e)}'
        }), 500

# 删除账户关联订单API
@app.route('/api/accounts/<int:account_id>/orders', methods=['DELETE'])
@login_required
def delete_account_orders(account_id):
    """删除指定账户的所有订单"""
    try:
        # 检查用户权限，安全地检查is_admin属性
        if not hasattr(current_user, 'is_admin') or not current_user.is_admin:
            return jsonify({
                'success': False,
                'error': '没有足够的权限执行此操作'
            }), 403
        
        # 检查账户是否存在
        account = Account.query.get(account_id)
        if not account:
            return jsonify({
                'success': False,
                'error': '账户不存在'
            }), 404
        
        # 获取该账户的所有订单
        orders = Order.query.filter_by(account_id=account_id).all()
        if not orders:
            return jsonify({
                'success': True,
                'message': '该账户没有关联订单'
            })
        
        # 删除所有关联订单的进度记录
        for order in orders:
            OrderProgress.query.filter_by(order_id=order.id).delete()
        
        # 删除所有关联订单
        deleted_count = Order.query.filter_by(account_id=account_id).delete()
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': f'成功删除 {deleted_count} 个关联订单'
        })
    except Exception as e:
        print(f"删除账户关联订单错误: {str(e)}")
        db.session.rollback()
        return jsonify({
            'success': False,
            'error': f'删除账户关联订单失败: {str(e)}'
        }), 500

# 获取识别记录API
@app.route('/api/recognition-records', methods=['GET'])
def get_recognition_records():
    """获取识别记录列表"""
    try:
        # 获取查询参数
        page = int(request.args.get('page', 1))
        per_page = int(request.args.get('per_page', 10))
        category = request.args.get('category')
        status = request.args.get('status')
        start_date = request.args.get('start_date')
        end_date = request.args.get('end_date')
        keyword = request.args.get('keyword')
        
        # 构建查询
        query = RecognitionRecord.query
        
        # 应用筛选条件
        if category:
            query = query.filter(RecognitionRecord.category == category)
        
        if status:
            query = query.filter(RecognitionRecord.status == status)
        
        if start_date:
            try:
                start_datetime = datetime.strptime(start_date, '%Y-%m-%d')
                query = query.filter(RecognitionRecord.recognized_at >= start_datetime)
            except ValueError:
                print(f"无效的开始日期格式: {start_date}")
        
        if end_date:
            try:
                # 将结束日期设置为当天的最后一秒，以便包含整天
                end_datetime = datetime.strptime(end_date, '%Y-%m-%d') + timedelta(days=1, microseconds=-1)
                query = query.filter(RecognitionRecord.recognized_at <= end_datetime)
            except ValueError:
                print(f"无效的结束日期格式: {end_date}")
        
        if keyword:
            query = query.filter(
                (RecognitionRecord.user_name.like(f'%{keyword}%')) |
                (RecognitionRecord.phone.like(f'%{keyword}%')) |
                (RecognitionRecord.category.like(f'%{keyword}%')) |
                (RecognitionRecord.device.like(f'%{keyword}%')) |
                (RecognitionRecord.location.like(f'%{keyword}%')) |
                (RecognitionRecord.remark.like(f'%{keyword}%'))
            )
        
        # 按时间倒序排序
        query = query.order_by(RecognitionRecord.recognized_at.desc())
        
        # 执行分页查询
        pagination = query.paginate(page=page, per_page=per_page)
        
        # 格式化结果
        records = []
        for record in pagination.items:
            # 直接使用模型的to_dict方法
            record_dict = record.to_dict()
            
            # 添加关联信息
            if record.account_id:
                account = Account.query.get(record.account_id)
                if account:
                    record_dict['account_info'] = {
                        'id': account.id,
                        'name': account.name,
                        'phone': account.phone
                    }
            
            if record.layout_selection_id:
                layout = LayoutSelection.query.get(record.layout_selection_id)
                if layout:
                    record_dict['layout_info'] = {
                        'id': layout.id,
                        'layout_type': layout.layout_type,
                        'layout_style': layout.layout_style
                    }
            
            records.append(record_dict)
        
        return jsonify({
            'success': True,
            'total': pagination.total,
            'page': page,
            'per_page': per_page,
            'records': records
        })
    except Exception as e:
        print(f"获取识别记录错误: {str(e)}")
        print(traceback.format_exc())
        return jsonify({
            'success': False,
            'error': f'获取识别记录失败: {str(e)}'
        }), 500

# 获取单个识别记录API
@app.route('/api/recognition-records/<int:record_id>', methods=['GET'])
def get_recognition_record(record_id):
    """获取单个识别记录详情"""
    try:
        record = RecognitionRecord.query.get(record_id)
        if not record:
            return jsonify({
                'success': False,
                'error': '识别记录不存在'
            }), 404
        
        # 获取详细数据
        record_dict = record.to_dict()
        
        # 添加关联信息
        if record.account_id:
            account = Account.query.get(record.account_id)
            if account:
                record_dict['account_info'] = {
                    'id': account.id,
                    'name': account.name,
                    'phone': account.phone,
                    'address': f"{account.address_province or ''}{account.address_city or ''}{account.address_district or ''}{account.address_detail or ''}",
                    'service_type': account.service_type,
                    'service_need': account.service_need
                }
        
        if record.layout_selection_id:
            layout = LayoutSelection.query.get(record.layout_selection_id)
            if layout:
                record_dict['layout_info'] = {
                    'id': layout.id,
                    'layout_type': layout.layout_type,
                    'layout_style': layout.layout_style,
                    'room_area': layout.room_area,
                    'budget': float(layout.budget) if layout.budget else None,
                    'special_requirements': layout.special_requirements
                }
        
        return jsonify({
            'success': True,
            'record': record_dict
        })
    except Exception as e:
        print(f"获取识别记录详情错误: {str(e)}")
        return jsonify({
            'success': False,
            'error': f'获取识别记录详情失败: {str(e)}'
        }), 500

# 删除识别记录API
@app.route('/api/recognition-records/<int:record_id>', methods=['DELETE'])
@login_required
def delete_recognition_record(record_id):
    """删除单个识别记录，同时删除关联图片"""
    try:
        # 检查用户权限，安全地检查is_admin属性
        if not hasattr(current_user, 'is_admin') or not current_user.is_admin:
            return jsonify({
                'success': False,
                'error': '没有足够的权限执行此操作'
            }), 403
        
        record = RecognitionRecord.query.get(record_id)
        if not record:
            return jsonify({
                'success': False,
                'error': '识别记录不存在'
            }), 404
        
        # 删除文件系统上的图片（如果存在）
        if record.image_path and record.image_path.startswith('/'):
            try:
                file_path = os.path.join(os.path.dirname(__file__), record.image_path[1:])
                if os.path.exists(file_path):
                    os.remove(file_path)
                    print(f"已删除文件系统图片: {file_path}")
            except Exception as file_err:
                print(f"删除文件系统图片失败: {str(file_err)}")
        
        # 删除数据库记录
        db.session.delete(record)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': '识别记录删除成功'
        })
    except Exception as e:
        db.session.rollback()
        print(f"删除识别记录错误: {str(e)}")
        return jsonify({
            'success': False,
            'error': f'删除识别记录失败: {str(e)}'
        }), 500

# 批量删除识别记录API
@app.route('/api/recognition-records/batch-delete', methods=['POST'])
@login_required
def batch_delete_recognition_records():
    """批量删除识别记录"""
    try:
        # 检查用户权限，安全地检查is_admin属性
        if not hasattr(current_user, 'is_admin') or not current_user.is_admin:
            return jsonify({
                'success': False,
                'error': '没有足够的权限执行此操作'
            }), 403
        
        data = request.get_json()
        record_ids = data.get('record_ids', [])
        
        if not record_ids:
            return jsonify({
                'success': False,
                'error': '未提供记录ID'
            }), 400
        
        # 删除记录
        deleted_count = 0
        deleted_images_count = 0
        
        for record_id in record_ids:
            try:
                record = RecognitionRecord.query.get(record_id)
                if record:
                    # 查找关联的图片
                    image = None
                    if record.image_id:
                        image = Image.query.get(record.image_id)
                    
                    # 删除文件系统上的图片（如果存在）
                    if record.image_path and record.image_path.startswith('/'):
                        try:
                            file_path = os.path.join(os.path.dirname(__file__), record.image_path[1:])
                            if os.path.exists(file_path):
                                os.remove(file_path)
                                print(f"已删除文件系统图片: {file_path}")
                        except Exception as file_err:
                            print(f"删除文件系统图片失败: {str(file_err)}")
                    
                    # 删除数据库中的记录
                    db.session.delete(record)
                    deleted_count += 1
                    
                    # 如果存在关联图片，也删除图片记录
                    if image:
                        db.session.delete(image)
                        deleted_images_count += 1
                        print(f"已删除数据库图片记录，ID: {image.id}")
            except Exception as record_err:
                print(f"删除记录 {record_id} 失败: {str(record_err)}")
                continue
        
        # 提交事务
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': f'成功删除{deleted_count}条识别记录和{deleted_images_count}张关联图片',
            'deleted_count': deleted_count,
            'deleted_images_count': deleted_images_count
        })
    except Exception as e:
        print(f"批量删除识别记录错误: {str(e)}")
        db.session.rollback()
        return jsonify({
            'success': False,
            'error': f'批量删除识别记录失败: {str(e)}'
        }), 500

# 识别记录管理页面
@app.route('/admin/records')
@login_required
def admin_records():
    """渲染识别记录管理页面"""
    return render_template('admin/records.html')

# 获取识别统计数据API
@app.route('/admin/api/recognition-statistics', methods=['GET'])
def admin_recognition_statistics():
    """获取识别记录的统计数据 (支持过滤)"""
    try:
        # 获取过滤参数
        category = request.args.get('category')
        status = request.args.get('status')
        start_date_str = request.args.get('start_date')
        end_date_str = request.args.get('end_date')
        keyword = request.args.get('keyword')

        # 构建基础查询
        query = RecognitionRecord.query

        # 应用筛选条件
        if category:
            query = query.filter(RecognitionRecord.category == category)
        
        if status:
            query = query.filter(RecognitionRecord.status == status)
        
        if start_date_str:
            try:
                start_datetime = datetime.strptime(start_date_str, '%Y-%m-%d')
                query = query.filter(RecognitionRecord.recognized_at >= start_datetime)
            except ValueError:
                print(f"无效的开始日期格式: {start_date_str}")
        
        if end_date_str:
            try:
                # 将结束日期设置为当天的最后一秒，以便包含整天
                end_datetime = datetime.strptime(end_date_str, '%Y-%m-%d') + timedelta(days=1, microseconds=-1)
                query = query.filter(RecognitionRecord.recognized_at <= end_datetime)
            except ValueError:
                print(f"无效的结束日期格式: {end_date_str}")
        
        if keyword:
            query = query.filter(
                (RecognitionRecord.user_name.like(f'%{keyword}%')) |
                (RecognitionRecord.phone.like(f'%{keyword}%')) |
                (RecognitionRecord.category.like(f'%{keyword}%')) |
                (RecognitionRecord.device.like(f'%{keyword}%')) |
                (RecognitionRecord.location.like(f'%{keyword}%')) |
                (RecognitionRecord.remark.like(f'%{keyword}%'))
            )

        # 基于过滤后的查询计算统计数据
        total_records = query.count()
        
        success_count = query.filter(
            RecognitionRecord.status.in_(['success', 'low_confidence'])
        ).count()
        
        low_confidence_count = query.filter(
            RecognitionRecord.status == 'low_confidence'
        ).count()

        failed_count = query.filter(
            RecognitionRecord.status == 'failed'
        ).count()
        
        # 其他统计（如果需要，也可以基于过滤后的 query 计算）
        # 按类别统计 (基于过滤后的结果)
        category_stats = db.session.query(
            RecognitionRecord.category,
            db.func.count(RecognitionRecord.id)
        ).select_from(query.subquery()).group_by(RecognitionRecord.category).all()
        category_data = {cat: count for cat, count in category_stats}

        # 按状态统计 (基于过滤后的结果)
        status_stats = db.session.query(
            RecognitionRecord.status,
            db.func.count(RecognitionRecord.id)
        ).select_from(query.subquery()).group_by(RecognitionRecord.status).all()
        status_data = {stat: count for stat, count in status_stats}

        # 计算成功识别总数 (success + low_confidence)
        success_count = 0
        if 'success' in status_data:
            success_count += status_data['success']
        if 'low_confidence' in status_data:
            success_count += status_data['low_confidence']
            
        return jsonify({
            'success': True,
            'total': total_records,
            'success_count': success_count,  # 确保包含成功计数
            'low_confidence_count': low_confidence_count, # 添加低置信度计数
            'failed_count': failed_count,         # 添加失败计数
            'category_stats': category_data,      # 基于过滤的分类统计
            'status_stats': status_data          # 基于过滤的状态统计
            # 注意：日期和置信度统计如果也需要过滤，需类似修改
        })
    except Exception as e:
        print(f"获取识别记录统计错误: {str(e)}")
        print(traceback.format_exc())
        return jsonify({
            'success': False,
            'error': f'获取识别记录统计失败: {str(e)}'
        }), 500

# 获取图片API
@app.route('/api/images/<int:image_id>', methods=['GET'])
def get_image(image_id):
    """从数据库获取图片并以二进制数据返回"""
    try:
        image = Image.query.get(image_id)
        if not image:
            return jsonify({
                'success': False,
                'error': '图片不存在'
            }), 404
        
        # 如果文件系统上存在图片，优先使用文件系统路径
        if image.file_path and image.file_path.startswith('/'):
            file_path = os.path.join(os.path.dirname(__file__), image.file_path[1:])
            if os.path.exists(file_path):
                # 使用send_file发送文件
                return send_file(
                    file_path,
                    mimetype=image.file_type,
                    as_attachment=False,
                    download_name=image.file_name
                )
        
        # 如果文件系统路径不存在或无效，使用数据库中的二进制数据
        if image.data:
            # 从内存发送二进制数据
            return send_file(
                io.BytesIO(image.data),
                mimetype=image.file_type,
                as_attachment=False,
                download_name=image.file_name
            )
        
        # 如果既没有文件系统路径也没有二进制数据，返回错误
        return jsonify({
            'success': False,
            'error': '图片数据不完整'
        }), 500
        
    except Exception as e:
        print(f"获取图片错误: {str(e)}")
        print(traceback.format_exc())
        return jsonify({
            'success': False,
            'error': f'获取图片失败: {str(e)}'
        }), 500

# 获取图片元数据API
@app.route('/api/images/<int:image_id>/metadata', methods=['GET'])
def get_image_metadata(image_id):
    try:
        # 获取图片元数据
        image = Image.query.get(image_id)
        if not image:
            return jsonify({
                'success': False,
                'error': f'图片不存在(ID: {image_id})'
            }), 404
        
        # 返回图片元数据
        return jsonify({
            'success': True,
            'metadata': image.to_dict()
        })
    except Exception as e:
        print(f"获取图片元数据出错: {str(e)}")
        return jsonify({
            'success': False,
            'error': f'获取图片元数据失败: {str(e)}'
        }), 500

@app.route('/api/layout-solutions/<int:layout_id>', methods=['GET'])
def layout_solutions_page(layout_id):
    """显示指定布局方案的解决方案选择页面，并按相似度排序"""
    try:
        # 获取布局选择记录
        layout = LayoutSelection.query.get_or_404(layout_id)
        
        # 检查是否是新提交的布局方案，如果是，显示欢迎消息
        is_new_submission = request.args.get('new_submission') == 'true'
        if is_new_submission:
            flash('您的定制方案已成功提交! 请查看以下为您生成的方案。', 'success')
        
        # 检查权限 - 只有创建者、管理员或非登录用户可以查看
        # 如果用户已登录，进行权限检查
        if current_user.is_authenticated and layout.user_id and layout.user_id != current_user.id and not current_user.is_admin:
            flash('您没有权限查看此内容', 'danger')
            return render_template('layout_solutions.html', 
                                  layout_id=layout_id,
                                  solutions=[],
                                  error_message="您没有权限查看此内容",
                                  selected_solution_id=None)
        
        # 获取该布局的所有解决方案
        solutions = db.session.query(LayoutSolution).filter_by(layout_id=layout_id).all()
        
        if not solutions:
            # 尝试从相似布局中获取方案
            similar_solutions = find_similar_layouts(layout)
            if similar_solutions:
                return render_template('layout_solutions.html', 
                                  layout_id=layout_id,
                                  solutions=similar_solutions,
                                  selected_solution_id=None)
            else:
                flash('该布局还没有生成方案，请稍后再试', 'warning')
                return render_template('layout_solutions.html', 
                                      layout_id=layout_id,
                                      solutions=[],
                                      error_message="该布局还没有生成方案，请稍后再试",
                                      selected_solution_id=None)
        
        # 按相似度排序解决方案
        sorted_solutions = sort_solutions_by_similarity(layout, solutions)
        
        # 获取当前选中的方案ID（如果有）
        selected_solution_id = request.args.get('selected', type=int)
        
        return render_template('layout_solutions.html', 
                              layout_id=layout_id,
                              solutions=sorted_solutions,
                              selected_solution_id=selected_solution_id)
    except Exception as e:
        app.logger.error(f"Error displaying layout solutions: {str(e)}")
        flash('获取方案信息时出错', 'danger')
        return render_template('layout_solutions.html', 
                              layout_id=layout_id,
                              solutions=[],
                              error_message="系统出错，请稍后再试",
                              selected_solution_id=None)

@app.route('/api/create-order', methods=['POST'])
@login_required
def create_order_from_solution():
    """将方案直接转换为订单"""
    try:
        data = request.get_json()
        
        # 获取必要参数
        solution_id = data.get('solution_id')
        layout_id = data.get('layout_id')
        name = data.get('name')
        phone = data.get('phone')
        
        # 地址信息
        address_province = data.get('address_province')
        address_city = data.get('address_city')
        address_district = data.get('address_district')
        address_detail = data.get('address_detail')
        
        # 验证必填字段
        if not all([solution_id, layout_id, name, phone]):
            return jsonify({
                'success': False,
                'error': '缺少必要参数'
            }), 400
            
        # 查询方案和布局选择
        solution = LayoutSolution.query.get(solution_id)
        layout = LayoutSelection.query.get(layout_id)
        
        if not solution or not layout:
            return jsonify({
                'success': False,
                'error': '未找到指定的方案或布局选择'
            }), 404
            
        # 获取识别记录ID - 从请求参数中获取
        recognition_record_ids = data.get('recognition_record_ids', '')
        
        # 创建订单
        order = Order(
            user_id=current_user.id,
            name=name,
            phone=phone,
            address_province=address_province,
            address_city=address_city,
            address_district=address_district,
            address_detail=address_detail,
            service_type='方案定制',
            total_amount=solution.price,
            status='pending',
            room_type=layout.recognition_type,
            room_layout=layout.layout_type,
            room_style=layout.layout_style,
            original_images=layout.original_image_path,
            layout_selection_id=layout.id,
            account_id=layout.related_account_id,
            recognition_record_ids=recognition_record_ids  # 保存识别记录ID
        )
        
        # 保存订单
        db.session.add(order)
        db.session.flush()  # 获取订单ID
        
        # 创建订单项
        order_item = OrderItem(
            order_id=order.id,
            item_type='solution',
            item_id=solution.id,
            item_name=solution.title,
            quantity=1,
            price=solution.price,
            subtotal=solution.price
        )
        db.session.add(order_item)
        
        # 更新布局选择状态和关联订单ID
        layout.is_converted = True
        layout.order_id = order.id  # 确保布局选择与订单正确关联
        db.session.add(layout)
        
        # 提交事务
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': '订单创建成功',
            'order_id': order.id,
            'redirect_url': url_for('order_detail', order_id=order.id)
        })
        
    except Exception as e:
        db.session.rollback()
        print(f"创建订单错误: {str(e)}")
        print(traceback.format_exc())
        return jsonify({
            'success': False,
            'error': f'创建订单失败: {str(e)}'
        }), 500

# 新增: 基于相似度显示布局方案的接口
@app.route('/api/layout-solutions-similar/<int:layout_id>', methods=['GET'])
def similar_layout_solutions(layout_id):
    """根据用户提交的尺寸，展示与之相似度最高的布局方案"""
    try:
        # 获取布局选择记录
        user_layout = LayoutSelection.query.get_or_404(layout_id)
        
        # 检查权限 - 只有创建者、管理员或非登录用户可以查看
        # 如果用户已登录，进行权限检查
        if current_user.is_authenticated and user_layout.user_id and user_layout.user_id != current_user.id and not current_user.is_admin:
            flash('您没有权限查看此内容', 'danger')
            return render_template('layout_solutions.html', 
                                 layout_id=layout_id,
                                 solutions=[],
                                 error_message="您没有权限查看此内容",
                                 selected_solution_id=None)
        
        # 获取该布局的所有解决方案
        all_solutions = db.session.query(LayoutSolution).filter_by(layout_id=layout_id).all()
        
        if not all_solutions:
            # 如果没有方案，尝试从数据库中查找类似布局的方案
            similar_layouts = find_similar_layouts(user_layout)
            
            if not similar_layouts:
                flash('没有找到类似布局的方案，请稍后再试', 'warning')
                return render_template('layout_solutions.html', 
                                     layout_id=layout_id,
                                     solutions=[],
                                     error_message="没有找到类似布局的方案，请稍后再试",
                                     selected_solution_id=None)
            
            # 获取当前选中的方案ID（如果有）
            selected_solution_id = request.args.get('selected', type=int)
            
            return render_template('layout_solutions.html', 
                                 layout_id=layout_id,
                                 solutions=similar_layouts,
                                 selected_solution_id=selected_solution_id)
        else:
            # 如果已有方案，按相似度排序
            sorted_solutions = sort_solutions_by_similarity(user_layout, all_solutions)
            
            # 获取当前选中的方案ID（如果有）
            selected_solution_id = request.args.get('selected', type=int)
            
            return render_template('layout_solutions.html', 
                                 layout_id=layout_id,
                                 solutions=sorted_solutions,
                                 selected_solution_id=selected_solution_id)
    except Exception as e:
        app.logger.error(f"Error displaying similar layout solutions: {str(e)}")
        flash('获取方案信息时出错', 'danger')
        return render_template('layout_solutions.html', 
                             layout_id=layout_id,
                             solutions=[],
                             error_message="系统出错，请稍后再试",
                             selected_solution_id=None)

def find_similar_layouts(user_layout):
    """查找与用户布局尺寸相似的方案"""
    try:
        # 从数据库中获取所有布局方案
        all_layouts = db.session.query(LayoutSelection).filter(
            LayoutSelection.id != user_layout.id,
            LayoutSelection.recognition_type == user_layout.recognition_type  # 相同房间类型
        ).all()
        
        if not all_layouts:
            return []
        
        # 计算用户布局的长宽比
        user_aspect_ratio = user_layout.room_width / user_layout.room_length if user_layout.room_length else 1
        
        # 计算每个布局与用户布局的相似度分数
        scored_layouts = []
        for layout in all_layouts:
            # 确保该布局有解决方案
            solutions = db.session.query(LayoutSolution).filter_by(layout_id=layout.id).all()
            if not solutions:
                continue
                
            # 计算长宽比
            layout_aspect_ratio = layout.room_width / layout.room_length if layout.room_length else 1
            
            # 计算相似度分数 (值越小越相似)
            length_diff = abs(user_layout.room_length - layout.room_length)
            width_diff = abs(user_layout.room_width - layout.room_width)
            ratio_diff = abs(user_aspect_ratio - layout_aspect_ratio)
            
            similarity_score = (length_diff * 0.25) + (width_diff * 0.25) + (ratio_diff * 0.5)
            
            # 添加到评分列表
            scored_layouts.append((layout, similarity_score, solutions))
        
        # 按相似度排序 (分数从低到高)
        scored_layouts.sort(key=lambda x: x[1])
        
        # 收集最相似布局的方案
        similar_solutions = []
        for layout, score, solutions in scored_layouts[:5]:  # 取前5个最相似的布局
            for solution in solutions:
                # 为每个方案添加一个相似度属性，以便前端可以显示
                solution.similarity_score = score
                similar_solutions.append(solution)
        
        return similar_solutions
        
    except Exception as e:
        app.logger.error(f"Error finding similar layouts: {str(e)}")
        return []

def sort_solutions_by_similarity(user_layout, solutions):
    """对当前布局的现有方案按相似度排序"""
    try:
        # 计算用户布局的长宽比
        user_aspect_ratio = user_layout.room_width / user_layout.room_length if user_layout.room_length else 1
        
        # 获取每个方案的布局数据
        scored_solutions = []
        for solution in solutions:
            # 获取方案对应的布局信息
            layout = solution.layout
            
            # 计算长宽比
            layout_aspect_ratio = layout.room_width / layout.room_length if layout.room_length else 1
            
            # 计算相似度分数 (值越小越相似)
            length_diff = abs(user_layout.room_length - layout.room_length)
            width_diff = abs(user_layout.room_width - layout.room_width)
            ratio_diff = abs(user_aspect_ratio - layout_aspect_ratio)
            
            similarity_score = (length_diff * 0.25) + (width_diff * 0.25) + (ratio_diff * 0.5)
            
            # 添加到评分列表
            solution.similarity_score = similarity_score
            scored_solutions.append(solution)
        
        # 按相似度排序 (分数从低到高)
        scored_solutions.sort(key=lambda x: x.similarity_score)
        
        return scored_solutions
        
    except Exception as e:
        app.logger.error(f"Error sorting solutions by similarity: {str(e)}")
        return solutions  # 如果出错，返回原始未排序的方案

# 管理员添加/生成布局方案的接口
@app.route('/api/admin/create-layout-solution', methods=['POST'])
@login_required
def admin_create_layout_solution():
    """管理员为布局选择创建解决方案"""
    # 检查是否为管理员
    if not current_user.is_admin:
        return jsonify({
            'success': False,
            'message': '没有管理员权限'
        }), 403
        
    try:
        data = request.json
        
        # 验证必填字段
        required_fields = ['layout_id', 'title', 'description', 'price']
        missing_fields = [field for field in required_fields if field not in data]
        
        if missing_fields:
            return jsonify({
                'success': False,
                'message': f'缺少必填字段: {", ".join(missing_fields)}'
            }), 400
            
        # 检查布局是否存在
        layout = LayoutSelection.query.get(data['layout_id'])
        if not layout:
            return jsonify({
                'success': False,
                'message': '未找到指定的布局选择'
            }), 404
            
        # 创建新的布局方案
        new_solution = LayoutSolution(
            layout_id=data['layout_id'],
            title=data['title'],
            description=data['description'],
            render_image_url=data.get('render_image_url', ''),
            blueprint_url=data.get('blueprint_url', ''),
            price=float(data['price']),
            created_at=datetime.now()
        )
        
        db.session.add(new_solution)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': '布局方案创建成功',
            'solution_id': new_solution.id
        }), 201
        
    except Exception as e:
        app.logger.error(f"Error creating layout solution: {str(e)}")
        return jsonify({
            'success': False,
            'message': f'创建布局方案失败: {str(e)}'
        }), 500

# 批量创建布局方案（用于自动生成多个方案）
@app.route('/api/admin/generate-layout-solutions/<int:layout_id>', methods=['POST'])
@login_required
def admin_generate_layout_solutions(layout_id):
    """为指定布局自动生成多个方案"""
    # 检查是否为管理员
    if not current_user.is_admin:
        return jsonify({
            'success': False,
            'message': '没有管理员权限'
        }), 403
        
    try:
        # 检查布局是否存在
        layout = LayoutSelection.query.get(layout_id)
        if not layout:
            return jsonify({
                'success': False,
                'message': '未找到指定的布局选择'
            }), 404
            
        # 获取用户提交的生成参数
        data = request.json or {}
        num_solutions = data.get('num_solutions', 3)  # 默认生成3个方案
        
        # 生成方案的基础价格
        base_price = data.get('base_price', 5000)  # 默认5000元
        
        # 模拟自动生成多个布局方案
        created_solutions = []
        styles = ['现代简约', '北欧风格', '新中式', '美式乡村', '工业风', '地中海风格']
        materials = ['实木', '板材', '钢架', '复合材料', '玻璃']
        
        for i in range(num_solutions):
            # 随机选择风格和材料
            style = random.choice(styles)
            material = random.choice(materials)
            
            # 根据布局尺寸和风格计算价格
            area = layout.room_length * layout.room_width
            price_factor = 1.0 + (random.random() * 0.5)  # 价格浮动因子
            solution_price = base_price + (area * 500 * price_factor)
            
            # 随机生成标题和描述
            title = f"{style}设计方案 - {material}材质"
            description = f"这是一个{style}风格的{layout.recognition_type}设计方案，主要使用{material}材质。"
            description += f"适合{layout.room_length}*{layout.room_width}米的{layout.recognition_type}，充分利用空间，提升实用性和美观度。"
            
            # 创建新的布局方案
            new_solution = LayoutSolution(
                layout_id=layout_id,
                title=title,
                description=description,
                render_image_url=f"/static/images/designs/{layout.recognition_type}_{i+1}.jpg",
                blueprint_url=f"/static/images/blueprints/{layout.recognition_type}_{i+1}.jpg",
                price=round(solution_price, 2),
                created_at=datetime.now()
            )
            
            db.session.add(new_solution)
            created_solutions.append({
                'title': title,
                'price': round(solution_price, 2)
            })
            
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': f'成功生成 {len(created_solutions)} 个布局方案',
            'solutions': created_solutions
        }), 201
        
    except Exception as e:
        app.logger.error(f"Error generating layout solutions: {str(e)}")
        return jsonify({
            'success': False,
            'message': f'生成布局方案失败: {str(e)}'
        }), 500

@app.route('/layout-solutions-view/<int:layout_id>')
def layout_solutions_view(layout_id):
    """专门用于显示布局方案的页面，去掉了api前缀，便于直接访问"""
    try:
        print(f"==== 进入layout_solutions_view路由，layout_id: {layout_id} ====")
        # Get roomType from query parameters (for iframe context)
        room_type = request.args.get('roomType') # Default is None if not provided
        print(f"Room type from query: {room_type}")

        # 获取布局选择记录
        layout = LayoutSelection.query.get(layout_id)
        if not layout:
            print(f"警告: 未找到ID为{layout_id}的布局记录，将直接查询方案")
            # 创建一个临时的layout对象，只用于方案显示
            # 这里我们手动创建一个LayoutSelection对象，不保存到数据库
            layout = LayoutSelection(
                id=layout_id,
                recognition_type=room_type or 'unknown',
                layout_type='default',
                room_length=3.0,
                room_width=3.0,
                room_height=2.5,
                room_area=9.0
            )
            # 不再返回错误页面，继续执行后面的代码
        else:
            print(f"找到布局记录: {layout.id}, 类型: {layout.recognition_type}, 风格: {layout.layout_style}")
            
            # 定义严格的布局ID与房间类型映射
            STRICT_LAYOUT_MAPPING = {
                1: 'bedroom',  # ID 1 必须是卧室
                2: 'kitchen',  # ID 2 必须是厨房
                3: 'bathroom'  # ID 3 必须是卫生间
            }

            # 检查是否需要应用严格映射规则
            if layout_id in STRICT_LAYOUT_MAPPING:
                expected_room_type = STRICT_LAYOUT_MAPPING[layout_id]
                actual_room_type = layout.recognition_type
                print(f"应用严格映射规则: 期望类型 {expected_room_type}, 实际类型 {actual_room_type}")
                
                # 如果实际类型与期望类型不符，则不允许显示并返回错误
                if actual_room_type != expected_room_type:
                    # 对于ID 1,2,3，如果类型不匹配，我们修正它而不是显示错误
                    print(f"警告: 布局ID {layout_id} 与预期房间类型不匹配，已自动修正为 {expected_room_type}")
                    layout.recognition_type = expected_room_type
        
        # 检查是否是新提交的布局方案，如果是，显示欢迎消息
        is_new_submission = request.args.get('new_submission') == 'true'
        if is_new_submission:
            print("这是新提交的布局方案，显示欢迎消息")
            flash('您的定制方案已成功提交! 请查看以下为您生成的方案。', 'success')
        
        # 获取该布局的所有解决方案
        solutions = db.session.query(LayoutSolution).filter_by(layout_id=layout_id).all()
        print(f"为布局{layout_id}找到了{len(solutions)}个方案")
        
        # 如果没有找到方案，尝试生成一些测试方案
        if not solutions:
            print("尝试生成测试方案")
            test_solutions = generate_test_solutions(layout)
            if test_solutions:
                print(f"成功生成{len(test_solutions)}个测试方案")
                solutions = test_solutions
            else:
                # 尝试从相似布局中获取方案
                print("尝试从相似布局中获取方案")
                similar_solutions = find_similar_layouts(layout)
                if similar_solutions:
                    print(f"找到{len(similar_solutions)}个相似方案")
                    return render_template('layout_solutions.html', 
                                      layout_id=layout_id,
                                      solutions=similar_solutions,
                                      selected_solution_id=None)
                else:
                    print("没有找到相似布局的方案")
                    flash('系统中暂时没有与您房间匹配的方案，我们会尽快为您生成', 'warning')
                    # 返回一个空方案页面，而不是重定向回主页
                    return render_template('layout_solutions.html', 
                                          layout_id=layout_id,
                                          solutions=[],
                                          error_message="暂无方案可用，请耐心等待。工作人员会尽快为您生成个性化方案。",
                                          selected_solution_id=None)
        
        # 按相似度排序解决方案
        try:
            sorted_solutions = sort_solutions_by_similarity(layout, solutions)
            print(f"方案已按相似度排序，共{len(sorted_solutions)}个")
        except Exception as sort_error:
            print(f"排序方案时出错: {str(sort_error)}")
            # 如果排序失败，使用原始方案
            sorted_solutions = solutions
        
        # 获取当前选中的方案ID（如果有）
        selected_solution_id = request.args.get('selected', type=int)
        if selected_solution_id:
            print(f"已选中方案ID: {selected_solution_id}")
        
        print("准备渲染模板layout_solutions.html")
        return render_template('layout_solutions.html', 
                              layout_id=layout_id,
                              solutions=sorted_solutions,
                              selected_solution_id=selected_solution_id)
    except Exception as e:
        app.logger.error(f"Error displaying layout solutions: {str(e)}")
        print(f"显示方案时出错: {str(e)}")
        print(traceback.format_exc())
        flash('获取方案信息时出错: ' + str(e), 'danger')
        # 返回错误页面，而不是重定向到主页
        return render_template('layout_solutions.html', 
                              layout_id=layout_id,
                              solutions=[],
                              error_message="系统发生错误，请稍后再试或联系客服。",
                              selected_solution_id=None)

def generate_test_solutions(layout):
    """生成测试方案，用于演示"""
    try:
        print(f"为布局{layout.id}生成测试方案")
        test_solutions = []
        
        # 定义不同风格的方案
        style_options = [
            {
                "title": "现代简约风格",
                "description": f"这是一个现代简约风格的{layout.recognition_type}设计方案，主要使用实木与玻璃材质。采用简洁明快的线条，极简的家具设计，创造出宽敞舒适的空间感。适合{layout.room_length}×{layout.room_width}米的{layout.recognition_type}，功能区划分明确，动线流畅。",
                "price": 6800,
                "similarity": 0.1
            },
            {
                "title": "北欧风格",
                "description": f"北欧风格{layout.recognition_type}设计，以浅色调为主，融入原木元素，打造温馨自然的空间。特点是功能性与美观性的完美结合，适合{layout.room_length}×{layout.room_width}米的{layout.recognition_type}。采用环保材料，注重收纳设计，让空间更加整洁有序。",
                "price": 7500,
                "similarity": 0.15
            },
            {
                "title": "新中式风格",
                "description": f"新中式{layout.recognition_type}设计，将传统元素与现代手法相结合，营造雅致空间。使用深色实木与石材，搭配具有中国传统纹样的软装，适合尺寸为{layout.room_length}×{layout.room_width}米的{layout.recognition_type}。方案注重空间的实用性和文化内涵。",
                "price": 8900,
                "similarity": 0.2
            }
        ]
        
        # 根据房间类型选择适当的图片路径
        demo_images = {
            "kitchen": ["kitchen_modern.jpg", "kitchen_nordic.jpg", "kitchen_chinese.jpg"],
            "bedroom": ["bedroom_modern.jpg", "bedroom_nordic.jpg", "bedroom_chinese.jpg"],
            "bathroom": ["bathroom_modern.jpg", "bathroom_nordic.jpg", "bathroom_chinese.jpg"],
            "living_room": ["living_modern.jpg", "living_nordic.jpg", "living_chinese.jpg"]
        }
        
        # 获取当前房间类型的图片，如果没有则使用默认图片
        room_type = layout.recognition_type if layout.recognition_type in demo_images else "living_room"
        images = demo_images[room_type]
        
        # 添加测试方案示例
        for i, style in enumerate(style_options):
            # 选择对应风格的图片，如果索引超出范围则使用默认图片
            image_index = i if i < len(images) else 0
            image_path = f"/static/images/demo/{images[image_index]}"
            blueprint_path = f"/static/images/demo/blueprint_{room_type}_{i+1}.jpg"
            
            solution = LayoutSolution(
                layout_id=layout.id,
                title=style["title"],
                description=style["description"],
                render_image_url=image_path,
                blueprint_url=blueprint_path,
                price=style["price"] + (layout.room_length * layout.room_width * 100),  # 根据面积调整价格
                similarity_score=style["similarity"]
            )
            test_solutions.append(solution)
            
        return test_solutions
    except Exception as e:
        print(f"生成测试方案出错: {str(e)}")
        return []

@app.route('/solution-demo')
def solution_demo():
    """显示方案选择演示页面"""
    return render_template('solution_demo.html')

@app.route('/my-orders')
@login_required
def my_orders():
    """显示当前登录用户的所有订单"""
    try:
        # 只获取当前登录用户ID关联的所有订单
        user_orders = Order.query.filter_by(user_id=current_user.id).order_by(Order.created_at.desc()).all()
        
        app.logger.info(f"找到用户 {current_user.username} 的 {len(user_orders)} 个订单")
        
        # 即使没有订单也显示页面，而不是重定向
        return render_template('my_orders.html', orders=user_orders)
    except Exception as e:
        app.logger.error(f"Error displaying user orders: {str(e)}")
        flash('获取订单信息时出错，请稍后再试', 'danger')
        # 出错时也显示订单页面，只是会有错误提示
        return render_template('my_orders.html', orders=[])

@app.route('/order_detail', methods=['GET'])
@login_required
def order_detail():
    """显示特定订单的详细信息"""
    try:
        # 从请求参数中获取订单ID
        order_id = request.args.get('order_id')
        if not order_id:
            flash('订单ID不能为空', 'danger')
            return redirect(url_for('my_orders'))
            
        # 查找指定的订单
        order = Order.query.get_or_404(order_id)
        
        # 检查用户是否有权限查看此订单 - 简化为只检查用户ID
        has_permission = order.user_id == current_user.id
        
        # 管理员可以查看任何订单
        if current_user.role == 'admin':
            has_permission = True
            
        if not has_permission:
            flash('您没有权限查看此订单', 'danger')
            return redirect(url_for('my_orders'))
        
        # 获取订单项目
        order_items = OrderItem.query.filter_by(order_id=order_id).all()
        
        # 获取相关进度记录
        progress_records = OrderProgress.query.filter_by(order_id=order_id).order_by(OrderProgress.created_at.desc()).all()
            
        return render_template('order_detail.html', 
                              order=order, 
                              items=order_items, 
                              progress_records=progress_records)
    except Exception as e:
        app.logger.error(f"Error displaying order detail: {str(e)}")
        flash('获取订单详细信息时出错，请稍后再试', 'danger')
        return redirect(url_for('my_orders'))

@app.route('/profile')
@login_required
def profile():
    """显示用户个人信息页面"""
    try:
        return render_template('profile.html', user=current_user)
    except Exception as e:
        app.logger.error(f"Error displaying user profile: {str(e)}")
        flash('获取个人信息时出错，请稍后再试', 'danger')
        return redirect(url_for('index'))

@app.route('/api/profile', methods=['GET'])
@login_required
def get_profile():
    """获取当前登录用户的个人信息"""
    try:
        user_data = current_user.to_dict()
        # 移除敏感信息
        if 'password' in user_data:
            del user_data['password']
        return jsonify({
            'success': True,
            'user': user_data
        })
    except Exception as e:
        app.logger.error(f"Error getting user profile: {str(e)}")
        return jsonify({
            'success': False,
            'error': '获取个人信息失败，请稍后再试'
        }), 500

@app.route('/api/profile', methods=['PUT'])
@login_required
def update_profile():
    """更新当前登录用户的个人信息"""
    try:
        data = request.json
        
        # 获取当前用户
        user = User.query.get(current_user.id)
        if not user:
            return jsonify({
                'success': False,
                'error': '用户不存在'
            }), 404
        
        # 更新可编辑的字段
        if 'username' in data:
            # 检查用户名是否已被使用
            existing_user = User.query.filter(User.username == data['username'], User.id != user.id).first()
            if existing_user:
                return jsonify({
                    'success': False,
                    'error': '该用户名已被使用'
                }), 400
            user.username = data['username']
            
        if 'email' in data:
            user.email = data['email']
            
        if 'real_name' in data:
            user.real_name = data['real_name']
            
        if 'avatar' in data:
            user.avatar = data['avatar']
            
        # 如果提供了新密码，则更新密码
        if 'old_password' in data and 'new_password' in data:
            if not user.check_password(data['old_password']):
                return jsonify({
                    'success': False,
                    'error': '原密码不正确'
                }), 400
            user.set_password(data['new_password'])
        
        # 保存更改
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': '个人信息更新成功',
            'user': user.to_dict()
        })
    except Exception as e:
        app.logger.error(f"Error updating user profile: {str(e)}")
        db.session.rollback()
        return jsonify({
            'success': False,
            'error': f'更新个人信息失败: {str(e)}'
        }), 500

@app.route('/api/profile/upload-avatar', methods=['POST'])
@login_required
def upload_avatar():
    """上传用户头像"""
    try:
        if 'avatar' not in request.files:
            return jsonify({
                'success': False,
                'error': '未找到头像文件'
            }), 400
            
        avatar_file = request.files['avatar']
        
        if avatar_file.filename == '':
            return jsonify({
                'success': False,
                'error': '未选择文件'
            }), 400
            
        if avatar_file:
            # 确保上传目录存在
            avatar_dir = os.path.join(current_dir, 'static', 'uploads', 'avatars')
            os.makedirs(avatar_dir, exist_ok=True)
            
            # 生成安全的文件名
            import uuid
            filename = f"{uuid.uuid4()}_{secure_filename(avatar_file.filename)}"
            filepath = os.path.join(avatar_dir, filename)
            
            # 保存文件
            avatar_file.save(filepath)
            
            # 更新用户头像路径
            user = User.query.get(current_user.id)
            user.avatar = f"/static/uploads/avatars/{filename}"
            db.session.commit()
            
            return jsonify({
                'success': True,
                'message': '头像上传成功',
                'avatar_url': user.avatar
            })
    except Exception as e:
        app.logger.error(f"Error uploading avatar: {str(e)}")
        db.session.rollback()
        return jsonify({
            'success': False,
            'error': f'头像上传失败: {str(e)}'
        }), 500

@app.route('/test_recognition_records')
def test_recognition_records():
    """测试识别记录数量"""
    try:
        count = RecognitionRecord.query.count()
        records = RecognitionRecord.query.order_by(RecognitionRecord.recognized_at.desc()).limit(5).all()
        
        records_data = []
        for record in records:
            records_data.append({
                'id': record.id,
                'user_id': record.user_id,
                'user_name': record.user_name,
                'category': record.category,
                'confidence': record.confidence,
                'image_path': record.image_path,
                'status': record.status,
                'recognized_at': record.recognized_at.strftime('%Y-%m-%d %H:%M:%S')
            })
        
        return jsonify({
            'success': True,
            'total_records': count,
            'records_sample': records_data
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/test_recognition_stats')
def test_recognition_stats():
    """测试识别记录统计接口，不需要登录权限"""
    try:
        # 按类别统计
        category_stats = db.session.query(
            RecognitionRecord.category,
            db.func.count(RecognitionRecord.id)
        ).group_by(RecognitionRecord.category).all()
        
        category_data = {category: count for category, count in category_stats}
        
        # 按状态统计
        status_stats = db.session.query(
            RecognitionRecord.status,
            db.func.count(RecognitionRecord.id)
        ).group_by(RecognitionRecord.status).all()
        
        status_data = {status: count for status, count in status_stats}
        
        # 计算所有记录的总数
        total_records = RecognitionRecord.query.count()
        
        return jsonify({
            'success': True,
            'total': total_records,
            'category_stats': category_data,
            'status_stats': status_data,
        })
    except Exception as e:
        print(f"测试识别记录统计错误: {str(e)}")
        print(traceback.format_exc())
        return jsonify({
            'success': False,
            'error': f'测试识别记录统计失败: {str(e)}'
        }), 500

@app.route('/generate_test_records')
def generate_test_records():
    """生成测试识别记录"""
    try:
        # 生成测试用户
        if User.query.filter_by(username='testuser').first() is None:
            test_user = User(
                username='testuser',
                phone='13800138000',
                role='user'
            )
            test_user.set_password('123456')
            db.session.add(test_user)
            db.session.commit()
            user_id = test_user.id
        else:
            user_id = User.query.filter_by(username='testuser').first().id
        
        # 生成3条测试记录
        categories = ['卫生间', '卧室', '厨房']
        statuses = ['success', 'low_confidence', 'failed']
        
        records = []
        for i in range(3):
            record = RecognitionRecord(
                user_id=user_id,
                user_name='测试用户',
                phone='13800138000',
                category=categories[i],
                confidence=0.7 + i*0.1,
                image_path='/static/images/default-avatar.png',
                status=statuses[i],
                device='Test Device',
                ip_address='127.0.0.1',
                location='测试位置',
                recognized_at=datetime.now() - timedelta(days=i)
            )
            db.session.add(record)
            records.append(record)
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': '成功生成3条测试记录',
            'records': [{'id': r.id, 'category': r.category, 'status': r.status} for r in records]
        })
    except Exception as e:
        print(f"生成测试记录错误: {str(e)}")
        print(traceback.format_exc())
        db.session.rollback()
        return jsonify({
            'success': False,
            'error': f'生成测试记录失败: {str(e)}'
        }), 500

# 删除单个订单API
@app.route('/api/orders/<order_id>', methods=['DELETE'])
# 暂时移除登录要求，方便测试
def delete_order(order_id):
    """删除单个订单"""
    try:
        order = Order.query.get(order_id)
        if not order:
            return jsonify({
                'success': False,
                'error': '订单不存在'
            }), 404
        
        # 处理layout_selection_ids关联关系
        if order.layout_selection_ids:
            layout_ids = [int(id_str) for id_str in order.layout_selection_ids.split(',') if id_str.strip()]
            # 更新关联的layout_selections记录，将order_id置为NULL
            for layout_id in layout_ids:
                layout = LayoutSelection.query.get(layout_id)
                if layout and layout.order_id == order.id:
                    layout.order_id = None
                    layout.is_converted = False
                    
        # 删除相关进度记录
        OrderProgress.query.filter_by(order_id=order_id).delete()
        
        # 删除订单，OrderItem会通过cascade自动删除
        db.session.delete(order)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': '订单删除成功'
        })
    except Exception as e:
        print(f"删除订单错误: {str(e)}")
        db.session.rollback()
        return jsonify({
            'success': False,
            'error': f'删除订单失败: {str(e)}'
        }), 500

# 批量删除订单API
@app.route('/api/orders/batch-delete', methods=['POST'])
@login_required
def batch_delete_orders():
    """批量删除订单"""
    try:
        # 检查用户权限，安全地检查is_admin属性
        if not hasattr(current_user, 'is_admin') or not current_user.is_admin:
            return jsonify({
                'success': False,
                'error': '没有足够的权限执行此操作'
            }), 403
        
        data = request.get_json()
        order_ids = data.get('order_ids', [])
        
        if not order_ids or not isinstance(order_ids, list):
            return jsonify({
                'success': False,
                'error': '请提供有效的订单ID列表'
            }), 400
        
        # 处理失败的订单ID列表
        failed_orders = []
        deleted_count = 0
        
        # 获取这些订单的layout_selection_ids关系
        for order_id in order_ids:
            try:
                # 获取订单详情
                order = Order.query.get(order_id)
                if not order:
                    failed_orders.append(order_id)
                    continue
                
                # 处理layout_selection_ids关联关系
                if order.layout_selection_ids:
                    layout_ids = [int(id_str) for id_str in order.layout_selection_ids.split(',') if id_str.strip()]
                    # 更新关联的layout_selections记录，将order_id置为NULL
                    for layout_id in layout_ids:
                        layout = LayoutSelection.query.get(layout_id)
                        if layout and layout.order_id == order.id:
                            layout.order_id = None
                            layout.is_converted = False
                
                # 删除订单关联的进度记录
                OrderProgress.query.filter_by(order_id=order_id).delete()
                
                # 删除订单(关联的OrderItem会通过cascade自动删除)
                db.session.delete(order)
                deleted_count += 1
                
            except Exception as e:
                print(f"删除订单 {order_id} 时出错: {str(e)}")
                failed_orders.append(order_id)
                db.session.rollback()
        
        # 提交事务
        db.session.commit()
        
        # 返回结果
        if failed_orders:
            return jsonify({
                'success': True,
                'message': f'成功删除 {deleted_count} 个订单，{len(failed_orders)} 个订单删除失败',
                'deleted_count': deleted_count,
                'failed_orders': failed_orders
            })
        else:
            return jsonify({
                'success': True,
                'message': f'成功删除 {deleted_count} 个订单',
                'deleted_count': deleted_count
            })
    except Exception as e:
        print(f"批量删除订单错误: {str(e)}")
        db.session.rollback()
        return jsonify({
            'success': False,
            'error': f'批量删除订单失败: {str(e)}'
        }), 500

# 删除单个账户API
@app.route('/api/accounts/<int:account_id>', methods=['DELETE'])
@login_required
def delete_account(account_id):
    """删除单个账户"""
    try:
        # 检查用户权限，安全地检查is_admin属性
        if not hasattr(current_user, 'is_admin') or not current_user.is_admin:
            return jsonify({
                'success': False,
                'error': '没有足够的权限执行此操作'
            }), 403
        
        # 查询账户是否存在
        account = Account.query.get(account_id)
        if not account:
            return jsonify({
                'success': False,
                'error': '账户不存在'
            }), 404
        
        # 检查是否有关联订单
        orders = Order.query.filter_by(account_id=account_id).all()
        if orders:
            # 可以选择一并删除关联订单，或者返回错误
            # 这里选择返回错误，提示用户先删除关联订单
            return jsonify({
                'success': False,
                'error': f'该账户有 {len(orders)} 个关联订单，请先删除这些订单'
            }), 400
        
        # 删除账户
        db.session.delete(account)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': '账户删除成功'
        })
    except Exception as e:
        print(f"删除账户错误: {str(e)}")
        db.session.rollback()
        return jsonify({
            'success': False,
            'error': f'删除账户失败: {str(e)}'
        }), 500

# 批量删除账户API
@app.route('/api/accounts/batch-delete', methods=['POST'])
@login_required
def batch_delete_accounts():
    """批量删除账户"""
    try:
        # 检查用户权限，安全地检查is_admin属性
        if not hasattr(current_user, 'is_admin') or not current_user.is_admin:
            return jsonify({
                'success': False,
                'error': '没有足够的权限执行此操作'
            }), 403
        
        data = request.get_json()
        account_ids = data.get('account_ids', [])
        force_delete = data.get('force_delete', False)  # 是否强制删除（包括关联订单）
        
        if not account_ids or not isinstance(account_ids, list):
            return jsonify({
                'success': False,
                'error': '请提供有效的账户ID列表'
            }), 400
        
        # 检查是否有关联订单
        accounts_with_orders = []
        for account_id in account_ids:
            order_count = Order.query.filter_by(account_id=account_id).count()
            if order_count > 0:
                accounts_with_orders.append({
                    'account_id': account_id,
                    'order_count': order_count
                })
        
        if accounts_with_orders and not force_delete:
            return jsonify({
                'success': False,
                'error': '以下账户有关联订单，请先删除这些订单或启用强制删除',
                'accounts_with_orders': accounts_with_orders
            }), 400
        
        # 如果是强制删除，先删除关联订单
        if force_delete and accounts_with_orders:
            for item in accounts_with_orders:
                account_id = item['account_id']
                # 删除关联订单的进度记录
                orders = Order.query.filter_by(account_id=account_id).all()
                for order in orders:
                    OrderProgress.query.filter_by(order_id=order.id).delete()
                # 删除关联订单
                Order.query.filter_by(account_id=account_id).delete()
        
        # 批量删除账户
        deleted_count = Account.query.filter(Account.id.in_(account_ids)).delete(synchronize_session=False)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': f'成功删除 {deleted_count} 个账户'
        })
    except Exception as e:
        print(f"批量删除账户错误: {str(e)}")
        db.session.rollback()
        return jsonify({
            'success': False,
            'error': f'批量删除账户失败: {str(e)}'
        }), 500

@app.route('/recognition-results')
def recognition_results():
    """显示识别结果统计页面"""
    return render_template('recognition_results.html')
# 定制方案结果
@app.route('/layout-solutions')
def layout_solutions():
    """显示所有布局方案的页面"""
    # 获取URL中的布局ID参数
    layout_id = request.args.get('layout_id', type=int)
    
    if layout_id:
        # 如果提供了布局ID，则获取该布局的解决方案
        solutions = get_solutions_by_layout(layout_id)
    else:
        # 否则，获取最新的几个解决方案展示
        solutions = LayoutSolution.query.order_by(LayoutSolution.create_time.desc()).limit(10).all()
    
    return render_template('layout_solutions.html', 
                          solutions=solutions,
                          layout_id=layout_id)

@app.route('/solution-detail/<int:solution_id>')
def solution_detail(solution_id):
    """显示单个解决方案的详细信息页面"""
    solution = LayoutSolution.query.get_or_404(solution_id)
    
    # 为了方便模板访问，可以预处理一些数据，例如图片URL
    # 确保即使某些字段为空，模板也不会出错
    blueprint_url = solution.blueprint_url or url_for('static', filename='images/placeholder_blueprint.png') # Provide a placeholder
    render_image_url = solution.render_image_url or url_for('static', filename='images/placeholder_render.png') # Provide a placeholder
    
    return render_template('solution_detail.html', 
                             solution=solution,
                             blueprint_url=blueprint_url,
                             render_image_url=render_image_url)

@app.route('/cart_summary')
@login_required
def cart_summary():
    """显示购物车汇总页面"""
    return render_template('cart_summary.html')

# 添加收藏
@app.route('/api/add-favorite', methods=['POST'])
@login_required
def add_favorite():
    """添加收藏"""
    try:
        data = request.get_json()
        solution_id = data.get('solution_id')
        
        if not solution_id:
            return jsonify({
                'success': False,
                'message': '缺少方案ID'
            }), 400
        
        # 检查方案是否存在
        solution = get_solution_by_id(solution_id)
        if not solution:
            return jsonify({
                'success': False,
                'message': '方案不存在'
            }), 404
            
        # 检查是否已经收藏
        existing_favorite = Favorite.query.filter_by(
            user_id=current_user.id,
            solution_id=solution_id
        ).first()
        
        if existing_favorite:
            return jsonify({
                'success': False,
                'message': '该方案已收藏'
            }), 400
            
        # 创建新收藏
        new_favorite = Favorite(
            user_id=current_user.id,
            solution_id=solution_id
        )
        
        db.session.add(new_favorite)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': '收藏成功',
            'favorite_id': new_favorite.id
        })
    except Exception as e:
        print(f"添加收藏失败: {str(e)}")
        db.session.rollback()
        return jsonify({
            'success': False,
            'message': f'收藏失败: {str(e)}'
        }), 500

@app.route('/solution/<int:solution_id>')
def solution_view(solution_id):
    """方案查看页面"""
    solution = get_solution_by_id(solution_id)
    
    if not solution:
        flash('方案不存在', 'danger')
        return redirect(url_for('layout_solutions'))
    
    # 格式化解决方案详情，用于前端显示
    formatted_solution = utils.format_solution_details(solution)
    
    return render_template('solution_view.html', solution=formatted_solution)

# Helper functions for layout solutions
def get_solutions_by_layout(layout_id):
    """获取指定布局ID的所有解决方案"""
    return LayoutSolution.query.filter_by(layout_id=layout_id).all()

def get_solution_by_id(solution_id):
    """通过ID获取特定解决方案"""
    return LayoutSolution.query.get(solution_id)

# SQL Server 连接配置
SQL_SERVER_CONFIG = {
    'driver': '{SQL Server}',
    'server': 'localhost',
    'database': 'GagaxinDB',
    'uid': 'sa',
    'pwd': '123456',
    'trusted_connection': 'no'
}

def get_sql_server_connection():
    """获取SQL Server数据库连接"""
    try:
        conn_str = (
            f"DRIVER={SQL_SERVER_CONFIG['driver']};"
            f"SERVER={SQL_SERVER_CONFIG['server']};"
            f"DATABASE={SQL_SERVER_CONFIG['database']};"
            f"UID={SQL_SERVER_CONFIG['uid']};"
            f"PWD={SQL_SERVER_CONFIG['pwd']};"
            f"Trusted_Connection={SQL_SERVER_CONFIG['trusted_connection']};"
        )
        return pyodbc.connect(conn_str)
    except Exception as e:
        print(f"SQL Server连接错误: {str(e)}")
        return None

def get_products_by_category(category_id):
    """根据分类ID获取产品列表"""
    try:
        conn = get_sql_server_connection()
        if not conn:
            return []
            
        cursor = conn.cursor()
        
        # 当前所有分类都从fushou表获取数据
        query = """
            SELECT * FROM fushou
        """ # <--- 去掉 ORDER BY id
        
        cursor.execute(query)
        columns = [column[0] for column in cursor.description]
        products = []
        
        for row in cursor.fetchall():
            product = {}
            for i, value in enumerate(row):
                column_name = columns[i]
                # Skip the 'images' column containing bytes data
                if column_name.lower() == 'images':
                    continue
                # 只对图片字段做strip
                if column_name.lower() in ['image', '产品图片']:
                    product[column_name] = str(value).strip() if value is not None else ''
                else:
                    product[column_name] = value
            products.append(product)
            
        cursor.close()
        conn.close()
        
        return products
    except Exception as e:
        print(f"获取产品数据错误: {str(e)}")
        return []

@app.route('/product_selection')
def product_selection():
    """产品选择页面"""
    return render_template('product_selection.html')

@app.route('/api/products/<int:category_id>')
def get_products_api(category_id):
    """获取产品API接口"""
    products = get_products_by_category(category_id)
    return jsonify({
        'success': True,
        'products': products
    })

# --- ADDED ROUTES FOR NAVBAR/FOOTER CONTENT ---
@app.route('/navbar-content')
def navbar_content():
    """Serves the navbar HTML content."""
    return render_template('navbar.html')

@app.route('/footer-content')
def footer_content():
    """Serves the footer HTML content."""
    return render_template('footer.html')
# --- END ADDED ROUTES ---

# API endpoint to get details for multiple solutions
@app.route('/api/solution-details-batch', methods=['POST'])
def get_solution_details_batch():
    """获取多个解决方案的详细信息 (ID, title, price, render_image_url, blueprint_url)"""
    try:
        data = request.get_json()
        solution_ids = data.get('solution_ids')

        if not solution_ids or not isinstance(solution_ids, list):
            return jsonify({
                'success': False,
                'error': '请提供有效的 solution_ids 列表'
            }), 400
        
        # Query the database for the requested solutions
        solutions = LayoutSolution.query.filter(LayoutSolution.id.in_(solution_ids)).all()
        
        # Format the results into a dictionary {id: {details}}
        results = {}
        for solution in solutions:
            results[solution.id] = {
                'id': solution.id,
                'title': solution.title,
                'price': float(solution.price) if solution.price is not None else 0.0,
                'model_url': getattr(solution, 'models_url', ''),
                'render_image_url': getattr(solution, 'render_image_url', ''),
                'blueprint_url': getattr(solution, 'blueprint_url', '')
            }
            # 你可以根据需要添加更多字段
            
        return jsonify({
            'success': True,
            'details': results
        })

    except Exception as e:
        app.logger.error(f"Error fetching batch solution details: {str(e)}")
        return jsonify({
            'success': False,
            'error': f'获取方案详情失败: {str(e)}'
        }), 500

@app.route('/api/solution/<int:solution_id>')
def api_solution_detail(solution_id):
    """返回指定方案的JSON数据"""
    solution = get_solution_by_id(solution_id)
    if not solution:
        return jsonify({'success': False, 'error': '方案不存在'}), 404
    # 格式化方案详情（可根据需要调整字段）
    formatted = {
        'id': solution.id,
        'name': getattr(solution, 'title', f'方案 #{solution_id}'),
        'description': getattr(solution, 'description', ''),
        'price': float(getattr(solution, 'price', 0)),
        'render_image_url': getattr(solution, 'render_image_url', ''),
        'blueprint_url': getattr(solution, 'blueprint_url', ''),  # 添加blueprint_url字段
        'layout': {
            'room_length': getattr(solution.layout, 'room_length', 0) if hasattr(solution, 'layout') and solution.layout else 0,
            'room_width': getattr(solution.layout, 'room_width', 0) if hasattr(solution, 'layout') and solution.layout else 0,
            'room_height': getattr(solution.layout, 'room_height', 0) if hasattr(solution, 'layout') and solution.layout else 0,
        }
    }
    return jsonify({'success': True, 'solution': formatted})

@app.route('/api/solution_details/<int:solution_id>')
def api_solution_full_details(solution_id):
    """返回指定方案的完整JSON数据，包含blueprint_url"""
    solution = get_solution_by_id(solution_id)
    if not solution:
        return jsonify({'success': False, 'error': '方案不存在'}), 404
    
    # 格式化方案详情，确保包含blueprint_url字段
    formatted = {
        'id': solution.id,
        'name': getattr(solution, 'title', f'方案 #{solution_id}'),
        'description': getattr(solution, 'description', ''),
        'price': float(getattr(solution, 'price', 0)),
        'render_image_url': getattr(solution, 'render_image_url', ''),
        'blueprint_url': getattr(solution, 'blueprint_url', ''),  # 确保包含blueprint_url
        'layout': {
            'room_length': getattr(solution.layout, 'room_length', 0) if hasattr(solution, 'layout') and solution.layout else 0,
            'room_width': getattr(solution.layout, 'room_width', 0) if hasattr(solution, 'layout') and solution.layout else 0,
            'room_height': getattr(solution.layout, 'room_height', 0) if hasattr(solution, 'layout') and solution.layout else 0,
        }
    }
    
    return jsonify({'success': True, 'solution': formatted})

@app.route('/initialize-test-data')
def initialize_test_data_route():
    """初始化测试数据的路由，方便通过浏览器直接初始化"""
    try:
        # 手动处理数据库会话上下文
        with app.app_context():
            # 清空现有订单数据
            try:
                orders = Order.query.all()
                if orders:
                    print(f"删除现有 {len(orders)} 条订单数据...")
                    for order in orders:
                        # 删除关联的进度记录
                        OrderProgress.query.filter_by(order_id=order.id).delete()
                    # 删除所有订单项目
                    OrderItem.query.delete()
                    # 删除所有订单
                    Order.query.delete()
                    db.session.commit()
                    print("现有订单数据已清空")
            except Exception as e:
                print(f"清空订单数据出错: {str(e)}")
                db.session.rollback()
                
            # 初始化测试数据
            initialize_test_data()
            
            # 检查结果
            orders_count = Order.query.count()
            items_count = OrderItem.query.count()
            
        return jsonify({
            'success': True, 
            'message': f'初始化测试数据成功，创建了 {orders_count} 条订单和 {items_count} 个订单项目',
            'orders_count': orders_count,
            'items_count': items_count
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': f'初始化测试数据出错: {str(e)}'
        }), 500

@app.route('/api/system-check')
def system_check():
    """系统检查接口，用于诊断系统状态"""
    try:
        with app.app_context():
            result = {
                'success': True,
                'system_info': {},
                'database': {},
                'tables': {}
            }
            
            # 系统信息
            result['system_info'] = {
                'app_name': 'Gagaxin Backend',
                'version': '1.0',
                'database_uri': app.config['SQLALCHEMY_DATABASE_URI'].replace('sa:123456', 'sa:******'),
                'debug_mode': app.debug,
                'upload_folder': app.config['UPLOAD_FOLDER'],
                'platform': sys.platform,
                'python_version': sys.version
            }
            
            # 数据库信息
            try:
                engine = db.engine
                conn = engine.connect()
                result['database']['connected'] = True
                result['database']['name'] = engine.url.database
                result['database']['driver'] = engine.driver
                result['database']['dialect'] = engine.dialect.name
                conn.close()
            except Exception as db_err:
                result['database']['connected'] = False
                result['database']['error'] = str(db_err)
            
            # 表信息
            tables = {}
            tables_list = inspect(db.engine).get_table_names()
            result['tables']['table_list'] = tables_list
            
            # 检查特定表的行数
            try:
                tables['orders'] = {'count': Order.query.count()}
                tables['order_items'] = {'count': OrderItem.query.count()}
                tables['users'] = {'count': User.query.count()}
                tables['accounts'] = {'count': Account.query.count()}
                result['tables']['details'] = tables
            except Exception as table_err:
                result['tables']['error'] = str(table_err)
            
            # 检查用户信息
            try:
                admin = User.query.filter_by(username='admin').first()
                if admin:
                    result['user_info'] = {
                        'admin_exists': True,
                        'admin_id': admin.id
                    }
                else:
                    result['user_info'] = {
                        'admin_exists': False
                    }
            except Exception as user_err:
                result['user_info'] = {
                    'error': str(user_err)
                }
                
            return jsonify(result)
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

# 订单导出功能
@app.route('/api/orders/export', methods=['GET'])
def export_orders():
    """导出订单数据为CSV文件"""
    try:
        # 获取查询参数
        status = request.args.get('status')
        keyword = request.args.get('keyword')
        account_id = request.args.get('account_id')
        
        # 基础查询 - 使用与获取订单列表相同的逻辑
        query = db.session.query(Order)
        
        # 应用筛选条件
        if status and status != 'all':
            query = query.filter(Order.status == status)
        if keyword:
            # 搜索订单ID或用户名
            query = query.filter(
                db.or_(
                    Order.id.like(f'%{keyword}%'),
                    Order.name.like(f'%{keyword}%'),
                    Order.phone.like(f'%{keyword}%')
                )
            )
        if account_id:
            query = query.filter(Order.account_id == account_id)
            
        # 添加用户相关信息的联合查询
        query = query.outerjoin(User, Order.user_id == User.id)
        
        # 执行查询
        orders = query.order_by(Order.create_time.desc()).all()
        
        # 如果没有数据，返回错误
        if not orders:
            return jsonify({
                'success': False,
                'error': '没有符合条件的订单数据'
            }), 404
            
        # 创建CSV数据
        import csv
        import io
        import datetime
        
        # 创建内存中的字节流
        output = io.StringIO()
        writer = csv.writer(output)
        
        # 写入CSV标题行
        writer.writerow([
            '订单ID', '用户名', '联系电话', '服务内容', '下单时间', '金额', 
            '地址', '状态', '关联账户ID', '备注'
        ])
        
        # 将订单数据写入CSV
        for order in orders:
            # 转换状态显示
            status_text = '未知'
            if order.status == 'pending':
                status_text = '待处理'
            elif order.status == 'processing':
                status_text = '处理中'
            elif order.status == 'completed':
                status_text = '已完成'
            elif order.status == 'cancelled':
                status_text = '已取消'
                
            # 获取用户名
            user_name = order.name
            if hasattr(order, 'user') and order.user:
                user_name = order.user.username
                
            # 处理地址字段
            address = '无地址'
            if order.address:
                address = order.address
            elif all([order.address_province, order.address_city, order.address_district, order.address_detail]):
                address = f"{order.address_province}{order.address_city}{order.address_district}{order.address_detail}"
                
            # 处理时间格式
            order_time = ''
            if order.create_time:
                try:
                    order_time = order.create_time.strftime('%Y-%m-%d %H:%M:%S')
                except:
                    if isinstance(order.create_time, str):
                        order_time = order.create_time
            
            # 处理金额
            amount = ''
            if order.amount is not None:
                amount = f'¥{order.amount:.2f}'
            elif order.total_amount is not None:
                amount = f'¥{order.total_amount:.2f}'
                
            # 写入行数据
            writer.writerow([
                order.id,
                user_name,
                order.phone or '无联系方式',
                order.service or order.service_type or '未指定服务',
                order_time,
                amount,
                address,
                status_text,
                order.account_id or '无关联账户',
                order.remark or ''
            ])
            
        # 获取CSV数据
        output.seek(0)
        csv_data = output.getvalue()
        
        # 转换为UTF-8 BOM编码，支持中文在Excel中正确显示
        csv_data_encoded = csv_data.encode('utf-8-sig') 
        
        # 生成当前时间作为文件名的一部分
        current_time = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f'orders_export_{current_time}.csv'
        
        # 创建响应对象
        response = make_response(csv_data_encoded)
        response.headers['Content-Type'] = 'text/csv; charset=utf-8-sig'
        response.headers['Content-Disposition'] = f'attachment; filename="{filename}"'
        
        return response
        
    except Exception as e:
        current_app.logger.error(f"导出订单出错: {str(e)}")
        
        # 返回JSON错误响应
        return jsonify({
            'success': False,
            'error': f'导出订单失败: {str(e)}'
        }), 500

@app.route('/api/orders/<order_id>/link-user', methods=['POST'])
@login_required
def link_order_to_user(order_id):
    """将订单直接关联到指定用户"""
    try:
        # 检查权限（只允许管理员或订单所属账户的用户操作）
        if current_user.role != 'admin':
            order = Order.query.get_or_404(order_id)
            if order.account_id:
                account = Account.query.get(order.account_id)
                # 如果用户不是管理员，且不是相关账户拥有者，则拒绝访问
                if not account or account.phone != current_user.phone:
                    return jsonify({
                        'success': False,
                        'message': '您没有权限执行此操作'
                    }), 403
        
        data = request.get_json()
        user_id = data.get('user_id')
        
        # 如果没有提供user_id，则使用当前登录用户的ID
        if not user_id and current_user.is_authenticated:
            user_id = current_user.id
        
        if not user_id:
            return jsonify({
                'success': False,
                'message': '未提供有效的用户ID'
            }), 400
            
        # 验证用户是否存在
        user = User.query.get(user_id)
        if not user:
            return jsonify({
                'success': False,
                'message': '指定的用户不存在'
            }), 404
            
        # 查找并更新订单
        order = Order.query.get_or_404(order_id)
        
        # 更新订单的用户ID
        order.user_id = user_id
        
        # 添加操作记录
        progress = OrderProgress(
            order_id=order_id,
            content=f'订单关联到用户 {user.username}（ID: {user_id}）'
        )
        
        db.session.add(progress)
        db.session.commit()
        
        app.logger.info(f"订单 {order_id} 已关联到用户 {user.username}（ID: {user_id}）")
        
        return jsonify({
            'success': True,
            'message': f'订单已成功关联到用户 {user.username}',
            'order_id': order_id,
            'user_id': user_id
        })
        
    except Exception as e:
        db.session.rollback()
        app.logger.error(f"关联订单到用户时出错: {str(e)}")
        return jsonify({
            'success': False,
            'message': f'操作失败: {str(e)}'
        }), 500

@app.route('/api/orders/batch-link-user', methods=['POST'])
@login_required
def batch_link_orders_to_user():
    """批量将订单关联到指定用户"""
    try:
        # 检查权限（只允许管理员操作）
        if current_user.role != 'admin':
            return jsonify({
                'success': False,
                'message': '只有管理员可以执行此操作'
            }), 403
        
        data = request.get_json()
        user_id = data.get('user_id')
        order_ids = data.get('order_ids', [])
        
        if not user_id:
            return jsonify({
                'success': False,
                'message': '未提供有效的用户ID'
            }), 400
        
        if not order_ids or not isinstance(order_ids, list):
            return jsonify({
                'success': False,
                'message': '未提供有效的订单ID列表'
            }), 400
            
        # 验证用户是否存在
        user = User.query.get(user_id)
        if not user:
            return jsonify({
                'success': False,
                'message': '指定的用户不存在'
            }), 404
            
        # 更新所有订单
        success_count = 0
        failed_orders = []
        
        for order_id in order_ids:
            try:
                order = Order.query.get(order_id)
                if order:
                    order.user_id = user_id
                    
                    # 添加操作记录
                    progress = OrderProgress(
                        order_id=order_id,
                        content=f'订单关联到用户 {user.username}（ID: {user_id}）'
                    )
                    
                    db.session.add(progress)
                    success_count += 1
                else:
                    failed_orders.append({'order_id': order_id, 'reason': '订单不存在'})
            except Exception as e:
                failed_orders.append({'order_id': order_id, 'reason': str(e)})
        
        db.session.commit()
        
        app.logger.info(f"批量关联订单：成功 {success_count} 个，失败 {len(failed_orders)} 个")
        
        return jsonify({
            'success': True,
            'message': f'成功关联 {success_count} 个订单到用户 {user.username}',
            'failed_orders': failed_orders
        })
        
    except Exception as e:
        db.session.rollback()
        app.logger.error(f"批量关联订单到用户时出错: {str(e)}")
        return jsonify({
            'success': False,
            'message': f'操作失败: {str(e)}'
        }), 500

@app.route('/api/orders/auto-link-by-name', methods=['POST'])
@login_required
def auto_link_orders_by_name():
    """根据用户名自动关联订单到用户账户"""
    try:
        # 检查权限（只允许管理员操作，或用户关联自己的订单）
        is_admin = current_user.role == 'admin'
        
        data = request.get_json()
        username = data.get('username')
        
        if not username:
            return jsonify({
                'success': False,
                'message': '未提供有效的用户名'
            }), 400
        
        # 查找用户
        user = None
        # 先尝试完全匹配用户名
        user = User.query.filter_by(username=username).first()
        
        # 如果没找到，尝试匹配真实姓名
        if not user:
            user = User.query.filter_by(real_name=username).first()
        
        if not user:
            return jsonify({
                'success': False,
                'message': f'未找到用户名或真实姓名为"{username}"的用户'
            }), 404
        
        # 如果不是管理员，只能关联自己的订单
        if not is_admin and user.id != current_user.id:
            return jsonify({
                'success': False,
                'message': '您只能关联自己的订单'
            }), 403
        
        # 简化匹配逻辑：只关联未绑定用户的订单
        unlinked_orders = Order.query.filter(
            Order.user_id.is_(None)  # 仅查找未关联用户的订单
        ).all()
        
        if not unlinked_orders:
            return jsonify({
                'success': True,
                'message': f'未找到未关联的订单',
                'success_count': 0
            })
        
        # 关联订单到用户
        success_count = 0
        failed_orders = []
        
        for order in unlinked_orders:
            try:
                order.user_id = user.id
                
                # 添加操作记录
                progress = OrderProgress(
                    order_id=order.id,
                    content=f'自动关联到用户 {user.username}（ID: {user.id}）'
                )
                
                db.session.add(progress)
                success_count += 1
            except Exception as e:
                failed_orders.append({'order_id': order.id, 'reason': str(e)})
        
        db.session.commit()
        
        app.logger.info(f"自动关联订单到用户 {user.username}：成功 {success_count} 个，失败 {len(failed_orders)} 个")
        
        return jsonify({
            'success': True,
            'message': f'成功关联 {success_count} 个订单到用户 {user.username}',
            'success_count': success_count,
            'failed_orders': failed_orders
        })
        
    except Exception as e:
        db.session.rollback()
        app.logger.error(f"自动关联订单到用户时出错: {str(e)}")
        return jsonify({
            'success': False,
            'message': f'操作失败: {str(e)}'
        }), 500

# 返回最近上传图片的API
@app.route('/api/recent-images', methods=['GET'])
def get_recent_images():
    """返回最近上传的图片，无需recognition_record_id"""
    try:
        # 获取最多5张最近上传的图片
        images = Image.query.order_by(Image.upload_time.desc()).limit(3).all()
        
        # 组装结果
        results = []
        for img in images:
            results.append({
                'id': img.id,
                'file_path': img.file_path,
                'width': img.width,
                'height': img.height,
                'upload_time': img.upload_time.strftime('%Y-%m-%d %H:%M:%S') if img.upload_time else None
            })
        
        return jsonify({
            'success': True,
            'images': results
        })
    except Exception as e:
        app.logger.error(f"获取最近图片出错: {str(e)}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

# 从多个LayoutSelection记录创建订单的API
@app.route('/api/create-order-from-layouts', methods=['POST'])
@login_required
def create_order_from_layouts():
    """从多个布局选择记录创建订单
    
    请求体示例:
    {
        "layout_ids": [1, 2, 3],
        "name": "客户姓名",
        "phone": "手机号码",
        "address_province": "省份",
        "address_city": "城市",
        "address_district": "区/县",
        "address_detail": "详细地址",
        "service_type": "服务类型"
    }
    """
    try:
        data = request.get_json()
        layout_ids = data.get('layout_ids', [])
        
        if not layout_ids:
            return jsonify({
                'success': False,
                'error': '未提供布局选择ID'
            })
        
        # 获取所有布局选择记录
        layouts = LayoutSelection.query.filter(LayoutSelection.id.in_(layout_ids)).all()
        if not layouts:
            return jsonify({
                'success': False, 
                'error': '找不到指定的布局选择记录'
            })
        
        # 创建新订单
        new_order = Order()
        
        # 设置订单基本信息
        new_order.user_id = current_user.id if hasattr(current_user, 'id') else None
        new_order.name = data.get('name', current_user.username if hasattr(current_user, 'username') else None)
        new_order.phone = data.get('phone', current_user.phone if hasattr(current_user, 'phone') else None)
        
        # 设置地址信息
        new_order.address_province = data.get('address_province')
        new_order.address_city = data.get('address_city')
        new_order.address_district = data.get('address_district')
        new_order.address_detail = data.get('address_detail')
        
        # 服务类型、状态等
        new_order.service_type = data.get('service_type', '适老化改造')
        new_order.status = 'pending'  # 默认状态为待处理
        
        # 基本属性设置（从第一个布局记录获取共享信息）
        primary_layout = layouts[0]
        new_order.room_type = primary_layout.recognition_type
        
        # 使用第一个布局选择ID作为主要关联（保持向后兼容）
        new_order.layout_selection_id = primary_layout.id
        
        # 使用逗号分隔的字符串存储所有布局选择ID
        new_order.layout_selection_ids = ','.join([str(layout.id) for layout in layouts])
        
        # 获取关联的识别记录ID（如果有）
        recognition_record_ids = []
        for layout in layouts:
            if layout.recognition_record_id:
                recognition_record_ids.append(str(layout.recognition_record_id))
        
        if recognition_record_ids:
            new_order.recognition_record_ids = ','.join(recognition_record_ids)
        
        # 先保存订单获取ID
        db.session.add(new_order)
        db.session.flush()  # 获取新订单ID但不提交事务
        
        # 更新所有布局选择记录，标记为已转换为订单
        for layout in layouts:
            layout.is_converted = True
            layout.order_id = new_order.id
        
        # 添加初始订单进度记录
        progress = OrderProgress(
            order_id=new_order.id,
            content="订单已创建，等待处理"
        )
        db.session.add(progress)
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': f'成功从{len(layouts)}条布局选择记录创建订单',
            'order_id': new_order.id
        })
    
    except Exception as e:
        db.session.rollback()
        print(f"创建订单失败: {str(e)}")
        return jsonify({
            'success': False,
            'error': f'创建订单失败: {str(e)}'
        }), 500

# 添加一个实际的login路由，与login_manager.login_view匹配
@app.route('/login')
def login():
    """登录页面路由，与login_manager.login_view匹配"""
    # 如果用户已登录，重定向到首页
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    # 否则渲染登录页面
    return render_template('index.html')

# 添加一个检查登录状态的API端点
@app.route('/api/check-auth', methods=['GET'])
def check_auth():
    """检查用户是否已登录的API端点"""
    if current_user.is_authenticated:
        return jsonify({
            'authenticated': True,
            'user': {
                'id': current_user.id,
                'username': current_user.username,
                'role': current_user.role,
                'is_admin': current_user.is_admin if hasattr(current_user, 'is_admin') else False
            }
        })
    else:
        return jsonify({
            'authenticated': False
        })

# 添加静态文件路由
@app.route('/static/<path:filename>')
def static_files(filename):
    return send_from_directory('backend/static', filename)

@app.route('/layout-solutions/<int:layout_id>')
def layout_solutions_by_id(layout_id):
    if not current_user.is_authenticated:
        flash('请先登录后再查看方案', 'warning')
        return redirect(url_for('login', next=request.url))

    # 获取URL参数中的房间类型
    room_type = request.args.get('roomType', 'bathroom')  # 默认为卫生间类型
    
    # 查询数据库获取方案
    solutions = LayoutSolution.query.filter_by(layout_id=layout_id).all()
    
    # 如果没有找到方案，显示错误信息
    if not solutions:
        error_message = "暂无可用方案，我们正在为您定制中，请稍后再查看。"
        return render_template('layout_solutions.html', layout_id=layout_id, error_message=error_message, roomType=room_type)
    
    # 按照相似度排序（如果有相似度字段）
    try:
        solutions = sorted(solutions, key=lambda x: x.similarity_score if hasattr(x, 'similarity_score') and x.similarity_score is not None else float('inf'))
    except Exception as e:
        print(f"排序方案时出错: {e}")
    
    return render_template('layout_solutions.html', solutions=solutions, layout_id=layout_id, roomType=room_type)

if __name__ == '__main__':
    print("\n========== 启动后台管理应用 ==========")
    try:
        with app.app_context():
            # 初始化数据库
            print("正在初始化数据库...")
            initialize_database()
            
            # 加载模型
            print("正在加载AI模型...")
            load_model()
            
            # 强制创建测试数据
            print("正在强制初始化测试数据...")
            # 先清空现有测试数据
            try:
                orders = Order.query.all()
                if orders:
                    print(f"删除现有 {len(orders)} 条订单数据...")
                    for order in orders:
                        # 删除关联的进度记录
                        OrderProgress.query.filter_by(order_id=order.id).delete()
                    # 删除所有订单
                    Order.query.delete()
                    db.session.commit()
                    print("现有订单数据已清空")
            except Exception as e:
                print(f"清空订单数据出错: {str(e)}")
                db.session.rollback()
            
            # 初始化测试数据
            initialize_test_data()
        
        # 启动应用
        host = '0.0.0.0'
        port = 8080
    
        print(f"启动服务器...")
        print(f"服务器将运行在: http://{host}:{port}")
        app.run(host=host, port=port, debug=True)
    except Exception as e:
        print(f"应用启动错误: {str(e)}")
        sys.exit(1)