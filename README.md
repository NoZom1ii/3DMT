# 三维大地电磁可视化平台

这是一个以真实 MT 反演数据为基础的三维 GIS 学习型项目。项目会按 Milestone 逐步构建，每个阶段都必须留下可运行、可验证的结果。

## 当前进度

最新完成 **可视化界面收尾**。原“最大电阻率筛选”和四种显示模式已经合并为高导上限/高阻下限两个可选阈值。两项留空时保留全部体素：高导按自身外壳70%→85%→100%，中间值30%，高阻降为65%，突出高导主视觉；填写任一阈值后只创建命中范围的体素，范围外完全不显示。后端以固定10/30 Ω·m核心—包络规则识别主要高导候选，前端稳定显示白底黑字的C1、C2……编号，并提供独立开关。界面已改为中性浅色折叠工作台，并加入内置网格、天地图、Mapbox和自定义XYZ地图源配置。

Milestone 3A 的地下电阻率视觉效果已经用户确认满足当前需求，但连续旋转缩放与浏览器内存证据仍为 `UNKNOWN`，因此不把 M3A 的性能验收写成全部完成。

已经具备：

- Vue 3 + TypeScript 工程；
- Cesium 本地静态资源和不依赖网络的内置网格地球；
- 可折叠的图层面板、三维地图、属性面板和状态栏；
- 天地图影像/矢量、Mapbox卫星/街道和自定义XYZ瓦片入口；Key只保存在当前浏览器本地存储；
- 研究区暂定视角、地球透明度控制和返回研究区按钮；
- 与 MATLAB 一致的 `log10(ρ) + flipud(jet(64))` 图例、可编辑色带最小/最大值和地下渲染进度；
- 统一高导/高阻阈值筛选；留空时中间单元为30%背景、高阻65%；填写阈值后范围外体素完全不创建；
- 高导命中单元仅按自身三维连通体外壳执行70%→85%→100%渐变；显式筛选的高阻命中单元满亮，不再对全部核心区做水平外围渐变；
- TypeScript 检查和 Vite 生产构建；
- Python 3.13 独立后端环境；
- 当前 `LINEAR + Nidx=0` `.rho` 解析器；
- `inspect-rho` 模型摘要命令；
- `validate-rho-xyz` MATLAB 派生结果全量验证命令；
- 当前格式 `.dat` Parser 与 `inspect-dat` 命令；
- 基于全部测站控制点的 WGS84/UTM 相似变换；
- 核心区自动识别、逐层变化统计和 WGS84 GeoJSON 预览；
- FastAPI 双文件上传、健康检查、当前模型读取与清除接口；
- 事务式模型替换：新文件失败时保留旧模型；
- Vue 双文件选择、加载状态、错误/警告和真实模型摘要；
- 测站与地表核心网格GeoJSON风格空间接口；
- Cesium真实测站、205条去重核心区网格线和自动核心区定位；
- 测站/名称/网格开关、测站点选属性和空白取消选择；
- 指定前N层核心区地下响应，默认前10层共96,520格；
- Cesium批量立方体、真实层厚和可独立关闭的即时高亮整层外框；层位与深度数值集中在控制区和属性面板；
- 基于缓存响应重建的高导/高阻阈值、浅表前N层整层隐藏、独立 MATLAB 色带范围和地下图层开关；
- 模型会话独立保存色带范围，默认 `1～10000 Ω·m`；筛选留空显示全部且只控制可见性，只有色带范围改变色相；
- 严格200 km完整层显示边界；当前真实样本最大为第63层、底深度185,539 m；
- 三类内置HimaTibetMap-1.0断层资源，共381条有效LineString；
- 基于当前模型核心区 `4/3` 包围框的断层相交选择，并保留命中断层完整原始几何；
- 内置断层GeoJSON风格接口；当前真实模型命中46条，其中正断层28条、左旋10条、右旋8条；
- 用户 `.shp/.shx/.dbf/.prj` 与可选 `.cpg` 文件组输入、同名校验和单套用户断层会话；
- PolyLine单段/多段读取、按 `.prj` 转WGS84、名称字段或文件名回退、`4/3`相交选择和完整几何保留；
- 用户断层事务式替换、清除和新MT模型成功加载后自动清除；失败导入或失败模型加载保留旧状态；
- 真实GCF验证：EPSG:4326、UTF-8、5条/5段/44点全部命中，名称回退为 `GCF`；
- Cesium三类内置断层与用户断层同时显示：正断层橙黄、左旋洋红、右旋青蓝、用户亮绿；
- 四类断层独立开关、2/3 px线宽、约50 m抬升、300 km内去重名称和简单颜色说明；
- 后端保留 `4/3` 查询命中断层的完整原始几何，前端按地表核心网格 `bbox` 只绘制核心区内部线段；
- 固定10/30 Ω·m核心—包络、三维面邻接连通、规模/层数/物理体积过滤和稳定西—东编号的高导候选接口；
- 当前真实模型识别8个主要临时候选并标注C1～C8；白底黑字编号可独立开关；分析只覆盖核心区和200 km内完整层；
- 35 个后端自动测试、3个MATLAB色带测试、6个透明度测试、7个断层裁剪测试，以及61层、860,832个真实值的交叉验证；
- 真实HTTP上传、地下接口和生产构建验证。

