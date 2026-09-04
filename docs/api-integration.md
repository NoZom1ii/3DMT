# Milestone 2B-2～3B-2 本机模型与空间图层 API 契约

> 状态：2026-08-29 已用32项自动测试、真实 `.rho + .dat + GCF` 和浏览器验证M3B-3断层显示；M3A连续交互与内存仍待补。  
> 接口权威来源：后端运行时的 `/docs` 与 `/openapi.json`；本文解释设计边界和验收方法。

## 1. 本阶段结果

浏览器可以选择一组 `.rho + .dat`，并在当前模型下选择完整用户Shapefile文件组。FastAPI负责解析、联合校验、CRS转换和单套内存会话；前端只读取标准响应，不解释原始文件布局，并已在Cesium绘制内置与用户断层。

```mermaid
flowchart LR
    A["浏览器选择 .rho + .dat"] --> B["Vite /api 本机代理"]
    B --> C["FastAPI multipart 上传"]
    C --> D["独立临时目录"]
    D --> E["已验证 Parser 与联合定位"]
    E --> F["单套内存模型会话"]
    F --> G["标准 JSON 摘要"]
    G --> H["空间图层 JSON 与模型摘要"]
    H --> I["Vue + Cesium 渲染"]
```

## 2. 接口

| 方法 | 路径 | 作用 | 成功结果 |
|---|---|---|---|
| `GET` | `/api/health` | 检查服务和当前模型状态 | `status=ok` |
| `POST` | `/api/models/load` | 上传并加载一组模型 | `status=loaded` 和模型摘要 |
| `GET` | `/api/models/current` | 读取当前内存模型摘要 | `loaded` 或 `empty` |
| `GET` | `/api/models/current/stations` | 读取当前测站 WGS84 点与属性 | GeoJSON 风格 `FeatureCollection` |
| `GET` | `/api/models/current/surface-grid` | 读取核心区地表唯一边线 | GeoJSON 风格 `FeatureCollection` |
| `GET` | `/api/models/current/faults/builtin` | 读取与核心区 `4/3` 范围相交的完整内置断层 | 三类WGS84 LineString `FeatureCollection` |
| `GET` | `/api/models/current/faults/user` | 读取当前用户断层状态 | `loaded/empty` 与可选WGS84图层 |
| `POST` | `/api/models/current/faults/user` | 导入完整同名Shapefile文件组 | `loaded` 与标准用户断层图层 |
| `DELETE` | `/api/models/current/faults/user` | 只清除当前用户断层 | `status=cleared` |
| `GET` | `/api/models/current/resistivity-volume?maximum_layer=N` | 读取第1～N层核心区地下电阻率 | 共享水平节点网格和逐层扁平电阻率数组 |
| `DELETE` | `/api/models/current` | 清除当前模型并删除临时目录 | `status=cleared` |

上传请求使用 `multipart/form-data`：

- `rho_file`：承担 `.rho` 角色的文件；
- `dat_file`：承担 `.dat` 角色的文件。

`CONVENTION`：两个原始文件名不需要相同；服务端以表单字段区分角色，并以 Parser 校验内容，不使用名称匹配判断是否可加载。

用户断层上传也是 `multipart/form-data`：

- `shp_file/shx_file/dbf_file/prj_file`：四个必需同名组件；
- `cpg_file`：可选编码声明；
- 与MT双文件不同，Shapefile各组件必须有相同主文件名，因为它们共同构成一个数据集。

## 3. 返回摘要

`CurrentModelSummary` 包含：

- 会话模型 ID 和加载时间；
- 两个原始文件名与字节数；
- `depth × northing × easting` 网格维度和总单元数；
- 模型底部、模型 Rotation 和电阻率范围；
- 测站、周期、记录和分量数量；
- 动态核心区轴索引、单元宽度、范围和每层单元数；
- 测站位于完整模型/核心区内外的数量；
- 自动 UTM EPSG、相似变换参数和残差；
- 非阻塞警告数组。
- `grid.display_limit`：200 km显示边界、允许的最大完整层号及该层底深度。

前端只依赖这套标准字段，不读取 MATLAB/ModEM 原始行结构。

## 4. 空间图层返回

`/stations` 直接使用 `.dat` 权威 WGS84经纬度，并返回站名、局部 northing/easting、源局部Z和逐站配准残差。

`/surface-grid` 从 `.rho` 的核心区水平边界构造网格交点，再使用当前测站拟合出的相似变换转为WGS84。接口按轴输出共享边线：northing方向 `N+1` 条、easting方向 `E+1` 条，并标记4条外边界；视觉高度不写入API。

