-- 为产品表添加model_url字段的SQL脚本
-- 用于支持3D模型显示功能

-- 为助听器表添加model_url字段
IF NOT EXISTS (SELECT * FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_NAME = '助听器$' AND COLUMN_NAME = 'model_url')
BEGIN
    ALTER TABLE [dbo].[助听器$] ADD [model_url] NVARCHAR(500) NULL;
    PRINT '已为助听器$表添加model_url字段';
END
ELSE
BEGIN
    PRINT '助听器$表已存在model_url字段';
END

-- 为护理床表添加model_url字段
IF NOT EXISTS (SELECT * FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_NAME = '护理床' AND COLUMN_NAME = 'model_url')
BEGIN
    ALTER TABLE [dbo].[护理床] ADD [model_url] NVARCHAR(500) NULL;
    PRINT '已为护理床表添加model_url字段';
END
ELSE
BEGIN
    PRINT '护理床表已存在model_url字段';
END

-- 为扶手表添加model_url字段
IF NOT EXISTS (SELECT * FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_NAME = 'fushou' AND COLUMN_NAME = 'model_url')
BEGIN
    ALTER TABLE [dbo].[fushou] ADD [model_url] NVARCHAR(500) NULL;
    PRINT '已为fushou表添加model_url字段';
END
ELSE
BEGIN
    PRINT 'fushou表已存在model_url字段';
END

-- 为轮椅表添加model_url字段
IF NOT EXISTS (SELECT * FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_NAME = '轮椅' AND COLUMN_NAME = 'model_url')
BEGIN
    ALTER TABLE [dbo].[轮椅] ADD [model_url] NVARCHAR(500) NULL;
    PRINT '已为轮椅表添加model_url字段';
END
ELSE
BEGIN
    PRINT '轮椅表已存在model_url字段';
END

-- 为防滑垫表添加model_url字段
IF NOT EXISTS (SELECT * FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_NAME = 'fanghuadian' AND COLUMN_NAME = 'model_url')
BEGIN
    ALTER TABLE [dbo].[fanghuadian] ADD [model_url] NVARCHAR(500) NULL;
    PRINT '已为fanghuadian表添加model_url字段';
END
ELSE
BEGIN
    PRINT 'fanghuadian表已存在model_url字段';
END

-- 为家具表添加model_url字段
IF NOT EXISTS (SELECT * FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_NAME = 'jiaju' AND COLUMN_NAME = 'model_url')
BEGIN
    ALTER TABLE [dbo].[jiaju] ADD [model_url] NVARCHAR(500) NULL;
    PRINT '已为jiaju表添加model_url字段';
END
ELSE
BEGIN
    PRINT 'jiaju表已存在model_url字段';
END

-- 为紧急呼叫表添加model_url字段
IF NOT EXISTS (SELECT * FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_NAME = 'jinjihujiao' AND COLUMN_NAME = 'model_url')
BEGIN
    ALTER TABLE [dbo].[jinjihujiao] ADD [model_url] NVARCHAR(500) NULL;
    PRINT '已为jinjihujiao表添加model_url字段';
END
ELSE
BEGIN
    PRINT 'jinjihujiao表已存在model_url字段';
END

-- 为818扶手组合表添加model_url字段
IF NOT EXISTS (SELECT * FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_NAME = '818fushouzuhe' AND COLUMN_NAME = 'model_url')
BEGIN
    ALTER TABLE [dbo].[818fushouzuhe] ADD [model_url] NVARCHAR(500) NULL;
    PRINT '已为818fushouzuhe表添加model_url字段';
END
ELSE
BEGIN
    PRINT '818fushouzuhe表已存在model_url字段';
END

-- 为坡道表添加model_url字段
IF NOT EXISTS (SELECT * FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_NAME = 'podao' AND COLUMN_NAME = 'model_url')
BEGIN
    ALTER TABLE [dbo].[podao] ADD [model_url] NVARCHAR(500) NULL;
    PRINT '已为podao表添加model_url字段';
END
ELSE
BEGIN
    PRINT 'podao表已存在model_url字段';
END

-- 为护理床表添加model_url字段
IF NOT EXISTS (SELECT * FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_NAME = 'hulichuang' AND COLUMN_NAME = 'model_url')
BEGIN
    ALTER TABLE [dbo].[hulichuang] ADD [model_url] NVARCHAR(500) NULL;
    PRINT '已为hulichuang表添加model_url字段';
END
ELSE
BEGIN
    PRINT 'hulichuang表已存在model_url字段';
END

-- 为其他表添加model_url字段
IF NOT EXISTS (SELECT * FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_NAME = 'qita' AND COLUMN_NAME = 'model_url')
BEGIN
    ALTER TABLE [dbo].[qita] ADD [model_url] NVARCHAR(500) NULL;
    PRINT '已为qita表添加model_url字段';
END
ELSE
BEGIN
    PRINT 'qita表已存在model_url字段';
END

PRINT '所有产品表的model_url字段添加完成！';
PRINT '';
PRINT '下一步操作：';
PRINT '1. 为产品表中的model_url字段填入对应的.glb文件路径';
PRINT '2. 例如：/static/models/chair.glb';
PRINT '3. 重启应用并测试3D模型显示功能';


