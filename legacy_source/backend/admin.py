from flask import Blueprint, request, jsonify, render_template, session, redirect, url_for
import os
import platform
import psutil
import time
from datetime import datetime, timedelta
from functools import wraps
import logging

# 创建蓝图
admin_bp = Blueprint('admin', __name__, url_prefix='/admin')

# 管理员账号 (实际应用中应使用数据库存储)
ADMIN_USERS = {
    'admin': {
        'password': 'admin123',
        'role': 'admin',
        'name': '管理员',
        'last_login': None
    },
    'operator': {
        'password': 'operator123',
        'role': 'operator',
        'name': '操作员',
        'last_login': None
    }
}

# 系统角色 (实际应用中应使用数据库存储)
ROLES = {
    'admin': {
        'name': '管理员',
        'description': '系统管理员，拥有所有权限',
        'created_at': datetime(2024, 5, 1, 0, 0, 0),
        'permissions': {
            'userManagement': {
                'view': True,
                'add': True,
                'edit': True,
                'delete': True
            },
            'recognitionManagement': {
                'recordView': True,
                'recordDelete': True,
                'modelView': True,
                'modelUpdate': True
            },
            'systemMonitoring': {
                'logView': True,
                'monitorView': True
            }
        }
    },
    'operator': {
        'name': '操作员',
        'description': '普通操作员，有基本操作权限',
        'created_at': datetime(2024, 5, 1, 0, 0, 0),
        'permissions': {
            'userManagement': {
                'view': True,
                'add': False,
                'edit': False,
                'delete': False
            },
            'recognitionManagement': {
                'recordView': True,
                'recordDelete': False,
                'modelView': True,
                'modelUpdate': False
            },
            'systemMonitoring': {
                'logView': True,
                'monitorView': True
            }
        }
    },
    'guest': {
        'name': '访客',
        'description': '访客账号，仅有查看权限',
        'created_at': datetime(2024, 5, 1, 0, 0, 0),
        'permissions': {
            'userManagement': {
                'view': True,
                'add': False,
                'edit': False,
                'delete': False
            },
            'recognitionManagement': {
                'recordView': True,
                'recordDelete': False,
                'modelView': True,
                'modelUpdate': False
            },
            'systemMonitoring': {
                'logView': False,
                'monitorView': False
            }
        }
    }
}

# 认证日志
AUTH_LOG = []

# 操作日志
OPERATION_LOG = []

# 识别记录 (模拟数据)
RECOGNITION_RECORDS = [
    {
        'id': 1,
        'user': '张三',
        'phone': '13812345678',
        'category': '卧室',
        'confidence': 0.92,
        'image_path': '/static/images/records/bedroom_1.jpg',
        'recognized_at': datetime(2024, 5, 18, 10, 30, 45),
        'status': 'success',
        'device': 'iPhone 13',
        'location': '北京市海淀区'
    },
    {
        'id': 2,
        'user': '李四',
        'phone': '13912345678',
        'category': '厨房',
        'confidence': 0.88,
        'image_path': '/static/images/records/kitchen_1.jpg',
        'recognized_at': datetime(2024, 5, 18, 11, 20, 15),
        'status': 'success',
        'device': 'Xiaomi 13',
        'location': '北京市朝阳区'
    },
    {
        'id': 3,
        'user': '王五',
        'phone': '13712345678',
        'category': '卫生间',
        'confidence': 0.79,
        'image_path': '/static/images/records/bathroom_1.jpg',
        'recognized_at': datetime(2024, 5, 17, 16, 45, 30),
        'status': 'success',
        'device': 'Huawei P40',
        'location': '上海市浦东新区'
    },
    {
        'id': 4,
        'user': '赵六',
        'phone': '13612345678',
        'category': '卧室',
        'confidence': 0.95,
        'image_path': '/static/images/records/bedroom_2.jpg',
        'recognized_at': datetime(2024, 5, 17, 14, 10, 25),
        'status': 'success',
        'device': 'OPPO Find X5',
        'location': '广州市天河区'
    },
    {
        'id': 5,
        'user': '钱七',
        'phone': '13512345678',
        'category': '厨房',
        'confidence': 0.66,
        'image_path': '/static/images/records/kitchen_2.jpg',
        'recognized_at': datetime(2024, 5, 16, 9, 5, 10),
        'status': 'low_confidence',
        'device': 'vivo X80',
        'location': '深圳市南山区'
    },
    {
        'id': 6,
        'user': '孙八',
        'phone': '13412345678',
        'category': '卫生间',
        'confidence': 0.91,
        'image_path': '/static/images/records/bathroom_2.jpg',
        'recognized_at': datetime(2024, 5, 16, 17, 30, 40),
        'status': 'success',
        'device': 'iPhone 14 Pro',
        'location': '成都市武侯区'
    },
    {
        'id': 7,
        'user': '周九',
        'phone': '13312345678',
        'category': '卧室',
        'confidence': 0.45,
        'image_path': '/static/images/records/bedroom_3.jpg',
        'recognized_at': datetime(2024, 5, 15, 20, 25, 35),
        'status': 'failed',
        'device': 'Samsung S22',
        'location': '武汉市洪山区'
    },
    {
        'id': 8,
        'user': '吴十',
        'phone': '13212345678',
        'category': '厨房',
        'confidence': 0.87,
        'image_path': '/static/images/records/kitchen_3.jpg',
        'recognized_at': datetime(2024, 5, 15, 13, 15, 20),
        'status': 'success',
        'device': 'Xiaomi 12',
        'location': '南京市鼓楼区'
    }
]

