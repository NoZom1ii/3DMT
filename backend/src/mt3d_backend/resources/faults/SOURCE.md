# HimaTibetMap-1.0 内置断层快照

本目录保存 Milestone 3B-1 使用的三类 WGS84 GeoJSON：

- `normal_faults.geojson`：正断层；
- `sinistral_faults.geojson`：左旋走滑断层；
- `dextral_faults.geojson`：右旋走滑断层。

类别由文件身份确定。原始 `Type` 字段存在拼写和少量分类噪声，只作为来源属性保留，不参与本项目的类别判断。

数据来源为 HimaTibetMap-1.0，创建者为 Mike Taylor、An Yin、Richard Styron 和 Kelechi Okoronkwo。使用或发表时应引用：

1. Styron, R., Taylor, M., and Okoronkwo, K. (2010), HimaTibetMap-1.0: new “web-2.0” online database of active structures from the Indo-Asian collision, *Eos*, 91(20), DOI: 10.1029/2010EO200001.
2. Taylor, M., and Yin, A. (2009), Active structures of the Himalayan-Tibetan orogen and their relationships to earthquake distribution, contemporary strain field, and Cenozoic volcanism, *Geosphere*, 5(3), 199–214, DOI: 10.1130/GES00217.1.

当前本机来源文件未附许可证正文。研发验证可以继续，但对外分发安装包前必须从官方仓库归档适用的许可证并完成署名页面；在此之前许可证精确条款标记为 `UNKNOWN`。

2026-08-28 纳入项目时的 SHA-256：

- `normal_faults.geojson`: `CE7023E0F26CC1CE58D41B40481B36D676B0CD03A7034D1DB82723405D3653F3`
- `sinistral_faults.geojson`: `75EDC751D4B8F506CD334E746219EB6ED48A83F5B8E1894024853BFB78260C48`
- `dextral_faults.geojson`: `242CAD41676B99460E23902D4544FE32DB3A49D92A003B88BAF84A2F3677FED8`
