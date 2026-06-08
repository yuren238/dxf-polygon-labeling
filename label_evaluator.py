"""
标注效果量化评估器

评估维度：
1. 顺序一致性 (55%) - 标注编号顺序是否与空间顺序一致
2. 位置合理性 (30%) - 标注是否在外侧、距离是否合适
3. 重叠避免 (15%) - 标注之间是否重叠
4. 可读性 (10%) - 标注方向是否便于阅读
"""

import math
from dataclasses import dataclass, field
from typing import List, Tuple, Optional


@dataclass
class Label:
    """标注对象"""
    id: str                    # 标注ID (j1, j2, ...)
    position: Tuple[float, float]  # 标注中心位置 (x, y)
    vertex: Tuple[float, float]    # 对应的顶点位置
    angle: float = 0.0             # 标注旋转角度


@dataclass
class EvalResult:
    """评估结果"""
    order_score: float = 0.0       # 顺序一致性得分
    position_score: float = 0.0    # 位置合理性得分
    overlap_score: float = 0.0     # 重叠避免得分
    readability_score: float = 0.0 # 可读性得分
    consistency_score: float = 0.0 # 距离一致性得分
    total_score: float = 0.0       # 综合得分

    # 详细信息
    order_details: dict = field(default_factory=dict)
    position_details: dict = field(default_factory=dict)
    overlap_details: dict = field(default_factory=dict)
    readability_details: dict = field(default_factory=dict)
    consistency_details: dict = field(default_factory=dict)

    # 问题标注列表
    problem_labels: List[str] = field(default_factory=list)


