"""
更新订单详情API，确保能加载与订单关联的布局选择信息
"""
import os
import re

def update_get_order_detail_function():
    """更新get_order_detail函数，添加布局选择信息的加载"""
    app_py_path = os.path.join(os.path.dirname(__file__), 'app.py')
    
    # 读取app.py文件内容
    with open(app_py_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # 查找get_order_detail函数
    match = re.search(r'def get_order_detail\(order_id\):(.*?)# 如果有关联账户ID，获取账户信息', 
                      content, re.DOTALL)
    
    if match:
        original_text = match.group(0)
        # 在"格式化结果"和"如果有关联账户ID"之间添加布局选择信息加载代码
        modified_text = original_text.replace(
            "        # 格式化结果\n        order_data = order.to_dict()\n        \n        # 如果有关联账户ID",
            "        # 格式化结果\n        order_data = order.to_dict()\n        \n        # 如果有关联布局选择ID，获取布局选择信息\n        if order.layout_selection_id:\n            layout_selection = LayoutSelection.query.get(order.layout_selection_id)\n            if layout_selection:\n                order_data['layout_selection'] = layout_selection.to_dict()\n        \n        # 如果有关联账户ID"
        )
        
        # 替换内容
        updated_content = content.replace(original_text, modified_text)
        
        # 写回文件
        with open(app_py_path, 'w', encoding='utf-8') as f:
            f.write(updated_content)
        
        print("成功更新get_order_detail函数，添加了布局选择信息的加载")
        return True
    else:
        print("未找到get_order_detail函数或函数结构与预期不符")
        return False

if __name__ == "__main__":
    update_get_order_detail_function() 