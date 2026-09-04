# `.rho + .dat` 坐标定位验证

> 状态：Milestone 2B-1 已验证 v0.2  
> 原则：先记录证据和误差，再允许模型进入 WGS84 场景。

## 1. 验证问题

1. `.dat` 的局部 X/Y 是否与 `.rho` 的 Model X/Model Y 使用同一局部米制坐标？
2. 测站经纬度投影后，是否可由局部坐标通过统一的二维变换复现？
3. 该变换对全部测站的平均、分位和最大残差是多少？
4. 变换后的核心区是否覆盖测站并位于合理的 WGS84 范围？

## 2. 已确认的源码证据

- `read_wsmodel.m` 注明 Model X 为南到北、Model Y 为西到东；
- `read_modemdata.m` 同时读取记录中的纬度、经度和 X/Y/Z；
- `load_results.m` 直接用 `.dat` 的 X/Y 在 `.rho` 网格中寻找测站所属单元；
- `deg2utm.m` 和 `utm2deg.m` 使用 WGS84 椭球和 UTM 思路；
- `export_xyz.m` 要求人工输入中心点，因此派生 `.xyz` 坐标不作为定位证据。

## 3. 本项目定位约定

`CONVENTION`：

- `.dat` 每个唯一测站的经纬度为权威 WGS84 控制点；
- `.dat` X 对应局部 northing，Y 对应局部 easting；
- 根据测站经度中位数自动选择标准 UTM 分区；
- WGS84 转 UTM 和逆转换使用 `pyproj.Transformer(..., always_xy=True)`；
- 在 UTM 平面中拟合局部坐标到 UTM 的二维相似变换，允许统一尺度、旋转和平移，不允许剪切；
- 使用全部唯一测站求最小二乘解，并对每个测站计算平面残差；
- 不用单个中心点，也不修改源文件坐标。

变换形式：

```text
E = a * local_easting - b * local_northing + tx
N = b * local_easting + a * local_northing + ty

scale = sqrt(a² + b²)
rotation = atan2(b, a)
```

## 4. 验证输出

- 唯一测站数和数据记录数；
- 自动选择的 UTM EPSG；
- `scale`、`rotation_deg`、`translation_easting_m`、`translation_northing_m`；
- 残差平均值、中位数、P95 和最大值；
- 落在完整模型和核心区内的测站数量；
- 核心区局部范围和 WGS84 包围范围；
- 可选 GeoJSON：测站控制点和核心区边界。

## 5. 状态边界

- `CONFIRMED`：当前 `.rho` 自身保存三方向单元尺寸，不需要 `.ws`；
- `CONFIRMED`：MATLAB 用 `.dat` 局部 X/Y 与 `.rho` 网格对应；
- `CONVENTION`：产品输出 CRS 为 WGS84；
- `CONFIRMED`：当前真实样本自动选择 WGS84 / UTM 45N（EPSG:32645）；
- `CONFIRMED`：141个唯一测站全部参与拟合，全部位于完整模型和核心区；
- `CONFIRMED`：拟合尺度约 `1.0000333`、旋转约 `0.523012°`；
- `CONFIRMED`：残差平均约 `42.13 m`、P95约 `72.73 m`、最大约 `84.90 m`；
- `UNKNOWN`：非零 `.rho` Rotation 的更多独立样本兼容性；
- `UNKNOWN`：自动推荐最大显示层的阈值，先输出层间变化统计后再冻结。

## 6. 验收门槛

- 合成数据证明相似变换和逆投影逻辑；
- 当前真实 `.dat` 的所有唯一测站参与拟合；
- 命令输出残差而不是宣称“零误差”；
- 所有测站是否位于模型/核心区必须显式报告；
- 生成的 GeoJSON 使用 `[longitude, latitude]` 顺序；
- 真实验收结果和限制写回本文档及 `development-log.md`。

## 7. 当前真实样本结果

```text
stations = 141
utm_epsg = 32645
scale = 1.0000333447
rotation_deg = 0.5230120398
translation_easting_m = 594470.694992
translation_northing_m = 3540869.076410
residual_mean_m = 42.1264
residual_median_m = 42.4197
residual_p95_m = 72.7263
residual_maximum_m = 84.9030
stations_in_full_model = 141
stations_in_core = 141
```

核心区：

```text
northing cells = 76, width = 3000 m, edges = -171000 .. 57000 m
easting cells = 127, width = 3000 m, edges = -235500 .. 145500 m
horizontal cells per layer = 9652
WGS84 longitude ≈ 85.493444 .. 89.548744°
WGS84 latitude  ≈ 30.433527 .. 32.504282°
```

`CONFIRMED`：残差远小于3 km核心单元宽度。当前 `.dat` 经纬度只保留三位小数，因此不能把几十米残差解释成地下模型本身发生了几十米形变；程序保留残差并继续显示，符合产品约定。

逐层统计显示：约从第60层开始，核心区相邻层的P90变化低于约0.05个 `log10(Ω·m)`，且超过0.05个对数单位的单元比例接近0。该结果与现有61层 `.xyz` 导出范围接近，但推荐最大显示层阈值仍保持 `UNKNOWN`，待渲染性能和解释需求共同确定。

预览文件：

```text
F:\3DMT\artifacts\m2b1-georeference-preview.geojson
```
