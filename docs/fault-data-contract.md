# Milestone 3B 断层数据契约

> 状态：M3B-3 已验证 v0.3  
> 日期：2026-08-29  
> 当前实现范围：三类内置断层接口、用户 Shapefile 输入与单套内存会话，以及Cesium分类绘制、开关、近距离名称和颜色说明。

## 1. 产品边界

第一版断层来源分为两类：

1. 内置 HimaTibetMap-1.0：正断层、左旋走滑断层和右旋走滑断层；
2. 用户构造数据：第一版只允许类别“断层”，通过完整 Shapefile 文件组输入。

两类来源可以同时显示，各自有开关，不自动去重。第一版同时只保留一套用户断层；加载新的 `.rho + .dat` 模型时清除用户断层。

## 2. 内置数据快照

内置资源位于 `backend/src/mt3d_backend/resources/faults/`。类别由文件身份确定，不使用噪声较多的原始 `Type` 文本判断：

| 系统类别 | 中文名称 | 文件 | 要素数 | 坐标点数 | SHA-256 |
|---|---|---|---:|---:|---|
| `normal` | 正断层 | `normal_faults.geojson` | 132 | 1,207 | `CE7023E0...D3653F3` |
| `sinistral` | 左旋走滑断层 | `sinistral_faults.geojson` | 167 | 1,368 | `75EDC751...260C48` |
| `dextral` | 右旋走滑断层 | `dextral_faults.geojson` | 82 | 638 | `242CAD41...7FED8` |

`CONFIRMED`：三个文件均为 WGS84 GeoJSON `FeatureCollection`，共381条有效 `LineString`、3,213个坐标点；没有少于两个点的几何、越界经纬度或同文件完全重复几何。

原始属性统一包含：

```text
Id, Name, Type, ltype, X, Y, Source
```

`CONFIRMED`：原始 `Type` 存在 `nromal`、`striek-slip` 等拼写噪声。后端保留 `original_type/original_ltype` 用于追溯，但系统类别严格由文件映射确定。

## 3. 来源与许可状态

数据集：HimaTibetMap-1.0。创建者为 Mike Taylor、An Yin、Richard Styron 和 Kelechi Okoronkwo。

发表或使用时应引用：

1. Styron, R., Taylor, M., and Okoronkwo, K. (2010), DOI: `10.1029/2010EO200001`；
2. Taylor, M., and Yin, A. (2009), DOI: `10.1130/GES00217.1`。

`UNKNOWN`：当前本机1.0来源包未附许可证正文。研发验证可以继续；对外分发Electron安装包前，必须从官方来源归档适用许可证并增加署名页面。

## 4. 空间筛选规则

`CONVENTION`：断层查询范围由当前模型地表核心网格的WGS84包围框生成，以包围框中心将宽和高分别放大到原来的 `4/3`。

选择规则固定为：

```text
intersects_query_bbox_return_full_geometry
```

含义：

- 断层任意线段与查询框相交即被选择；
- 不能只用“是否有顶点位于框内”判断，因为两端都在框外的线段仍可能穿过查询框；
- 被选择后返回完整原始坐标，不裁剪到查询框；
- `query_bbox` 表示筛选框；响应 `bbox` 表示返回完整几何的实际范围，因此后者允许超出前者；
- 当前后端不裁剪原始几何；前端显示层按地表核心网格 `bbox` 裁剪，只显示核心区内部。后续引入长距离断裂带时，再单独讨论服务端切片和多尺度策略。

## 5. M3B-1 API

```http
GET /api/models/current/faults/builtin
```

前置条件：必须已有当前 `.rho + .dat` 模型。没有模型时返回：

```json
{
  "detail": {
    "code": "no_current_model",
    "message": "当前没有已加载模型，请先上传 .rho + .dat。"
  }
}
```

成功响应是GeoJSON风格 `FeatureCollection`，额外包含：

- `model_id`：必须与当前模型一致；
- `source_dataset`：`HimaTibetMap-1.0`；
- `query_scale_factor`：`4/3`；
- `selection_policy`：相交并返回完整几何；
- `query_bbox`：放大后的筛选框；
- `bbox`：返回完整几何的范围，无要素时为 `null`；
- `source_feature_counts`：三类源快照总数；
- `feature_counts`：三类本次命中数；
- `feature_count` 与 `features`。

每条要素的标准属性包括：

```text
feature_type = fault
source_kind = builtin
source_dataset = HimaTibetMap-1.0
category
category_label
name
source
original_type
original_ltype
```

## 6. 当前真实模型结果

权威 `name_LBFGS_135.rho + name_LBFGS_135.dat`：

```text
核心区 bbox：约 85.493444, 30.433527, 89.548744, 32.514153
4/3 query_bbox：84.817561, 30.086756, 90.224627, 32.860925
完整断层 bbox：84.603484, 29.549363, 91.526478, 33.336286
```

命中结果：

| 类别 | 命中完整断层数 |
|---|---:|
| 正断层 | 28 |
| 左旋走滑断层 | 10 |
| 右旋走滑断层 | 8 |
| 合计 | 46 |

其中5个命中要素有名称，去重后为 `Gyaring Co Fault` 和 `Riganpei Co Fault`。真实接口返回约30,835 bytes，本机TestClient生成响应约0.020 s。