当前明确不包含：

- 浏览器直接解释 `.rho`、`.dat`、`.xyz` 或 MATLAB 原始文件布局；
- PostGIS、NetCDF/Zarr 和 GeoServer；
- 地形、MBTiles文件直读和完整离线瓦片管理；自定义XYZ目前要求浏览器可访问的瓦片服务；
- 基于电阻率变化的自动推荐最大显示层（第一版暂用严格200 km完整层边界）。
- M3A默认96,520格的WebGL可见性能结论（当前待补测）。

## 运行后端

```powershell
cd F:\3DMT\backend
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m mt3d_backend inspect-rho "F:\qingzang\模型结果\2026.3.24\name_LBFGS_135.rho"
.\.venv\Scripts\python.exe -m mt3d_backend inspect-dat "F:\qingzang\模型结果\2026.3.24\name_LBFGS_135.dat"
.\.venv\Scripts\python.exe -m mt3d_backend validate-rho-dat "F:\qingzang\模型结果\2026.3.24\name_LBFGS_135.rho" "F:\qingzang\模型结果\2026.3.24\name_LBFGS_135.dat" --without-layer-statistics
```

启动本机 API：

```powershell
cd F:\3DMT\backend
.\.venv\Scripts\python.exe -m uvicorn mt3d_backend.api:app --host 127.0.0.1 --port 8000
```

保持这个终端运行，再启动前端。接口文档位于 `http://127.0.0.1:8000/docs`。

详细命令见 `backend/README.md` 和 `docs/backend-setup.md`。

## 运行前端

环境要求：Node.js 20.19+ 或 22.12+。当前开发机已使用 Node.js 24.18.1 验证。

```powershell
cd F:\3DMT\frontend
F:\nodejs\npm.cmd install
F:\nodejs\npm.cmd run dev
```

终端显示本地地址后，在浏览器访问该地址。默认通常为：

```text
http://localhost:5173/
```

生产构建验证：

```powershell
cd F:\3DMT\frontend
F:\nodejs\npm.cmd run build
F:\nodejs\npm.cmd run test:color
```

成功时生成 `frontend/dist/`，并看到 `built in ...` 提示。

## 项目目录

```text
F:\3DMT
├─ frontend/                 Vue + TypeScript + Cesium 前端
├─ backend/                  Python Parser、CLI 与自动测试
├─ docs/                     数据、架构、运行和阶段记录
├─ AGENTS.md                 项目协作与数据判断规则
└─ README.md                 项目入口说明
```

## 当前验收边界

当前可视化已实现稳定高导候选、双阈值显示、折叠式浅色工作台和地图配置。候选识别仍是临时自动分析，不等同于地质解释；在线地图成功响应需由用户使用有效Key进一步验收。按用户最新安排，先验收界面，再由用户手动学习封装流程；当前未引入Electron。空间分析和PostGIS暂缓。

详细说明见：

- [前端搭建与验收](docs/frontend-setup.md)
- [当前架构与数据边界](docs/architecture.md)
- [Python 后端环境](docs/backend-setup.md)
- [`.rho` Parser 契约](docs/parser-contract.md)
- [标准模型 v1](docs/standard-model-v1.md)
- [第一版产品需求](docs/product-requirements-v1.md)
- [坐标定位验证](docs/coordinate-validation.md)
- [本机 API 与数据入口](docs/api-integration.md)
- [断层数据契约](docs/fault-data-contract.md)
- [断层渲染验收](docs/fault-rendering-validation.md)
- [高导候选识别与阈值显示验收](docs/conductor-identification-validation.md)
- [测站与地表网格渲染验收](docs/rendering-validation.md)
- [地下模型UI状态](docs/ui-state-notes.md)
- [地下模型性能基线](docs/performance-baseline.md)
- [旧前端原型审计](docs/reference-prototype-analysis.md)
- [开发日志](docs/development-log.md)
