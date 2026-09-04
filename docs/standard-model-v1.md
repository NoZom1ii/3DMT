# MT 三维标准模型 v1（最小版）

> 状态：Draft v0.2。当前定义 `.rho/.dat` 联合验证所需的最小内存输出，不代表 API 或 NetCDF 已经冻结。

## 1. 数组

`CONVENTION`：

```text
resistivity_ohm_m[depth, northing, easting]
```

当前样本：

```text
shape = [74, 96, 147]
dtype = float64
value_domain = linear
units = ohm m
cell_location = cell_center
```

## 2. 网格轴

```text
northing_widths_m[northing]
easting_widths_m[easting]
depth_thicknesses_m[depth]

northing_edges_m[northing + 1]
easting_edges_m[easting + 1]
depth_edges_m[depth + 1]
```

`CONVENTION`：深度为正数向下，第一层边界从 `0 m` 开始。

`CONFIRMED`：源 Model X 对应南到北，源 Model Y 对应西到东。

## 3. 必须保留的源元数据

```text
source_path
storage_mode
source_origin_m[3]
source_rotation_deg
source_axis_definition
georeference_status
```

当前真实样本：

```text
georeference_status = validated_with_station_residuals
output_crs = EPSG:4326
working_projected_crs = EPSG:32645
```

## 4. 当前模型对象边界

最小 `RhoModel` 负责：

- 保存已验证的三维电阻率和网格轴；
- 提供维度、单元数、范围和最小/最大值摘要；
- 保留源 Origin/Rotation；
- 防止前端接触原始 MATLAB/ModEM 文件布局。

`ModemData` 当前负责：

- 保存唯一测站的名称、WGS84 经纬度和局部 northing/easting/z；
- 保存数据块、周期、分量和记录数量摘要；
- 验证同名测站坐标一致性；
- 不在本阶段保存完整阻抗和倾子复数数组。

`PairValidation` 当前负责：

- 保存核心区水平索引和局部边界；
- 保存局部坐标到 WGS84/UTM 的相似变换和测站残差；
- 报告测站是否落入完整模型/核心区；
- 提供核心区 WGS84 边界、逐层变化统计和预览 GeoJSON。

联合模型暂不负责：

- CRS 或经纬度转换；
- 阻抗和倾子完整数据数组；
- NetCDF/Zarr 持久化；
- 切片、抽稀或 API 序列化；
- 空气、海水和 NoData 分类。

## 5. 进入 v1.0 前的冻结条件

- 真实 `.rho` 与 MATLAB 单元值抽查通过；
- 至少第二个独立模型格式验证通过；
- Origin Z 与掩膜语义确认；
- NetCDF 维度、属性和编码完成往返测试。

## 6. 新增最小对象

```text
Station
├─ name
├─ latitude_deg
├─ longitude_deg
├─ local_northing_m
├─ local_easting_m
└─ local_z_m

SimilarityGeoreference
├─ utm_epsg
├─ scale / rotation_deg
├─ translation_easting_m / translation_northing_m
└─ residuals_m[station]

CoreRegion
├─ northing start/stop/width/edges
└─ easting start/stop/width/edges
```
