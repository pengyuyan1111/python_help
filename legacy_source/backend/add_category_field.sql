-- 为产品表添加category字段的SQL脚本
-- 用于支持产品分类功能

-- 为助听器表添加category字段
IF NOT EXISTS (SELECT * FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_NAME = '助听器$' AND COLUMN_NAME = 'category')
BEGIN
    ALTER TABLE [dbo].[助听器$] ADD [category] INT DEFAULT 4;
    PRINT '已为助听器$表添加category字段，默认值为4(其他)';
END
ELSE
BEGIN
    PRINT '助听器$表已存在category字段';
END

-- 为护理床表添加category字段
IF NOT EXISTS (SELECT * FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_NAME = '护理床' AND COLUMN_NAME = 'category')
BEGIN
    ALTER TABLE [dbo].[护理床] ADD [category] INT DEFAULT 1;
    PRINT '已为护理床表添加category字段，默认值为1(卧室)';
END
ELSE
BEGIN
    PRINT '护理床表已存在category字段';
END

-- 为扶手表添加category字段
IF NOT EXISTS (SELECT * FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_NAME = 'fushou' AND COLUMN_NAME = 'category')
BEGIN
    ALTER TABLE [dbo].[fushou] ADD [category] INT DEFAULT 2;
    PRINT '已为fushou表添加category字段，默认值为2(卫生间)';
END
ELSE
BEGIN
    PRINT 'fushou表已存在category字段';
END

-- 为轮椅表添加category字段
IF NOT EXISTS (SELECT * FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_NAME = '轮椅' AND COLUMN_NAME = 'category')
BEGIN
    ALTER TABLE [dbo].[轮椅] ADD [category] INT DEFAULT 1;
    PRINT '已为轮椅表添加category字段，默认值为1(卧室)';
END
ELSE
BEGIN
    PRINT '轮椅表已存在category字段';
END

-- 为防滑垫表添加category字段
IF NOT EXISTS (SELECT * FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_NAME = 'fanghuadian' AND COLUMN_NAME = 'category')
BEGIN
    ALTER TABLE [dbo].[fanghuadian] ADD [category] INT DEFAULT 2;
    PRINT '已为fanghuadian表添加category字段，默认值为2(卫生间)';
END
ELSE
BEGIN
    PRINT 'fanghuadian表已存在category字段';
END

-- 为家具表添加category字段
IF NOT EXISTS (SELECT * FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_NAME = 'jiaju' AND COLUMN_NAME = 'category')
BEGIN
    ALTER TABLE [dbo].[jiaju] ADD [category] INT DEFAULT 1;
    PRINT '已为jiaju表添加category字段，默认值为1(卧室)';
END
ELSE
BEGIN
    PRINT 'jiaju表已存在category字段';
END

-- 为紧急呼叫表添加category字段
IF NOT EXISTS (SELECT * FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_NAME = 'jinjihujiao' AND COLUMN_NAME = 'category')
BEGIN
    ALTER TABLE [dbo].[jinjihujiao] ADD [category] INT DEFAULT 4;
    PRINT '已为jinjihujiao表添加category字段，默认值为4(其他)';
END
ELSE
BEGIN
    PRINT 'jinjihujiao表已存在category字段';
END

-- 为818扶手组合表添加category字段
IF NOT EXISTS (SELECT * FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_NAME = '818fushouzuhe' AND COLUMN_NAME = 'category')
BEGIN
    ALTER TABLE [dbo].[818fushouzuhe] ADD [category] INT DEFAULT 2;
    PRINT '已为818fushouzuhe表添加category字段，默认值为2(卫生间)';
END
ELSE
BEGIN
    PRINT '818fushouzuhe表已存在category字段';
END

-- 为坡道表添加category字段
IF NOT EXISTS (SELECT * FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_NAME = 'podao' AND COLUMN_NAME = 'category')
BEGIN
    ALTER TABLE [dbo].[podao] ADD [category] INT DEFAULT 4;
    PRINT '已为podao表添加category字段，默认值为4(其他)';
END
ELSE
BEGIN
    PRINT 'podao表已存在category字段';
END

-- 为护理床表添加category字段
IF NOT EXISTS (SELECT * FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_NAME = 'hulichuang' AND COLUMN_NAME = 'category')
BEGIN
    ALTER TABLE [dbo].[hulichuang] ADD [category] INT DEFAULT 1;
    PRINT '已为hulichuang表添加category字段，默认值为1(卧室)';
END
ELSE
BEGIN
    PRINT 'hulichuang表已存在category字段';
END

-- 为其他表添加category字段
IF NOT EXISTS (SELECT * FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_NAME = 'qita' AND COLUMN_NAME = 'category')
BEGIN
    ALTER TABLE [dbo].[qita] ADD [category] INT DEFAULT 4;
    PRINT '已为qita表添加category字段，默认值为4(其他)';
END
ELSE
BEGIN
    PRINT 'qita表已存在category字段';
END

PRINT '';
PRINT '所有产品表的category字段添加完成！';
PRINT '';
PRINT '分类规则说明：';
PRINT '1 = 卧室 (护理床、轮椅、家具等)';
PRINT '2 = 卫生间 (扶手、防滑垫、卫生间用品等)';
PRINT '3 = 厨房 (厨房用品、厨具等)';
PRINT '4 = 其他 (助听器、紧急呼叫、坡道等)';
PRINT '';
PRINT '下一步操作：';
PRINT '1. 检查默认分类是否符合预期';
PRINT '2. 根据需要调整特定产品的分类值';
PRINT '3. 重启应用并测试产品分类功能';
PRINT '';
PRINT '示例：调整特定产品的分类';
PRINT 'UPDATE [dbo].[护理床] SET [category] = 2 WHERE [产品名称] LIKE ''%卫生间%'';';