# 装饰器：需要登录
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'admin_user' not in session:
            return redirect(url_for('admin.login'))
        return f(*args, **kwargs)
    return decorated_function

# 装饰器：需要管理员权限
def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'admin_user' not in session:
            return redirect(url_for('admin.login'))
        if session.get('admin_role') != 'admin':
            return jsonify({
                'error': '需要管理员权限'
            }), 403
        return f(*args, **kwargs)
    return decorated_function

# 记录操作日志
def log_operation(operation_type, description, user=None):
    if not user and 'admin_user' in session:
        user = session['admin_user']
    
    OPERATION_LOG.append({
        'timestamp': datetime.now(),
        'type': operation_type,
        'description': description,
        'user': user,
        'ip': request.remote_addr
    })

# 登录页面
@admin_bp.route('/login')
def login():
    if 'admin_user' in session:
        return redirect(url_for('admin.index'))
    return render_template('admin/login.html')

# 管理后台首页
@admin_bp.route('/')
@admin_bp.route('/index')
@login_required
def index():
    return render_template('admin/index.html')

# 用户管理页面
@admin_bp.route('/users')
@login_required
def users():
    return render_template('admin/users.html')

# 角色管理页面
@admin_bp.route('/roles')
@login_required
def roles():
    return render_template('admin/roles.html')

# 识别记录页面
@admin_bp.route('/records')
@login_required
def records():
    return render_template('admin/records.html')

# 模型管理页面
@admin_bp.route('/models')
@login_required
def models():
    return render_template('admin/models.html')

# 系统日志页面
@admin_bp.route('/logs')
@login_required
def logs():
    return render_template('admin/logs.html')

# 个人信息页面
@admin_bp.route('/profile')
@login_required
def profile():
    return render_template('admin/profile.html')

# 系统设置页面
@admin_bp.route('/settings')
@login_required
def settings():
    return render_template('admin/settings.html')

# ======== API 接口 ========

