# 官方软件库

基于 Flask 的轻量级软件分发平台，支持访客下载、管理员上传管理，适用于企业内部软件分发场景。



## 功能特性

- **访客下载**：无需登录，直接浏览和下载软件
- **管理员上传**：登录后上传安装包，自动提取软件名称和版本号
- **文件去重**：相同文件 SHA256 哈希比对，避免重复占用存储空间
- **分类管理**：支持自定义软件分类，按分类筛选浏览
- **图标支持**：上传时可选择本地图标文件或留空（显示首字母占位）
- **搜索筛选**：支持按名称搜索和分类过滤
- **数据持久化**：所有数据存储在 `data.json`，重启不丢失

## 技术栈

- 后端：Python 3.7+ / Flask
- 前端：原生 HTML + CSS + JavaScript
- 存储：本地 JSON 文件（`data.json`）+ 磁盘文件目录

## 项目结构

```
├── app.py          # Flask 后端主程序
├── index.html      # 前端页面
├── requirements.txt # Python 依赖
├── data.json       # 运行数据（用户、软件、分类）— 由运行时生成
├── soft/           # 软件安装包存储目录 — 由运行时生成
└── icon/           # 图标图片存储目录 — 由运行时生成
```

## 环境要求

- Python 3.7 或更高版本
- 支持 pip 的包管理工具

## 本地运行

```bash
pip install -r requirements.txt
python app.py
```

浏览器访问 `http://localhost:5000`

## 服务器部署（宝塔面板）

### 1. 安装系统依赖

```bash
# CentOS
yum install -y python3 python3-pip git

# Ubuntu/Debian
apt update && apt install -y python3 python3-pip git
```

### 2. 安装 Python 依赖

```bash
pip3 install flask werkzeug -i https://pypi.tuna.tsinghua.edu.cn/simple
```

### 3. 创建必要目录

```bash
mkdir -p /www/wwwroot/software/soft /www/wwwroot/software/icon
chmod 755 /www/wwwroot/software/soft /www/wwwroot/software/icon
```

### 4. 宝塔配置

1. 安装「Python 项目管理器」应用
2. 新建项目：目录 `/www/wwwroot/software`，主文件 `app.py`，端口 `5000`
3. 创建站点并配置反向代理，目标 URL 填 `http://127.0.0.1:5000`
4. 启动项目

### 5. 首次使用

浏览器打开网站，点击「登录」→「注册」创建第一个账号，该账号自动成为管理员。

## 使用说明

### 上传软件

1. 登录管理员账号
2. 点击「上传软件」按钮
3. 选择安装包文件，系统会自动从文件名提取软件名称和版本号
4. 可选：填写分类、描述，上传图标
5. 点击「上传」提交

### 管理面板

登录后点击头像进入管理面板，可：
- 查看已上传软件列表
- 管理分类（新增 / 删除）
- 删除已上传的软件（无引用时自动清理磁盘文件）

## 注意事项

- 首次注册的账号自动获得管理员权限，后续注册用户为普通访客
- 删除软件后若其他软件引用同一文件，磁盘文件会被保留
- 数据文件 `data.json` 包含密码哈希，请勿上传至公开仓库
- 软件安装包存储无大小限制，建议单文件不超过 500MB
