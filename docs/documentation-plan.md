# 项目阶段文档计划与提醒清单

> 适用对象：第一次进行完整软件开发的项目作者  
> 原则：只写能帮助理解、运行、验证和维护的文档，不为“看起来专业”而堆文档。

## 1. 文档的三种类型

### 1.1 活文档

随着代码持续更新：

```text
README.md
docs/data-format.md
docs/architecture.md
docs/development-log.md
```

### 1.2 阶段成果文档

在特定 Milestone 产生，例如：

```text
docs/database-design.md
docs/performance-baseline.md
docs/lod-design.md
docs/geoserver-setup.md
```

### 1.3 决策记录

只在出现有明显取舍的重要决定时编写：

```text
docs/decisions/ADR-001-storage-split.md
```

普通变量命名或小组件拆分不需要写 ADR。

## 2. 每个 Milestone 的统一完成门槛

完成阶段前检查：

- [ ] 有一个可以运行的结果；
- [ ] 运行命令已记录；
- [ ] 预期结果已记录；
- [ ] 验收步骤已经实际执行；
- [ ] 失败或限制已经记录；
- [ ] 数据/架构约定发生变化时，相关文档已更新；
- [ ] `docs/development-log.md` 已增加本阶段记录；
- [ ] Git commit/tag 名称能够说明本阶段结果。

## 3. 各 Milestone 文档清单

| Milestone | 必需文档 | 条件性文档/更新 |
|---|---|---|
| M0 数据侦察 | `data-format.md`、`data-investigation-report.md` | `coordinate-validation.md` |
| M1 Vue/TS/Cesium 环境 | `README.md`、`frontend-setup.md` | 更新 `architecture.md` 初稿 |
| M2A 后端最小 Parser | `backend-setup.md`、`standard-model-v1.md`、`parser-contract.md` | 更新 `data-format.md`、`architecture.md` |
| M2B-1 数据定位验证 | `product-requirements-v1.md`、`coordinate-validation.md` | 更新 Parser、标准模型、架构和数据规范 |
| M2B-2 本机数据入口 | `api-integration.md` | FastAPI/OpenAPI 与文件输入边界 |
| M2B-3 测站与地表网格 | `rendering-validation.md` | 更新前端运行说明 |
| M3 多层与控制 | 更新 `README.md`、`development-log.md` | 简短 `ui-state-notes.md` |
| M3B-1 内置断层接口 | `fault-data-contract.md` | 更新产品需求、API契约、架构和来源说明 |
| M3B-2 用户断层输入 | 更新 `fault-data-contract.md`、`api-integration.md` | Shapefile Parser测试、错误案例与运行说明 |
| M3B-3 断层Cesium显示 | `fault-rendering-validation.md` | 更新前端说明、UI状态和性能记录 |
| 可视化收尾：双阈值与高导候选 | `conductor-identification-validation.md` | 更新产品需求、API、架构、UI和性能记录 |
| 可视化收尾：折叠UI与地图源 | `ui-state-notes.md`、`frontend-setup.md` | 更新README与开发日志；有效Key在线瓦片验收待用户完成；不执行封装 |
| M4 Parser 扩展/第二格式 | `parser-comparison.md` | 更新 Parser 契约与标准模型 |
| M5 FastAPI | `api-integration.md` | OpenAPI 自动文档作为接口权威来源 |
| M6 单元拾取 | `picking-validation.md` | 更新用户操作说明 |
| M7 X/Y/Z 切片 | `slice-validation.md` | 记录索引/坐标边界案例 |
| M8 PostGIS | `database-design.md`、`database-setup.md` | 迁移说明、ADR |
| M9 MapLibre 2D/3D | `map-linkage.md` | 更新 `architecture.md` |
| M10 GeoServer | `geoserver-setup.md`、`ogc-service-notes.md` | SLD/图层清单 |
| M11 任意剖面 | `section-method.md`、`section-validation.md` | 插值方法 ADR |
| M12 Parser A | `parser-comparison.md` | 更新 Parser 契约与数据规范 |
| M13 性能/Chunk | `performance-baseline.md` | Chunk 选择 ADR |
| M14 Primitive/等值面 | `rendering-notes.md`、`isosurface-validation.md` | 性能对比 |
| M15 LOD/Octree | `lod-design.md`、`lod-validation.md` | 降采样地球物理风险说明 |
| M16 Electron 发布 | `user-guide.md`、`troubleshooting.md`、`release-checklist.md` | `portfolio-evidence.md` |

