"""
公共工具函数模块
"""
import os
import re
import json
from datetime import datetime, timedelta
import random
import string

def format_datetime(dt, format_str='%Y-%m-%d %H:%M:%S'):
    """格式化日期时间"""
    if dt is None:
        return None
    return dt.strftime(format_str)

def generate_random_string(length=8):
    """生成指定长度的随机字符串"""
    chars = string.ascii_letters + string.digits
    return ''.join(random.choice(chars) for _ in range(length))

def format_solution_details(solution):
    """格式化解决方案详情，用于前端显示"""
    if not solution:
        return {}
    
    result = {
        'id': solution.id,
        'title': solution.title,
        'description': solution.description,
        'image_url': solution.image_url,
        'create_time': format_datetime(solution.create_time),
        'features': []
    }
    
    # 处理特性列表
    if solution.features:
        try:
            if isinstance(solution.features, str):
                result['features'] = json.loads(solution.features)
            else:
                result['features'] = solution.features
        except:
            result['features'] = []
    
    return result

def get_solutions_by_layout(layout_style, room_type, length, width, height):
    # 这里实现根据布局风格查询方案的逻辑
    # 现在返回示例数据
    solutions = [
        {
            'id': 1,
            'title': f'{room_type} {layout_style}风格方案一',
            'description': '这是一个简约而不简单的方案，适合大多数家庭。',
            'price': 15800,
            'image': '/static/images/solution1.jpg',
            'specs': {
                '房间尺寸': f'{length}m × {width}m × {height}m',
                '适用风格': layout_style,
                '主要材料': '实木、瓷砖',
                '预计工期': '15天'
            }
        },
        {
            'id': 2,
            'title': f'{room_type} {layout_style}风格方案二',
            'description': '豪华定制方案，使用高端材料，提供更好的使用体验。',
            'price': 22500,
            'image': '/static/images/solution2.jpg',
            'specs': {
                '房间尺寸': f'{length}m × {width}m × {height}m',
                '适用风格': layout_style,
                '主要材料': '进口实木、天然大理石',
                '预计工期': '20天'
            }
        },
        {
            'id': 3,
            'title': f'{room_type} {layout_style}风格方案三',
            'description': '经济实用方案，价格实惠但不失品质。',
            'price': 9800,
            'image': '/static/images/solution3.jpg',
            'specs': {
                '房间尺寸': f'{length}m × {width}m × {height}m',
                '适用风格': layout_style,
                '主要材料': '板材、瓷砖',
                '预计工期': '10天'
            }
        }
    ]
    
    return solutions

def get_solution_by_id(solution_id):
    """
    根据ID获取单个方案的详细信息
    """
    # 注意：在实际应用中，这里应该从数据库中查询
    # 现在返回示例数据
    solutions = [
        {
            'id': 1,
            'title': '现代简约风格浴室方案一',
            'description': '这是一个简约而不简单的方案，适合大多数家庭。采用简洁的线条和实用的空间布局，打造舒适实用的浴室空间。',
            'price': 15800,
            'image': '/static/images/solution1.jpg',
            'detail_images': ['/static/images/solution1.jpg', '/static/images/solution2.jpg', '/static/images/solution3.jpg'],
            'specs': {
                '房间尺寸': '3.5m × 2.2m × 2.4m',
                '适用风格': '现代简约',
                '主要材料': '实木、瓷砖',
                '预计工期': '15天'
            },
            'features': [
                '节省空间的悬挂式洗脸盆',
                '防滑地面处理',
                '大型镜柜，提供充足收纳空间',
                '节水型马桶',
                '高品质淋浴设备'
            ],
            'materials': [
                {'name': '墙面瓷砖', 'brand': '东鹏瓷砖', 'specs': '300x600mm'},
                {'name': '地面瓷砖', 'brand': '冠军瓷砖', 'specs': '600x600mm防滑'},
                {'name': '浴室柜', 'brand': '欧派', 'specs': '实木框架'},
                {'name': '马桶', 'brand': '科勒', 'specs': '智能节水型'}
            ]
        },
        {
            'id': 2,
            'title': '现代简约风格浴室方案二',
            'description': '豪华定制方案，使用高端材料，提供更好的使用体验。融合现代工艺与豪华材质，打造尊贵浴室空间。',
            'price': 22500,
            'image': '/static/images/solution2.jpg',
            'detail_images': ['/static/images/solution2.jpg', '/static/images/solution1.jpg', '/static/images/solution3.jpg'],
            'specs': {
                '房间尺寸': '3.5m × 2.2m × 2.4m',
                '适用风格': '现代简约',
                '主要材料': '进口实木、天然大理石',
                '预计工期': '20天'
            },
            'features': [
                '大理石洗漱台面',
                '独立式浴缸',
                '高端淋浴设备',
                '双盆设计',
                '智能照明系统',
                '地暖系统'
            ],
            'materials': [
                {'name': '墙面材料', 'brand': '意大利进口瓷砖', 'specs': '600x900mm'},
                {'name': '地面材料', 'brand': '进口大理石', 'specs': '定制尺寸'},
                {'name': '浴室柜', 'brand': '德国柏丽', 'specs': '实木定制'},
                {'name': '马桶', 'brand': 'TOTO', 'specs': '智能一体式'}
            ]
        },
        {
            'id': 3,
            'title': '现代简约风格浴室方案三',
            'description': '经济实用方案，价格实惠但不失品质。精心设计每一个细节，让有限的预算发挥最大价值。',
            'price': 9800,
            'image': '/static/images/solution3.jpg',
            'detail_images': ['/static/images/solution3.jpg', '/static/images/solution1.jpg', '/static/images/solution2.jpg'],
            'specs': {
                '房间尺寸': '3.5m × 2.2m × 2.4m',
                '适用风格': '现代简约',
                '主要材料': '板材、瓷砖',
                '预计工期': '10天'
            },
            'features': [
                '紧凑型设计',
                '多功能浴室柜',
                '标准淋浴设备',
                '节能LED照明',
                '实用收纳空间'
            ],
            'materials': [
                {'name': '墙面瓷砖', 'brand': '马可波罗', 'specs': '300x450mm'},
                {'name': '地面瓷砖', 'brand': '简一', 'specs': '500x500mm防滑'},
                {'name': '浴室柜', 'brand': '箭牌', 'specs': '环保板材'},
                {'name': '马桶', 'brand': '法恩莎', 'specs': '节水型'}
            ]
        }
    ]
    
    for solution in solutions:
        if solution['id'] == solution_id:
            return solution
    
    return None 