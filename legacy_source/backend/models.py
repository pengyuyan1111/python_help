from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
import hashlib
from flask_login import UserMixin
import random

db = SQLAlchemy()

class User(db.Model, UserMixin):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password = db.Column(db.String(128), nullable=False)  # 存储哈希后的密码
    phone = db.Column(db.String(11), unique=True, nullable=False)
    email = db.Column(db.String(100), nullable=True)
    real_name = db.Column(db.String(50), nullable=True)
    role = db.Column(db.String(20), nullable=False, default='user')  # user, admin, operator
    avatar = db.Column(db.String(200), nullable=True)
    status = db.Column(db.Integer, nullable=False, default=1)  # 1:正常, 0:禁用
    last_login = db.Column(db.DateTime, nullable=True)
    create_time = db.Column(db.DateTime, default=datetime.now)
    update_time = db.Column(db.DateTime, default=datetime.now, onupdate=datetime.now)
    
    def set_password(self, password):
        """设置密码，使用哈希加盐存储"""
        salt = 'gagaxin_salt'  # 在实际应用中，这应该是一个配置项或随机生成的值
        password_with_salt = password + salt
        self.password = hashlib.sha256(password_with_salt.encode()).hexdigest()
        
    def check_password(self, password):
        """验证密码是否正确"""
        salt = 'gagaxin_salt'
        password_with_salt = password + salt
        hashed = hashlib.sha256(password_with_salt.encode()).hexdigest()
        return hashed == self.password
    
    def to_dict(self):
        return {
            'id': self.id,
            'username': self.username,
            'phone': self.phone,
            'email': self.email,
            'real_name': self.real_name,
            'role': self.role,
            'avatar': self.avatar,
            'status': self.status,
            'last_login': self.last_login.strftime('%Y-%m-%d %H:%M:%S') if self.last_login else None,
            'create_time': self.create_time.strftime('%Y-%m-%d %H:%M:%S')
        }

class Account(db.Model):
    """用于保存index.html页面的账户信息"""
    __tablename__ = 'accounts'
    
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    name = db.Column(db.String(50), nullable=True, comment='姓名')
    phone = db.Column(db.String(11), nullable=False, comment='手机号')
    address_province = db.Column(db.String(50), nullable=True, comment='省份')
    address_city = db.Column(db.String(50), nullable=True, comment='城市')
    address_district = db.Column(db.String(50), nullable=True, comment='区县')
    address_detail = db.Column(db.String(200), nullable=True, comment='详细地址')
    
    # 新增字段: 布局信息
    buju = db.Column(db.String(50), nullable=True, comment='布局信息(床型结构、空间布局等)')
    
    # 新增字段: 房间类型
    room_type = db.Column(db.String(50), nullable=True, comment='房间类型：bedroom(卧室)、bathroom(卫生间)、kitchen(厨房)、living_room(客厅)、other(其他)')
    # 新增字段: 房间面积 (平方米)
    room_area = db.Column(db.Float, nullable=True, comment='房间面积(平方米)')
    # 新增字段: 房间长度 (米)
    room_length = db.Column(db.Float, nullable=True, comment='房间长度(米)')
    # 新增字段: 房间宽度 (米)
    room_width = db.Column(db.Float, nullable=True, comment='房间宽度(米)')
    # 新增字段: 房间高度 (米)
    room_height = db.Column(db.Float, nullable=True, comment='房间高度(米)')
    # 新增字段: 房间照片URL (可存储多张照片，用逗号分隔)
    room_photos = db.Column(db.Text, nullable=True, comment='房间照片URL，多张照片用逗号分隔')
    # 新增字段: 房间改造要求
    room_requirements = db.Column(db.Text, nullable=True, comment='房间改造具体要求')
    
    service_type = db.Column(db.String(50), nullable=True, comment='服务类型')
    service_need = db.Column(db.Text, nullable=True, comment='服务需求描述')
    elderly_info = db.Column(db.Text, nullable=True, comment='老人信息')
    verification_code = db.Column(db.String(6), nullable=True, comment='验证码')
    status = db.Column(db.String(20), nullable=False, default='pending', comment='状态：pending(待处理), processed(已处理), cancelled(已取消)')
    remark = db.Column(db.Text, nullable=True, comment='备注')
    create_time = db.Column(db.DateTime, default=datetime.now, comment='创建时间')
    update_time = db.Column(db.DateTime, default=datetime.now, onupdate=datetime.now, comment='更新时间')
    
    def to_dict(self):
        """将对象转换为字典"""
        return {
            'id': self.id,
            'name': self.name,
            'phone': self.phone,
            'address': {
                'province': self.address_province,
                'city': self.address_city,
                'district': self.address_district,
                'detail': self.address_detail
            },
            # 新增字段
            'buju': self.buju,
            'room_info': {
                'type': self.room_type,
                'area': self.room_area,
                'length': self.room_length,
                'width': self.room_width,
                'height': self.room_height,
                'photos': self.room_photos.split(',') if self.room_photos else [],
                'requirements': self.room_requirements
            },
            'service_type': self.service_type,
            'service_need': self.service_need,
            'elderly_info': self.elderly_info,
            'status': self.status,
            'remark': self.remark,
            'create_time': self.create_time.strftime('%Y-%m-%d %H:%M:%S'),
            'update_time': self.update_time.strftime('%Y-%m-%d %H:%M:%S')
        }

