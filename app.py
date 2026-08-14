import os, re, json, math, io
from datetime import datetime
from flask import Flask, request, jsonify, render_template_string, session, send_file
from flask_cors import CORS
from werkzeug.security import generate_password_hash, check_password_hash
import pandas as pd
from sqlalchemy import create_engine, Column, Integer, String, Text, Float
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

app = Flask(__name__)
app.secret_key = os.urandom(24)
CORS(app)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, 'uploads')
DB_PATH = os.path.join(BASE_DIR, 'data', 'geo.db')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)

Base = declarative_base()

class GeologicalReport(Base):
    __tablename__ = 'geological_reports'
    id = Column(Integer, primary_key=True)
    archive_no = Column(String(50))
    title = Column(String(500))
    organization = Column(String(300))
    compile_date = Column(String(50))
    report_type = Column(String(100))
    mineral_type = Column(String(100))
    start_longitude = Column(String(50))
    end_longitude = Column(String(50))
    start_latitude = Column(String(50))
    end_latitude = Column(String(50))
    city = Column(String(100))
    county = Column(String(100))
    town = Column(String(100))
    author = Column(String(300))
    project_desc = Column(Text)
    lon_decimal = Column(Float)
    lat_decimal = Column(Float)

class User(Base):
    __tablename__ = 'users'
    id = Column(Integer, primary_key=True)
    username = Column(String(50), unique=True)
    password_hash = Column(String(200))
    role = Column(String(20), default='user')
    department = Column(String(100))
    fullname = Column(String(50))
    email = Column(String(100))
    phone = Column(String(20))

class Setting(Base):
    __tablename__ = 'settings'
    id = Column(Integer, primary_key=True)
    key = Column(String(50), unique=True)
    value = Column(String(200))

engine = create_engine(f'sqlite:///{DB_PATH}')
Base.metadata.create_all(engine)
Session = sessionmaker(bind=engine)

def dms_to_decimal(dms_str):
    if not dms_str or pd.isna(dms_str):
        return None
    try:
        m = re.search(r'(\d+)度(\d+)分(\d+)秒', dms_str)
        if m:
            return int(m.group(1)) + int(m.group(2))/60.0 + int(m.group(3))/3600.0
    except:
        pass
    return None

def init_data():
    sess = Session()
    if not sess.query(User).filter_by(username='admin').first():
        admin = User(username='admin', password_hash=generate_password_hash('admin123'), role='admin',
                     department='总部', fullname='系统管理员')
        sess.add(admin)
    if not sess.query(Setting).filter_by(key='allow_register').first():
        sess.add(Setting(key='allow_register', value='false'))
    sess.commit()
    sess.close()
    print("✅ 初始化完成 (admin/admin123)")

def import_excel(file_path):
    try:
        df = pd.read_excel(file_path, engine='openpyxl')
        sess = Session()
        sess.query(GeologicalReport).delete()
        count = 0
        for _, row in df.iterrows():
            r = GeologicalReport()
            r.archive_no = str(row.get('资料档号', '')) if pd.notna(row.get('资料档号')) else ''
            r.title = str(row.get('报告名称', '')) if pd.notna(row.get('报告名称')) else ''
            r.organization = str(row.get('报告编制单位（人）', '')) if pd.notna(row.get('报告编制单位（人）')) else ''
            r.compile_date = str(row.get('报告编制时间', '')) if pd.notna(row.get('报告编制时间')) else ''
            r.report_type = str(row.get('类型', '')) if pd.notna(row.get('类型')) else ''
            r.mineral_type = str(row.get('矿种', '')) if pd.notna(row.get('矿种')) else ''
            r.start_longitude = str(row.get('起始经度', '')) if pd.notna(row.get('起始经度')) else ''
            r.end_longitude = str(row.get('终止经度', '')) if pd.notna(row.get('终止经度')) else ''
            r.start_latitude = str(row.get('起始纬度', '')) if pd.notna(row.get('起始纬度')) else ''
            r.end_latitude = str(row.get('终止纬度', '')) if pd.notna(row.get('终止纬度')) else ''
            r.city = str(row.get('市', '')) if pd.notna(row.get('市')) else ''
            r.county = str(row.get('县', '')) if pd.notna(row.get('县')) else ''
            r.town = str(row.get('镇', '')) if pd.notna(row.get('镇')) else ''
            r.author = str(row.get('作者', '')) if pd.notna(row.get('作者')) else ''
            r.project_desc = str(row.get('项目简介', '')) if pd.notna(row.get('项目简介')) else ''
            lon_str = r.start_longitude if r.start_longitude else r.end_longitude
            lat_str = r.start_latitude if r.start_latitude else r.end_latitude
            r.lon_decimal = dms_to_decimal(lon_str)
            r.lat_decimal = dms_to_decimal(lat_str)
            sess.add(r)
            count += 1
        sess.commit()
        sess.close()
        return {'success': True, 'count': count, 'message': f'成功导入{count}条记录'}
    except Exception as e:
        return {'success': False, 'error': str(e)}