# 管理员登录API
@admin_bp.route('/api/login', methods=['POST'])
def api_login():
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')
    remember_me = data.get('remember_me', False)
    
    if not username or not password:
        return jsonify({
            'error': '请提供用户名和密码'
        }), 400
    
    if username not in ADMIN_USERS or ADMIN_USERS[username]['password'] != password:
        # 记录失败登录
        AUTH_LOG.append({
            'timestamp': datetime.now(),
            'username': username,
            'action': 'login_failed',
            'ip': request.remote_addr
        })
        
        return jsonify({
            'error': '用户名或密码错误'
        }), 401
    
    # 登录成功
    session['admin_user'] = username
    session['admin_role'] = ADMIN_USERS[username]['role']
    session['admin_name'] = ADMIN_USERS[username]['name']
    
    if remember_me:
        # 设置会话有效期为30天
        session.permanent = True
        admin_bp.permanent_session_lifetime = timedelta(days=30)
    
    # 更新最后登录时间
    ADMIN_USERS[username]['last_login'] = datetime.now()
    
    # 记录成功登录
    AUTH_LOG.append({
        'timestamp': datetime.now(),
        'username': username,
        'action': 'login_success',
        'ip': request.remote_addr
    })
    
    return jsonify({
        'success': True,
        'message': '登录成功'
    })

# 退出登录API
@admin_bp.route('/api/logout', methods=['POST'])
def api_logout():
    if 'admin_user' in session:
        username = session['admin_user']
        session.pop('admin_user', None)
        session.pop('admin_role', None)
        session.pop('admin_name', None)
        
        # 记录退出登录
        AUTH_LOG.append({
            'timestamp': datetime.now(),
            'username': username,
            'action': 'logout',
            'ip': request.remote_addr
        })
    
    return jsonify({
        'success': True,
        'message': '已退出登录'
    })

# 仪表盘数据API
@admin_bp.route('/api/dashboard', methods=['GET'])
@login_required
def api_dashboard():
    # 获取系统信息
    cpu_percent = psutil.cpu_percent(interval=0.1)
    memory_info = psutil.virtual_memory()
    memory_usage = f"{memory_info.used / (1024**3):.1f}GB / {memory_info.total / (1024**3):.1f}GB"
    
    # 获取系统运行时间
    boot_time = datetime.fromtimestamp(psutil.boot_time())
    uptime = datetime.now() - boot_time
    days, remainder = divmod(uptime.total_seconds(), 86400)
    hours, remainder = divmod(remainder, 3600)
    minutes, _ = divmod(remainder, 60)
    uptime_str = f"{int(days)}天 {int(hours)}小时 {int(minutes)}分钟"
    
    # 模拟识别数据统计
    recent_records = []
    for i in range(5):
        record = {
            'id': i + 1,
            'category': ['卧室', '厨房', '卫生间'][i % 3],
            'time': ['10分钟前', '25分钟前', '1小时前', '2小时前', '3小时前'][i],
            'user': ['张三', '李四', '王五', '赵六', '钱七'][i]
        }
        recent_records.append(record)
    
    return jsonify({
        'total_users': len(session.get('users_db', {})),
        'total_records': len(RECOGNITION_RECORDS),
        'total_visits': 256,  # 模拟数据
        'server_load': cpu_percent,
        'os_info': f"{platform.system()} {platform.release()}",
        'python_version': platform.python_version(),
        'cpu_usage': cpu_percent,
        'memory_usage': memory_usage,
        'uptime': uptime_str,
        'current_model': 'ResNet50',
        'model_accuracy': 95.7,
        'avg_recognition_time': 0.8,
        'last_update_time': '2023-06-15 14:30:22',
        'model_status': '正常',
        'recent_records': recent_records
    })

# 获取用户列表API
@admin_bp.route('/api/users', methods=['GET'])
@login_required
def api_get_users():
    # 从全局用户字典中获取用户数据
    users_db = session.get('users_db', {})
    
    # 格式化用户数据
    users_list = []
    for phone, user_info in users_db.items():
        users_list.append({
            'phone': phone,
            'register_time': user_info.get('register_time').strftime('%Y-%m-%d %H:%M:%S') if user_info.get('register_time') else None,
            'last_login': user_info.get('last_login').strftime('%Y-%m-%d %H:%M:%S') if user_info.get('last_login') else None
        })
    
    return jsonify({
        'total': len(users_list),
        'users': users_list
    })

# 获取管理员列表API
@admin_bp.route('/api/admins', methods=['GET'])
@admin_required
def api_get_admins():
    admins_list = []
    for username, admin_info in ADMIN_USERS.items():
        admins_list.append({
            'username': username,
            'role': admin_info['role'],
            'name': admin_info['name'],
            'last_login': admin_info['last_login'].strftime('%Y-%m-%d %H:%M:%S') if admin_info['last_login'] else None
        })
    
    return jsonify({
        'total': len(admins_list),
        'admins': admins_list
    })

