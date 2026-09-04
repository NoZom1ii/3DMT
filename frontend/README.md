# MT 3D GIS 前端

本目录是项目的 Vue 3 + TypeScript + Cesium 前端。

```powershell
cd F:\3DMT\frontend
F:\nodejs\npm.cmd install
F:\nodejs\npm.cmd run dev
```

加载 `.rho + .dat` 前需要另开终端启动本机后端：

```powershell
cd F:\3DMT\backend
.\.venv\Scripts\python.exe -m uvicorn mt3d_backend.api:app --host 127.0.0.1 --port 8000
```

生产构建：

```powershell
F:\nodejs\npm.cmd run build
```

完整的阶段范围、架构边界和验收说明见项目根目录：

- `F:\3DMT\README.md`
- `F:\3DMT\docs\frontend-setup.md`
- `F:\3DMT\docs\architecture.md`

当前前端允许用户选择 `.rho + .dat`，但只负责上传；文件解析、核心区识别、坐标拟合和实际电阻率标准化均由本机后端完成。M3A在测站与地表核心网格基础上，默认请求前10层核心区并用批量Primitive绘制地下立方体，支持高亮层、最大电阻率筛选、色带最大值、真实深度和独立开关。当前自动测试与生产构建已通过，WebGL可见性能验收状态见 `F:\3DMT\docs\performance-baseline.md`。