# ---------- 路由 ----------
@app.route('/')
def index():
    return render_template_string(HTML)

@app.route('/api/login', methods=['POST'])
def login():
    data = request.json
    sess = Session()
    user = sess.query(User).filter_by(username=data.get('username')).first()
    sess.close()
    if user and check_password_hash(user.password_hash, data.get('password')):
        session['user_id'] = user.id
        session['username'] = user.username
        session['role'] = user.role
        return jsonify({'success': True, 'user': {'username': user.username, 'role': user.role}})
    return jsonify({'success': False, 'error': '用户名或密码错误'})

@app.route('/api/logout')
def logout():
    session.clear()
    return jsonify({'success': True})

@app.route('/api/check_session')
def check_session():
    if 'user_id' in session:
        return jsonify({'logged_in': True, 'user': {'username': session['username'], 'role': session['role']}})
    return jsonify({'logged_in': False})

@app.route('/api/upload', methods=['POST'])
def upload_excel():
    if session.get('role') != 'admin':
        return jsonify({'success': False, 'error': '需管理员权限'}), 403
    file = request.files.get('file')
    if not file or not file.filename.endswith(('.xlsx','.xls')):
        return jsonify({'success': False, 'error': '文件格式错误'})
    path = os.path.join(UPLOAD_FOLDER, f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{file.filename}")
    file.save(path)
    res = import_excel(path)
    os.remove(path)
    return jsonify(res)

@app.route('/api/search', methods=['GET'])
def search():
    sess = Session()
    try:
        q = sess.query(GeologicalReport)
        for field in ['title','organization','report_type','mineral_type','city','county','author','archive_no']:
            val = request.args.get(field, '').strip()
            if val:
                q = q.filter(getattr(GeologicalReport, field).like(f'%{val}%'))
        items = q.limit(1000).all()
        result = []
        for i in items:
            result.append({
                'id': i.id, 'archive_no': i.archive_no, 'title': i.title, 'organization': i.organization,
                'compile_date': i.compile_date, 'report_type': i.report_type, 'mineral_type': i.mineral_type,
                'start_longitude': i.start_longitude, 'end_longitude': i.end_longitude,
                'start_latitude': i.start_latitude, 'end_latitude': i.end_latitude,
                'city': i.city, 'county': i.county, 'town': i.town, 'author': i.author,
                'project_desc': i.project_desc, 'lon_decimal': i.lon_decimal, 'lat_decimal': i.lat_decimal
            })
        return jsonify({'success': True, 'total': len(items), 'items': result})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})
    finally:
        sess.close()