# 添加管理员API
@admin_bp.route('/api/admins', methods=['POST'])
@admin_required
def api_add_admin():
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')
    name = data.get('name')
    role = data.get('role', 'operator')
    
    if not username or not password or not name:
        return jsonify({
            'error': '请提供完整的管理员信息'
        }), 400
    
    if username in ADMIN_USERS:
        return jsonify({
            'error': '用户名已存在'
        }), 400
    
    ADMIN_USERS[username] = {
        'password': password,
        'role': role,
        'name': name,
        'last_login': None
    }
    
    log_operation('admin_create', f'创建了管理员: {username}')
    
    return jsonify({
        'success': True,
        'message': '添加管理员成功'
    })

# 获取角色列表API
@admin_bp.route('/api/roles', methods=['GET'])
@login_required
def api_get_roles():
    roles_list = []
    for role_id, role_info in ROLES.items():
        roles_list.append({
            'id': role_id,
            'name': role_info['name'],
            'description': role_info['description'],
            'created_at': role_info['created_at'].strftime('%Y-%m-%d %H:%M:%S')
        })
    
    return jsonify({
        'total': len(roles_list),
        'roles': roles_list
    })

# 获取角色权限API
@admin_bp.route('/api/roles/<role_id>/permissions', methods=['GET'])
@login_required
def api_get_role_permissions(role_id):
    if role_id not in ROLES:
        return jsonify({
            'error': '角色不存在'
        }), 404
    
    return jsonify({
        'success': True,
        'role_id': role_id,
        'role_name': ROLES[role_id]['name'],
        'permissions': ROLES[role_id]['permissions']
    })

# 更新角色权限API
@admin_bp.route('/api/roles/<role_id>/permissions', methods=['PUT'])
@admin_required
def api_update_role_permissions(role_id):
    if role_id not in ROLES:
        return jsonify({
            'error': '角色不存在'
        }), 404
    
    data = request.get_json()
    permissions = data.get('permissions')
    
    if not permissions:
        return jsonify({
            'error': '未提供权限数据'
        }), 400
    
    ROLES[role_id]['permissions'] = permissions
    
    log_operation('role_permissions_update', f'更新了角色权限: {ROLES[role_id]["name"]}')
    
    return jsonify({
        'success': True,
        'message': '角色权限更新成功'
    })

# 添加/更新角色API
@admin_bp.route('/api/roles', methods=['POST'])
@admin_required
def api_add_role():
    data = request.get_json()
    role_id = data.get('id')
    name = data.get('name')
    description = data.get('description')
    
    if not name or not description:
        return jsonify({
            'error': '请提供完整的角色信息'
        }), 400
    
    # 如果没有提供ID，生成一个
    if not role_id:
        role_id = name.lower().replace(' ', '_')
    
    # 检查ID是否已存在（更新模式除外）
    is_update = role_id in ROLES
    
    ROLES[role_id] = {
        'name': name,
        'description': description,
        'created_at': ROLES.get(role_id, {}).get('created_at', datetime.now()),
        'permissions': ROLES.get(role_id, {}).get('permissions', {
            'userManagement': {
                'view': True,
                'add': False,
                'edit': False,
                'delete': False
            },
            'recognitionManagement': {
                'recordView': True,
                'recordDelete': False,
                'modelView': True,
                'modelUpdate': False
            },
            'systemMonitoring': {
                'logView': False,
                'monitorView': False
            }
        })
    }
    
    action = '更新' if is_update else '创建'
    log_operation(f'role_{action}', f'{action}了角色: {name}')
    
    return jsonify({
        'success': True,
        'message': f'角色{action}成功',
        'role_id': role_id
    })