两响应都带当前 `model_id`、WGS84范围和 `RFC 7946 WGS84 longitude/latitude` 说明。空会话访问时返回 `404`，错误码为 `no_current_model`。

### 4.1 地下电阻率响应

`/resistivity-volume` 的 `maximum_layer` 使用从1开始的UI层号，并且必须位于200 km边界内的完整层范围。只有层底深度 `≤ 200,000 m` 的整层允许返回；跨越边界的整层排除。越界返回 `422 / invalid_layer_range`。

`CONVENTION`：响应只包含核心区，采用“共享水平节点 + 逐层数值”的紧凑结构：

- `grid.node_shape` 和两条扁平经纬度数组定义所有水平节点；
- `grid.cell_shape`、东西/南北单元宽度定义核心区水平单元；
- `layers[].top_depth_m / bottom_depth_m / thickness_m` 定义真实米制层位；
- `layers[].resistivity_ohm_m` 按 northing-major、easting-minor 扁平；
- `value_domain=linear`、`units=ohm m`，接口不向前端暴露 `log10(ρ)`；
- `model_id` 必须与当前摘要和其他空间图层一致。

筛选、透明度和色带最小/最大值是本机前端显示状态，不触发重新解析原始文件；只有显示最大层改变时才重新请求相应的前N层数据。

### 4.2 内置断层响应

`/faults/builtin` 使用地表核心网格全部WGS84节点的包围框，以中心将宽和高分别放大到 `4/3`。线段与查询框相交即选择该断层，并返回完整原始几何，不在后端裁剪。

响应同时提供：

- `query_bbox`：用于相交选择的 `4/3` 范围；
- `bbox`：返回完整断层的实际范围，允许超出 `query_bbox`；
- `source_feature_counts`：内置快照总量，固定为正断层132、左旋167、右旋82；
- `feature_counts`：当前模型范围内三类命中数量；
- `selection_policy=intersects_query_bbox_return_full_geometry`；
- 每条要素的系统类别、中文类别、名称、来源和原始 `Type/ltype`。

`CONVENTION`：系统类别由三个资源文件身份确定。原始 `Type` 存在拼写噪声，只用于追溯。详细契约见 `fault-data-contract.md`。

### 4.3 用户断层响应

`POST /faults/user` 读取Shapefile `PolyLine/PolyLineZ/PolyLineM`，按 `.prj` 建立到EPSG:4326的转换。单部件记录输出 `LineString`，多部件记录输出 `MultiLineString`；任一部件与查询框相交即返回该源记录的全部部件。

`UserFaultLayerResponse` 包含：

- 源文件组名称与每个组件的文件名/大小；
- 源CRS名称、可识别authority、目标EPSG:4326；
- 实际DBF编码及来自 `.cpg` 或UTF-8回退；
- 名称字段；字段缺失或值为空时回退为文件主名；
- 源/命中要素、部件、点数和单/多部件统计；
- `query_bbox`、完整几何 `bbox`、`4/3` 倍数和统一选择策略；
- 用户类别固定为 `user / 断层`。

`GET /faults/user` 在已有模型但未导入用户断层时返回 `status=empty, layer=null`，便于页面恢复会话而不把正常空状态当错误。无当前MT模型时，GET/POST/DELETE均返回 `404 / no_current_model`。

## 5. 替换与错误规则

`CONVENTION`：后端进程同时只保存一套模型。

加载过程采用事务式替换：

1. 新上传写入新的临时目录；
2. `.rho` 与 `.dat` 分别解析；
3. 执行核心区识别和坐标联合校验；
4. 全部成功后替换旧模型；
5. 删除旧模型临时目录；
6. 任一步失败则删除新临时目录，旧模型保持不变。

用户断层采用同样的事务原则：全部组件、编码、CRS、几何与转换成功后才替换旧用户断层。失败导入保留旧用户断层；新MT模型成功加载时清除用户断层，新MT模型失败时保留旧模型与旧用户断层。

用户断层稳定错误码包括：`missing_shapefile_component`、`invalid_shapefile_group`、`empty_shapefile_component`、`invalid_shapefile_encoding`、`invalid_shapefile_crs`、`unsupported_fault_geometry`、`invalid_fault_geometry`、`invalid_shapefile` 和 `empty_fault_dataset`。

HTTP `422` 的 `detail` 包含稳定错误码和用户可读消息。当前错误码包括：

- `invalid_request`：缺少两个上传字段之一；
- `empty_upload`：空文件；
- `invalid_rho`：`.rho` 内容不符合当前 Parser 契约；
- `invalid_dat`：`.dat` 内容不符合当前 Parser 契约；
- `invalid_model_pair`：文件可以单独读取，但不能完成联合校验；
- `upload_io_error`：本机临时文件写入失败。