class Order(db.Model):
    __tablename__ = 'orders'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True) # 关联到 User 表 (假设 User 表名为 'users')
    name = db.Column(db.String(100), nullable=True)
    phone = db.Column(db.String(20), nullable=True)
    address_province = db.Column(db.String(50), nullable=True) # 地址可以为空，以防万一
    address_city = db.Column(db.String(50), nullable=True)
    address_district = db.Column(db.String(50), nullable=True)
    address_detail = db.Column(db.String(200), nullable=True)
    service_type = db.Column(db.String(100), nullable=True, comment='服务类型')
    total_amount = db.Column(db.Float, nullable=False, default=0.0)
    status = db.Column(db.String(20), nullable=False, default='pending') # 例如: pending, processing, shipped, completed, cancelled
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # 新增字段，存储房型选择信息
    room_type = db.Column(db.String(50), nullable=True, comment='房间类型：bedroom(卧室)、bathroom(卫生间)、kitchen(厨房)等')
    room_layout = db.Column(db.String(50), nullable=True, comment='房间布局，如双人间/单人间/L型/U型等')
    room_style = db.Column(db.String(50), nullable=True, comment='房间风格，如床型结构/厨房结构等二级选择')
    original_images = db.Column(db.Text, nullable=True, comment='用户上传的原始房间照片，多张用逗号分隔')
    layout_selection_id = db.Column(db.Integer, db.ForeignKey('layout_selections.id'), nullable=True, comment='关联的布局选择ID')
    account_id = db.Column(db.Integer, db.ForeignKey('accounts.id'), nullable=True, comment='关联的账户ID')

    # 建立与 OrderItem 的关系 (一对多)
    # cascade="all, delete-orphan" 表示删除 Order 时，其关联的 OrderItem 也会被删除
    items = db.relationship('OrderItem', backref='order', lazy=True, cascade="all, delete-orphan")

    # 建立与 User 的关系 (User 模型关联)
    user = db.relationship('User', backref=db.backref('orders', lazy=True))
    
    # 新建与 Account 和 LayoutSelection 的关系
    account = db.relationship('Account', backref=db.backref('orders', lazy=True))
    # 明确指定外键关系，避免冲突
    layout_selection = db.relationship('LayoutSelection', 
                                     foreign_keys=[layout_selection_id], 
                                     primaryjoin="Order.layout_selection_id == LayoutSelection.id",
                                     backref=db.backref('orders_as_layout', lazy=True))

    def __repr__(self):
        return f'<Order {self.id}>'
        
    def to_dict(self):
        """将订单对象转换为字典，用于API响应"""
        result = {
            'id': self.id,
            'user_id': self.user_id,
            'user_name': self.user.username if self.user else self.name,  # 优先使用关联用户名，否则使用订单中存储的名称
            'name': self.name,
            'phone': self.phone,
            'address_province': self.address_province,
            'address_city': self.address_city,
            'address_district': self.address_district,
            'address_detail': self.address_detail,
            'service': self.service_type,  # 保持与前端命名一致
            'service_type': self.service_type,
            'amount': self.total_amount,  # 保持与前端命名一致
            'total_amount': self.total_amount,
            'status': self.status,
            'create_time': self.created_at.strftime('%Y-%m-%d %H:%M:%S') if self.created_at else None,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S') if self.created_at else None,
            # 添加新字段的响应信息
            'room_type': self.room_type,
            'room_layout': self.room_layout,
            'room_style': self.room_style,
            # 添加房间尺寸信息
            'room_size': None,  # 初始值为None，后面会从layout_selection或账户中获取
            'original_images': self.original_images.split(',') if self.original_images else [],
            'layout_selection_id': self.layout_selection_id,
            'account_id': self.account_id,
            # 添加订单来源信息
            'source_type': 'account' if self.account_id else 'user'
        }
        
        # 添加完整地址字符串方便前端显示
        full_address_parts = [
            self.address_province or '',
            self.address_city or '',
            self.address_district or '',
            self.address_detail or ''
        ]
        result['address'] = ''.join(filter(None, full_address_parts))
        
        # 添加订单项目信息
        if hasattr(self, 'items') and self.items:
            result['items'] = [item.to_dict() for item in self.items]
        else:
            result['items'] = []
        
        # 添加Layout信息，如果存在
        if self.layout_selection:
            result['layout_selection'] = self.layout_selection.to_dict()
            # 从布局选择中提取房间尺寸信息
            if self.layout_selection.room_length and self.layout_selection.room_width:
                size_text = f"{self.layout_selection.room_length}m × {self.layout_selection.room_width}m"
                if self.layout_selection.room_area:
                    size_text += f" ({self.layout_selection.room_area}㎡)"
                result['room_size'] = size_text
                
        return result