## 4. 当前阶段文档状态

### Milestone 0

| 文档 | 状态 | 说明 |
|---|---|---|
| `data-format.md` | 已建立 Draft v0.1 | 已记录首组真实样本结论 |
| `data-investigation-report.md` | 待建立 | 坐标校准和更多样本出现后补充 |
| `coordinate-validation.md` | 已完成当前样本 v0.2 | 141个测站定位残差已量化 |
| `development-log.md` | 已建立模板 | 每个 Milestone 持续更新 |

在坐标转换未验证前，M0 可以继续探索，但不能被标记为完全完成。

### Milestone 1

| 文档 | 状态 | 说明 |
|---|---|---|
| `README.md` | 已建立 | 已记录当前范围、运行和构建命令 |
| `frontend-setup.md` | 已建立 | 已记录技术作用、运行步骤与验收结果 |
| `architecture.md` | 已建立初稿 | 已明确前端、后端和未来存储的职责边界 |
| `reference-prototype-analysis.md` | 已建立 | 已记录旧页面可参考内容与不可直接迁移实现 |
| `development-log.md` | 已更新 | 已追加 M1 实施、验证、问题与学习记录 |

M1 的代码、构建和文档已就位；Git 仓库已初始化，但当前开发机尚未配置用户名与邮箱，因此首个 commit/tag 仍待完成。

### Milestone 2A

| 文档 | 状态 | 说明 |
|---|---|---|
| `backend-setup.md` | 已建立 | Python 3.13、虚拟环境与依赖说明 |
| `parser-contract.md` | 已建立 Draft v0.1 | 已限定当前支持格式与错误行为 |
| `standard-model-v1.md` | 已建立 Draft v0.1 | 已定义最小内存数组和轴约定 |
| `data-format.md` | 已更新 v0.2 | 已记录 Python 全量数值验证 |
| `architecture.md` | 已更新 | 已加入当前可运行后端边界 |
| `development-log.md` | 已更新 | 已记录命令、测试和限制 |

原 M4 的当前样本 Parser 工作提前为 M2A，是因为坐标仍为 `UNKNOWN`，前端真实地理渲染不能先于可信数据读取。M4 保留为第二格式、索引/对数模式和更多样本扩展阶段。

### Milestone 2B-1

| 文档 | 状态 | 说明 |
|---|---|---|
| `product-requirements-v1.md` | 已建立 v0.1 | 已冻结第一版输入、图层、筛选、性能和暂不实现范围 |
| `coordinate-validation.md` | 已验证 v0.2 | 已记录 MATLAB 证据、转换约定、残差和核心区 |
| `parser-contract.md` | 已更新 v0.2 | 已加入 `.dat` 和联合验证契约 |
| `standard-model-v1.md` | 已更新 v0.2 | 已加入 Station、CoreRegion 和 Georeference |
| `data-format.md` | 已更新 v0.3 | 已将当前坐标结论从 `UNKNOWN` 更新为带残差的 `CONFIRMED` |
| `architecture.md` | 已更新 | 已加入当前可运行定位模块，未把 FastAPI 写成已实现 |
| `development-log.md` | 已更新 | 已记录命令、测试、真实结果和限制 |

M2B-1 完成的是数据定位证据，不是前端地理渲染。下一步 M2B-2 才建立本机文件输入和标准接口。

### Milestone 2B-2

| 文档 | 状态 | 说明 |
|---|---|---|
| `api-integration.md` | 已建立 v0.1 | 已记录四个接口、事务式替换、错误/警告、文件与内存边界 |
| `architecture.md` | 已更新 | 已加入 FastAPI、临时目录、单套内存会话和前端摘要边界 |
| `backend-setup.md` | 已更新 | 已记录新增依赖、启动命令与实际版本 |
| `frontend-setup.md` | 已更新 | 已记录双文件入口、真实浏览器验收和 Cesium 资源修复 |
| `development-log.md` | 已更新 | 已记录测试、真实数据结果和当前限制 |

M2B-2 完成的是“选择原始文件—后端标准化—建立当前模型”的通路。M2B-3 才提供并渲染真实测站与地表核心网格。

### Milestone 2B-3