# 获取日志API
@admin_bp.route('/api/logs', methods=['GET'])
@admin_required
def api_get_logs():
    log_type = request.args.get('type', 'operation')
    
    if log_type == 'auth':
        logs = AUTH_LOG
    else:
        logs = OPERATION_LOG
    
    # 格式化日志数据
    formatted_logs = []
    for log in logs:
        formatted_log = log.copy()
        formatted_log['timestamp'] = formatted_log['timestamp'].strftime('%Y-%m-%d %H:%M:%S')
        formatted_logs.append(formatted_log)
    
    return jsonify({
        'total': len(formatted_logs),
        'logs': formatted_logs
    })

# 获取识别记录API
@admin_bp.route('/api/recognition-records', methods=['GET'])
@login_required
def api_recognition_records():
    # 获取查询参数
    page = int(request.args.get('page', 1))
    limit = int(request.args.get('limit', 10))
    category = request.args.get('category')
    status = request.args.get('status')
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    keyword = request.args.get('keyword', '').lower()
    
    # 过滤记录
    filtered_records = RECOGNITION_RECORDS.copy()
    
    if category:
        filtered_records = [r for r in filtered_records if r['category'] == category]
    
    if status:
        filtered_records = [r for r in filtered_records if r['status'] == status]
    
    if start_date:
        start_datetime = datetime.strptime(start_date, '%Y-%m-%d')
        filtered_records = [r for r in filtered_records if r['recognized_at'] >= start_datetime]
    
    if end_date:
        end_datetime = datetime.strptime(end_date, '%Y-%m-%d') + timedelta(days=1)  # 包含结束日期
        filtered_records = [r for r in filtered_records if r['recognized_at'] <= end_datetime]
    
    if keyword:
        filtered_records = [r for r in filtered_records if 
                          keyword in r['user'].lower() or 
                          keyword in r['category'].lower() or 
                          keyword in r['phone'].lower() or 
                          keyword in r['location'].lower()]
    
    # 排序（按识别时间倒序）
    filtered_records.sort(key=lambda x: x['recognized_at'], reverse=True)
    
    # 计算分页
    total = len(filtered_records)
    start_idx = (page - 1) * limit
    end_idx = min(start_idx + limit, total)
    paginated_records = filtered_records[start_idx:end_idx]
    
    # 格式化输出
    formatted_records = []
    for record in paginated_records:
        formatted_record = record.copy()
        formatted_record['recognized_at'] = formatted_record['recognized_at'].strftime('%Y-%m-%d %H:%M:%S')
        formatted_record['confidence'] = f"{formatted_record['confidence'] * 100:.1f}%"
        formatted_records.append(formatted_record)
    
    return jsonify({
        'total': total,
        'page': page,
        'limit': limit,
        'pages': (total + limit - 1) // limit,
        'records': formatted_records
    })

# 获取单个识别记录API
@admin_bp.route('/api/recognition-records/<int:record_id>', methods=['GET'])
@login_required
def api_get_recognition_record(record_id):
    # 查找记录
    record = next((r for r in RECOGNITION_RECORDS if r['id'] == record_id), None)
    
    if not record:
        return jsonify({
            'error': '识别记录不存在'
        }), 404
    
    # 格式化输出
    formatted_record = record.copy()
    formatted_record['recognized_at'] = formatted_record['recognized_at'].strftime('%Y-%m-%d %H:%M:%S')
    formatted_record['confidence'] = f"{formatted_record['confidence'] * 100:.1f}%"
    
    return jsonify({
        'success': True,
        'record': formatted_record
    })

# 删除识别记录API
@admin_bp.route('/api/recognition-records/<int:record_id>', methods=['DELETE'])
@login_required
def api_delete_recognition_record(record_id):
    # 检查用户是否有删除权限
    if session.get('admin_role') != 'admin':
        role_id = session.get('admin_role')
        if role_id not in ROLES or not ROLES[role_id]['permissions']['recognitionManagement']['recordDelete']:
            return jsonify({
                'error': '没有足够的权限执行此操作'
            }), 403
    
    # 查找记录
    record_index = next((i for i, r in enumerate(RECOGNITION_RECORDS) if r['id'] == record_id), None)
    
    if record_index is None:
        return jsonify({
            'error': '识别记录不存在'
        }), 404
    
    # 删除记录
    deleted_record = RECOGNITION_RECORDS.pop(record_index)
    
    # 记录操作日志
    log_operation('record_delete', f'删除了识别记录: ID={record_id}, 用户={deleted_record["user"]}, 类别={deleted_record["category"]}')
    
    return jsonify({
        'success': True,
        'message': '识别记录删除成功'
    })

