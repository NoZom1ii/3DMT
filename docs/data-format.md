# MT 三维数据格式与统一模型规范

> 文档状态：Draft v0.3  
> 首次建立：2026-08-14  
> 当前阶段：Milestone 2B-1 — `.rho + .dat` 数据定位验证  
> 适用样本：`name_LBFGS_135.rho`、`name_LBFGS_135.dat`、`3d/Horizontal-*.xyz`

## 1. 文档目的

本文档定义本项目如何理解、验证、转换、存储和提供 MT 三维反演数据。它是原始 ModEM/EM3DVP 文件、Python 后端、NetCDF、PostGIS 和 Vue/Cesium 前端之间的数据合同。

本文档不等于数据库设计，也不等于 Parser 实现。它先回答“数据是什么”，后续代码再回答“如何实现”。

## 2. 状态标记

本文档中的结论使用三种状态：

| 状态 | 含义 |
|---|---|
| `CONFIRMED` | 已通过真实文件、EM3DVP 源码或数值交叉验证确认 |
| `CONVENTION` | 本项目为消除歧义主动采用的统一约定 |
| `UNKNOWN` | 当前证据不足，后续必须验证，禁止猜测 |

## 3. 数据来源与派生关系

```text
MT 观测/输入数据
    └── .dat
         ├── 测站信息
         ├── 周期与分量
         ├── 阻抗/倾子
         └── 局部坐标与经纬度
                 │
                 ▼
          外部 ModEM 反演程序
                 │
                 └── .rho
                      ├── 三维网格尺寸
                      ├──网格单元宽度/厚度
                      ├── Origin/Rotation
                      └── 三维电阻率
                              │
                              ▼
                  EM3DVP read_wsmodel.m
                              │
                              ▼
                  batch_xyz_output.m
                              │
                              ▼
                   export_xyz.m + 手工参考点
                              │
                              └── Horizontal-*.xyz
```

`CONFIRMED`：`EM3DVP.m` 是 GUI 入口和前后处理/显示包，不是 LBFGS/ModEM 反演算法本体。实际读取和导出规则位于 `src` 中。

## 4. 原始 `.rho` 模型格式

### 4.1 当前样本摘要

| 项目 | 当前值 | 状态 |
|---|---:|---|
| 格式 | ModEM/WS model | `CONFIRMED` |
| `Nx` | 96 | `CONFIRMED` |
| `Ny` | 147 | `CONFIRMED` |
| `Nz` | 74 | `CONFIRMED` |
| 总单元数 | 1,044,288 | `CONFIRMED` |
| 数值模式 | `LINEAR` | `CONFIRMED` |
| 电阻率单位 | Ω·m | `CONFIRMED` |
| 网格类型 | 变尺寸结构化直角网格 | `CONFIRMED` |
| Origin | `[-680986, -745486, 0] m` | `CONFIRMED` |
| Rotation | `0°` | `CONFIRMED` |

### 4.2 文件组成

`.rho` 按以下顺序保存：

```text
1. 可选注释行
2. Nx Ny Nz Nidx StorageMode
3. X 方向单元宽度，共 Nx 个
4. Y 方向单元宽度，共 Ny 个
5. Z 方向单元厚度，共 Nz 个
6. 电阻率值，共 Nx × Ny × Nz 个
7. Origin X/Y/Z
8. Rotation
```

### 4.3 原始坐标轴语义

根据 `read_wsmodel.m` 注释：

| 原始轴 | 方向 | 当前数量 | 状态 |
|---|---|---:|---|
| Model X | 南 → 北 | 96 | `CONFIRMED` |
| Model Y | 西 → 东 | 147 | `CONFIRMED` |
| Model Z | 上 → 下 | 74 | `CONFIRMED` |

注意：原始 Model X 不是 GIS 中通常所说的 Easting。后端和前端不得仅凭字母 X/Y 推断东西、南北方向。

### 4.4 网格宽度与范围

Model X：

- 76 个核心单元宽度为 3,000 m；
- 两侧各有 10 个逐步增大的外围单元；
- 最大单元宽度为 172,995 m；
-边界范围约为 `-680986 ～ 566986 m`。