class LabelEvaluator:
    """标注效果评估器"""

    def __init__(self, polygon: List[Tuple[float, float]], labels: List[Label],
                 target_offset: float = 4.5, min_gap: float = 3.0, scale: float = 1.0):
        """
        Args:
            polygon: 多边形顶点列表 [(x1,y1), (x2,y2), ...]
            labels: 标注列表
            target_offset: 目标偏移距离（原始坐标单位）
            min_gap: 最小安全间距（原始坐标单位）
            scale: 缩放比例（用于转换到mm显示）
        """
        self.polygon = polygon
        # 按数字排序，不是字符串排序（避免J10排在J2前面）
        self.labels = sorted(labels, key=lambda l: int(l.id[1:]))
        self.target_offset = target_offset
        self.min_gap = min_gap
        self.scale = scale

    def evaluate(self) -> EvalResult:
        """执行评估，返回综合结果"""
        result = EvalResult()

        # 1. 顺序一致性评估 (45%)
        order = self._evaluate_order()
        result.order_score = order['score']
        result.order_details = order

        # 2. 位置合理性评估 (25%)
        position = self._evaluate_position()
        result.position_score = position['score']
        result.position_details = position

        # 3. 重叠避免评估 (10%)
        overlap = self._evaluate_overlap()
        result.overlap_score = overlap['score']
        result.overlap_details = overlap

        # 4. 可读性评估 (5%)
        readability = self._evaluate_readability()
        result.readability_score = readability['score']
        result.readability_details = readability

        # 5. 距离一致性评估 (15%)
        consistency = self._evaluate_consistency()
        result.consistency_score = consistency['score']
        result.consistency_details = consistency

        # 综合得分
        result.total_score = (
            result.order_score * 0.45 +
            result.position_score * 0.25 +
            result.overlap_score * 0.10 +
            result.readability_score * 0.05 +
            result.consistency_score * 0.15
        ) * 100

        return result

    def _evaluate_order(self) -> dict:
        """评估顺序一致性"""
        if len(self.labels) < 2:
            return {'score': 1.0, 'correct_ratio': 1.0, 'cross_ratio': 0.0, 'local_order': 1.0}

        # 1. 计算顺序正确率
        correct_count = 0
        total_pairs = len(self.labels) - 1

        for i in range(total_pairs):
            if self._is_order_correct(self.labels[i], self.labels[i + 1]):
                correct_count += 1

        correct_ratio = correct_count / total_pairs if total_pairs > 0 else 1.0

        # 2. 计算交叉率
        cross_count = self._count_crosses()
        max_crosses = len(self.labels) * (len(self.labels) - 1) // 2
        cross_ratio = cross_count / max_crosses if max_crosses > 0 else 0.0

        # 3. 计算局部顺序一致性
        local_order = self._evaluate_local_order()

        # 综合得分（归一化到0~1）
        score = 0.545 * correct_ratio + 0.273 * (1 - cross_ratio) + 0.182 * local_order

        return {
            'score': score,
            'correct_ratio': correct_ratio,
            'cross_ratio': cross_ratio,
            'local_order': local_order,
            'cross_count': cross_count
        }

    def _is_order_correct(self, label1: Label, label2: Label) -> bool:
        """检查label1->label2的顺序是否与多边形顶点顺序一致"""
        idx1 = self._find_vertex_index(label1.vertex)
        idx2 = self._find_vertex_index(label2.vertex)

        if idx1 is None or idx2 is None or idx1 == idx2:
            return True

        n = len(self.polygon)
        # 检查idx2是否在idx1之后（考虑环绕）
        steps_forward = (idx2 - idx1) % n
        return steps_forward < n // 2 + 1

    def _get_polygon_direction(self) -> int:
        """获取多边形绕行方向 (正=逆时针, 负=顺时针)"""
        # 鞋带公式
        area = 0
        n = len(self.polygon)
        for i in range(n):
            j = (i + 1) % n
            area += self.polygon[i][0] * self.polygon[j][1]
            area -= self.polygon[j][0] * self.polygon[i][1]
        return 1 if area > 0 else -1

    def _find_vertex_index(self, vertex: Tuple[float, float]) -> Optional[int]:
        """查找顶点在多边形中的索引"""
        for i, v in enumerate(self.polygon):
            if abs(v[0] - vertex[0]) < 0.001 and abs(v[1] - vertex[1]) < 0.001:
                return i
        return None

    def _count_crosses(self) -> int:
        """计算标注连线的交叉数量"""
        count = 0
        n = len(self.labels)

        for i in range(n):
            for j in range(i + 2, n):
                # 不检查相邻标注
                if j == i + 1:
                    continue

                # 检查线段 (label_i, label_i+1) 和 (label_j, label_j+1) 是否交叉
                if j + 1 < n:
                    if self._segments_intersect(
                        self.labels[i].position, self.labels[i + 1].position,
                        self.labels[j].position, self.labels[j + 1].position
                    ):
                        count += 1

        return count

    def _segments_intersect(self, p1, p2, p3, p4) -> bool:
        """检查两条线段是否相交"""
        def cross(o, a, b):
            return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

        d1 = cross(p3, p4, p1)
        d2 = cross(p3, p4, p2)
        d3 = cross(p1, p2, p3)
        d4 = cross(p1, p2, p4)

        if ((d1 > 0 and d2 < 0) or (d1 < 0 and d2 > 0)) and \
           ((d3 > 0 and d4 < 0) or (d3 < 0 and d4 > 0)):
            return True

        return False

    def _evaluate_local_order(self) -> float:
        """评估局部顺序一致性"""
        if len(self.labels) < 3:
            return 1.0

        consistent_count = 0
        total_checks = 0

        for i in range(1, len(self.labels) - 1):
            # 检查与前后标注的顺序
            prev_ok = self._is_order_correct(self.labels[i - 1], self.labels[i])
            next_ok = self._is_order_correct(self.labels[i], self.labels[i + 1])

            if prev_ok and next_ok:
                consistent_count += 1
            total_checks += 1

        return consistent_count / total_checks if total_checks > 0 else 1.0

    def _evaluate_position(self) -> dict:
        """评估位置合理性"""
        outside_count = 0
        total_dist_error = 0
        total_angle_error = 0
        label_details = []  # 每个标注的详细状态

        for label in self.labels:
            # 1. 检查是否在外侧
            is_out = self._is_outside(label.position)
            if is_out:
                outside_count += 1

            # 2. 计算距离偏差
            dist = self._distance(label.position, label.vertex)
            total_dist_error += abs(dist - self.target_offset)

            # 3. 计算角度偏差（基于实际位置与顶点的方向）
            actual_direction = math.degrees(math.atan2(
                label.position[1] - label.vertex[1],
                label.position[0] - label.vertex[0]
            ))
            expected_angle = self._get_expected_angle(label.vertex)
            angle_diff = abs(actual_direction - expected_angle)
            if angle_diff > 180:
                angle_diff = 360 - angle_diff
            total_angle_error += angle_diff

            # 检测是否压线
            is_on_edge, edge_dist = self._is_label_on_edge(label)

            # 记录详细状态（距离转换到mm显示）
            label_details.append({
                'id': label.id,
                'outside': is_out,
                'on_edge': is_on_edge,
                'edge_distance': edge_dist,
                'distance': dist * self.scale,  # 转换到mm
                'dist_error': abs(dist - self.target_offset) * self.scale,  # 转换到mm
                'angle_error': angle_diff
            })

        n = len(self.labels)
        outside_ratio = outside_count / n if n > 0 else 1.0
        avg_dist_error = total_dist_error / n if n > 0 else 0
        avg_angle_error = total_angle_error / n if n > 0 else 0

        # 归一化（距离误差用mm比较）
        dist_score = max(0, 1 - avg_dist_error / self.target_offset)
        angle_score = max(0, 1 - avg_angle_error / 90)

        score = 0.15 * outside_ratio + 0.1 * dist_score + 0.05 * angle_score

        return {
            'score': score,
            'outside_ratio': outside_ratio,
            'avg_dist_error': avg_dist_error,
            'avg_angle_error': avg_angle_error,
            'label_details': label_details  # 每个标注的详细状态
        }

    def _is_outside(self, point: Tuple[float, float]) -> bool:
        """检查点是否在多边形外侧（射线法）"""
        x, y = point
        n = len(self.polygon)
        crossings = 0

        for i in range(n):
            xi, yi = self.polygon[i]
            xj, yj = self.polygon[(i + 1) % n]

            # 检查边是否与水平射线相交
            if (yi <= y and yj > y) or (yi > y and yj <= y):
                # 计算交点的x坐标
                x_intersect = xi + (y - yi) / (yj - yi) * (xj - xi)
                if x < x_intersect:
                    crossings += 1

        # 奇数次穿越表示在内部
        inside = (crossings % 2) == 1
        return not inside

    def _distance(self, p1: Tuple[float, float], p2: Tuple[float, float]) -> float:
        """计算两点距离"""
        return math.sqrt((p1[0] - p2[0]) ** 2 + (p1[1] - p2[1]) ** 2)

    def _get_expected_angle(self, vertex: Tuple[float, float]) -> float:
        """获取期望的标注角度（外角平分线方向）"""
        idx = self._find_vertex_index(vertex)
        if idx is None:
            return 0

        n = len(self.polygon)
        prev_idx = (idx - 1) % n
        next_idx = (idx + 1) % n

        # 计算两条边的方向（从顶点指向相邻顶点）
        v1 = (self.polygon[prev_idx][0] - vertex[0], self.polygon[prev_idx][1] - vertex[1])
        v2 = (self.polygon[next_idx][0] - vertex[0], self.polygon[next_idx][1] - vertex[1])

        # 归一化
        len1 = math.sqrt(v1[0] ** 2 + v1[1] ** 2)
        len2 = math.sqrt(v2[0] ** 2 + v2[1] ** 2)

        if len1 > 0:
            v1 = (v1[0] / len1, v1[1] / len1)
        if len2 > 0:
            v2 = (v2[0] / len2, v2[1] / len2)

        # 内角平分线 = v1 + v2
        inner_bisector = (v1[0] + v2[0], v1[1] + v2[1])
        inner_len = math.sqrt(inner_bisector[0] ** 2 + inner_bisector[1] ** 2)

        # 用径向方向判断哪侧是外侧
        center = (
            sum(p[0] for p in self.polygon) / len(self.polygon),
            sum(p[1] for p in self.polygon) / len(self.polygon)
        )
        radial = (vertex[0] - center[0], vertex[1] - center[1])

        if inner_len > 0:
            inner_bisector = (inner_bisector[0] / inner_len, inner_bisector[1] / inner_len)
            # 与径向同侧的就是外角平分线
            if (inner_bisector[0] * radial[0] + inner_bisector[1] * radial[1]) >= 0:
                outer_bisector = inner_bisector
            else:
                outer_bisector = (-inner_bisector[0], -inner_bisector[1])
        else:
            rlen = math.sqrt(radial[0] ** 2 + radial[1] ** 2)
            outer_bisector = (radial[0] / rlen, radial[1] / rlen) if rlen > 0 else (1.0, 0.0)

        # 计算角度（与X轴正方向的夹角）
        angle = math.degrees(math.atan2(outer_bisector[1], outer_bisector[0]))

        # 归一化到 [-180, 180]
        while angle > 180:
            angle -= 360
        while angle < -180:
            angle += 360

        return angle

    def _evaluate_overlap(self) -> dict:
        """评估重叠情况"""
        if len(self.labels) < 2:
            return {'score': 1.0, 'overlap_ratio': 0.0, 'min_gap': self.min_gap}

        overlap_count = 0
        min_gap = float('inf')
        total_pairs = 0

        for i in range(len(self.labels)):
            for j in range(i + 1, len(self.labels)):
                total_pairs += 1
                dist = self._distance(self.labels[i].position, self.labels[j].position)

                if dist < self.min_gap:
                    overlap_count += 1

                min_gap = min(min_gap, dist)

        overlap_ratio = overlap_count / total_pairs if total_pairs > 0 else 0.0
        gap_score = min(1.0, min_gap / self.min_gap) if min_gap != float('inf') else 1.0

        score = 0.1 * (1 - overlap_ratio) + 0.05 * gap_score

        return {
            'score': score,
            'overlap_ratio': overlap_ratio,
            'min_gap': min_gap if min_gap != float('inf') else self.min_gap,
            'overlap_count': overlap_count
        }

    def _evaluate_readability(self) -> dict:
        """评估可读性"""
        if not self.labels:
            return {'score': 1.0, 'orientation_std': 0.0, 'upright_ratio': 1.0}

        # 计算方向一致性
        angles = [label.angle for label in self.labels]
        angle_std = self._angle_std(angles)

        # 计算正立比例（非倒置）
        upright_count = sum(1 for a in angles if -90 <= a <= 90)
        upright_ratio = upright_count / len(angles)

        score = 0.05 * (1 - angle_std / 180) + 0.05 * upright_ratio

        return {
            'score': score,
            'orientation_std': angle_std,
            'upright_ratio': upright_ratio
        }

    def _angle_std(self, angles: List[float]) -> float:
        """计算角度的标准差（处理360度周期性）"""
        if not angles:
            return 0.0

        # 转换为弧度
        radians = [math.radians(a) for a in angles]

        # 计算平均方向
        sin_sum = sum(math.sin(r) for r in radians)
        cos_sum = sum(math.cos(r) for r in radians)
        avg_angle = math.atan2(sin_sum, cos_sum)

        # 计算与平均方向的偏差
        deviations = []
        for r in radians:
            diff = r - avg_angle
            # 归一化到 [-pi, pi]
            while diff > math.pi:
                diff -= 2 * math.pi
            while diff < -math.pi:
                diff += 2 * math.pi
            deviations.append(abs(diff))

        return math.degrees(sum(deviations) / len(deviations))

    def _point_to_segment_distance(self, point, seg_start, seg_end):
        """
        计算点到线段的最短距离

        Args:
            point: 点坐标 (x, y)
            seg_start: 线段起点 (x, y)
            seg_end: 线段终点 (x, y)

        Returns:
            distance: 最短距离
        """
        px, py = point
        sx, sy = seg_start
        ex, ey = seg_end

        # 线段向量
        dx = ex - sx
        dy = ey - sy

        # 如果线段退化为点
        if dx == 0 and dy == 0:
            return math.sqrt((px - sx) ** 2 + (py - sy) ** 2)

        # 计算投影参数 t
        t = ((px - sx) * dx + (py - sy) * dy) / (dx * dx + dy * dy)

        # 限制 t 在 [0, 1] 范围内
        t = max(0, min(1, t))

        # 计算投影点
        proj_x = sx + t * dx
        proj_y = sy + t * dy

        # 计算距离
        return math.sqrt((px - proj_x) ** 2 + (py - proj_y) ** 2)

    def _is_label_on_edge(self, label, radius=None):
        """
        判断标注是否压线（圆与边相交）

        Args:
            label: 标注对象
            radius: 检测半径（默认为字号高度/2）

        Returns:
            is_on_edge: 是否压线
            min_distance: 到最近边的距离
        """
        if radius is None:
            radius = 1.0 / self.scale  # 字号高度2mm，半径1mm，换算到原始坐标

        center = label.position
        n = len(self.polygon)
        min_distance = float('inf')

        for i in range(n):
            j = (i + 1) % n
            seg_start = self.polygon[i]
            seg_end = self.polygon[j]

            dist = self._point_to_segment_distance(center, seg_start, seg_end)
            min_distance = min(min_distance, dist)

        # 如果距离 < 半径，说明圆与边相交，压线
        is_on_edge = min_distance < radius

        return is_on_edge, min_distance * self.scale  # 返回mm单位

    def _evaluate_consistency(self) -> dict:
        """
        评估距离一致性

        检查所有标注到对应顶点的距离是否一致。
        特殊部位（斜边）可以适当放宽要求。
        """
        if len(self.labels) < 2:
            return {'score': 1.0, 'distances': [], 'std': 0.0, 'cv': 0.0}

        # 计算每个标注到对应顶点的距离
        distances = []
        for label in self.labels:
            dist = self._distance(label.position, label.vertex)
            distances.append(dist)

        # 计算平均距离
        avg_dist = sum(distances) / len(distances)

        # 计算标准差
        variance = sum((d - avg_dist) ** 2 for d in distances) / len(distances)
        std = math.sqrt(variance)

        # 计算变异系数 (CV = 标准差 / 平均值)
        cv = std / avg_dist if avg_dist > 0 else 0.0

        # 检查每条边的斜率，斜边允许更大的距离偏差
        edge_slopes = []
        n = len(self.polygon)
        for i in range(n):
            j = (i + 1) % n
            dx = self.polygon[j][0] - self.polygon[i][0]
            dy = self.polygon[j][1] - self.polygon[i][1]
            edge_len = math.sqrt(dx ** 2 + dy ** 2)
            # 斜边长度与水平/垂直边的比值
            if abs(dx) > 0 and abs(dy) > 0:
                # 斜边：允许更大的距离
                edge_slopes.append('diagonal')
            else:
                edge_slopes.append('straight')

        # 计算一致性得分
        # CV < 0.1 为优秀，CV > 0.5 为差
        if cv <= 0.1:
            consistency_score = 1.0
        elif cv <= 0.3:
            consistency_score = 1.0 - (cv - 0.1) / 0.2 * 0.5  # 线性衰减到0.5
        elif cv <= 0.5:
            consistency_score = 0.5 - (cv - 0.3) / 0.2 * 0.3  # 线性衰减到0.2
        else:
            consistency_score = max(0.0, 0.2 - (cv - 0.5) / 0.5 * 0.2)  # 衰减到0

        # 转换到mm显示
        distances_mm = [d * self.scale for d in distances]
        avg_dist_mm = avg_dist * self.scale
        std_mm = std * self.scale

        return {
            'score': consistency_score,
            'distances': distances_mm,
            'avg_distance': avg_dist_mm,
            'std': std_mm,
            'cv': cv,
            'edge_slopes': edge_slopes
        }


