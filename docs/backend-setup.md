# Python 后端环境搭建

> 当前阶段：Milestone 2B-2 — 本机数据入口与当前模型会话

## 1. 环境选择

当前开发解释器：

```text
Python 3.13.14
64 bit AMD64
```

`CONVENTION`：项目后端使用 `F:\3DMT\backend\.venv` 独立虚拟环境，不向 ArcGIS Python、系统 Python 或其他科研软件环境安装项目依赖。

## 2. 当前依赖

| 依赖 | 用途 | 当前必要性 | 暂不采用的替代方案 |
|---|---|---|---|
| NumPy | 三维数组重排、有限值检查和统计 | `.rho` 含 1,044,288 个电阻率值，当前 Parser 必需 | Python 列表可读取，但维度变换和数值验证更易出错 |
| pyproj | WGS84/UTM 投影和逆投影 | 避免复制 MATLAB 旧投影公式，并为后续 `.prj` 读取准备 | 自行实现公式可行，但坐标轴、分区和精度维护风险更高 |
| FastAPI | 定义本机文件入口、返回模型摘要和 OpenAPI | 前端必须只消费标准接口 | 手写 HTTP 服务会增加上传、校验和文档维护成本 |
| Uvicorn | 在 `127.0.0.1` 启动 ASGI 服务 | 本机前后端联调必需 | 暂不引入生产进程管理器 |
| python-multipart | 解析两个文件的 `multipart/form-data` | FastAPI 文件上传必需 | 前端把文件转 Base64 JSON 会增大体积和内存占用 |
| pytest | 合成网格和错误分支自动验证 | 防止数组轴顺序回归 | `unittest` 可用，但测试表达更冗长 |
| httpx2 | FastAPI/Starlette 接口测试客户端 | 验证真实 HTTP 路由、文件上传和状态码 | 仅手工 curl 不能稳定覆盖失败分支 |

xarray、NetCDF、PostGIS 客户端本阶段均不安装。

本阶段实际验收版本：

```text
NumPy 2.5.2
pyproj 3.7.2
FastAPI 0.141.1
Uvicorn 0.52.3
python-multipart 0.0.32
httpx2 2.11.0
pytest 9.1.1
```

## 3. 创建环境

```powershell
cd F:\3DMT\backend
C:\Users\86181\AppData\Local\Programs\Python\Python313\python.exe -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

## 4. 验证命令

```powershell
.\.venv\Scripts\python.exe --version
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m mt3d_backend inspect-rho "F:\qingzang\模型结果\2026.3.24\name_LBFGS_135.rho"
.\.venv\Scripts\python.exe -m mt3d_backend inspect-dat "F:\qingzang\模型结果\2026.3.24\name_LBFGS_135.dat"
.\.venv\Scripts\python.exe -m mt3d_backend validate-rho-dat "F:\qingzang\模型结果\2026.3.24\name_LBFGS_135.rho" "F:\qingzang\模型结果\2026.3.24\name_LBFGS_135.dat" --without-layer-statistics
.\.venv\Scripts\python.exe -m uvicorn mt3d_backend.api:app --host 127.0.0.1 --port 8000
```

## 5. VS Code 解释器

在 VS Code 中执行 `Python: Select Interpreter`，选择：

```text
F:\3DMT\backend\.venv\Scripts\python.exe
```

这样编辑器运行、终端测试和以后启动 API 使用同一套环境。
