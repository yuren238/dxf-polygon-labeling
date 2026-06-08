# API 与开发标准

## 核心 API

### 多边形读取

```python
def read_polygon_from_dxf(dxf_path: str) -> List[Tuple[float, float]]
```
从 DXF 文件读取第一个闭合 LWPOLYLINE。返回顶点列表（闭合点自动移除）。

### 顶点标准化

```python
def normalize_polygon_order(polygon: List[Tuple[float, float]]) -> List[Tuple[float, float]]
```
- J1 = 西北角（Y最大，若相同取X最小）
- 顺时针编号
- 不修改坐标值，仅调整顺序

### 标注计算

```python
def calculate_label_positions(
    polygon: List[Tuple[float, float]],
    offset_mm: float = 4.5,
    scale: float = 1.0
) -> List[Label]
```
五阶段算法主入口。返回 Label 对象列表。

### 缩放计算

```python
def calc_scale(polygon: List[Tuple[float, float]]) -> float
```
计算多边形适合 A4 图框（80%填充）的缩放比例。

### DXF 可视化

```python
def create_visualization_dxf(
    polygon, labels, output_path,
    offset_x=0, offset_y=0, doc=None, msp=None
) -> Tuple[doc, msp, scale, fx, fy]
```
创建单图框 DXF。支持三图框拼接。

```python
def create_triple_visualization_dxf(
    polygon1, labels1, polygon2, labels2, polygon3, labels3, output_path
)
```
创建三图框并排 DXF 输出。图框间距 13mm。

---

## 数据结构

### Label
```python
@dataclass
class Label:
    id: str                      # "J1", "J2", ...
    position: Tuple[float, float]  # 标注中心坐标
    vertex: Tuple[float, float]    # 对应顶点坐标
    angle: float                   # 标注方向（atan2, 度）
```

### EvalResult
```python
@dataclass
class EvalResult:
    total_score: float        # 综合评分 (0~100)
    order_score: float        # 顺序得分 (0~1)
    position_score: float     # 位置得分 (0~1)
    overlap_score: float      # 重叠得分 (0~1)
    readability_score: float  # 可读性得分 (0~1)
    details: dict             # 明细
    issues: List[str]         # 问题列表
```

### LabelEvaluator
```python
class LabelEvaluator:
    def __init__(self, polygon, labels, target_offset=5.0, scale=1.0)
    def evaluate(self) -> EvalResult
    def _eval_order(self) -> float       # 顺序一致性
    def _eval_position(self) -> float    # 位置合理性
    def _eval_overlap(self) -> float     # 重叠避免
    def _eval_readability(self) -> float # 可读性
```

---

## 命名规范

| 规则 | 示例 |
|------|------|
| 函数/变量: snake_case | `calculate_label_positions()` |
| 类名: PascalCase | `LabelEvaluator` |
| 常量: UPPER_SNAKE_CASE | `A4_WIDTH = 297` |
| 数据分析临时变量: 下划线后缀 | `deg_`, `cx_v` |
| 中文注释 | `# 判断顶点是否为凹角` |

## 几何函数

| 函数 | 用途 |
|------|------|
| `is_point_outside_polygon(point, polygon)` | 射线法判断点是否在多边形外部 |
| `is_on_edge(point, polygon, edge_radius)` | 判断点是否压线 |
| `get_polygon_center(polygon)` | 面积加权质心（比顶点平均更准确） |
| `is_concave_vertex(vertex_idx, polygon)` | 叉积法判断凸凹（顺时针多边形中叉积>0=凹角） |
| `concave_outer_bisector_global(vertex_idx, polygon)` | 计算凹角外侧角平分线方向 |
| `normalize_line_angle(angle)` | 角度归一化到 [0, 180) 范围 |

## 图框规格

| 参数 | 值 |
|------|-----|
| A4 宽度 | 297mm |
| A4 高度 | 210mm |
| 图形占比 | 80% |
| 三图框间距 | 13mm |

## 标注规格

| 参数 | 值 |
|------|-----|
| 标注偏移 | 4.5mm（距顶点） |
| 安全间距 | 3.0mm（标注之间） |
| 字体高度 | 2.0mm |
| 字体 | 等线 (DENG: dxftxt.shx) |
| 对齐 | MIDDLE_CENTER |
| 候选方向 | 16方向（22.5°步长） |

---

## 迭代流程标准

```
1. 分析 → 阅读评估报告，定位问题点
2. 假设 → 提出算法改进方案
3. 实现 → 在 visualize_labels.py 中修改算法
4. 验证 → 运行 python visualize_labels.py
5. 记录 → 更新 CHANGELOG.md 和 CLAUDE.md
6. 提交 → 迭代计数器自动 +1
```

## 禁止事项

> 🚫 **严禁手动调整标注**
> 所有标注位置必须由算法生成，不得硬编码或手动微调。
> 如某标注不理想，正确做法是优化算法规则。

> 🚫 **严禁重复运行同一次迭代**
> 迭代计数器自动递增，每次运行都是新迭代。
> 如需回退，使用 git revert，然后重新运行。