class OrderItem(db.Model):
    __tablename__ = 'order_items' # 明确指定表名 (可选但推荐)
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey('orders.id'), nullable=False) # 关联到 Order 表 (使用上面定义的表名 'orders')
    item_type = db.Column(db.String(20), nullable=False) # 'solution' or 'product'
    # 假设 LayoutSelection 和 Product 的主键都是 Integer
    item_id = db.Column(db.Integer, nullable=False) # 对应 LayoutSelection.id 或 Product.id
    item_name = db.Column(db.String(150), nullable=False) # 下单时的名称
    quantity = db.Column(db.Integer, nullable=False, default=1)
    price = db.Column(db.Float, nullable=False) # 下单时的单价
    subtotal = db.Column(db.Float, nullable=False) # quantity * price

    # 外键定义 (可选，但有助于数据库层面强制约束)
    # order = db.relationship('Order', back_populates='items') # 如果 Order 中用了 back_populates

    def __repr__(self):
        return f'<OrderItem {self.id} for Order {self.order_id}>'
        
    def to_dict(self):
        """将订单项目对象转换为字典，用于API响应"""
        return {
            'id': self.id,
            'order_id': self.order_id,
            'item_type': self.item_type,
            'item_id': self.item_id,
            'item_name': self.item_name,
            'quantity': self.quantity,
            'price': self.price,
            'subtotal': self.subtotal
        }

class Product(db.Model):
    __tablename__ = 'products'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150), nullable=False, unique=True)
    description = db.Column(db.Text, nullable=True)
    price = db.Column(db.Float, nullable=False)
    category = db.Column(db.String(50), nullable=True)
    stock = db.Column(db.Integer, default=0)
    image_url = db.Column(db.String(255), nullable=True)
    # 您可以根据需要添加更多字段，例如：
    # brand = db.Column(db.String(100))
    # specifications = db.Column(db.Text) # 例如 JSON 字符串存储规格
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __repr__(self):
        return f'<Product {self.id} - {self.name}>'