def print_report(result: EvalResult):
    """打印评估报告"""
    print("\n" + "=" * 50)
    print("标注效果评估报告")
    print("=" * 50)

    print(f"\n综合评分: {result.total_score:.1f}/100")

    # 等级
    if result.total_score >= 90:
        grade = "优秀"
    elif result.total_score >= 70:
        grade = "良好"
    elif result.total_score >= 50:
        grade = "一般"
    else:
        grade = "差"
    print(f"等级: {grade}")

    print("\n--- 顺序一致性 (权重45%) ---")
    print(f"得分: {result.order_score * 100:.1f}/45")
    print(f"  顺序正确率: {result.order_details.get('correct_ratio', 0) * 100:.1f}%")
    print(f"  交叉数量: {result.order_details.get('cross_count', 0)}")
    print(f"  局部顺序: {result.order_details.get('local_order', 0) * 100:.1f}%")

    print("\n--- 位置合理性 (权重25%) ---")
    print(f"得分: {result.position_score * 100:.1f}/25")
    print(f"  外侧率: {result.position_details.get('outside_ratio', 0) * 100:.1f}%")
    print(f"  距离偏差: {result.position_details.get('avg_dist_error', 0):.2f}mm")
    print(f"  角度偏差: {result.position_details.get('avg_angle_error', 0):.1f}°")

    # 显示每个标注的详细状态
    label_details = result.position_details.get('label_details', [])
    if label_details:
        print("\n  标注位置详情:")
        for detail in label_details:
            if detail['outside']:
                if detail['on_edge']:
                    status = "[压线]"
                else:
                    status = "[外]"
            else:
                status = "[内]"
            print(f"    {detail['id']}: {status}  距离={detail['distance']:.2f}mm  边距={detail['edge_distance']:.2f}mm  距离误差={detail['dist_error']:.2f}mm")

    print("\n--- 重叠避免 (权重10%) ---")
    print(f"得分: {result.overlap_score * 100:.1f}/10")
    print(f"  重叠率: {result.overlap_details.get('overlap_ratio', 0) * 100:.1f}%")
    print(f"  最小间距: {result.overlap_details.get('min_gap', 0):.2f}mm")

    print("\n--- 可读性 (权重5%) ---")
    print(f"得分: {result.readability_score * 100:.1f}/5")
    print(f"  方向标准差: {result.readability_details.get('orientation_std', 0):.1f}°")
    print(f"  正立比例: {result.readability_details.get('upright_ratio', 0) * 100:.1f}%")

    print("\n--- 距离一致性 (权重15%) ---")
    print(f"得分: {result.consistency_score * 100:.1f}/15")
    print(f"  平均距离: {result.consistency_details.get('avg_distance', 0):.2f}mm")
    print(f"  标准差: {result.consistency_details.get('std', 0):.2f}mm")
    print(f"  变异系数: {result.consistency_details.get('cv', 0):.3f}")

    # 显示每个标注的距离
    distances = result.consistency_details.get('distances', [])
    if distances:
        print("\n  标注距离详情:")
        for i, dist in enumerate(distances):
            label_id = f"J{i + 1}"
            print(f"    {label_id}: {dist:.2f}mm")

    # 等级
    if result.total_score >= 90:
        grade = "优秀"
    elif result.total_score >= 70:
        grade = "良好"
    elif result.total_score >= 50:
        grade = "一般"
    else:
        grade = "差"
    print(f"等级: {grade}")

    print("\n--- 顺序一致性 (权重55%) ---")
    print(f"得分: {result.order_score * 100:.1f}/55")
    print(f"  顺序正确率: {result.order_details.get('correct_ratio', 0) * 100:.1f}%")
    print(f"  交叉数量: {result.order_details.get('cross_count', 0)}")
    print(f"  局部顺序: {result.order_details.get('local_order', 0) * 100:.1f}%")

    print("\n--- 位置合理性 (权重30%) ---")
    print(f"得分: {result.position_score * 100:.1f}/30")
    print(f"  外侧率: {result.position_details.get('outside_ratio', 0) * 100:.1f}%")
    print(f"  距离偏差: {result.position_details.get('avg_dist_error', 0):.2f}mm")
    print(f"  角度偏差: {result.position_details.get('avg_angle_error', 0):.1f}°")

    # 显示每个标注的详细状态
    label_details = result.position_details.get('label_details', [])
    if label_details:
        print("\n  标注位置详情:")
        for detail in label_details:
            status = "[外]" if detail['outside'] else "[内]"
            print(f"    {detail['id']}: {status}  距离={detail['distance']:.2f}mm  距离误差={detail['dist_error']:.2f}mm  角度误差={detail['angle_error']:.1f}°")

    print("\n--- 重叠避免 (权重15%) ---")
    print(f"得分: {result.overlap_score * 100:.1f}/15")
    print(f"  重叠率: {result.overlap_details.get('overlap_ratio', 0) * 100:.1f}%")
    print(f"  最小间距: {result.overlap_details.get('min_gap', 0):.2f}mm")

    print("\n--- 可读性 (权重10%) ---")
    print(f"得分: {result.readability_score * 100:.1f}/10")
    print(f"  方向标准差: {result.readability_details.get('orientation_std', 0):.1f}°")
    print(f"  正立比例: {result.readability_details.get('upright_ratio', 0) * 100:.1f}%")

    if result.problem_labels:
        print("\n--- 问题标注 ---")
        for label_id in result.problem_labels:
            print(f"  - {label_id}")

    print("\n" + "=" * 50)


