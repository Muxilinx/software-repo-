import os
import sys

# 支持项目内 lib 目录（绕过系统权限限制）
# 只有当 lib/flask/__init__.py 文件完整时才优先使用，否则走系统 Flask
_here = os.path.dirname(os.path.abspath(__file__))
_lib = os.path.join(_here, 'lib')
if os.path.isdir(_lib):
    _flask_init = os.path.join(_lib, 'flask', '__init__.py')
    if os.path.isfile(_flask_init) and os.path.getsize(_flask_init) > 1000:
        if _lib not in sys.path:
            sys.path.insert(0, _lib)

import json
import uuid
import base64
import hashlib
from datetime import datetime
from functools import wraps
from flask import Flask, request, jsonify, send_from_directory, send_file
from werkzeug.utils import secure_filename

app = Flask(__name__, static_folder='.')
app.config['MAX_CONTENT_LENGTH'] = 500 * 1024 * 1024  # 500MB max upload

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_FILE = os.path.join(BASE_DIR, 'data.json')
SOFT_DIR = os.path.join(BASE_DIR, 'soft')
ICON_DIR = os.path.join(BASE_DIR, 'icon')
ALLOWED_EXTENSIONS = {'exe', 'msi', 'dmg', 'zip', 'rar', '7z', 'apk', 'app', 'deb', 'rpm'}

os.makedirs(SOFT_DIR, exist_ok=True)
os.makedirs(ICON_DIR, exist_ok=True)

# ── 数据持久化 ──────────────────────────────────────────

def load_data():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {'users': [], 'packages': [], 'categories': []}

