# MT 3D GIS Codex 对话交接说明

> 交接日期：2026-08-28  
> 项目工作目录：`F:\3DMT`  
> 当前最新完成阶段：Milestone 3B-1  
> 推荐下一阶段：Milestone 3B-2 用户断层 Shapefile 输入  
> 用途：把本文件交给新的 Codex 对话，使其在不重新猜测需求的情况下继续工作。

## 0. 给新 Codex 的第一条指令

开始任何修改前，必须按顺序完整阅读：

1. `F:\3DMT\AGENTS.md`；
2. 本交接文件；
3. `F:\3DMT\README.md`；
4. `F:\3DMT\docs\product-requirements-v1.md`；
5. `F:\3DMT\docs\fault-data-contract.md`；
6. `F:\3DMT\docs\api-integration.md`；
7. `F:\3DMT\docs\architecture.md`；
8. `F:\3DMT\docs\documentation-plan.md`；
9. `F:\3DMT\docs\development-log.md` 的最近阶段记录。

然后先向用户报告：

- 你理解的当前进度；
- 下一Milestone的范围与明确不包含项；
- 文档检查结果；
- 仍需用户确认的问题。

用户已经明确要求：**以后修改或写代码前，必须先提问并确认理解了需求，不能只顾写代码后再返工。** 已冻结的需求不必反复要求用户从头回答，但遇到会改变产品行为、数据契约、依赖或阶段范围的空白，必须先问。

## 1. 项目目标

这是一个本机运行的MT地下电性结构三维GIS可视化与解释平台，同时也是用户第一次开发软件时用于学习GIS开发的项目。

核心产品目标：

- 用户输入一组 `.rho + .dat`；
- 后端解析、联合定位并生成统一数据模型；
- Cesium真实地球上同时显示测站、地表核心区计算网格、地下电阻率立方体和断层；
- 后续再加入空间分析、PostGIS、NetCDF/Zarr和Electron封装；
- 每个Milestone都必须有可运行、可验证的最小结果，不一次性生成整个项目。

## 2. 不可违反的协作和数据原则

### 2.1 阶段原则

- 每次只推进一个Milestone；
- 开始和结束阶段都检查 `docs/documentation-plan.md`；
- 不能在关键数据约定、运行说明或验收记录缺失时宣布完成；
- 新依赖必须说明用途、当前必要性和替代方案；
- 不因未来可能需要就提前引入LOD、Octree、Shader或Volume Rendering。

### 2.2 数据结论状态

所有重要数据判断使用：

- `CONFIRMED`：由真实文件和代码验证；
- `CONVENTION`：本项目主动选择的统一约定；
- `UNKNOWN`：尚未验证，禁止猜测。

### 2.3 前后端边界

- 前端不解释MATLAB/ModEM原始文件行结构；
- 前端只依赖后端统一API；
- 当前后端是本机FastAPI单进程、单模型内存会话；
- 当前没有PostGIS、NetCDF/Zarr、GeoServer或持久化；
- 先完成Vue + TypeScript + Cesium Web原型，再引入Electron。

### 2.4 Git状态提醒

最近一次检查时，`F:\3DMT` 虽然存在 `.git`，但 `git status --short` 将项目内容显示为未跟踪文件。不要假设存在可恢复的提交基线，不要执行 `git reset --hard`、`git clean` 或删除用户文件。开始新阶段时应再次只读检查状态。

## 3. 权威输入、参考代码和外部数据路径

### 3.1 当前权威MT模型

- `.rho`：`F:\qingzang\模型结果\2026.3.24\name_LBFGS_135.rho`
- `.dat`：`F:\qingzang\模型结果\2026.3.24\name_LBFGS_135.dat`

这两个文件属于同一模型，是当前解析、定位和验收的权威样本。

### 3.2 MATLAB算法参考

- 主入口：`D:\科研\大地电磁测深法\5-MT三维反演\EM3DVP\EM3DVP.m`
- 同目录相关读取与绘图代码已经用于确认 `.rho` 数值模式和MATLAB色带规则。

### 3.3 旧纯前端原型

- 目录：`F:\soulmap\3dmt`
- 重点文件：`F:\soulmap\3dmt\3dmt4.0.html`