以下情况是警告，不阻止加载：

- 测站位于完整模型水平范围外；
- 测站位于核心区外；
- 最大坐标拟合残差超过 250 m；
- 相似变换尺度与 1 相差超过 1%。

## 6. 文件与内存边界

`CONFIRMED`：FastAPI `UploadFile` 使用可转存磁盘的上传对象；本项目再以 1 MiB 分块复制到每次加载专属的系统临时目录。

`CONVENTION`：第一版不设置人为文件大小上限。当前 Parser 随后仍会一次性读取文本并把完整电阻率数组保存在内存，因此“分块上传”不等于“流式解析”。超大文件的内存上限要在性能基线阶段测量后再决定。

当前模型在以下时机清理：

- 成功加载另一套模型；
- 调用 `DELETE /api/models/current`；
- Uvicorn 正常关闭并执行 FastAPI lifespan 清理。

`CONVENTION`：后端重启后会话为空；本阶段没有数据库持久化。

## 7. 运行

终端 1：

```powershell
cd F:\3DMT\backend
.\.venv\Scripts\python.exe -m uvicorn mt3d_backend.api:app --host 127.0.0.1 --port 8000
```

终端 2：

```powershell
cd F:\3DMT\frontend
F:\nodejs\npm.cmd run dev
```

浏览器访问终端显示的地址，通常是 `http://127.0.0.1:5173/` 或 `http://localhost:5173/`。Vite 把 `/api` 代理到 `127.0.0.1:8000`。

接口调试页面：`http://127.0.0.1:8000/docs`。

## 8. 验收证据

### 自动测试

```text
32 passed in 1.44s
No broken requirements found.
vue-tsc -b && vite build：成功
```

接口测试覆盖原有模型、空间、地下和内置断层行为，并新增用户断层四个必需组件缺失、同名校验、UTF-8回退成功/失败、EPSG:32645转换、单/多部件、名称回退、完整几何、成功替换、失败保留、新模型清除和独立清除。

### 真实 HTTP 上传

`CONFIRMED`：使用 `name_LBFGS_135.rho + name_LBFGS_135.dat`：

| 项目 | 结果 |
|---|---:|
| `.rho` 大小 | 13,590,636 bytes |
| `.dat` 大小 | 7,134,103 bytes |
| 本机 HTTP 加载耗时 | 约 1.884 s |
| 模型形状 | `74 × 96 × 147` |
| 总单元数 | 1,044,288 |
| 测站数 | 141 |
| 核心区 | `76 × 127` |
| 自动投影 | EPSG:32645 |
| 平均/最大残差 | 42.1264 m / 84.9030 m |
| 警告 | 0 |

浏览器实际选择两个真实文件并点击“加载模型”后，页面显示相同摘要；Cesium 初始化成功，浏览器控制台无错误或警告。

### M2B-3 真实空间响应

| 项目 | 结果 |
|---|---:|
| 测站 Feature | 141 |
| 测站范围 | `85.623～89.439°E, 30.552～32.410°N` |
| 核心区单元 | `76 × 127 = 9,652` |
| 唯一网格线 | `77 + 128 = 205` |
| 外边界线 | 4 |
| 完整网格顶点包围盒 | `85.493444～89.548744°E, 30.433527～32.514153°N` |

旧定位摘要的核心区范围只统计四个角点，最高纬度为 `32.504282°`；空间接口统计全部边线顶点。UTM边线转为经纬度后会产生曲线，因此两者口径不同，不是轴顺序错误。

详细可见验收见 `docs/rendering-validation.md`。

### M3A 真实地下响应

`CONFIRMED`：2026-08-19 使用同一真实模型请求 `maximum_layer=10`：

| 项目 | 结果 |
|---|---:|
| 核心区水平单元 | `76 × 127 = 9,652` |
| 返回层数 / 单元数 | `10 / 96,520` |
| JSON响应大小 | `1,121,691 bytes` |
| 本机接口耗时 | `0.030622 s` |
| 第1层 | `0～50 m` |
| 第10层 | `665～778 m` |
| 10层实际电阻率范围 | `0.0367497～176962 Ω·m` |
| 第一单元实际值 | `102.143 Ω·m` |

2026-08-20边界复测：该真实模型允许显示的最大完整层为第63层，底深度185,539 m；第64层跨越200 km边界并返回 `422 / invalid_layer_range`。前63层响应为5,164,271 bytes，本机耗时约0.108 s。