def save_data(data):
    with open(DATA_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

# 简单的 session 存储（内存）
sessions = {}

# ── 认证装饰器 ──────────────────────────────────────────

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        auth_header = request.headers.get('Authorization', '')
        if auth_header.startswith('Bearer '):
            token = auth_header[7:]
            user = sessions.get(token)
            if user:
                request.user = user
                return f(*args, **kwargs)
        return jsonify({'error': '未登录'}), 401
    return decorated

def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        auth_header = request.headers.get('Authorization', '')
        if auth_header.startswith('Bearer '):
            token = auth_header[7:]
            user = sessions.get(token)
            if user and user.get('role') == 'admin':
                request.user = user
                return f(*args, **kwargs)
        return jsonify({'error': '无权限'}), 403
    return decorated

# ── 路由 ────────────────────────────────────────────────

@app.route('/')
def index():
    return send_file(os.path.join(BASE_DIR, 'index.html'))

@app.route('/soft/<path:filename>')
def serve_soft(filename):
    return send_from_directory(SOFT_DIR, secure_filename(filename))

@app.route('/icon/<path:filename>')
def serve_icon(filename):
    return send_from_directory(ICON_DIR, secure_filename(filename))

# ── 认证 API ────────────────────────────────────────────

@app.route('/api/auth/register', methods=['POST'])
def register():
    body = request.get_json()
    username = (body.get('username') or '').strip()
    password = body.get('password') or ''
    role = body.get('role', 'admin')  # 第一个注册的用户默认为 admin

    if not username or not password:
        return jsonify({'error': '用户名和密码不能为空'}), 400
    if len(username) < 2 or len(username) > 30:
        return jsonify({'error': '用户名长度 2-30 个字符'}), 400
    if len(password) < 4:
        return jsonify({'error': '密码至少 4 位'}), 400

    data = load_data()
    if any(u['username'] == username for u in data['users']):
        return jsonify({'error': '用户名已存在'}), 409

    user = {
        'id': str(uuid.uuid4()),
        'username': username,
        'password': base64.b64encode(password.encode()).decode(),
        'role': 'admin' if not data['users'] else 'user',
        'created_at': datetime.now().isoformat()
    }
    data['users'].append(user)
    save_data(data)

    token = str(uuid.uuid4())
    sessions[token] = {**user, 'password': ''}
    return jsonify({'token': token, 'user': {'id': user['id'], 'username': user['username'], 'role': user['role']}})

@app.route('/api/auth/login', methods=['POST'])
def login():
    body = request.get_json()
    username = (body.get('username') or '').strip()
    password = body.get('password') or ''

    if not username or not password:
        return jsonify({'error': '请输入用户名和密码'}), 400

    data = load_data()
    user = next((u for u in data['users'] if u['username'] == username), None)
    if not user or base64.b64decode(user['password']).decode() != password:
        return jsonify({'error': '用户名或密码错误'}), 401

    token = str(uuid.uuid4())
    sessions[token] = {**user, 'password': ''}
    return jsonify({'token': token, 'user': {'id': user['id'], 'username': user['username'], 'role': user['role']}})

@app.route('/api/auth/logout', methods=['POST'])
@login_required
def logout():
    auth_header = request.headers.get('Authorization', '')
    token = auth_header[7:] if auth_header.startswith('Bearer ') else ''
    sessions.pop(token, None)
    return jsonify({'ok': True})

@app.route('/api/auth/me', methods=['GET'])
@login_required
def me():
    return jsonify({'user': request.user})

# ── 分类 API ────────────────────────────────────────────

@app.route('/api/categories', methods=['GET'])
def list_categories():
    data = load_data()
    return jsonify(data['categories'])

@app.route('/api/categories', methods=['POST'])
@admin_required
def create_category():
    body = request.get_json()
    name = (body.get('name') or '').strip()
    if not name:
        return jsonify({'error': '分类名称不能为空'}), 400

    data = load_data()
    cat = {'id': str(uuid.uuid4()), 'name': name, 'created_at': datetime.now().isoformat()}
    data['categories'].append(cat)
    save_data(data)
    return jsonify(cat), 201

@app.route('/api/categories/<cat_id>', methods=['DELETE'])
@admin_required
def delete_category(cat_id):
    data = load_data()
    data['categories'] = [c for c in data['categories'] if c['id'] != cat_id]
    # 移除该分类下所有软件
    data['packages'] = [p for p in data['packages'] if p.get('categoryId') != cat_id]
    save_data(data)
    return jsonify({'ok': True})

# ── 软件包 API ──────────────────────────────────────────

@app.route('/api/packages', methods=['GET'])
def list_packages():
    data = load_data()
    categories = {c['id']: c['name'] for c in data['categories']}
    result = []
    for p in data['packages']:
        result.append({
            'id': p['id'],
            'name': p['name'],
            'exePath': p['exePath'],
            'icon': p.get('icon', ''),
            'categoryId': p.get('categoryId', ''),
            'categoryName': categories.get(p.get('categoryId', ''), ''),
            'description': p.get('description', ''),
            'version': p.get('version', ''),
            'created_at': p.get('created_at', ''),
        })
    return jsonify(result)

@app.route('/api/packages', methods=['POST'])
@admin_required
def upload_package():
    # FormData 请求：字段在 request.form，文件在 request.files
    body = request.form.to_dict() if request.form else (request.get_json() or {})
    name = (body.get('name') or '').strip()
    category_id = (body.get('categoryId') or '').strip()
    description = (body.get('description') or '').strip()
    version = (body.get('version') or '').strip()
    icon_data = (body.get('icon') or '').strip()

    if not name:
        return jsonify({'error': '软件名称不能为空'}), 400

    # 处理文件上传
    file = request.files.get('file')
    if not file or not file.filename:
        return jsonify({'error': '请选择安装包文件'}), 400

    ext = file.filename.rsplit('.', 1)[-1].lower() if '.' in file.filename else ''
    if ext not in ALLOWED_EXTENSIONS:
        return jsonify({'error': f'不支持的文件类型: {ext}，支持的类型: {", ".join(ALLOWED_EXTENSIONS)}'}), 400

    # 计算文件内容哈希，用于去重
    file_hash = hashlib.sha256(file.read()).hexdigest()
    file.stream.seek(0)  # 重置文件指针

    # 提前处理图标
    icon_url = ''
    if icon_data and icon_data.startswith('data:image'):
        header, b64 = icon_data.split(',', 1)
        icon_filename = f'{uuid.uuid4().hex[:8]}.png'
        with open(os.path.join(ICON_DIR, icon_filename), 'wb') as f:
            f.write(base64.b64decode(b64))
        icon_url = f'/icon/{icon_filename}'

    # 查询已存储的 hash 文件名映射
    hash_map = load_data().get('hash_map', {})
    if file_hash in hash_map:
        existing = hash_map[file_hash]
        package = {
            'id': str(uuid.uuid4()),
            'name': name,
            'exePath': existing['exePath'],
            'icon': icon_url,
            'categoryId': category_id,
            'description': description,
            'version': version,
            'created_at': datetime.now().isoformat(),
            'fileHash': file_hash,
        }
        data = load_data()
        data['packages'].append(package)
        save_data(data)
        return jsonify({**package, 'duplicate': True}), 201

    filename = secure_filename(f'{uuid.uuid4().hex[:8]}_{file.filename}')
    filepath = os.path.join(SOFT_DIR, filename)
    file.save(filepath)

    package = {
        'id': str(uuid.uuid4()),
        'name': name,
        'exePath': f'/soft/{filename}',
        'icon': icon_url,
        'categoryId': category_id,
        'description': description,
        'version': version,
        'created_at': datetime.now().isoformat(),
        'fileHash': file_hash,
    }

    data = load_data()
    data['packages'].append(package)
    data.setdefault('hash_map', {})[file_hash] = {'exePath': f'/soft/{filename}', 'refCount': 1}
    save_data(data)
    return jsonify(package), 201

@app.route('/api/packages/<pkg_id>', methods=['PUT'])
@admin_required
def update_package(pkg_id):
    data = load_data()
    pkg = next((p for p in data['packages'] if p['id'] == pkg_id), None)
    if not pkg:
        return jsonify({'error': '软件不存在'}), 404

    body = request.get_json()
    if body.get('name'):
        pkg['name'] = body['name'].strip()
    if body.get('categoryId') is not None:
        pkg['categoryId'] = body['categoryId'].strip()
    if body.get('description') is not None:
        pkg['description'] = body['description'].strip()
    if body.get('version') is not None:
        pkg['version'] = body['version'].strip()
    if body.get('color'):
        pkg['color'] = body['color'].strip()

    save_data(data)
    return jsonify(pkg)

@app.route('/api/packages/<pkg_id>', methods=['DELETE'])
@admin_required
def delete_package(pkg_id):
    data = load_data()
    pkg = next((p for p in data['packages'] if p['id'] == pkg_id), None)
    if not pkg:
        return jsonify({'error': '软件不存在'}), 404

    # 删除文件（若其他软件仍引用同一文件则保留）
    file_hash = pkg.get('fileHash')
    hash_map = data.get('hash_map', {})
    if file_hash and file_hash in hash_map:
        hash_map[file_hash]['refCount'] -= 1
        if hash_map[file_hash]['refCount'] <= 0:
            soft_path = os.path.join(BASE_DIR, hash_map[file_hash]['exePath'].lstrip('/'))
            if os.path.exists(soft_path):
                os.remove(soft_path)
            del hash_map[file_hash]
        data['hash_map'] = hash_map
    else:
        soft_path = os.path.join(BASE_DIR, pkg['exePath'].lstrip('/'))
        if os.path.exists(soft_path):
            os.remove(soft_path)
    if pkg.get('icon'):
        icon_path = os.path.join(BASE_DIR, pkg['icon'].lstrip('/'))
        if os.path.exists(icon_path):
            os.remove(icon_path)

    data['packages'] = [p for p in data['packages'] if p['id'] != pkg_id]
    save_data(data)
    return jsonify({'ok': True})

# ── 全局错误处理：所有异常返回 JSON 而非 HTML ──────────────────

@app.errorhandler(500)
def handle_500(e):
    return jsonify({'error': '服务器内部错误', 'message': str(e)}), 500

@app.errorhandler(404)
def handle_404(e):
    return jsonify({'error': '接口不存在'}), 404

@app.errorhandler(405)
def handle_405(e):
    return jsonify({'error': '请求方法不允许'}), 405

# ── 启动 ────────────────────────────────────────────────

if __name__ == '__main__':
    # 初始化默认数据（兼容旧 data.js）
    if not os.path.exists(DATA_FILE):
        default_data = {'users': [], 'packages': [], 'categories': []}
        save_data(default_data)
    print('服务器运行在 http://localhost:5000')
    app.run(host='0.0.0.0', port=5000, debug=True)
