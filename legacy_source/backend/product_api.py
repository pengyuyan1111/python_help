from flask import Blueprint, jsonify
import pyodbc

# 创建一个Blueprint
product_api = Blueprint('product_api', __name__)

# 数据库连接配置
DB_CONFIG = {
    'driver': 'SQL Server',
    'server': 'localhost',
    'database': 'GagaxinDB',
    'trusted_connection': 'yes'
}

def get_db_connection():
    """创建数据库连接"""
    conn_str = (
        f"DRIVER={{{DB_CONFIG['driver']}}};"
        f"SERVER={DB_CONFIG['server']};"
        f"DATABASE={DB_CONFIG['database']};"
        f"Trusted_Connection={DB_CONFIG['trusted_connection']};"
    )
    try:
        return pyodbc.connect(conn_str)
    except pyodbc.Error as e:
        print(f"数据库连接错误: {str(e)}")
        return None

@product_api.route('/api/products/all', methods=['GET'])
def get_all_products():
    """获取所有分类的产品列表"""
    try:
        conn = get_db_connection()
        if not conn:
            return jsonify({'success': False, 'message': '数据库连接失败'}), 500

        cursor = conn.cursor()
        
        # 定义所有表名
        tables = [
            ('dbo.助听器$', 1),
            ('dbo.护理床', 2),
            ('dbo.fushou', 3),
            ('dbo.轮椅', 4),
            ('dbo.fanghuadian', 5),
            ('dbo.jiaju', 6),
            ('dbo.jinjihujiao', 7),
            ('dbo.818fushouzuhe', 8),
            ('dbo.podao', 9),
            ('dbo.hulichuang', 10),
            ('dbo.qita', 11)
        ]
        
        all_products = []
        product_id_counter = 0
        
        # 遍历所有表获取数据
        for table_name, category_id in tables:
            try:
                query = """
                    SELECT 
                        产品图片 as image, 
                        产品名称 as name,
                        单位 as unit,
                        数量 as quantity,
                        单价 as unit_price,
                        金额 as total_amount,
                        参数 as parameter,
                        备注 as remark,
                        model_url as model_url,
                        category as category
                    FROM {}
                """.format(table_name)
                
                cursor.execute(query)
                
                # 获取所有列名
                columns = [column[0] for column in cursor.description]
                
                # 构建产品列表
                for row in cursor.fetchall():
                    product_data = {}
                    for i, value in enumerate(row):
                        col_name = columns[i].lower()
                        # 将 None 值转换为空字符串
                        if col_name == 'unit_price' or col_name == 'total_amount':
                            # 对于价格字段，确保是数字格式
                            try:
                                product_data[col_name] = float(value) if value is not None else 0.0
                            except (ValueError, TypeError):
                                product_data[col_name] = 0.0
                        # 将 image 字段确保为字符串并去除首尾空格
                        elif col_name == 'image':
                             product_data[col_name] = str(value).strip() if value is not None else ''
                        else:
                            product_data[col_name] = str(value) if value is not None else ''
                    
                    # 为每个产品添加唯一的ID
                    product_data['unique_id'] = f"all-{product_id_counter}"
                    product_id_counter += 1
                    
                    all_products.append(product_data)
                    
            except Exception as e:
                print(f"获取表 {table_name} 数据时出错: {str(e)}")
                continue

        cursor.close()
        conn.close()

        print(f"成功获取到 {len(all_products)} 条产品数据")
        return jsonify({
            'success': True,
            'products': all_products
        })

    except Exception as e:
        print(f"获取所有产品数据错误: {str(e)}")
        print("错误详细信息:", e.__class__.__name__)
        return jsonify({
            'success': False,
            'message': f'获取所有产品数据失败: {str(e)}'
        }), 500

@product_api.route('/api/products/<int:category_id>', methods=['GET'])
def get_products(category_id):
    """获取指定分类的产品列表"""
    try:
        conn = get_db_connection()
        if not conn:
            return jsonify({'success': False, 'message': '数据库连接失败'}), 500

        cursor = conn.cursor()
        
        # 根据分类ID选择不同的表
        table_name = ''
        if category_id == 1:
            table_name = 'dbo.助听器$'  # 分类一显示助听器数据
        elif category_id == 2:
            table_name = 'dbo.护理床' # 分类二显示护理床数据
        elif category_id == 3:
            table_name = 'dbo.fushou' 
        elif category_id == 4:
            table_name = 'dbo.轮椅' 
        elif category_id == 5:
            table_name = 'dbo.fanghuadian' 
        elif category_id == 6:
            table_name = 'dbo.jiaju' 
        elif category_id == 7:
            table_name = 'dbo.jinjihujiao' 
        elif category_id == 8:
            table_name = 'dbo.818fushouzuhe' 
        elif category_id == 9:
            table_name = 'dbo.podao'
        elif category_id == 10:
            table_name = 'dbo.hulichuang'
        elif category_id == 11:
            table_name = 'dbo.qita'    
        else:
            return jsonify({
                'success': True,
                'products': []  # 其他分类暂时返回空列表
            })

        # 查询产品表中的数据
        query = """
            SELECT 
                产品图片 as image, 
                产品名称 as name,
                单位 as unit,
                 category as category,
                数量 as quantity,
                单价 as unit_price,
                金额 as total_amount,
                参数 as parameter,
                备注 as remark,
                model_url as model_url
            FROM {}
        """.format(table_name)
        
        cursor.execute(query)
        
        # 获取所有列名
        columns = [column[0] for column in cursor.description]
        
        # 构建产品列表
        products_raw = []
        for row in cursor.fetchall():
            product_data = {}
            for i, value in enumerate(row):
                col_name = columns[i].lower()
                # 将 None 值转换为空字符串
                if col_name == 'unit_price' or col_name == 'total_amount':
                    # 对于价格字段，确保是数字格式
                    try:
                        product_data[col_name] = float(value) if value is not None else 0.0
                    except (ValueError, TypeError):
                        product_data[col_name] = 0.0
                # 将 image 字段确保为字符串并去除首尾空格
                elif col_name == 'image':
                     product_data[col_name] = str(value).strip() if value is not None else ''
                else:
                    product_data[col_name] = str(value) if value is not None else ''
            products_raw.append(product_data)

        # 为每个产品添加唯一的复合ID
        products = []
        for idx, product_data in enumerate(products_raw):
            product_data['unique_id'] = f"{category_id}-{idx}"
            products.append(product_data)

        cursor.close()
        conn.close()

        print(f"成功获取到 {len(products)} 条产品数据")  # 添加调试信息
        return jsonify({
            'success': True,
            'products': products
        })

    except Exception as e:
        print(f"获取产品数据错误: {str(e)}")
        print("错误详细信息:", e.__class__.__name__)  # 添加更多错误信息
        return jsonify({
            'success': False,
            'message': f'获取产品数据失败: {str(e)}'
        }), 500 