| 文档 | 状态 | 说明 |
|---|---|---|
| `rendering-validation.md` | 已建立并验证 | 已记录141站、205条网格线、点选、开关、镜头与清除验收 |
| `api-integration.md` | 已更新 | 已加入测站与地表核心网格两类空间接口 |
| `frontend-setup.md` | 已更新 | 已记录Cesium图层、交互约定和真实浏览器结果 |
| `architecture.md` | 已更新 | 已加入空间响应构建与前端图层控制职责 |
| `development-log.md` | 已更新 | 已记录测试、真实数值、问题、限制与学习 |

M2B-3 完成的是“当前内存模型—轻量空间接口—Cesium地表对象”的闭环。地下电阻率单元、深度层控制和筛选必须作为下一阶段独立验证，不能把205条线的实体方案直接扩展到百万体素。

### Milestone 3A

| 文档 | 状态 | 说明 |
|---|---|---|
| `ui-state-notes.md` | 已更新 Draft v1.0 | 双空默认、显式阈值隐藏、高导外壳和C编号开关 |
| `performance-baseline.md` | 已更新，部分完成 | 后端/传输/构建、默认WebGL和筛选恢复耗时已测；内存与连续交互待补 |
| `product-requirements-v1.md` | 已更新 v1.1 | MATLAB色带、双阈值、高导外壳与临时候选边界 |
| `api-integration.md` | 已更新 | 前N层紧凑响应、200 km校验、真实接口体积与耗时 |
| `architecture.md` | 已更新 | Primitive批量渲染和地下响应职责边界 |
| `frontend-setup.md` | 已更新 | 联合筛选控件、缓存重建、深度信息卡和当前验收状态 |
| `development-log.md` | 已更新 | 实施、测试、限制和待补验收 |

M3A目前不能标记完成：代码、18项测试、200 km真实接口边界、生产构建、默认96,520格WebGL绘制、1000筛选、清空恢复全部和色带独立性已通过；首批可见时间、完整高亮/开关流程、连续旋转缩放和内存证据仍待补。

### Milestone 3B-1

| 文档 | 状态 | 说明 |
|---|---|---|
| `fault-data-contract.md` | 已建立并验证 v0.1 | 三类资源、来源、分类、4/3相交、完整几何和未来Shapefile约定 |
| `product-requirements-v1.md` | 已更新 v1.0 | 用户断层进入第一版范围，冻结共存、不去重、完整显示和临时颜色 |
| `api-integration.md` | 已更新 | 新增内置断层接口、真实46条响应和错误边界 |
| `architecture.md` | 已更新 | 新增包资源、断层选择服务及当前前后端边界 |
| `README.md` / `backend/README.md` | 已更新 | 增加运行入口和当前未实现项说明 |
| `development-log.md` | 已更新 | 记录数据证据、实现、测试、限制和下一步 |

M3B-1完成的是“内置数据快照—模型范围选择—标准API”的后端闭环。M3B-2才实现用户Shapefile输入，M3B-3才把两类断层绘制到Cesium。用户已确认M3A电阻率视觉效果满足当前需求，但连续交互内存仍为 `UNKNOWN`；本阶段不据此虚假宣布M3A全部性能验收完成。

### Milestone 3B-2

| 文档 | 状态 | 说明 |
|---|---|---|
| `fault-data-contract.md` | 已更新并验证 v0.2 | 用户文件组、编码、CRS、单/多部件、事务和错误契约 |
| `api-integration.md` | 已更新 | 用户断层GET/POST/DELETE、真实GCF响应和状态规则 |
| `architecture.md` | 已更新 | 新增pyshp Parser、用户断层会话和前端摘要边界 |
| `README.md` / `backend/README.md` | 已更新 | 增加Web操作范围、依赖、接口和运行说明 |
| `development-log.md` | 已更新 | 记录设计、实现、测试、真实文件和浏览器证据 |

M3B-2完成的是“网页选择完整同名文件组—后端校验与WGS84转换—`4/3`范围选择—事务式用户断层会话—网页摘要”的闭环。M3B-3才在Cesium绘制内置和用户断层、名称、开关和简单颜色说明；因此本阶段不建立 `fault-rendering-validation.md`。

### Milestone 3B-3