@app.route('/api/export', methods=['POST'])
def export_excel():
    if 'user_id' not in session:
        return jsonify({'error': '请先登录'}), 401
    ids = request.json.get('ids', [])
    if not ids:
        return jsonify({'error': '未选中记录'}), 400
    sess = Session()
    recs = sess.query(GeologicalReport).filter(GeologicalReport.id.in_(ids)).all()
    sess.close()
    data = []
    for r in recs:
        data.append({
            '资料档号': r.archive_no, '报告名称': r.title, '编制单位': r.organization,
            '编制时间': r.compile_date, '类型': r.report_type, '矿种': r.mineral_type,
            '起始经度': r.start_longitude, '终止经度': r.end_longitude,
            '起始纬度': r.start_latitude, '终止纬度': r.end_latitude,
            '市': r.city, '县': r.county, '镇': r.town, '作者': r.author,
            '项目简介': r.project_desc, '经度(十进制)': r.lon_decimal, '纬度(十进制)': r.lat_decimal
        })
    df = pd.DataFrame(data)
    out = io.BytesIO()
    df.to_excel(out, index=False, engine='openpyxl')
    out.seek(0)
    return send_file(out, as_attachment=True, download_name=f"地质资料_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx")

@app.route('/api/box_search', methods=['POST'])
def box_search():
    data = request.json
    min_lon, max_lon = data.get('min_lon'), data.get('max_lon')
    min_lat, max_lat = data.get('min_lat'), data.get('max_lat')
    sess = Session()
    q = sess.query(GeologicalReport).filter(
        GeologicalReport.lon_decimal.between(min_lon, max_lon),
        GeologicalReport.lat_decimal.between(min_lat, max_lat)
    )
    items = q.all()
    result = [{'id': i.id, 'title': i.title, 'archive_no': i.archive_no, 'report_type': i.report_type,
               'mineral_type': i.mineral_type, 'city': i.city, 'county': i.county,
               'lon_decimal': i.lon_decimal, 'lat_decimal': i.lat_decimal} for i in items]
    sess.close()
    return jsonify({'success': True, 'total': len(items), 'items': result})

@app.route('/api/radius_search', methods=['POST'])
def radius_search():
    data = request.json
    lon, lat, radius = data.get('lon'), data.get('lat'), data.get('radius')
    delta = radius / 111000.0
    sess = Session()
    candidates = sess.query(GeologicalReport).filter(
        GeologicalReport.lon_decimal.between(lon - delta, lon + delta),
        GeologicalReport.lat_decimal.between(lat - delta, lat + delta)
    ).all()
    result = []
    for r in candidates:
        if r.lon_decimal and r.lat_decimal:
            d = math.hypot((r.lon_decimal - lon) * 111000 * math.cos(math.radians(lat)),
                           (r.lat_decimal - lat) * 111000)
            if d <= radius:
                result.append(r)
    items = [{'id': i.id, 'title': i.title, 'archive_no': i.archive_no, 'report_type': i.report_type,
              'mineral_type': i.mineral_type, 'city': i.city, 'county': i.county,
              'lon_decimal': i.lon_decimal, 'lat_decimal': i.lat_decimal} for i in result]
    sess.close()
    return jsonify({'success': True, 'total': len(result), 'items': items})

@app.route('/api/register', methods=['POST'])
def register():
    sess = Session()
    allow = sess.query(Setting).filter_by(key='allow_register').first()
    if not allow or allow.value != 'true':
        sess.close()
        return jsonify({'success': False, 'error': '系统暂未开放注册'}), 403
    data = request.json
    if sess.query(User).filter_by(username=data.get('username')).first():
        sess.close()
        return jsonify({'success': False, 'error': '用户名已存在'})
    if not all([data.get('username'), data.get('password'), data.get('department'), data.get('fullname')]):
        sess.close()
        return jsonify({'success': False, 'error': '必填项缺失'})
    new_user = User(
        username=data['username'],
        password_hash=generate_password_hash(data['password']),
        role='user',
        department=data['department'],
        fullname=data['fullname'],
        email=data.get('email',''),
        phone=data.get('phone','')
    )
    sess.add(new_user)
    sess.commit()
    sess.close()
    return jsonify({'success': True, 'message': '注册成功'})