Model Y：

- 127 个核心单元宽度为 3,000 m；
- 两侧各有 10 个逐步增大的外围单元；
- 最大单元宽度为 172,995 m；
- 边界范围约为 `-745486 ～ 655486 m`。

Model Z：

- 最浅单元厚度为 50 m；
- 最深单元厚度为 785,510 m；
- 完整模型底部约为 2,519.75 km。

`CONFIRMED`：这是变尺寸结构化网格，不应被整体描述为固定 3 km 分辨率。3 km 只适用于中心核心区域。

### 4.5 电阻率读取顺序

EM3DVP 按以下顺序读取电阻率：

```text
for depth k = 1..Nz
    for model_y j = 1..Ny
        for model_x i = Nx..1
            rho(i, j, k) = next_value
```

`CONFIRMED`：X 索引在文件内反向读取。任何 Parser 都必须用真实单元抽查验证展开顺序。

### 4.6 当前电阻率统计

| 项目 | 当前值 | 状态 |
|---|---:|---|
| 最小值 | 0.0367497 Ω·m | `CONFIRMED` |
| 最大值 | 176,962 Ω·m | `CONFIRMED` |
| 非正数 | 0 | `CONFIRMED` |
| `≥1×10⁷ Ω·m` 单元 | 0 | `CONFIRMED` |

`UNKNOWN`：当前样本中空气、海水和 NoData 是否已经被删除、替换或以其他方式编码，尚未完全确认。

## 5. 原始 `.dat` 数据格式

### 5.1 当前样本摘要

| 项目 | 当前值 | 状态 |
|---|---:|---|
| 测站数 | 141 | `CONFIRMED` |
| 周期数 | 45 | `CONFIRMED` |
| 周期范围 | 0.01～3000 s | `CONFIRMED` |
| 记录数 | 35,847 | `CONFIRMED` |
| 数据块 | Full Impedance、Full Vertical Components | `CONFIRMED` |
| 分量 | ZXX、ZXY、ZYX、ZYY、TX、TY | `CONFIRMED` |

### 5.2 单条记录字段

```text
period_s
station_name
latitude_deg
longitude_deg
local_model_x_m
local_model_y_m
local_model_z_m
component
real
imaginary
error
orientation_fields
```

### 5.3 当前空间范围

| 字段 | 范围 | 状态 |
|---|---|---|
| 纬度 | 30.552～32.410° | `CONFIRMED` |
| 经度 | 85.623～89.439° | `CONFIRMED` |
| 局部 Model X | -160248.614～46172.999 m | `CONFIRMED` |
| 局部 Model Y | -224083.853～135819.183 m | `CONFIRMED` |
| Z | 全部为 0 m | `CONFIRMED` |

当前文件所有 Error 字段均为 `1×10¹³`。各站记录数为 220～270，说明并非每个测站都具有完整的周期/分量组合。

### 5.4 文件角色

同一个 `.dat` 扩展名可能表示：

```text
observed_data       观测/反演输入数据
predicted_response  某次迭代的计算响应
```

`UNKNOWN`：当前 `name_LBFGS_135.dat` 的确切业务角色仍需用户确认。文件头写有 `INITIAL DATA`，但 `load_results.m` 也可能按同名规则将它作为响应读取。

`CONVENTION`：导入时必须显式记录 `file_role`，不得只凭文件名推断。

## 6. 派生 `Horizontal-*.xyz` 格式

当前目录包含 61 个文件，每个文件 14,112 行，即 `96 × 147`。

### 6.1 列定义

```text
column 1 = longitude_deg
column 2 = latitude_deg
column 3 = log10(resistivity_ohm_m)
```

`CONFIRMED`：第三列不是线性电阻率。

### 6.2 深度定义

文件名中的深度表示层顶，不表示层中心。

| 文件 | 层顶 | 层底 | 层中心 |
|---|---:|---:|---:|
| `Horizontal0km.xyz` | 0 km | -0.05 km | -0.025 km |
| `Horizontal-0.05km.xyz` | -0.05 km | -0.105 km | -0.0775 km |
| `Horizontal-139.343km.xyz` | -139.343 km | -153.300 km | -146.3215 km |