它是交互和视觉参考，不是当前架构。旧原型在浏览器直接处理数据，现项目必须让后端解析、前端消费标准API。

### 3.4 `.ws` 参考文件

- `F:\qingzang\模型结果\2026.03.31\GCF0331.ws`

此 `.ws` 与当前 `name_LBFGS_135.rho/.dat` **不属于同一个模型，禁止混用**。当前产品权威输入仍为 `.rho + .dat`，后端已经可以从 `.rho` 得到网格尺寸和各方向单元宽度，因此当前不要求用户再输入 `.ws`。

### 3.5 `.xyz` 参考

- `F:\qingzang\模型结果\2026.3.24\3d`

当前仅用这些MATLAB派生文件的第三列验证 `log10(ρ)` 数值。用户曾因导出时中心坐标输入错误导致 `.xyz` 经纬度偏差，所以派生 `.xyz` 坐标不是权威位置；将来添加 `.xyz` 输入时用户会提供正确中心坐标。

### 3.6 断层数据

内置数据的开发期来源：

- 原始GMT目录：`D:\科研\大地电磁测深法\gmt0\faults-tibet`
- 转换GeoJSON目录：`F:\duanceng\gmt`
- 当前已内置：
  - `F:\duanceng\gmt\normal_faults.geojson`
  - `F:\duanceng\gmt\sinistral_faults.geojson`
  - `F:\duanceng\gmt\dextral_faults.geojson`

用户Shapefile参考：

- 文件组目录：`F:\duanceng\input`
- 主文件：`F:\duanceng\input\GCF.shp`

## 4. 当前真实数据已经确认的事实

### 4.1 `.rho`

- `CONFIRMED`：模型形状为 `74 × 96 × 147`，顺序为深度、南北、东西；
- `CONFIRMED`：总单元数1,044,288；
- `CONFIRMED`：头部为 `LINEAR + Nidx=0`，文件值是实际电阻率，不是log10值；
- `CONFIRMED`：电阻率范围约 `0.0367497～176962 Ω·m`；
- 当前Parser只支持已验证的 `LINEAR + Nidx=0`，不支持时必须明确失败，不能猜；
- 后端如果未来支持 `LOG10/LOGE`，API仍应向前端输出实际 `Ω·m`。

### 4.2 `.dat` 与定位

- `CONFIRMED`：141个测站、45个周期、35,847条记录；
- 用户要求信任 `.dat` 的测站经纬度；第一版统一约定为WGS84；
- 当前使用全部141个测站把模型局部坐标拟合到WGS84/自动UTM；
- `CONFIRMED`：平均残差约42.13 m、P95约72.73 m、最大约84.90 m；
- 定位误差可以警告但继续显示；
- 第一版不使用测站高程和真实地形，测站与断层放在地球表面附近，地下模型从表面向下。

### 4.3 核心区和显示边界

- `CONFIRMED`：自动核心区为 `76 × 127` 个水平单元，每层9,652格；
- `CONFIRMED`：地表只需205条共享网格线，其中4条外边界；
- 地下立方体始终只显示核心区；
- 默认请求和显示前10层，共96,520格；
- 只允许返回层底不超过200 km的完整层；当前第63层底185,539 m，是最后允许层，第64层越界；
- 网格核心区必须动态识别，不应硬编码索引或固定3 km假设。

## 5. 已完成的Milestone和当前实现

### 5.1 前端基础与地表图层

已经实现：

- Vue 3 + TypeScript + Vite；
- Cesium本地静态资源和离线椭球；
- 数据加载、图层、属性、状态、工具栏等基础UI；
- 测站点、按缩放显示名称、测站名称开关；
- 地表核心网格开关；
- 真实模型自动定位；
- 同时只显示一套MT模型，新加载替换旧模型。

### 5.2 地下电阻率显示（M3A）

已经实现并经用户确认视觉效果满足当前需要：