class OrderProgress(db.Model):
    __tablename__ = 'order_progress'
    
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    order_id = db.Column(db.Integer, db.ForeignKey('orders.id'), nullable=False)
    content = db.Column(db.String(200), nullable=False)
    time = db.Column(db.DateTime, default=datetime.now)
    
    def to_dict(self):
        return {
            'id': self.id,
            'order_id': self.order_id,
            'content': self.content,
            'time': self.time.strftime('%Y-%m-%d %H:%M:%S')
        }

class LayoutSelection(db.Model):
    __tablename__ = 'layout_selections'
    
    id = db.Column(db.Integer, primary_key=True)
    recognition_type = db.Column(db.String(50))  # e.g., bathroom, bedroom, kitchen
    recognition_confidence = db.Column(db.Float, nullable=True)
    original_image_path = db.Column(db.Text, nullable=True)
    layout_type = db.Column(db.String(100))  # e.g., Standard Layout, Custom Layout
    layout_style = db.Column(db.String(100), nullable=True) # e.g., Modern, Nordic, Chinese
    layout_color = db.Column(db.String(50), nullable=True)
    room_length = db.Column(db.Float, nullable=True)
    room_width = db.Column(db.Float, nullable=True)
    room_height = db.Column(db.Float, nullable=True)
    room_area = db.Column(db.Float, nullable=True)
    special_requirements = db.Column(db.Text, nullable=True)
    budget = db.Column(db.Float, nullable=True)
    preferred_materials = db.Column(db.String(255), nullable=True)
    target_completion_date = db.Column(db.Date, nullable=True)
    is_converted = db.Column(db.Boolean, default=False) # 是否已转换为订单
    related_order_id = db.Column(db.String(50), nullable=True) # 关联的订单ID（老字段，字符串类型）
    order_id = db.Column(db.Integer, db.ForeignKey('orders.id'), nullable=True, comment='关联的订单ID（整型外键）')
    related_account_id = db.Column(db.Integer, db.ForeignKey('accounts.id'), nullable=True) # 关联的账户ID
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True) # 关联的用户ID
    recognition_record_id = db.Column(db.Integer, db.ForeignKey('recognition_records.id'), nullable=True) # 关联的识别记录ID
    create_time = db.Column(db.DateTime, default=datetime.now)
    update_time = db.Column(db.DateTime, default=datetime.now, onupdate=datetime.now)

    # Relationships
    account = db.relationship('Account', backref=db.backref('layout_selections', lazy=True))
    user = db.relationship('User', backref=db.backref('layout_selections', lazy=True))
    # 明确指定外键关系，避免冲突
    order = db.relationship('Order', 
                           foreign_keys=[order_id], 
                           primaryjoin="LayoutSelection.order_id == Order.id",
                           backref=db.backref('linked_layouts', lazy=True))
    
    # Relationship for solutions
    solutions = db.relationship('LayoutSolution', backref='layout', lazy=True, cascade="all, delete-orphan")

    def to_dict(self):
        result = {
            'id': self.id,
            'recognition_type': self.recognition_type,
            'recognition_confidence': self.recognition_confidence,
            'original_image_path': self.original_image_path,
            'layout_type': self.layout_type,
            'layout_style': self.layout_style,
            'layout_color': self.layout_color,
            'room_length': self.room_length,
            'room_width': self.room_width,
            'room_height': self.room_height,
            'room_area': self.room_area,
            'special_requirements': self.special_requirements,
            'budget': self.budget,
            'preferred_materials': self.preferred_materials,
            'target_completion_date': self.target_completion_date.strftime('%Y-%m-%d') if self.target_completion_date else None,
            'is_converted': self.is_converted,
            'related_order_id': self.related_order_id,
            'order_id': self.order_id,
            'related_account_id': self.related_account_id,
            'user_id': self.user_id,
            'recognition_record_id': self.recognition_record_id,
            'create_time': self.create_time.strftime('%Y-%m-%d %H:%M:%S') if self.create_time else None,
            'update_time': self.update_time.strftime('%Y-%m-%d %H:%M:%S') if self.update_time else None
        }
        
        # Add user name if available
        if self.user:
            result['user_name'] = self.user.username
        
        # Add account information if available
        if self.account:
            result['account'] = {
                'id': self.account.id,
                'name': self.account.name,
                'phone': self.account.phone,
                'address_province': self.account.address_province,
                'address_city': self.account.address_city,
                'address_district': self.account.address_district,
                'address_detail': self.account.address_detail
            }
            
        # Add order information if available
        if self.order:
            result['order'] = {
                'id': self.order.id,
                'status': self.order.status
            }
        
        # Add recognition record information if available
        if self.recognition_record_id:
            try:
                # 直接使用SQL查询获取识别记录，避免循环导入
                rec_query = db.session.execute(
                    f"SELECT id, category, confidence, image_path, status FROM recognition_records WHERE id = {self.recognition_record_id}"
                ).fetchone()
                
                if rec_query:
                    result['recognition_info'] = {
                        'category': rec_query.category,
                        'confidence': rec_query.confidence,
                        'image_path': rec_query.image_path,
                        'status': rec_query.status
                    }
            except Exception as e:
                # 处理异常但不中断程序
                print(f"获取识别记录失败: {e}")
        
        return result

