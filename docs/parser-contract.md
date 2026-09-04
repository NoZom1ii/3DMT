# `.rho/.dat` Parser 契约

> 状态：Draft v0.2，仅覆盖当前真实样本已经验证的格式。

## 1. 当前支持范围

| 项目 | 支持状态 | 判断状态 |
|---|---|---|
| ModEM/WS 文本模型 | 支持 | `CONFIRMED` |
| `Nidx = 0` | 支持 | `CONFIRMED` |
| `LINEAR` 电阻率 | 支持 | `CONFIRMED` |
| `LOGE/LOG10` | 本阶段拒绝并返回明确错误 | `CONVENTION` |
| 索引电阻率 `Nidx > 0` | 本阶段拒绝并返回明确错误 | `CONVENTION` |
| Origin/Rotation | 必须存在并读取 | `CONFIRMED` |

Parser 不根据扩展名猜测数据含义；调用者明确选择 `inspect-rho` 或 `inspect-dat`。

## 2. 文件读取顺序

`CONFIRMED`：`read_wsmodel.m` 的电阻率循环为：

```text
for depth k = 1..Nz
    for Model Y j = 1..Ny
        for Model X i = Nx..1
            rho(i, j, k) = next_value
```

Python 首先按 `(depth, model_y, reversed_model_x)` 解释文件序列，然后转换为：

```text
resistivity[depth, northing, easting]
```

## 3. 禁止复制的 MATLAB 绘图行为

`read_wsmodel.m` 在读取后执行：

- 将三轴各扩展一个单元，方便 `pcolor` 绘图；
- 将最后一个电阻率值加 1，避免单值模型显示问题。

`CONVENTION`：这些不是源数据语义。后端禁止执行以上操作，当前真实模型必须保持：

```text
shape = [74, 96, 147]
cell_count = 1,044,288
```

## 4. 验证规则

- `Nx/Ny/Nz` 必须为正整数；
- 数值数量必须严格等于 `Nx + Ny + Nz + Nx×Ny×Nz + 4`；
- 网格宽度、层厚和线性电阻率必须为有限正数；
- Origin 与 Rotation 必须为有限数；
- 不支持的 StorageMode/Nidx 必须失败，不能静默猜测；
- 输出数组必须为 `float64`，轴顺序必须显式返回；
- 不执行地理坐标转换。

## 5. 错误行为

CLI 解析失败时：

- 退出码为 `2`；
- 标准错误输出 JSON；
- 不产生部分处理文件；
- 错误信息指出失败类型，例如数量不匹配或模式不支持。

## 6. MATLAB 派生结果验证

`validate-rho-xyz` 按 `export_xyz.m` 的真实循环顺序，将每层：

```text
log10(resistivity[depth, northing, easting])
```

与 `Horizontal*.xyz` 第三列逐值比较。文件名深度只用于匹配模型层顶。

`CONVENTION`：验证命令完全忽略 `.xyz` 的经纬度列，因为当前坐标仍为 `UNKNOWN`。

当前真实样本验收结果：

```text
files_compared = 61
values_compared = 860832
maximum_absolute_log10_error ≈ 4.99997×10⁻⁶
coordinate_columns_used = false
```

## 7. `.dat` 当前支持范围

`CONFIRMED`：当前样本含两个 ModEM list-format 数据块：

```text
Full_Impedance: ZXX ZXY ZYX ZYY
Full_Vertical_Components: TX TY
```

Parser：

- 读取每个数据块的符号约定、单位、旋转、声明周期数和测站数；
- 逐行验证 period、测站名、经纬度、局部 X/Y/Z、分量和数值字段；
- 同名测站在所有周期和数据块中的坐标必须一致；
- 允许测站缺失某些周期/分量组合，但实际唯一周期和测站数量必须符合块头声明；
- 当前不把阻抗和倾子复数数组写入标准模型，只保留记录/分量摘要和唯一测站；
- 经纬度字段按 WGS84 控制点解释，源 X 为 northing、Y 为 easting。

当前真实样本：

```text
blocks = 2
stations = 141
periods = 45
records = 35,847
components = TX, TY, ZXX, ZXY, ZYX, ZYY
```

## 8. `.rho + .dat` 联合验证

`validate-rho-dat`：

- 从 `.rho` 水平轴识别最长且最接近中央的连续最小宽度区域；
- 根据测站经度中位数选择 WGS84 UTM 分区；
- 用全部唯一测站拟合局部坐标到 UTM 的二维相似变换；
- 报告尺度、旋转、平移、平均/中位/P95/最大残差；
- 报告完整模型和核心区内的测站数量；
- 输出核心区 WGS84 范围和可选 GeoJSON；
- 输出核心区内74层相邻 `log10(ρ)` 变化统计。

坐标残差超过约定阈值只产生警告，不篡改源坐标，也不静默宣称零误差。

## 9. 当前未知项

- `UNKNOWN`：其他模型是否存在 `LOGE/LOG10`；
- `UNKNOWN`：索引电阻率格式是否需要支持；
- `UNKNOWN`：非零 Origin Z 的统一深度含义；
- `UNKNOWN`：空气、海水与 NoData 的编码；
- `UNKNOWN`：非零 Rotation 模型的独立样本验证；
- `UNKNOWN`：第二组同格式模型的 Parser 回归结果；
- `UNKNOWN`：阻抗/倾子完整数组何时进入统一模型；
- `UNKNOWN`：推荐最大显示层的最终统计阈值。