- 默认显示前10层；
- 真实层厚和负高度；
- 立方体不提供点击信息；
- 高亮层用青色整层外框，按钮或键盘上下切换，不重新上传或解析模型；
- 西北角绿色短深度尺和左上角当前层/深度信息卡；
- 严格最大电阻率筛选：只保留 `ρ < 阈值`，等于或高于阈值不创建；
- 筛选留空恢复全部；
- 隐藏浅表前N层；
- 筛选和浅表隐藏只决定可见性，不允许改变保留单元色相；
- 用户单独编辑色带最小/最大值；默认 `1～10000 Ω·m`；
- 完全参考MATLAB：颜色依据 `log10(ρ)`，使用 `flipud(jet(64))` 和64级索引；
- 低阻为红黄，高阻为蓝紫；
- 四种透明度模式：综合异常、高导聚焦、高阻聚焦、均匀显示；
- 默认“综合异常”，核心区水平四周逐渐透明，深度方向不做外围渐变。

未完成的M3A证据：

- 连续斜视、旋转缩放、不同高亮层的长期交互；
- 浏览器内存和稳定性完整记录。

因此M3A视觉效果可以继续使用，但完整性能结论仍为 `UNKNOWN`。

### 5.3 M3B-1 内置断层后端

已经完成：

- 三类内置HimaTibetMap-1.0 GeoJSON打包到 `backend/src/mt3d_backend/resources/faults/`；
- 正断层132条、左旋走滑167条、右旋走滑82条，共381条和3,213个点；
- 系统类别由资源文件身份决定，不依赖存在拼写噪声的原始 `Type`；
- 核心区WGS84包围框宽高以中心放大到 `4/3`；
- 任意线段与查询框相交即选择；
- 选择后返回整条原始几何，不裁剪到查询框；
- 新接口：`GET /api/models/current/faults/builtin`；
- 无当前模型时返回统一 `404 / no_current_model`；
- 权威模型实际命中46条：正断层28、左旋10、右旋8；
- 返回约30,835 bytes，本机TestClient约0.020 s；
- 后端22项测试全部通过。

当前前端尚未请求或绘制这个断层接口。

## 6. 当前API

FastAPI版本标识为 `0.6.0`。当前接口：

| 方法 | 路径 | 状态 |
|---|---|---|
| GET | `/api/health` | 已实现 |
| POST | `/api/models/load` | 已实现，上传 `.rho + .dat` |
| GET | `/api/models/current` | 已实现 |
| GET | `/api/models/current/stations` | 已实现 |
| GET | `/api/models/current/surface-grid` | 已实现 |
| GET | `/api/models/current/resistivity-volume?maximum_layer=N` | 已实现 |
| GET | `/api/models/current/faults/builtin` | M3B-1已实现 |
| DELETE | `/api/models/current` | 已实现 |

模型加载是事务式替换：新文件完全成功才替换旧模型；失败时删除新临时目录并保留旧模型。

## 7. 第一版断层产品规则（已由用户确认）

### 7.1 两类来源

1. 内置：正断层、左旋走滑、右旋走滑；
2. 用户导入：第一版构造类别固定为“断层”，不再选择子类型。

内置与用户断层可以同时显示，各有开关，不自动去重。

### 7.2 空间范围

- 断层范围依据当前核心区包围框宽高放大到 `4/3`；
- 断层只要有一部分进入范围，就完整显示整条线；
- 不裁剪超出范围的部分；
- 当前数据都是较短断层，长距离断裂带以后另行设计裁剪和LOD。

### 7.3 用户Shapefile输入

- Web阶段使用文件选择器一次多选完整同名文件组；
- `.shp/.shx/.dbf/.prj` 必需，`.cpg` 可选；
- 缺少 `.prj` 必须停止加载，不能猜CRS；
- 按 `.prj` 转换到WGS84；
- 缺少 `.cpg` 时先尝试UTF-8，失败则报告编码错误；
- Electron阶段可以让用户只选择 `.shp`，桌面层自动收集同目录同名附属文件，再复用同一后端校验逻辑；
- 有 `Name/name/NAME` 时作为名称，没有时使用文件名；
- 同时只保存一套用户断层，新导入替换旧数据；
- 加载新的 `.rho + .dat` 时清除旧的用户断层；
- 导入数据与内置数据不自动去重。

参考GCF文件组已调查：

- `CONFIRMED`：EPSG:4326；
- `CONFIRMED`：UTF-8；
- `CONFIRMED`：5条有效LineString、44个坐标点；
- `CONFIRMED`：属性只有 `Id`，名称应回退为 `GCF`；
- `CONFIRMED`：其中4/5与内置Gyaring Co相关断层几何重合，但用户明确要求不去重。