class LayoutSolution(db.Model):
    __tablename__ = 'layout_solutions'
    
    id = db.Column(db.Integer, primary_key=True)
    layout_id = db.Column(db.Integer, db.ForeignKey('layout_selections.id'), nullable=False)
    title = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, nullable=False)
    render_image_url = db.Column(db.String(255))
    blueprint_url = db.Column(db.String(255))
    models_url = db.Column(db.String(255), nullable=True)
    price = db.Column(db.Float, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.now)

class RecognitionRecord(db.Model):
    """存储识别记录的模型"""
    __tablename__ = 'recognition_records'
    
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    
    # 用户信息（可以为空，表示未登录或未填写用户）
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True, comment='关联的用户ID')
    user_name = db.Column(db.String(50), nullable=True, comment='用户姓名')
    phone = db.Column(db.String(20), nullable=True, comment='联系电话')
    
    # 识别信息
    category = db.Column(db.String(50), nullable=False, comment='识别的类别：卫生间、卧室、厨房')
    confidence = db.Column(db.Float, nullable=False, comment='识别的置信度')
    image_path = db.Column(db.String(255), nullable=False, comment='识别图片保存路径')
    # image_id字段在数据库中不存在，暂时注释掉
    # image_id = db.Column(db.Integer, db.ForeignKey('images.id'), nullable=True, comment='关联的图片ID')
    
    # 状态信息
    status = db.Column(db.String(20), nullable=False, default='success', comment='识别状态：success, failed, low_confidence')
    
    # 设备和位置信息
    device = db.Column(db.String(100), nullable=True, comment='用户设备信息')
    ip_address = db.Column(db.String(50), nullable=True, comment='用户IP地址')
    location = db.Column(db.String(100), nullable=True, comment='识别位置')
    
    # 附加信息
    account_id = db.Column(db.Integer, db.ForeignKey('accounts.id'), nullable=True, comment='关联的账户ID')
    has_layout_selection = db.Column(db.Boolean, default=False, comment='是否有关联的布局选择')
    layout_selection_id = db.Column(db.Integer, db.ForeignKey('layout_selections.id'), nullable=True, comment='关联的布局选择ID')
    remark = db.Column(db.Text, nullable=True, comment='备注')
    
    # 时间信息
    recognized_at = db.Column(db.DateTime, default=datetime.now, comment='识别时间')
    create_time = db.Column(db.DateTime, default=datetime.now, comment='创建时间')
    update_time = db.Column(db.DateTime, default=datetime.now, onupdate=datetime.now, comment='更新时间')
    
    def to_dict(self):
        """将对象转换为字典"""
        return {
            'id': self.id,
            'user_info': {
                'user_id': self.user_id,
                'user_name': self.user_name,
                'phone': self.phone
            },
            'recognition_info': {
                'category': self.category,
                'confidence': self.confidence,
                'image_path': self.image_path,
                'status': self.status
            },
            'device_info': {
                'device': self.device,
                'ip_address': self.ip_address,
                'location': self.location
            },
            'related_info': {
                'account_id': self.account_id,
                'has_layout_selection': self.has_layout_selection,
                'layout_selection_id': self.layout_selection_id,
                'remark': self.remark
            },
            'time_info': {
                'recognized_at': self.recognized_at.strftime('%Y-%m-%d %H:%M:%S'),
                'create_time': self.create_time.strftime('%Y-%m-%d %H:%M:%S'),
                'update_time': self.update_time.strftime('%Y-%m-%d %H:%M:%S')
            }
        }