当前仅导出了前 61/74 层。未导出的底部 13 层主要是深部外围层，但是否应永久排除仍为 `UNKNOWN`。

### 6.3 数值可靠性与坐标状态

`CONFIRMED`：Python Parser 按 `export_xyz.m` 行顺序，对 61 个 `.xyz` 文件的 860,832 个第三列数值进行了全量比较；它们与 `.rho` 对应单元 `log10(ρ)` 的最大绝对误差约为 `5×10⁻⁶`。坐标两列没有参与该验证。

`UNKNOWN`：当前 `.xyz` 经纬度尚未通过测站控制点验证。`export_xyz.m` 使用操作者手工输入的中心经纬度，没有自动使用 `.dat` 中的测站经纬度，因此它不能作为权威地理坐标来源。

## 7. 项目统一数据模型 V0.1

### 7.1 设计原则

1. 前端不依赖 `.rho/.dat/.xyz` 的原始布局。
2. 保留完整的网格边界，不能只保存中心点。
3. 统一使用明确的 `northing/easting/depth` 名称。
4. 保存线性电阻率；对数值用于显示时动态计算。
5. 深度语义、坐标系、单位和来源必须显式记录。

### 7.2 维度和坐标

`CONVENTION`：标准数组维度统一为：

```text
resistivity[depth, northing, easting]
```

当前样本形状为：

```text
resistivity[74, 96, 147]
```

坐标变量：

```text
northing_edges_m[97]
easting_edges_m[148]
depth_edges_m[75]

northing_centers_m[96]
easting_centers_m[147]
depth_centers_m[74]
```

原始 MATLAB 数组需要从：

```text
source_rho[model_x_northing, model_y_easting, depth]
```

转换为：

```text
standard_rho[depth, northing, easting]
```

### 7.3 深度约定

`CONVENTION`：统一模型使用正数向下：

```text
depth_top_m    = 0
depth_bottom_m = 50
depth_center_m = 25
positive       = down
```

Cesium 渲染高度应在渲染层转换，不能把 NetCDF 深度直接当作 Cesium 高度。

### 7.4 电阻率变量

```text
resistivity_ohm_m[depth, northing, easting]
```

建议属性：

```text
units = "ohm m"
value_domain = "linear"
cell_location = "cell_center"
```

### 7.5 掩膜

统一模型预留：

```text
cell_mask[depth, northing, easting]
```

建议枚举：

```text
0 = valid_earth
1 = air
2 = sea
3 = nodata
4 = excluded
```

当前样本的掩膜来源未确认，因此 V0.1 可以标记：

```text
mask_status = "not_available"
```

### 7.6 地理参考

必须保存：

```text
source_origin
source_rotation_deg
source_axis_definition
crs
georeference_status
```

当前真实样本应记录：

```text
georeference_status = "validated_with_station_residuals"
crs = "EPSG:4326"
working_projected_crs = "EPSG:32645"
```

`CONFIRMED`：使用141个测站的局部 X/Y 与 `.dat` WGS84 经纬度拟合后，平均残差约42.13 m、P95约72.73 m、最大约84.90 m。所有测站均位于完整模型和自动识别核心区。

`CONVENTION`：局部到投影坐标使用二维相似变换，允许统一尺度、旋转和平移但不允许剪切；残差随数据集保存，不能只保存转换后的坐标。

## 8. 持久化边界

### 8.1 PostgreSQL/PostGIS

适合保存：

```text
Project
Dataset metadata
SourceFile metadata
ImportTask
Station
StudyArea
Fault
GeologicalBoundary
SectionLine
DatasetExtent
```

Dataset 记录保存模型摘要和数组文件位置，例如：

```text
nx / ny / nz
mesh_type
min_depth / max_depth
min_resistivity / max_resistivity
crs / georeference_status
extent geometry
processed_file_path
import_status
```

### 8.2 NetCDF/Zarr

适合保存：

```text
三维网格边界与中心
resistivity 三维数组
cell_mask
后期的 Chunk/LOD 数据
```

