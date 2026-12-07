# 简易人脸识别系统（FRS）

基于 Django + MySQL + `face_recognition` 的轻量人脸识别系统。一个 Django 进程、五个页面，
完成一条完整主线：

```text
登录 → 人脸识别页 → 打开摄像头 → 抓拍 → 后台比对 → 显示结果 → 写入记录
```

技术栈：Python 3.12、Django 5.0、MySQL 8、dlib / face_recognition、Bootstrap 5、ECharts、openpyxl。

## 目录

- [一、功能概览](#features)
- [二、角色与权限](#roles)
- [三、目录结构](#structure)
- [四、本机运行](#run)
- [五、换一台机器搭建](#setup)
- [六、关键参数](#config)
- [七、接口一览](#api)
- [八、数据模型](#models)
- [九、自动化测试](#tests)
- [十、常见问题](#faq)
- [十一、与需求文档的差异](#differences)
- [十二、上传 GitHub 前](#github)

<a id="features"></a>
## 一、功能概览

| 模块 | 能力 |
| --- | --- |
| 登录 / 注销 | Django 自带认证，登录后进入识别页 |
| 人脸识别 | 摄像头预览、抓拍、上传后台比对、结果展示 |
| 人员管理 | 人员增删改查、人脸录入/重录/删除、账号绑定、启停用、导出 Excel |
| 识别记录 | 按结果/部门/日期/姓名编号筛选、详情弹窗、导出 Excel、管理员删除/清空 |
| 统计看板 | 总次数、成功/失败次数、成功率、结果分布、近 7 天趋势 |
| 权限控制 | 管理员 / 普通人员两级权限，页面与接口双重校验 |

识别结果统一为六种，全部写入记录表：

| 结果 | 含义 |
| --- | --- |
| `success` | 识别成功 |
| `low` | 相似度偏低，建议调整姿态重试 |
| `unmatched` | 底库中未查询到 |
| `no_face` | 未检测到人脸 |
| `multi_face` | 检测到多张人脸 |
| `too_small` | 人脸过小 |

<a id="roles"></a>
## 二、角色与权限

角色直接使用 Django 自带字段判断，不额外建角色表：

- **管理员**：`is_staff` 或 `is_superuser` 为 `True`；
- **普通人员**：其余已登录账号。

| 页面 / 能力 | 地址 | 管理员 | 普通人员 |
| --- | --- | --- | --- |
| 登录 | `/login/` | 可用 | 可用 |
| 人脸识别 | `/recognize/` | 可用 | 可用 |
| 人员管理 | `/persons/` | 增删改查 + 账号绑定 + 启停用 + 导出 | 403 |
| 识别记录 | `/records/` | 全部记录 + 全部筛选 + 导出/删除/清空 | 本人操作或本人档案命中的记录，可看详情 |
| 统计看板 | `/dashboard/` | 可用 | 403 |
| Django 后台 | `/admin/` | 可用 | 不可用 |

管理员可在 `/admin/` 创建账号：勾选“职员状态”为管理员，不勾选为普通人员。

### 人员档案与账号绑定

每条人员档案可以绑定一个普通人员账号，一个账号只能绑定一人，管理员账号不可绑定。
演示时可在人员管理页给 `demo` 选择要绑定的人员。初始化脚本在 `demo` 和 `P001`
都未绑定时会把两者绑定，已有绑定不会被覆盖。绑定后：

- 导航显示 `demo · 人员姓名`；
- “我的记录”显示本账号操作的记录，以及识别结果为本人档案的记录，并标记“本人”；
- 识别成功且匹配到本人档案时，接口返回 `is_self=true`。

> 种子人员默认都没有人脸。要演示“识别为本人”，请先给 `demo` 当前绑定的人员录入照片。

<a id="structure"></a>
## 三、目录结构

```text
FRS/
├─ .gitignore
├─ README.md
├─ manage.py
├─ requirements.txt
├─ run.ps1                         # 一键迁移 + 启动（Windows）
├─ simpleface/                     # 项目配置
│  ├─ settings.py                  # 数据库、media、阈值、环境变量
│  ├─ local_settings.py            # 本机数据库密码（不入库，需本地创建）
│  ├─ test_settings.py             # 测试用内存 SQLite
│  ├─ urls.py
│  ├─ wsgi.py
│  └─ asgi.py
├─ faceapp/                        # 唯一业务应用
│  ├─ models.py                    # Person / FaceFeature / RecognizeLog
│  ├─ admin.py
│  ├─ tests.py                     # 绑定、筛选、删除、清空的回归测试
│  ├─ urls.py
│  ├─ migrations/
│  │  ├─ 0001_initial.py
│  │  └─ 0002_person_user.py       # Person 绑定账号
│  ├─ views/                       # 按业务拆分，统一在 __init__.py 导出
│  │  ├─ pages.py                  # 五个页面
│  │  ├─ person.py                 # 人员接口：增删改、绑定、启停用、导出
│  │  ├─ face.py                   # 人脸注册 + 识别
│  │  ├─ record.py                 # 记录筛选、详情、删除/清空、导出
│  │  └─ stats.py                  # 统计接口
│  ├─ utils/
│  │  ├─ response.py               # 统一 JSON 响应
│  │  ├─ permissions.py            # 管理员 / 普通人员权限校验
│  │  └─ face.py                   # 检测、特征、1:N 比对
│  ├─ templates/                   # base / login / recognize / persons / records / dashboard / 403
│  └─ static/
│     ├─ css/app.css
│     ├─ js/                       # common / camera / persons / face / records / dashboard
│     └─ vendor/                   # Bootstrap 5、ECharts（本地文件，断网可用）
├─ scripts/
│  ├─ init_data.py                 # 初始化账号、10 名种子人员与默认绑定规则
│  ├─ check_face.py                # 单图检测/距离自检
│  ├─ load_face.py                 # 命令行录入人脸
│  └─ verify_match.py              # 命令行验证 1:N 比对
├─ photos/                         # 演示照片（不入库，只有 README）
└─ media/                          # faces/ 与 captures/ 运行时上传（不入库）
```

<a id="run"></a>
## 四、本机运行

当前电脑已创建好 `E:\FRS\.venv`（Python 3.12，复用系统已有的 Django、mysqlclient、
Pillow、openpyxl，并额外安装了 dlib-bin / face_recognition）。

```powershell
cd E:\FRS
.\run.ps1
```

`run.ps1` 会使用 `.venv` 中的解释器，先执行迁移，再启动 `127.0.0.1:8000`。

如果 PowerShell 禁止执行脚本：

```powershell
powershell -ExecutionPolicy Bypass -File .\run.ps1
```

也可以手动启动：

```powershell
cd E:\FRS
.\.venv\Scripts\Activate.ps1
python manage.py migrate
python manage.py runserver 127.0.0.1:8000
```

浏览器打开 <http://127.0.0.1:8000/>，会跳转到登录页。

| 账号 | 密码 | 角色 | 说明 |
| --- | --- | --- | --- |
| `admin` | `admin123456` | 管理员 | 人员管理、全部记录、统计看板、后台 |
| `demo` | `demo123456` | 普通人员 | 人脸识别、本人记录；可在人员管理页绑定/改绑人员 |

> 摄像头只能在 `http://127.0.0.1:8000` 或 `http://localhost:8000` 下使用。
> 用局域网 IP + HTTP 访问时，浏览器不会授予摄像头权限。
> 这两个账号是演示账号，公开部署前请修改密码。

<a id="setup"></a>
## 五、换一台机器搭建

### 1. 安装 Python 与依赖

建议 Python 3.12（Windows 下已验证）：

```powershell
git clone <你的仓库地址> FRS
cd FRS
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

`requirements.txt` 中 `dlib-bin` 是 Windows 预编译轮子；Linux/macOS 请改装 `dlib`
（需要 cmake 和编译环境），或使用对应平台的预编译包。

### 2. 建库（MySQL 8）

```sql
CREATE DATABASE simple_face
  DEFAULT CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;
```

### 3. 配置数据库连接

复制本机配置的方式（`simpleface/local_settings.py` 已被 `.gitignore` 排除）：

```python
# simpleface/local_settings.py
DB_PASSWORD = "你的数据库密码"
```

或者使用环境变量，不创建该文件：

```powershell
$env:DB_PASSWORD = "你的数据库密码"
$env:DB_NAME = "simple_face"
$env:DB_USER = "root"
$env:DB_HOST = "127.0.0.1"
$env:DB_PORT = "3306"
```

同时建议设置：

```powershell
$env:DJANGO_SECRET_KEY = "请换成随机长字符串"
$env:DJANGO_DEBUG = "0"       # 本地开发可保持 1
```

### 4. 迁移并初始化

```powershell
python manage.py migrate
python scripts/init_data.py
```

### 5. 录入演示人脸

把正面照放到 `photos/`（该目录不入库），例如 `photos/P001.jpg`：

```powershell
python scripts/load_face.py P001 photos/P001.jpg
python scripts/verify_match.py photos/P001_2.jpg
```

也可以直接在「人员管理」页点「录入」上传照片。

### 6. 启动

```powershell
python manage.py runserver 127.0.0.1:8000
```

<a id="config"></a>
## 六、关键参数

人脸相关参数集中在 `simpleface/settings.py`，均支持环境变量覆盖：

| 参数 | 默认值 | 作用 |
| --- | --- | --- |
| `FACE_MATCH_THRESHOLD` | `0.40` | 距离 ≤ 0.40 判定识别成功 |
| `FACE_LOW_THRESHOLD` | `0.50` | 0.40～0.50 提示相似度偏低；大于 0.50 判定未查询到 |
| `FACE_MIN_SIZE` | `80` | 人脸短边小于 80px 提示“人脸过小” |
| `FACE_MAX_UPLOAD_MB` | `5` | 上传图片大小上限 |

其他环境变量：

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `DB_NAME` | `simple_face` | 数据库名 |
| `DB_USER` | `root` | 数据库账号 |
| `DB_PASSWORD` | 本机文件 / `123456` | 数据库密码 |
| `DB_HOST` | `127.0.0.1` | 数据库地址 |
| `DB_PORT` | `3306` | 数据库端口 |
| `DJANGO_SECRET_KEY` | 开发用默认值 | 生产环境必须覆盖 |
| `DJANGO_DEBUG` | `1` | 生产环境应设为 `0` |

<a id="api"></a>
## 七、接口一览

所有接口返回统一 JSON：成功 `{"status": true, "data": ..., "error": null}`，
失败 `{"status": false, "data": null, "error": "错误信息"}`。

| 方法 | 路径 | 权限 | 说明 |
| --- | --- | --- | --- |
| GET | `/api/persons/` | 管理员 | 人员分页列表，支持关键词/部门/状态 |
| GET | `/api/persons/options/` | 管理员 | 可绑定账号与部门选项 |
| POST | `/api/persons/save/` | 管理员 | 新增/编辑人员与账号绑定 |
| POST | `/api/persons/<id>/toggle/` | 管理员 | 在册/停用切换 |
| POST | `/api/persons/<id>/delete/` | 管理员 | 删除人员并清理人脸照片 |
| GET | `/api/persons/export/` | 管理员 | 按筛选条件导出人员 Excel |
| POST | `/api/face/register/` | 管理员 | 上传/更新人脸照片 |
| POST | `/api/face/<person_id>/delete/` | 管理员 | 删除某人员的人脸特征 |
| POST | `/api/recognize/` | 登录用户 | 抓拍图片识别并写入记录 |
| GET | `/api/records/` | 登录用户 | 记录分页；普通人员自动按本人过滤 |
| GET | `/api/records/export/` | 管理员 | 按筛选条件导出记录 Excel |
| POST | `/api/records/<log_id>/delete/` | 管理员 | 删除单条记录及抓拍图 |
| POST | `/api/records/clear/` | 管理员 | 清空全部记录及抓拍图 |
| GET | `/api/stats/` | 管理员 | 看板统计数据 |

<a id="models"></a>
## 八、数据模型

| 模型 | 关键字段 | 说明 |
| --- | --- | --- |
| `Person` | `code`（唯一）、`name`、`department`、`status`、`remark`、`user` | 人员档案；`user` 一对一绑定普通账号 |
| `FaceFeature` | `person`、`image`、`embedding`、`created_at` | 人脸底库；一个人员可存多张，当前录入会覆盖旧特征 |
| `RecognizeLog` | `person`、`image`、`distance`、`result`、`operator`、`created_at` | 识别记录；人员删除后记录保留但人员置空 |

删除规则：

- 删除人员：级联删除 `FaceFeature` 并清理 `media/faces/` 照片；历史记录保留，`person` 置空。
- 删除账号：`Person.user` 自动置空，人员档案不删除。
- 删除记录 / 清空记录：同时删除 `media/captures/` 下的抓拍图。

<a id="tests"></a>
## 九、自动化测试

使用内存 SQLite，不会读写 `simple_face` 开发库：

```powershell
cd E:\FRS
.\.venv\Scripts\python.exe manage.py test faceapp --settings=simpleface.test_settings
```

当前 5 项测试覆盖：

- 账号一对一绑定冲突；
- 人员停用后禁止录入人脸；
- 人员 Excel 导出；
- 记录筛选、普通人员可见范围与“本人”标记；
- 管理员删除单条记录、清空记录及抓拍图清理。

<a id="faq"></a>
## 十、常见问题

**摄像头打不开 / 没有画面**
使用 `127.0.0.1` 或 `localhost`，不要用局域网 IP + HTTP；检查浏览器摄像头权限，
并确认没有其他程序占用摄像头。

**一直提示“未检测到人脸”**
正对镜头、光线充足，人脸短边至少 80px；侧脸、遮挡、逆光都会影响检测。

**提示“未查询到”**
先确认目标人员已录入人脸且状态为“在册”；可在人员管理页查看“人脸”列是否为“已录入”。

**报 `No module named 'pkg_resources'`**
`setuptools` 82 已移除该模块，按 `requirements.txt` 安装 `setuptools==75.8.0`。

**`mysqlclient` 安装失败**
Windows 建议使用与 Python 版本匹配的预编译轮子；Linux 需要 MySQL/MariaDB 开发头文件。

**数据库连接失败**
确认 MySQL 服务已启动、`simple_face` 已创建，并检查 `DB_PASSWORD` /
`local_settings.py` 是否与当前机器一致。

**Linux/macOS 安装 `dlib-bin` 失败**
`dlib-bin` 主要面向 Windows；改用 `dlib` 并安装 cmake、C++ 编译工具。

**8000 端口被占用**
改用 `python manage.py runserver 127.0.0.1:8001`，仍然通过 `localhost` 访问即可使用摄像头。

<a id="differences"></a>
## 十一、与需求文档的差异

- 文档写 Django 4.2 LTS；本机已有 5.0.14，代码全部兼容 5.0，为避免重复安装直接沿用 5.0.14。
- `dlib-bin` 使用预编译轮子，不需要 Visual Studio Build Tools。
- `face_recognition_models` 依赖 `pkg_resources`，因此把 `setuptools` 固定在 75.8.0。
- 选做任务只实现了 S4（记录导出 Excel）；S1 多帧、S2 连续识别、S3 阈值实验未启用。
- 在原始需求之上补充了：账号绑定、人员启停用、人员导出、记录日期/部门筛选、详情弹窗、
  单条删除/清空、两级权限与自动化测试。

<a id="github"></a>
## 十二、上传 GitHub 前

### 不要提交的内容

| 内容 | 原因 | 状态 |
| --- | --- | --- |
| `simpleface/local_settings.py` | 含真实数据库密码 | 已忽略 |
| `media/` | 真实人脸底库、抓拍图 | 已忽略 |
| `photos/` | 演示照片、肖像 | 已忽略，仅保留 `README.md` |
| `.venv/` | 体积大、含本机路径 | 已忽略 |
| `.env`、`*.sql`、`*.dump`、`*.sqlite3` | 环境变量、数据库备份 | 已忽略 |
| `.idea/`、`__pycache__/`、`staticfiles/` | IDE 与构建产物 | 已忽略 |

这些规则已写入 `.gitignore`。但**不要用 GitHub 网页把整个 `FRS` 文件夹拖进去**，
网页上传不保证遵守 `.gitignore`；建议使用 Git 命令行或 GitHub Desktop，并在提交前检查 Changes。

### 提交前自检

```powershell
cd E:\FRS
git init
git add .
git status --short
git ls-files | Select-String 'local_settings|^media/|\.venv|\.env'
git ls-files photos
```

第一条检查命令应没有输出；第二条应只输出 `photos/README.md`。

确认后再提交：

```powershell
git commit -m "feat: 简易人脸识别系统"
git branch -M main
git remote add origin https://github.com/<你的用户名>/<仓库名>.git
git push -u origin main
```

### 公开仓库注意事项

- 只要包含真实人脸、真实姓名或单位数据，建议先设为**私有仓库**；公开演示请换假数据。
- README、Issues、截图中的人脸、用户名、人员姓名都要打码。
- `admin` / `demo` 是公开演示账号，部署到公网前必须改密码。
- GitHub 只能托管代码，不能直接运行 Django；GitHub Pages 也不能运行 Python/MySQL。
- 仓库只保留 1MB 左右的 ECharts 和 Bootstrap 静态文件，不需要 Git LFS；不要把视频、
  人脸数据集、数据库备份传上去。
- 如需开源，补充 `LICENSE`（如 MIT）；课程作业请先确认学校/课程对公开代码的要求。

### 如果误传了密码或人脸照片

1. 立即修改数据库密码和相关账号密码；
2. 用 `git rm --cached` 移除文件；
3. 已进入提交历史的，用 `git filter-repo` / BFG 重写历史后再强制推送；
4. 公开仓库一旦推送，应视为密码已泄露；人脸图片还需按隐私要求删除并评估影响。
