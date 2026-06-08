# 架构设计

## 系统概览

本项目是一个封闭多边形顶点标注算法研究系统，包含三个核心模块：

```
┌─────────────────────────────────────────────────────────────┐
│                      visualize_labels.py                     │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────┐  │
│  │  DXF 读取     │  │  标注算法     │  │  DXF 可视化输出   │  │
│  │ (ezdxf)      │  │ (五阶段放置)   │  │ (三图框A4)       │  │
│  └──────┬───────┘  └──────┬───────┘  └────────┬─────────┘  │
│         │                 │                    │            │
│         ▼                 ▼                    ▼            │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────┐  │
│  │ 顶点标准化     │  │ 候选点生成   │  │  评估器集成       │  │
│  │ (J1=西北角)   │  │ 贪心放置     │  │  (LabelEvaluator) │  │
│  │              │  │ 微调+纠正    │  │                  │  │
│  │              │  │ 暴力搜索     │  │                  │  │
│  └──────────────┘  └──────────────┘  └──────────────────┘  │
└─────────────────────────────────────────────────────────────┘
```

## 文件职责

| 文件 | 职责 | 关键函数/类 |
|------|------|-----------|
| `visualize_labels.py` | 主程序：算法实现 + DXF输出 + 评估 | `calculate_label_positions()`, `LabelEvaluator`, `main()` |
| `label_evaluator.py` | 独立评估器 | (已集成到 visualize_labels.py) |
| `test_evaluator.py` | 评估器单元测试 | - |

## 数据流

```
test.dxf ──→ read_polygon_from_dxf() ──→ normalize_polygon_order()
                                              │
                                              ▼
test1.dxf ──→ read_polygon_from_dxf() ──→ normalize_polygon_order()
                                              │
                                              ▼
test2.dxf ──→ read_polygon_from_dxf() ──→ normalize_polygon_order()
                                              │
                    ┌─────────────────────────┴─────────────────────────┐
                    ▼                         ▼                         ▼
         calc_scale(poly1)          calc_scale(poly2)          calc_scale(poly3)
                    │                         │                         │
                    ▼                         ▼                         ▼
         calculate_label_positions  calculate_label_positions  calculate_label_positions
                    │                         │                         │
                    ▼                         ▼                         ▼
               labels1                   labels2                   labels3
                    │                         │                         │
                    ▼                         ▼                         ▼
         LabelEvaluator.eval()      LabelEvaluator.eval()      LabelEvaluator.eval()
                    │                         │                         │
                    ▼                         ▼                         ▼
               result1                   result2                   result3
                    │                         │                         │
                    └─────────────────────────┴─────────────────────────┘
                                              │
                                              ▼
                              create_triple_visualization_dxf()
                                              │
                                              ▼
                                    out/labels_iter{N}.dxf
                                    out/report_iter{N}.txt
```

## 坐标系统

- **原始坐标（米）**: DXF 文件中存储的原始坐标，单位为米
- **图框坐标（毫米）**: A4 图框 (297×210mm) 中的显示坐标
- **转换公式**: `scale = min(297*0.8/w, 210*0.8/h)`，其中 `w, h` 为多边形在原始坐标中的宽高

## 关键设计决策

1. **单个脚本 vs 模块化**: 算法迭代阶段采用单文件 `visualize_labels.py`，方便快速调整和调试
2. **三图框输出**: 一次运行输出三个多边形的结果，便于横向对比
3. **迭代计数**: 自动递增 `out/iteration.txt`，保持实验可追溯
4. **算法研究原则**: 严禁手动调整，所有改进必须通过算法规则实现