class Image(db.Model):
    """存储图片数据的模型"""
    __tablename__ = 'images'
    
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    
    # 图片内容，以二进制形式存储
    data = db.Column(db.LargeBinary, nullable=False, comment='图片二进制数据')
    
    # 图片元信息
    file_name = db.Column(db.String(255), nullable=False, comment='原始文件名')
    file_type = db.Column(db.String(50), nullable=False, comment='文件类型，如image/jpeg, image/png')
    file_size = db.Column(db.Integer, nullable=False, comment='文件大小（字节）')
    
    # 图片路径（可选，用于存储文件系统路径的备份）
    file_path = db.Column(db.String(255), nullable=True, comment='图片在文件系统上的保存路径')
    
    # 关联记录ID（可选）
    recognition_record_id = db.Column(db.Integer, nullable=True, comment='关联的识别记录ID')
    layout_selection_id = db.Column(db.Integer, nullable=True, comment='关联的布局选择ID')
    
    # 元数据
    width = db.Column(db.Integer, nullable=True, comment='图片宽度（像素）')
    height = db.Column(db.Integer, nullable=True, comment='图片高度（像素）')
    
    # 时间信息
    upload_time = db.Column(db.DateTime, default=datetime.now, comment='上传时间')
    create_time = db.Column(db.DateTime, default=datetime.now, comment='创建时间')
    update_time = db.Column(db.DateTime, default=datetime.now, onupdate=datetime.now, comment='更新时间')
    
    def to_dict(self, include_data=False):
        """将对象转换为字典
        
        Args:
            include_data: 是否包含图片二进制数据
        """
        result = {
            'id': self.id,
            'file_info': {
                'file_name': self.file_name,
                'file_type': self.file_type,
                'file_size': self.file_size,
                'width': self.width,
                'height': self.height
            },
            'file_path': self.file_path,
            'relations': {
                'recognition_record_id': self.recognition_record_id,
                'layout_selection_id': self.layout_selection_id
            },
            'upload_time': self.upload_time.strftime('%Y-%m-%d %H:%M:%S'),
            'create_time': self.create_time.strftime('%Y-%m-%d %H:%M:%S'),
            'update_time': self.update_time.strftime('%Y-%m-%d %H:%M:%S')
        }
        
        if include_data:
            # 注意：这会将二进制数据转为Base64，可能导致大量内存使用
            import base64
            result['data'] = base64.b64encode(self.data).decode('utf-8')
            
        return result 

class Favorite(db.Model):
    __tablename__ = 'favorites'
    
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    solution_id = db.Column(db.Integer, db.ForeignKey('layout_solutions.id'), nullable=False)
    create_time = db.Column(db.DateTime, default=datetime.now)
    
    # 关联关系
    user = db.relationship('User', backref=db.backref('favorites', lazy=True))
    solution = db.relationship('LayoutSolution', backref=db.backref('favorited_by', lazy=True))
    
    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'solution_id': self.solution_id,
            'create_time': self.create_time.strftime('%Y-%m-%d %H:%M:%S') if self.create_time else None
        } 