| 文档 | 状态 | 说明 |
|---|---|---|
| `fault-rendering-validation.md` | 已建立并验证 | 真实46条内置断层、GCF 5条、四开关、唯一名称、图例和控制台结果 |
| `fault-data-contract.md` | 已更新并验证 v0.3 | 冻结颜色、线宽、高度、名称距离、同名去重和几何支持 |
| `api-integration.md` | 已更新 | 补充前端并行请求、数据源开关和真实显示证据 |
| `architecture.md` | 已更新 | 新增四个Cesium断层数据源、图例及生命周期边界 |
| `frontend-setup.md` | 已更新 | 增加M3B-3显示规则、运行行为和浏览器验收 |
| `README.md` / `development-log.md` | 已更新 | 将当前阶段推进到M3B-3并记录限制与下一方向 |

M3B-3完成的是“标准断层响应—Cesium分类绘制—独立开关—300 km内去重名称—简单颜色说明—真实浏览器验收”的闭环。断层仍是二维地表迹线；下一阶段若做空间分析，应先确定一个可以用现有地表迹线诚实回答的问题和验收口径，再决定是否需要数据库。

### 可视化收尾：双阈值与高导候选

| 文档 | 状态 | 说明 |
|---|---|---|
| `conductor-identification-validation.md` | 已建立并验证 | 固定候选规则、双阈值透明度、真实8候选和边界限制 |
| `product-requirements-v1.md` | 已更新 v1.1 | 删除旧最大筛选/四模式，冻结30%背景和高导外壳渐变 |
| `ui-state-notes.md` | 已更新 v1.0 | 双阈值、原位更新、稳定C编号和清理状态 |
| `api-integration.md` / `architecture.md` | 已更新 | 高导候选接口、前后端职责和临时候选边界 |
| `performance-baseline.md` | 已更新 | 30/1000双阈值显示5,231格、隐藏91,289格 |
| `README.md` / `development-log.md` | 已更新 | 当前功能、测试结果、限制与下一步 |

本阶段已完成代码、自动测试、生产构建和真实浏览器验收。数据库仍不是此显示闭环的前置条件；需要候选人工确认、分析版本和项目持久化时再进入PostGIS设计。

## 5. 文档最小模板

### 5.1 Milestone 开始记录

```markdown
## Milestone N — 名称

### 目标
这一阶段要得到什么可运行结果？

### 为什么现在做
它解决了什么真实问题？

### 本阶段学习
- 技术概念 1
- 技术概念 2

### 输入
- 数据、已有代码或前置阶段

### 计划任务
- [ ] 任务 1
- [ ] 任务 2

### 验收标准
- [ ] 运行命令
- [ ] 预期可见结果
- [ ] 数据或数值验证

### 文档检查
- 已有：
- 需要新建：
- 需要更新：
```

### 5.2 Milestone 完成记录

```markdown
### 实际完成
- 完成内容

### 如何运行
运行命令和环境要求。

### 验收结果
- 通过项
- 未通过项

### 遇到的问题
- 问题、原因和处理方式

### 当前限制
- 尚未解决但不阻塞本阶段的问题

### 关键学习
- 自己现在能够解释的知识

### 下一步
- 下一个最小目标
```

### 5.3 技术决策记录 ADR

```markdown
# ADR-NNN — 决策标题

## 状态
Proposed / Accepted / Superseded

## 背景
为什么必须做这个决定？

## 选择
最终选择了什么？

## 备选方案
还考虑了什么？

## 影响
带来哪些好处、成本和未来限制？
```

## 6. 提醒机制

Codex 在以下时间主动检查文档：

1. 用户说“开始下一个 Milestone”时；
2. 开始引入新的主要技术时；
3. 数据结构、坐标约定、API 或数据库发生变化时；
4. 用户说“完成了”“提交代码”“进入下一步”时；
5. 准备发布演示版或安装包时。

提醒采用以下格式：

```text
文档提醒：
- 必须补写：...
- 建议更新：...
- 当前可以不写：...
```

## 7. 避免过度文档化

以下内容通常不需要单独文档：

- 每一个按钮的实现细节；
- 每一个组件的所有变量；
- 可以由代码类型直接表达的内容；
- 尚未采用的技术的大段教程；
- 为未来十年设计但当前没有需求的架构。

优先记录：

- 数据含义；
- 关键设计边界；
- 运行方法；
- 验收证据；
- 重要取舍；
- 已知限制。
