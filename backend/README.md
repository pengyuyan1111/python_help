# help-old-man 重构骨架

当前目录下的 `backend/` 是新的重构骨架，保留 Flask + SQLAlchemy 技术栈，先优先解决了原先 `app.py` 职责过重的问题。

## 已完成

- 引入 `create_app` 工厂模式。
- 拆分为 `config/common/infra/models/domains` 结构。
- 把识别链路拆到 `domains/recognition`。
- 把下单与图片转正式存储拆到 `domains/order`。
- 图片不再存二进制到数据库，只保存文件路径和元数据。

## 识别与图片存储新流程

1. 调用 `POST /api/v1/recognitions` 上传图片。
2. 服务把图片写入 `storage/temp/recognitions/...`。
3. 数据库只记录识别会话和临时文件路径，不存二进制。
4. 调用 `POST /api/v1/orders` 下单时，系统把临时文件移动到 `storage/final/orders/<order_id>/...`。
5. 数据库保存正式文件路径和图片元数据。

## 启动

```bash
cd backend
pip install -r requirements.txt
python run.py
```