@app.route('/api/change_password', methods=['POST'])
def change_password():
    if 'user_id' not in session:
        return jsonify({'success': False, 'error': '未登录'}), 401
    data = request.json
    old, new = data.get('old_password'), data.get('new_password')
    if not old or not new:
        return jsonify({'success': False, 'error': '密码不能为空'})
    sess = Session()
    user = sess.query(User).get(session['user_id'])
    if not check_password_hash(user.password_hash, old):
        sess.close()
        return jsonify({'success': False, 'error': '原密码错误'})
    user.password_hash = generate_password_hash(new)
    sess.commit()
    sess.close()
    return jsonify({'success': True})

@app.route('/api/admin/settings', methods=['GET','POST'])
def admin_settings():
    if session.get('role') != 'admin':
        return jsonify({'error': '无权限'}), 403
    sess = Session()
    if request.method == 'GET':
        allow = sess.query(Setting).filter_by(key='allow_register').first()
        users = sess.query(User).all()
        sess.close()
        return jsonify({
            'allow_register': allow.value == 'true',
            'users': [{'id':u.id,'username':u.username,'role':u.role,'fullname':u.fullname,'department':u.department} for u in users]
        })
    else:
        allow = request.json.get('allow_register', False)
        setting = sess.query(Setting).filter_by(key='allow_register').first()
        setting.value = 'true' if allow else 'false'
        sess.commit()
        sess.close()
        return jsonify({'success': True})