# 批量删除识别记录API
@admin_bp.route('/api/recognition-records/batch-delete', methods=['POST'])
@login_required
def api_batch_delete_recognition_records():
    # 检查用户是否有删除权限
    if session.get('admin_role') != 'admin':
        role_id = session.get('admin_role')
        if role_id not in ROLES or not ROLES[role_id]['permissions']['recognitionManagement']['recordDelete']:
            return jsonify({
                'error': '没有足够的权限执行此操作'
            }), 403
    
    data = request.get_json()
    record_ids = data.get('record_ids', [])
    
    if not record_ids:
        return jsonify({
            'error': '未提供记录ID'
        }), 400
    
    # 删除记录
    deleted_count = 0
    for record_id in record_ids:
        record_index = next((i for i, r in enumerate(RECOGNITION_RECORDS) if r['id'] == record_id), None)
        if record_index is not None:
            RECOGNITION_RECORDS.pop(record_index)
            deleted_count += 1
    
    # 记录操作日志
    log_operation('record_batch_delete', f'批量删除了{deleted_count}条识别记录')
    
    return jsonify({
        'success': True,
        'message': f'成功删除{deleted_count}条识别记录',
        'deleted_count': deleted_count
    })

# 获取识别统计数据API
@admin_bp.route('/api/recognition-statistics', methods=['GET'])
@login_required
def api_recognition_statistics():
    # 按类别统计
    category_stats = {}
    for record in RECOGNITION_RECORDS:
        category = record['category']
        if category not in category_stats:
            category_stats[category] = 0
        category_stats[category] += 1
    
    # 按状态统计
    status_stats = {}
    for record in RECOGNITION_RECORDS:
        status = record['status']
        if status not in status_stats:
            status_stats[status] = 0
        status_stats[status] += 1
    
    # 按日期统计
    date_stats = {}
    for record in RECOGNITION_RECORDS:
        date_str = record['recognized_at'].strftime('%Y-%m-%d')
        if date_str not in date_stats:
            date_stats[date_str] = 0
        date_stats[date_str] += 1
    
    # 按信心值统计
    confidence_ranges = {
        '90-100%': 0,
        '80-90%': 0,
        '70-80%': 0,
        '60-70%': 0,
        '<60%': 0
    }
    
    for record in RECOGNITION_RECORDS:
        confidence = record['confidence'] * 100
        if confidence >= 90:
            confidence_ranges['90-100%'] += 1
        elif confidence >= 80:
            confidence_ranges['80-90%'] += 1
        elif confidence >= 70:
            confidence_ranges['70-80%'] += 1
        elif confidence >= 60:
            confidence_ranges['60-70%'] += 1
        else:
            confidence_ranges['<60%'] += 1
    
    return jsonify({
        'success': True,
        'total': len(RECOGNITION_RECORDS),
        'category_stats': category_stats,
        'status_stats': status_stats,
        'date_stats': date_stats,
        'confidence_stats': confidence_ranges
    })

# 测试API
@admin_bp.route('/api/test', methods=['GET'])
def api_test():
    return jsonify({
        'success': True,
        'message': '后台管理API正常'
    })

# 获取当前模型信息API
@admin_bp.route('/api/model/current', methods=['GET'])
@login_required
def api_get_current_model():
    return jsonify({
        'success': True,
        'model': {
            'name': 'ResNet50',
            'version': 'v1.0.5',
            'deployed_at': '2024-05-15 14:30:22',
            'size': '98.7 MB',
            'status': '正常',
            'last_update': '30天前',
            'accuracy': 95.7,
            'avg_time': 0.8
        }
    })

