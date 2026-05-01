# MySQL 数据迁移说明

## 目标

将项目运行库迁移到新的 MySQL 数据库 `help_old_man`，迁移范围只包含：

- 账号：`users`
- 方案：`layout_selections`、`layout_solutions`
- 配件：`product_categories`、`products`

订单相关表可以由应用自动建表，但本次脚本不会迁移订单数据。

## 是否需要 Redis

当前迁移不需要 Redis。Redis 适合后续做图片识别队列、接口缓存、会话共享，但数据库迁移阶段先保持简单，避免增加新的运行依赖。

## 执行顺序

```text
10%  确认 MySQL 服务运行
20%  配置 MySQL 连接账号
30%  创建新数据库 help_old_man
45%  使用 Flask-SQLAlchemy 创建目标表
60%  从 SQL Server 迁移 users
75%  从 SQL Server 迁移 layout_selections / layout_solutions
90%  从 SQL Server 迁移配件表到 product_categories / products
100% 切换 Flask 运行库到 MySQL 并验证页面
```

## 运行前配置

在 PowerShell 中进入 `backend` 目录后，按你的真实账号密码设置：

```powershell
$env:MYSQL_HOST="127.0.0.1"
$env:MYSQL_PORT="3306"
$env:MYSQL_USER="root"
$env:MYSQL_PASSWORD="你的MySQL密码"
$env:MYSQL_DATABASE="help_old_man"

$env:PRODUCT_DB_DRIVER="SQL Server"
$env:PRODUCT_DB_SERVER="localhost"
$env:PRODUCT_DB_NAME="GagaxinDB"
$env:PRODUCT_DB_TRUSTED_CONNECTION="yes"
```

如果 SQL Server 不是 Windows 集成认证，改用：

```powershell
$env:PRODUCT_DB_USER="你的SQLServer用户名"
$env:PRODUCT_DB_PASSWORD="你的SQLServer密码"
```

## 执行迁移

```powershell
D:\a3\envs\ENVS\myenv\python.exe scripts\migrate_sqlserver_to_mysql.py --database help_old_man
```

如果旧 SQL Server 表名不是默认值，可以指定：

```powershell
D:\a3\envs\ENVS\myenv\python.exe scripts\migrate_sqlserver_to_mysql.py `
  --database help_old_man `
  --users-table dbo.users `
  --layout-table dbo.layout_selections `
  --solution-table dbo.layout_solutions
```

## 切换应用到 MySQL

迁移完成后，运行 Flask 前设置：

```powershell
$env:DATABASE_URL="mysql+pymysql://root:你的MySQL密码@127.0.0.1:3306/help_old_man?charset=utf8mb4"
D:\a3\envs\ENVS\myenv\python.exe run.py
```

当前项目默认会连接：

```text
mysql+pymysql://root:123456@127.0.0.1:3306/help_old_man?charset=utf8mb4
```

如果设置了 `DATABASE_URL`，则优先使用 `DATABASE_URL` 指定的数据库。

## 验证接口

```powershell
D:\a3\envs\ENVS\myenv\python.exe -c "from app import create_app; app=create_app('development'); c=app.test_client(); print(c.get('/health').status_code); print(c.get('/api/products/all').status_code)"
```

期望输出两个 `200`。

## 注意事项

- 迁移脚本不会删除 SQL Server 数据。
- 迁移脚本不会迁移订单数据。
- 配件数据会从 SQL Server 的多个旧表合并到 MySQL 的 `products` 表。
- 如果 SQL Server 旧表名或字段名和脚本默认值不同，需要通过参数指定表名，字段名则需要在脚本中补充映射。