### 7.4 前端显示规则

- 三类内置断层默认全部打开，分别有开关；
- 用户断层有独立开关；
- 没有加载MT模型时，内置开关保持默认选中但显示等待状态，用户导入按钮禁用；
- 临时颜色：正断层橙黄、左旋洋红、右旋青蓝、用户断层亮绿；
- 内置线宽2 px，用户断层3 px；
- 线放在椭球表面上方约50 m避免闪烁；
- 远处只显示线，放大后显示名称；
- 同名多段只标注一次；
- 第一版断层只显示线和名称，不要求点击属性；
- 提供简单颜色说明；正式地质符号和图例以后调研。

## 8. 下一步推荐：Milestone 3B-2

### 8.1 建议目标

得到一个最小可运行闭环：用户在网页选择完整GCF Shapefile文件组，后端验证组成、读取属性和CRS、转换WGS84、按当前模型 `4/3` 范围选择完整断层，并在单套内存会话中返回摘要。此阶段可以暂不在Cesium绘线，绘制属于M3B-3。

### 8.2 开始前必须做的文档检查

根据 `documentation-plan.md`：

- 已存在并有效：`fault-data-contract.md`、`api-integration.md`、`architecture.md`；
- 本阶段需要更新：`fault-data-contract.md`、`api-integration.md`、`README.md`、`backend/README.md`、`development-log.md`；
- 本阶段需要补充：Shapefile Parser真实测试、错误案例和运行说明；
- 暂不需要：`fault-rendering-validation.md`，它属于M3B-3。

### 8.3 新对话开始编码前仍应确认的问题

这些问题目前没有必要在本交接中替用户做决定：

1. M3B-2是否同时实现Web文件选择器与后端上传闭环，还是先只做后端接口；推荐同时做最小闭环，但必须由用户确认；
2. 第一版是否只接受LineString，还是也要拆分并支持MultiLineString；参考GCF只能证明LineString；
3. Shapefile读取依赖选择，例如轻量 `pyshp + pyproj` 或GDAL系方案；必须说明安装成本和Electron打包影响再决定；
4. 用户断层接口的最终路径、上传字段名和摘要字段；应先更新契约，再实现；
5. 新MT模型加载成功后清除用户断层；若新MT模型加载失败，是否保留旧模型及其用户断层。推荐遵守现有事务语义保留，但需明确写入契约。

### 8.4 建议验收

- 完整GCF文件组成功；
- 缺 `.shp/.shx/.dbf/.prj` 分别返回可理解错误；
- 无 `.cpg` 的UTF-8回退成功和失败案例；
- 非WGS84 `.prj` 的转换用可控测试文件验证；
- 没有名称字段时返回 `GCF`；
- 与 `4/3` 范围相交时返回完整几何；
- 新用户数据替换旧用户数据；
- 新MT模型成功加载后清除用户断层；
- 失败的用户导入不破坏当前有效用户断层；
- 无当前MT模型时禁止导入或返回稳定错误；
- 后端自动测试、真实文件测试和文档全部记录。

## 9. M3B-3 之后的空间分析和数据库方向

用户刚讨论过：当体数据和断层线同时存在后，可以开始简单空间分析。

推荐顺序：

1. 完成M3B-2用户断层输入；
2. 完成M3B-3 Cesium断层显示；
3. 做一个不依赖数据库的最小2D/2.5D空间分析原型；
4. 确认分析规则有实际价值后，再进入PostGIS阶段。

可先验证的分析：

- 测站到最近断层距离；
- 断层缓冲区内指定深度层的高导/高阻单元；
- 距断层不同距离分组的电阻率统计；
- 沿断层方向提取电阻率剖面；
- 低阻异常与断层地表迹线的水平投影关系。

重要限制：当前断层只有地表迹线，没有倾向、倾角和地下断层面，因此只能称为二维/2.5D关联，不能声称某个地下体素被断层真实穿过。

最终推荐混合存储：

- PostGIS：项目、数据集元数据、测站、断层、核心区、坐标参考、缓冲区和空间分析结果；
- NetCDF/Zarr：三维电阻率数组、网格边界、层深和大规模数值；
- FastAPI：组合两类存储并向前端提供统一API。