以上耗时是后端响应时间，不等于浏览器GPU编译时间；后者单独记录在 `performance-baseline.md`。

### M3B-1 真实内置断层响应

`CONFIRMED`：2026-08-28 使用同一权威模型：

| 项目 | 结果 |
|---|---:|
| 内置源要素 | 正断层132、左旋167、右旋82，共381 |
| `query_bbox` | `84.817561～90.224627°E, 30.086756～32.860925°N` |
| 返回完整几何 `bbox` | `84.603484～91.526478°E, 29.549363～33.336286°N` |
| 当前命中 | 正断层28、左旋10、右旋8，共46 |
| 有名称要素 / 去重名称 | 5 / `Gyaring Co Fault`、`Riganpei Co Fault` |
| JSON响应大小 | 30,835 bytes |
| 本机TestClient接口耗时 | 约0.020 s |

返回 `bbox` 四边均超出 `query_bbox`，是“相交即整条返回”的直接验收证据，不是筛选错误。

### M3B-2 真实用户断层响应

`CONFIRMED`：使用同一权威模型与 `F:\duanceng\input\GCF` 完整文件组：

| 项目 | 结果 |
|---|---:|
| 源CRS / 目标CRS | `EPSG:4326 / EPSG:4326` |
| DBF编码 | `UTF-8`，来自 `.cpg` |
| 源要素 / 命中要素 | `5 / 5` |
| 源部件 / 坐标点 | `5 / 44` |
| 名称字段 | 无，回退为 `GCF` |
| `query_bbox` | `84.817561～90.224627°E, 30.086756～32.860925°N` |
| 完整结果 `bbox` | `85.829255～89.043910°E, 30.633723～32.098767°N` |

浏览器在本机页面一次选择5个文件后显示同一摘要；文件选择器确认支持多选，控制台warning/error为0。解析完成后没有残留 `mt3d-user-fault-*` 临时目录。

### M3B-3 真实断层显示

页面加载当前模型后并行请求测站、地表网格、内置断层和当前用户断层。四个断层数据源分别管理正断层、左旋、右旋和用户断层，因此开关只改变对应Cesium数据源的 `show` 状态，不重新上传、解析或请求数据。

API继续按 `intersects_query_bbox_return_full_geometry` 返回核心区 `4/3` 查询范围命中的完整几何。前端使用地表网格响应的 `bbox`，在创建Cesium折线前执行矩形裁剪，只显示核心区本身内部的线段；标签也以裁剪后的可见线段为依据。这个显示调整不改变接口数据和可追溯性。

真实浏览器验收：

- 内置断层46条，分类为28/10/8；真实GCF为5条、5段、44点；
- 正断层 `#ffb347`、左旋 `#ff4fa3`、右旋 `#28c7fa`，均为2 px；用户断层 `#69f08d`、3 px；
- 四个开关逐一关闭时地图画面哈希均发生变化，重新开启后均恢复到同一基线哈希；
- 隔离用户断层并放大后，5条同名记录只显示一个 `GCF` 名称；
- 简单颜色说明、50 m视觉抬升和300 km名称阈值在地图内说明；控制台warning/error为0。

详细步骤见 `fault-rendering-validation.md`。

## 9. 当前限制与下一步

- `UNKNOWN`：第二组独立真实数据是否完全符合当前 Parser 契约；
- 第一版暂用严格200 km完整层边界，自动根据电阻率变化推荐最大显示层的算法尚未实现；
- 页面没有上传字节级进度条，当前只显示“上传并解析中”；
- 当前会话不是多用户服务，也不支持并发项目管理；
- 地下接口已支持指定前N层核心区；暂未实现切片、LOD、Octree或服务端分块流式传输；
- 断层点击属性、正式地质线型和多尺度LOD尚未实现；当前只显示二维地表迹线与名称，不能表达地下断层面；
- HimaTibetMap-1.0对外分发许可证正文尚未归档，发布Electron安装包前必须补齐；
- 当前只验证一组真实模型，第二组格式兼容性仍为 `UNKNOWN`。

## 10. 高导候选接口与双阈值显示

`GET /api/models/current/conductors` 返回固定分析参数下的临时高导候选。当前响应状态为 `provisional_candidate_analysis`，分析掩膜状态为 `core_region_only`，并明确每个候选是否接触分析边界。用户在前端输入的高导/高阻阈值不会传入此接口，也不会改变C编号。

当前真实模型结果：核心区前63个完整层、底深185,539 m，共识别8个主要候选；响应5,254 bytes，本机HTTP约0.314 s。后端35项测试全部通过。详细规则与限制见 `conductor-identification-validation.md`。