# ---------- 前端HTML ----------
HTML = '''
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>地质资料服务平台</title>
    <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
    <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
    <style>
        * { box-sizing: border-box; }
        body { font-family: 'Segoe UI', Arial; margin:0; background:#f0f2f5; }
        .app-container { max-width: 1400px; margin:20px auto; background:white; border-radius:12px; box-shadow:0 2px 10px rgba(0,0,0,0.1); overflow:hidden; }
        .header { background:#0a3d62; color:white; padding:12px 20px; display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; }
        .header h1 { margin:0; font-size:1.4rem; }
        .user-actions { display:flex; gap:12px; align-items:center; }
        button, .btn { background:#0a3d62; color:white; border:none; padding:6px 12px; border-radius:6px; cursor:pointer; }
        .btn-outline { background:transparent; border:1px solid white; }
        .btn-success { background:#28a745; }
        .section { padding:15px 20px; border-bottom:1px solid #eee; }
        .filter-row { display:flex; flex-wrap:wrap; gap:8px; margin-bottom:12px; }
        .filter-group { flex:1; min-width:130px; }
        .filter-group label { font-size:12px; color:#666; display:block; }
        input, select { width:100%; padding:6px 10px; border:1px solid #ccc; border-radius:6px; }
        .map-container { height: 400px; margin:10px 0; border-radius:8px; overflow:hidden; border:1px solid #ddd; }
        .result-item { border-left:4px solid #0a3d62; background:#f8f9fa; padding:10px; margin-bottom:12px; border-radius:6px; display:flex; gap:10px; }
        .result-checkbox { margin-top:4px; }
        .result-content { flex:1; }
        .result-title { font-weight:bold; color:#0a3d62; }
        .result-meta { font-size:12px; color:#555; margin-top:6px; display:flex; flex-wrap:wrap; gap:8px; }
        .toolbar { display:flex; gap:8px; flex-wrap:wrap; margin-bottom:12px; align-items:center; }
        .modal { display:none; position:fixed; top:0; left:0; width:100%; height:100%; background:rgba(0,0,0,0.5); justify-content:center; align-items:center; z-index:1000; }
        .modal-content { background:white; padding:20px; border-radius:12px; min-width:300px; }
        .close { float:right; cursor:pointer; }
    </style>
</head>
<body>
<div class="app-container">
    <div class="header">
        <h1>📊 全国地质资料网络订单服务平台</h1>
        <div class="user-actions" id="userPanel"></div>
    </div>

    <div id="loginPanel" class="section" style="text-align:center; display:flex; gap:20px; justify-content:center;">
        <div><input type="text" id="loginUsername" placeholder="用户名" onkeypress="if(event.key==='Enter') doLogin();"><br><input type="password" id="loginPassword" placeholder="密码" onkeypress="if(event.key==='Enter') doLogin();"><br><button onclick="doLogin()">登录</button></div>
        <div><button onclick="showRegisterModal()" id="registerBtn" style="background:#28a745;">注册新账号</button></div>
    </div>

    <div id="appContent" style="display:none;">
        <div id="adminUpload" class="section" style="background:#e9ecef; display:none;">
            <h3>📂 数据导入（管理员）</h3>
            <input type="file" id="excelFile" accept=".xlsx"> <button onclick="uploadExcel()">导入数据库</button> <span id="uploadStatus"></span>
        </div>
        <div class="section">
            <h3>🔍 条件检索</h3>
            <div class="filter-row">
                <div class="filter-group"><label>报告名称</label><input id="title" placeholder="模糊"></div>
                <div class="filter-group"><label>编制单位</label><input id="organization"></div>
                <div class="filter-group"><label>类型</label><input id="report_type"></div>
                <div class="filter-group"><label>矿种</label><input id="mineral_type"></div>
            </div>
            <div class="filter-row">
                <div class="filter-group"><label>市</label><input id="city"></div>
                <div class="filter-group"><label>县</label><input id="county"></div>
                <div class="filter-group"><label>作者</label><input id="author"></div>
                <div class="filter-group"><label>档号</label><input id="archive_no"></div>
                <button onclick="search()">查询</button>
                <button onclick="resetSearch()" class="btn-outline" style="background:#6c757d;">重置</button>
            </div>
        </div>
        <div class="section">
            <h3>🗺️ 地图检索</h3>
            <div class="toolbar">
                <select id="mapLayerSelect">
                    <option value="vec">电子地图</option>
                    <option value="img">卫星地图</option>
                    <option value="ter">地形地图</option>
                </select>
                <button onclick="startDrawRectangle()">📐 矩形框选</button>
                <button onclick="showRadiusDialog()">📍 半径搜索</button>
                <button onclick="clearMapOverlays()">🗑️ 清除标注</button>
            </div>
            <div id="map" class="map-container"></div>
        </div>
        <div class="section">
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:12px;">
                <h3>📋 资料列表</h3>
                <div>
                    <button onclick="selectAll()">全选</button>
                    <button onclick="deselectAll()">取消全选</button>
                    <button id="exportBtn" class="btn-success">📎 导出选中</button>
                    <span id="count"></span>
                </div>
            </div>
            <div id="resultList"></div>
        </div>
    </div>
</div>

<div id="registerModal" class="modal">
    <div class="modal-content"><span class="close" onclick="closeRegisterModal()">&times;</span><h3>注册</h3>
        <input id="regUsername" placeholder="用户名*"><br><input id="regPassword" type="password" placeholder="密码*"><br>
        <input id="regDepartment" placeholder="部门*"><br><input id="regFullname" placeholder="姓名*"><br>
        <input id="regEmail" placeholder="邮箱(选填)"><br><input id="regPhone" placeholder="手机(选填)"><br>
        <button onclick="doRegister()">注册</button> <span id="regMsg"></span>
    </div>
</div>
<div id="radiusModal" class="modal">
    <div class="modal-content"><span class="close" onclick="closeRadiusModal()">&times;</span><h3>半径搜索</h3>
        <input id="radiusLon" placeholder="经度(十进制)"><br><input id="radiusLat" placeholder="纬度(十进制)"><br>
        <input id="radiusMeters" placeholder="半径(米)"><br><button onclick="doRadiusSearch()">搜索</button>
    </div>
</div>
<div id="changePwdModal" class="modal">
    <div class="modal-content"><span class="close" onclick="closeChangePwdModal()">&times;</span><h3>修改密码</h3>
        <input type="password" id="oldPassword" placeholder="当前密码"><br>
        <input type="password" id="newPassword" placeholder="新密码"><br>
        <input type="password" id="confirmPassword" placeholder="确认新密码"><br>
        <button onclick="changePassword()">确认修改</button> <span id="pwdMsg"></span>
    </div>
</div>

<script>
let map, currentLayerGroup, mapLayers = {};
let currentItems = [];
let loggedInUser = null;
let drawControl = null;

function initMap() {
    let mapDiv = document.getElementById('map');
    if (!mapDiv) return;
    mapDiv.style.height = '400px';
    mapDiv.style.width = '100%';
    if (map) { map.invalidateSize(); return; }
    map = L.map('map').setView([36.5, 117.0], 7);
    const vec = L.tileLayer('https://webrd01.is.autonavi.com/appmaptile?lang=zh_cn&size=1&scale=1&style=8&x={x}&y={y}&z={z}', {attribution: '高德'});
    const img = L.tileLayer('https://webst01.is.autonavi.com/appmaptile?style=6&x={x}&y={y}&z={z}', {attribution: '高德卫星'});
    const ter = L.tileLayer('https://mt1.google.com/vt/lyrs=p&x={x}&y={y}&z={z}', {attribution: '地形'});
    mapLayers = { vec, img, ter };
    vec.addTo(map);
    document.getElementById('mapLayerSelect').addEventListener('change', e => {
        Object.values(mapLayers).forEach(l => map.removeLayer(l));
        mapLayers[e.target.value].addTo(map);
    });
    currentLayerGroup = L.layerGroup().addTo(map);
    window.addEventListener('resize', () => map.invalidateSize());
    setTimeout(() => map.invalidateSize(), 200);
}
function updateMapPoints(points) {
    if (!currentLayerGroup) return;
    currentLayerGroup.clearLayers();
    if (!points || !points.length) return;
    let bounds = [];
    points.forEach(p => {
        if (p.lon && p.lat) {
            let m = L.marker([p.lat, p.lon]).bindPopup(`<b>${escapeHtml(p.title||'')}</b><br>档号:${p.archive_no}`);
            currentLayerGroup.addLayer(m);
            bounds.push([p.lat, p.lon]);
        }
    });
    if (bounds.length) map.fitBounds(bounds);
}
function startDrawRectangle() {
    if (drawControl) map.removeControl(drawControl);
    drawControl = new L.Draw.Rectangle(map, { shapeOptions: { color: 'red', weight: 2 } });
    drawControl.enable();
    map.once('draw:created', e => {
        drawControl.disable();
        const bounds = e.layer.getBounds();
        fetch('/api/box_search', {
            method:'POST', headers:{'Content-Type':'application/json'},
            body: JSON.stringify({ min_lon: bounds.getWest(), max_lon: bounds.getEast(), min_lat: bounds.getSouth(), max_lat: bounds.getNorth() })
        }).then(r=>r.json()).then(data=> {
            renderResultList(data.items);
            updateMapPoints(data.items.filter(p=>p.lon_decimal&&p.lat_decimal).map(p=>({lon:p.lon_decimal, lat:p.lat_decimal, title:p.title, archive_no:p.archive_no})));
            document.getElementById('count').innerHTML = `共${data.total}条`;
            currentItems = data.items;
        });
    });
}
function showRadiusDialog() { document.getElementById('radiusModal').style.display='flex'; }
function closeRadiusModal() { document.getElementById('radiusModal').style.display='none'; }
function doRadiusSearch() {
    let lon = parseFloat(document.getElementById('radiusLon').value);
    let lat = parseFloat(document.getElementById('radiusLat').value);
    let radius = parseFloat(document.getElementById('radiusMeters').value);
    if (isNaN(lon)||isNaN(lat)||isNaN(radius)) { alert('请正确填写数值'); return; }
    fetch('/api/radius_search', { method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({lon,lat,radius}) })
        .then(r=>r.json()).then(data=> {
            renderResultList(data.items);
            updateMapPoints(data.items.filter(p=>p.lon_decimal&&p.lat_decimal).map(p=>({lon:p.lon_decimal, lat:p.lat_decimal, title:p.title, archive_no:p.archive_no})));
            document.getElementById('count').innerHTML = `共${data.total}条`;
            currentItems = data.items;
            closeRadiusModal();
        });
}
function clearMapOverlays() { if(currentLayerGroup) currentLayerGroup.clearLayers(); }
function escapeHtml(str) { if(!str) return ''; return str.replace(/[&<>]/g, m=>({'&':'&amp;','<':'&lt;','>':'&gt;'})[m]); }
async function search() {
    let params = new URLSearchParams({
        title: document.getElementById('title').value,
        organization: document.getElementById('organization').value,
        report_type: document.getElementById('report_type').value,
        mineral_type: document.getElementById('mineral_type').value,
        city: document.getElementById('city').value,
        county: document.getElementById('county').value,
        author: document.getElementById('author').value,
        archive_no: document.getElementById('archive_no').value
    });
    let resp = await fetch('/api/search?'+params);
    let data = await resp.json();
    renderResultList(data.items);
    updateMapPoints(data.items.filter(p=>p.lon_decimal&&p.lat_decimal).map(p=>({lon:p.lon_decimal, lat:p.lat_decimal, title:p.title, archive_no:p.archive_no})));
    document.getElementById('count').innerHTML = `共${data.total}条`;
    currentItems = data.items;
}
function renderResultList(items) {
    if (!items.length) { document.getElementById('resultList').innerHTML='<p>暂无数据</p>'; return; }
    let html = '';
    items.forEach(item=>{
        html+=`<div class="result-item"><div class="result-checkbox"><input type="checkbox" class="item-chk" data-id="${item.id}"></div>
        <div class="result-content"><div class="result-title">📄 ${escapeHtml(item.title||'')}</div>
        <div class="result-meta"><span>档号:${item.archive_no||'-'}</span><span>单位:${(item.organization||'-').substring(0,40)}</span><span>时间:${item.compile_date||'-'}</span></div>
        <div class="result-meta"><span>类型:${item.report_type||'-'}</span><span>矿种:${item.mineral_type||'-'}</span><span>位置:${item.city||''} ${item.county||''}</span><span>作者:${item.author||'-'}</span></div></div></div>`;
    });
    document.getElementById('resultList').innerHTML = html;
}
function resetSearch() { document.querySelectorAll('#title,#organization,#report_type,#mineral_type,#city,#county,#author,#archive_no').forEach(i=>i.value=''); search(); }
function selectAll() { document.querySelectorAll('.item-chk').forEach(cb=>cb.checked=true); }
function deselectAll() { document.querySelectorAll('.item-chk').forEach(cb=>cb.checked=false); }
async function exportSelected() {
    if (!loggedInUser) { alert('请先登录'); return; }
    let ids = Array.from(document.querySelectorAll('.item-chk:checked')).map(cb=>parseInt(cb.dataset.id));
    if (!ids.length) { alert('未选中任何记录'); return; }
    let resp = await fetch('/api/export', { method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({ids}) });
    if (resp.ok) {
        let blob = await resp.blob();
        let a = document.createElement('a');
        a.href = URL.createObjectURL(blob);
        a.download = `地质资料_${Date.now()}.xlsx`;
        a.click();
        URL.revokeObjectURL(a.href);
    } else {
        let err = await resp.json();
        alert('导出失败: ' + (err.error || '未知错误'));
    }
}
async function uploadExcel() {
    if (!loggedInUser || loggedInUser.role!=='admin') { alert('无权限'); return; }
    let file = document.getElementById('excelFile').files[0];
    if (!file) { alert('请选择文件'); return; }
    let fd = new FormData();
    fd.append('file', file);
    let span = document.getElementById('uploadStatus');
    span.innerText = '上传中...';
    let resp = await fetch('/api/upload', { method:'POST', body:fd });
    let data = await resp.json();
    span.innerText = data.message;
    if (data.success) search();
}
async function doLogin() {
    let uname = document.getElementById('loginUsername').value;
    let pwd = document.getElementById('loginPassword').value;
    let resp = await fetch('/api/login', { method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({username:uname,password:pwd}) });
    let data = await resp.json();
    if (data.success) {
        loggedInUser = data.user;
        sessionStorage.setItem('user', JSON.stringify(loggedInUser));
        showApp();
    } else alert('登录失败: ' + data.error);
}
function showApp() {
    document.getElementById('loginPanel').style.display='none';
    document.getElementById('appContent').style.display='block';
    document.getElementById('userPanel').innerHTML = `欢迎 ${loggedInUser.username} (${loggedInUser.role}) <button onclick="logout()" class="btn-outline">退出</button> <button onclick="showChangePwdModal()" class="btn-outline" style="background:#ffc107;color:#333;">修改密码</button>`;
    if (loggedInUser.role === 'admin') document.getElementById('adminUpload').style.display = 'block';
    initMap();
    search();
}
async function logout() {
    await fetch('/api/logout');
    sessionStorage.clear();
    location.reload();
}
function showRegisterModal() {
    fetch('/api/admin/settings').then(r=>r.json()).then(data=>{
        if (data.allow_register) document.getElementById('registerModal').style.display='flex';
        else alert('管理员未开放注册');
    });
}
async function doRegister() {
    let data = {
        username: document.getElementById('regUsername').value,
        password: document.getElementById('regPassword').value,
        department: document.getElementById('regDepartment').value,
        fullname: document.getElementById('regFullname').value,
        email: document.getElementById('regEmail').value,
        phone: document.getElementById('regPhone').value
    };
    if (!data.username||!data.password||!data.department||!data.fullname) { alert('带*为必填'); return; }
    let resp = await fetch('/api/register', { method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(data) });
    let res = await resp.json();
    if (res.success) { alert('注册成功，请登录'); closeRegisterModal(); }
    else alert(res.error);
}
function closeRegisterModal() { document.getElementById('registerModal').style.display='none'; }
function showChangePwdModal() { document.getElementById('changePwdModal').style.display='flex'; }
function closeChangePwdModal() { document.getElementById('changePwdModal').style.display='none'; }
async function changePassword() {
    let oldPwd = document.getElementById('oldPassword').value;
    let newPwd = document.getElementById('newPassword').value;
    let confirmPwd = document.getElementById('confirmPassword').value;
    if (!oldPwd || !newPwd) { document.getElementById('pwdMsg').innerText = '请填写完整'; return; }
    if (newPwd !== confirmPwd) { document.getElementById('pwdMsg').innerText = '两次新密码不一致'; return; }
    let resp = await fetch('/api/change_password', {
        method:'POST', headers:{'Content-Type':'application/json'},
        body: JSON.stringify({old_password: oldPwd, new_password: newPwd})
    });
    let data = await resp.json();
    if (data.success) { alert('密码修改成功，请重新登录'); logout(); }
    else document.getElementById('pwdMsg').innerText = data.error;
}
window.onload = async() => {
    let resp = await fetch('/api/check_session');
    let data = await resp.json();
    if (data.logged_in) { loggedInUser = data.user; showApp(); }
    else { document.getElementById('loginPanel').style.display='flex'; document.getElementById('appContent').style.display='none'; initMap(); }
};
</script>
</body>
</html>
'''

if __name__ == '__main__':
    init_data()
    print("\n🚀 服务启动: http://0.0.0.0:5000")
    print("👤 管理员: admin / admin123")
    app.run(host='0.0.0.0', port=5000, debug=False)