WGS84适合交换和保存，但公里/米距离不能直接用经纬度“度”计算。未来使用PostGIS `geography`，或转换到适合研究区的米制投影后计算。

## 10. 当前重要限制和UNKNOWN

- `.dat`经纬度按WGS84使用是当前约定，精确原始投影过程尚未从数据生产链完全验证；
- 派生 `.xyz` 坐标因错误中心参数不可信；
- 内置HimaTibetMap-1.0当前本机来源包没有许可证正文；研发可以继续，但Electron对外分发前必须从官方来源归档许可并增加署名；
- M3A浏览器长期内存与连续交互证据未完整；
- 当前没有用户Shapefile Parser和会话；
- 当前没有Cesium断层图层；
- 当前没有数据库、持久化、在线业务底图和地形；
- 当前异常透明度模式是视觉强调，不是电阻率成因或固定地球物理阈值。

## 11. 关键代码地图

### 后端

- `backend/src/mt3d_backend/api.py`：FastAPI路由；
- `backend/src/mt3d_backend/api_models.py`：API响应模型；
- `backend/src/mt3d_backend/model_session.py`：单套模型会话与事务替换；
- `backend/src/mt3d_backend/parsers/rho.py`：`.rho` Parser；
- `backend/src/mt3d_backend/parsers/dat.py`：`.dat` Parser；
- `backend/src/mt3d_backend/georeference.py`：测站控制定位；
- `backend/src/mt3d_backend/spatial_layers.py`：测站和地表网格；
- `backend/src/mt3d_backend/volume_layers.py`：地下前N层响应；
- `backend/src/mt3d_backend/built_in_faults.py`：内置断层校验、4/3相交和完整几何；
- `backend/tests/`：当前22项测试。

### 前端

- `frontend/src/App.vue`：模型与显示会话状态；
- `frontend/src/api/models.ts`：后端类型和请求；
- `frontend/src/components/DataLoader.vue`：当前 `.rho + .dat` 输入；
- `frontend/src/components/LayerPanel.vue`：图层开关；
- `frontend/src/components/CesiumView.vue`：场景图层整合；
- `frontend/src/components/VolumeControls.vue`：地下筛选、高亮和模式；
- `frontend/src/gis/modelLayers.ts`：测站和网格；
- `frontend/src/gis/resistivityVolume.ts`：批量地下立方体；
- `frontend/src/gis/matlabColormap.ts`：MATLAB `flipud(jet(64))`；
- `frontend/src/gis/opacityTransfer.ts`：综合异常和外围透明度。

## 12. 运行与验证命令

### 后端

```powershell
cd F:\3DMT\backend
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m uvicorn mt3d_backend.api:app --host 127.0.0.1 --port 8000
```

Swagger：`http://127.0.0.1:8000/docs`

最近验证结果：22项后端测试通过。

### 前端

```powershell
cd F:\3DMT\frontend
F:\nodejs\npm.cmd run dev
```

浏览器通常打开：`http://localhost:5173/`

构建和测试：

```powershell
cd F:\3DMT\frontend
F:\nodejs\npm.cmd run build
F:\nodejs\npm.cmd run test:color
F:\nodejs\npm.cmd run test:opacity
```

已知前端测试：3项MATLAB色带测试、4项透明度测试。

## 13. 可直接复制到新 Codex 对话的开场提示词

```text
请把 F:\3DMT 作为项目工作目录。先完整阅读：
1. F:\3DMT\AGENTS.md
2. F:\3DMT\docs\codex-handoff-2026-08-28.md
3. 交接文件第0节列出的其他权威文档

不要立即写代码。先向我总结你理解的当前进度、下一Milestone边界、文档检查结果，以及Milestone 3B-2开始前仍需我确认的问题。已经冻结的需求以 fault-data-contract.md 和交接文件为准，不要自行改变。

我们的协作要求是：每次修改或写代码前先提问，直到确认理解需求；每个Milestone必须有可运行、可验证结果，并更新对应文档与development-log。当前M3B-1已经完成，下一步准备M3B-2用户断层Shapefile输入，M3B-3才进行Cesium断层绘制。
```