### 8.3 原始文件

用户上传的原始文件必须原样保留：

```text
data/projects/{project_id}/raw/
data/projects/{project_id}/processed/
data/projects/{project_id}/cache/
```

`CONVENTION`：PostGIS 不逐行存储一百万个地下体素，也不优先把大文件保存为数据库 BLOB。

## 9. 后端导入流程合同

```text
1. 接收上传文件和 file_role
2. 保存原始文件
3. 计算文件大小与 checksum
4. 识别真实格式，不只看扩展名
5. 解析 .rho/.dat
6. 执行结构、数值和坐标验证
7. 转换为统一模型
8. 原子写入 NetCDF
9. 计算统计摘要
10. 写入 PostGIS 元数据
11. 将 import_status 更新为 ready
```

失败状态必须保存错误阶段和可读错误信息，不能产生“数据库显示成功但数组文件不完整”的数据集。

## 10. 最小验证规则

### 10.1 `.rho`

- `Nx/Ny/Nz` 必须为正整数；
- 单元宽度和层厚必须为有限正数；
- 电阻率数量必须严格等于 `Nx × Ny × Nz`；
- 当前样本必须读取到 1,044,288 个值；
- 线性电阻率必须为有限正数；
- Origin/Rotation 的缺失或异常必须报告；
- 至少抽查浅层、中层、深层各一个单元的索引映射。

### 10.2 `.dat`

- 记录站点、周期、分量的实际数量；
- 允许缺失组合，但必须生成缺失摘要；
- 同一站点重复记录中的位置应一致；
- 经纬度范围必须合法；
- `file_role` 必须明确。

### 10.3 坐标

- 局部模型坐标与测站经纬度转换必须有独立误差报告；
- `.xyz` 只能用于数值交叉验证，坐标验证完成前不能作为权威结果；
- CRS 未知时必须保持 `UNKNOWN/pending_validation`；
- 当前样本自动选择 EPSG:32645 作为计算平面，并输出 EPSG:4326；
- GeoJSON 坐标顺序必须为 `[longitude, latitude]`；
- 坐标误差产生警告但不自动修改源测站或模型坐标。

## 11. 后端 API 草案

以下只是 V0.1 草案，等 FastAPI Milestone 开始时再冻结：

```text
POST /api/projects/{project_id}/datasets/import
GET  /api/datasets/{dataset_id}
GET  /api/datasets/{dataset_id}/layers
GET  /api/datasets/{dataset_id}/slice
GET  /api/datasets/{dataset_id}/stations
```

前端不应一次请求完整三维数组。初期以元数据、单层切片和站点 GeoJSON 为主要接口。

## 12. 待确认问题

| 问题 | 状态 | 解决阶段 |
|---|---|---|
| `name_LBFGS_135.dat` 是观测还是响应文件 | `UNKNOWN` | Milestone 0/4 |
| 局部 Model X/Y 到 WGS84 的当前样本转换 | `CONFIRMED`，保留残差 | Milestone 2B-1 |
| 当前样本计算平面与输出 CRS | EPSG:32645 → EPSG:4326 | Milestone 2B-1 |
| 空气、海水、NoData 的准确编码 | `UNKNOWN` | Milestone 0/4 |
| 第一版显示哪些外围 X/Y 单元 | `CONVENTION`：只显示连续最小单元核心区 | Milestone 2B-1 |
| 底部 13 个外围层是否进入正式可视化 | `UNKNOWN` | Milestone 2/4 |
| 后续其他 `.rho/.dat` 文件是否完全同构 | `UNKNOWN` | Parser 契约测试 |

## 13. 变更记录

| 日期 | 版本 | 变更 |
|---|---|---|
| 2026-08-14 | 0.1 | 根据首组真实 `.rho/.dat/.xyz` 样本建立初始规范 |
| 2026-08-17 | 0.2 | Python Parser 完成 61 层、860,832 个值的 MATLAB 派生结果全量对照 |
| 2026-08-18 | 0.3 | 完成 `.dat` Parser、141测站 WGS84 定位、核心区和74层变化统计 |