## 7. M3B-2 用户 Shapefile 输入

已实现接口：

```http
GET    /api/models/current/faults/user
POST   /api/models/current/faults/user
DELETE /api/models/current/faults/user
```

- `POST` 一次接收同名 `shp_file/shx_file/dbf_file/prj_file`，以及可选 `cpg_file`；
- 四个必需组件缺一即返回 `422 / missing_shapefile_component`；扩展名角色或主文件名不一致返回 `invalid_shapefile_group`；
- `.prj` 必须可被pyproj识别，并转换到EPSG:4326；缺失、空白或无法建立转换时停止加载；
- `.cpg` 存在时读取其编码声明；缺失时严格使用UTF-8，失败返回 `invalid_shapefile_encoding`；
- 接受Shapefile `PolyLine/PolyLineZ/PolyLineM`。单部件输出 `LineString`，多部件输出 `MultiLineString`；Z/M暂不进入第一版二维地表迹线；
- 名称字段按大小写不敏感的精确 `name` 匹配；字段不存在或单条值为空时使用文件主名；
- 任一部件与 `4/3` 查询框相交即选择源记录，并返回该记录的全部部件，不裁剪；
- 用户类别固定为 `user / 断层`，与内置断层不去重；
- `GET` 返回当前模型下 `loaded/empty` 状态，页面刷新后可恢复内存会话摘要；
- `DELETE` 只清除用户断层，不清除当前MT模型；
- 新用户断层完全解析成功后才替换旧数据；失败导入保留旧用户断层；
- 新MT模型成功加载后清除旧用户断层；新MT模型加载失败时，旧模型及其用户断层一起保留；
- 原始文件只在独立临时目录解析，完成或失败后均立即关闭并清理；内存中只保存标准WGS84响应。

响应摘要同时记录源CRS、编码来源、名称字段、文件名/大小、源与命中要素数、单/多部件数量、段数、点数、查询框和完整结果范围。

`CONFIRMED`：真实 `GCF` 文件组为EPSG:4326、UTF-8，含5条有效LineString、5段和44个坐标点；5条均与当前权威模型 `4/3` 范围相交。属性只有 `Id`，5条名称全部回退为 `GCF`。

## 8. M3B-3 前端冻结约定

本节已实现并保持以下约定：

- 三类内置断层默认全部显示，并分别提供开关；
- 用户断层提供独立开关；
- 暂用正断层橙黄 `#ffb347`、左旋洋红 `#ff4fa3`、右旋青蓝 `#28c7fa`、用户断层亮绿 `#69f08d`；
- 内置线宽2 px、用户线宽3 px；线位于椭球表面上方约50 m；
- 远处只显示线，放大后显示名称；同名多段只标注一次；
- 增加简单颜色说明，正式地质符号和图例留待后续调研；
- 未加载MT模型时内置开关保持默认选中但等待模型，用户导入按钮禁用。

前端用四个独立Cesium `CustomDataSource` 管理可见性。内置响应为 `LineString`；用户响应同时支持 `LineString` 与 `MultiLineString`。前端使用地表核心网格响应的 `bbox` 将可见折线严格裁剪到核心区内部；断层响应仍保留 `4/3` 查询命中的完整原始几何和原始 `bbox`。名称放在裁剪后同名要素首次出现的代表线段中点，并用 `DistanceDisplayCondition(0, 300000)` 限制显示距离。第一版不提供断层点击属性，也不对内置与用户断层做几何去重。

## 9. 验收

- `pytest`：32项全部通过，其中10项覆盖用户Shapefile输入；
- 内置资源加载：381条，分类数量与文件调查一致；
- 线段穿过查询框但端点在框外的测试通过；
- 当前真实模型：46条，分类为28/10/8；
- `bbox` 四边均可超出 `query_bbox`，证明完整几何未裁剪；
- 无模型访问接口返回统一 `404 / no_current_model`；
- 缺少 `.shp/.shx/.dbf/.prj` 的四个独立错误案例通过；
- 无 `.cpg` 的UTF-8成功与解码失败案例通过；
- EPSG:32645测试文件成功转换到WGS84；单部件与多部件均通过；
- 同名校验、无模型拒绝、名称回退、相交后完整多部件保留通过；
- 成功替换、失败导入保留、新模型失败保留、新模型成功清除和单独清除通过；
- 真实权威模型与GCF端到端API验证为5条、5段、44点；无临时目录残留；
- Web页面一次选择5个GCF文件并显示相同摘要，浏览器warning/error为0；
- 真实浏览器同时绘制46条内置断层和5条用户断层；分类数量为28/10/8，用户为5条、5段、44点；
- 四个断层开关分别改变Cesium画面，恢复后画面哈希与基线一致；
- 隔离用户图层并放大后，5条同名GCF只显示一个 `GCF` 名称；浏览器warning/error为0；
- 7项前端折线裁剪测试覆盖完全框内、两端框外但穿框、离开后重新进入、完全框外、旧外围扩展带移除、裁剪后标签中点和按几何长度选择代表段；
- 真实浏览器确认内置与用户断层只绘制核心区 `bbox` 内的线段，核心区网格外不再保留断层小段；
- 详细复现步骤和截图观察口径见 `fault-rendering-validation.md`。