# 获取模型历史版本API
@admin_bp.route('/api/model/history', methods=['GET'])
@login_required
def api_get_model_history():
    return jsonify({
        'success': True,
        'history': [
            {
                'version': 'v1.0.5',
                'name': 'ResNet50',
                'deployed_at': '2024-05-15 14:30:22',
                'accuracy': 95.7,
                'status': 'current'
            },
            {
                'version': 'v1.0.4',
                'name': 'ResNet50',
                'deployed_at': '2024-04-18 10:15:37',
                'accuracy': 94.2,
                'status': 'historical'
            },
            {
                'version': 'v1.0.3',
                'name': 'ResNet50',
                'deployed_at': '2024-03-05 16:42:51',
                'accuracy': 93.8,
                'status': 'historical'
            },
            {
                'version': 'v1.0.2',
                'name': 'ResNet50',
                'deployed_at': '2024-02-12 09:23:15',
                'accuracy': 91.5,
                'status': 'historical'
            },
            {
                'version': 'v1.0.1',
                'name': 'ResNet50',
                'deployed_at': '2024-01-20 15:10:33',
                'accuracy': 89.3,
                'status': 'historical'
            }
        ]
    })

# 切换模型版本API
@admin_bp.route('/api/model/activate/<version>', methods=['POST'])
@login_required
def api_activate_model(version):
    # 检查用户是否有权限更新模型
    if session.get('admin_role') != 'admin':
        role_id = session.get('admin_role')
        if role_id not in ROLES or not ROLES[role_id]['permissions']['recognitionManagement']['modelUpdate']:
            return jsonify({
                'error': '没有足够的权限执行此操作'
            }), 403
    
    # 记录操作日志
    log_operation('model_activate', f'激活模型版本: {version}')
    
    # 实际应用中，这里应该有激活模型的逻辑
    
    return jsonify({
        'success': True,
        'message': f'成功激活模型版本 {version}'
    })

# 上传新模型API
@admin_bp.route('/api/model/upload', methods=['POST'])
@login_required
def api_upload_model():
    # 检查用户是否有权限更新模型
    if session.get('admin_role') != 'admin':
        role_id = session.get('admin_role')
        if role_id not in ROLES or not ROLES[role_id]['permissions']['recognitionManagement']['modelUpdate']:
            return jsonify({
                'error': '没有足够的权限执行此操作'
            }), 403
    
    # 实际应用中，这里应该有处理模型文件上传的逻辑
    
    # 记录操作日志
    log_operation('model_upload', '上传了新模型文件')
    
    return jsonify({
        'success': True,
        'message': '模型上传成功'
    })

# 获取模型性能指标API
@admin_bp.route('/api/model/metrics/<version>', methods=['GET'])
@login_required
def api_get_model_metrics(version):
    # 模拟数据，实际应用中应从数据库或文件中获取
    metrics = {
        'accuracy': 95.7,
        'precision': 94.2,
        'recall': 93.8,
        'f1_score': 94.0,
        'avg_inference_time': 0.8,
        'class_accuracy': {
            '卧室': 96.3,
            '厨房': 95.1,
            '卫生间': 94.8
        },
        'confusion_matrix': [
            [96.3, 2.1, 1.6],
            [3.4, 95.1, 1.5],
            [2.7, 2.5, 94.8]
        ]
    }
    
    return jsonify({
        'success': True,
        'version': version,
        'metrics': metrics
    })

# 获取动态模型信息API
@admin_bp.route('/api/model-info', methods=['GET'])
@login_required
def get_model_info():
    # 获取当前时间
    current_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    
    # 返回模型信息，包括当前时间戳
    return jsonify({
        'success': True,
        'model': {
            'name': 'ResNet50',
            'version': 'v2.5.0',
            'size': '98.7 MB',
            'status': 'online',
            'accuracy': '96.8%',
            'avg_recognition_time': '0.82s',
            'online_time': current_time,
            'features': [
                '改进的卷积层结构',
                '优化的池化操作',
                '增强的特征提取能力',
                '更高的识别准确率',
                '更快的推理速度'
            ],
            'performance_metrics': {
                'precision': 96.5,
                'recall': 97.1,
                'f1_score': 96.8
            }
        }
    }) 