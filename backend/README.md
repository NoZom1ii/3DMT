# MT 3D GIS Backend

当前后端提供经过验证的 `.rho/.dat` 解析、MATLAB数值对照、核心区识别、WGS84定位、本机FastAPI文件入口、单套内存模型会话，以及测站、地表核心网格、指定前N层地下电阻率、三类内置断层、单套用户Shapefile断层和临时高导候选接口。不包含Cesium绘制、数据库、持久化、切片或LOD。

## 初始化

```powershell
cd F:\3DMT\backend
C:\Users\86181\AppData\Local\Programs\Python\Python313\python.exe -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

## 检查真实模型

```powershell
.\.venv\Scripts\python.exe -m mt3d_backend inspect-rho "F:\qingzang\模型结果\2026.3.24\name_LBFGS_135.rho"
```

与 MATLAB 派生 `.xyz` 的第三列做全量数值对照：

```powershell
.\.venv\Scripts\python.exe -m mt3d_backend validate-rho-xyz `
  "F:\qingzang\模型结果\2026.3.24\name_LBFGS_135.rho" `
  "F:\qingzang\模型结果\2026.3.24\3d"
```

该命令明确忽略 `.xyz` 的经纬度列，只验证 `log10(ρ)`。

## 检查测站和模型定位

```powershell
.\.venv\Scripts\python.exe -m mt3d_backend inspect-dat `
  "F:\qingzang\模型结果\2026.3.24\name_LBFGS_135.dat"

.\.venv\Scripts\python.exe -m mt3d_backend validate-rho-dat `
  "F:\qingzang\模型结果\2026.3.24\name_LBFGS_135.rho" `
  "F:\qingzang\模型结果\2026.3.24\name_LBFGS_135.dat" `
  --without-layer-statistics `
  --geojson-output "F:\3DMT\artifacts\m2b1-georeference-preview.geojson"
```

不加 `--without-layer-statistics` 时，JSON 会包含74层核心区层间变化统计。

## 运行测试

```powershell
.\.venv\Scripts\python.exe -m pytest
```

## 启动本机 API

```powershell
cd F:\3DMT\backend
.\.venv\Scripts\python.exe -m uvicorn mt3d_backend.api:app --host 127.0.0.1 --port 8000
```

启动后：

- 健康检查：`http://127.0.0.1:8000/api/health`
- OpenAPI 调试页面：`http://127.0.0.1:8000/docs`
- 测站图层：`http://127.0.0.1:8000/api/models/current/stations`
- 地表核心网格：`http://127.0.0.1:8000/api/models/current/surface-grid`
- 前10层地下电阻率：`http://127.0.0.1:8000/api/models/current/resistivity-volume?maximum_layer=10`
- 当前模型范围内置断层：`http://127.0.0.1:8000/api/models/current/faults/builtin`
- 当前用户断层状态：`GET http://127.0.0.1:8000/api/models/current/faults/user`
- 导入用户断层：`POST http://127.0.0.1:8000/api/models/current/faults/user`
- 清除用户断层：`DELETE http://127.0.0.1:8000/api/models/current/faults/user`
- 当前高导候选：`GET http://127.0.0.1:8000/api/models/current/conductors`
- 前端通过 Vite 的 `/api` 代理访问，不解释原始文件格式。

内置断层接口必须在当前模型加载后访问。它以地表核心网格包围框中心将宽、高放大到 `4/3`，选择与该范围相交的断层，并返回每条命中断层的完整原始几何。当前权威模型命中46条：正断层28条、左旋走滑10条、右旋走滑8条。M3B-1只提供后端数据，前端暂时不会显示这些断层。

用户断层导入也必须先有当前模型。`POST` 使用 `multipart/form-data` 字段 `shp_file/shx_file/dbf_file/prj_file` 和可选 `cpg_file`；文件必须同名。`.prj` 用于转换到WGS84；无 `.cpg` 时严格尝试UTF-8。新数据完全成功后才替换旧用户断层，失败不会破坏旧状态；新MT模型成功加载或清除当前模型时，用户断层一并清除。

新增轻量运行依赖 `pyshp` 负责Shapefile几何与DBF属性读取；已有 `pyproj` 负责CRS解析与WGS84转换。未采用GDAL，是因为当前只需要本机Shapefile线数据，轻量方案安装和未来Electron打包成本更低。

高导候选接口在核心区与200 km内完整层上，使用固定10/30 Ω·m核心—包络、三维面6邻接和规模过滤生成稳定C编号。当前没有空气/海水/无效区分析掩膜，响应状态明确为临时候选；用户前端阈值不会改变C编号。

数据约定与限制见：

- `F:\3DMT\docs\parser-contract.md`
- `F:\3DMT\docs\standard-model-v1.md`
- `F:\3DMT\docs\backend-setup.md`
- `F:\3DMT\docs\coordinate-validation.md`
- `F:\3DMT\docs\api-integration.md`
- `F:\3DMT\docs\fault-data-contract.md`
- `F:\3DMT\docs\conductor-identification-validation.md`