# 测试用例
if __name__ == "__main__":
    # 测试多边形（五边形）
    polygon = [
        (0, 0),
        (10, 0),
        (12, 8),
        (5, 12),
        (-2, 8)
    ]

    # 模拟标注（顺序正确）
    labels_correct = [
        Label("j1", (-1, -1), (0, 0)),
        Label("j2", (11, -1), (10, 0)),
        Label("j3", (13, 9), (12, 8)),
        Label("j4", (5, 13), (5, 12)),
        Label("j5", (-3, 9), (-2, 8)),
    ]

    # 模拟标注（顺序颠倒）
    labels_wrong = [
        Label("j1", (-1, -1), (0, 0)),
        Label("j2", (5, 13), (5, 12)),  # 颠倒
        Label("j3", (11, -1), (10, 0)),  # 颠倒
        Label("j4", (13, 9), (12, 8)),
        Label("j5", (-3, 9), (-2, 8)),
    ]

    evaluator_correct = LabelEvaluator(polygon, labels_correct)
    evaluator_wrong = LabelEvaluator(polygon, labels_wrong)

    print("\n【顺序正确的标注】")
    result_correct = evaluator_correct.evaluate()
    print_report(result_correct)

    print("\n【顺序颠倒的标注】")
    result_wrong = evaluator_wrong.evaluate()
    print_report(result_wrong)
