import math
import os
import ezdxf
from dataclasses import dataclass
from typing import List, Tuple, Optional


@dataclass
class Label:
    id: str
    position: Tuple[float, float]
    vertex: Tuple[float, float]
    angle: float


@dataclass
class EvalResult:
    total_score: float
    order_score: float
    position_score: float
    overlap_score: float
    readability_score: float
    details: dict
    issues: List[str]


def read_polygon_from_dxf(dxf_path):
    """从DXF文件读取多边形"""
    doc = ezdxf.readfile(dxf_path)
    msp = doc.modelspace()

    for entity in msp.query('LWPOLYLINE'):
        points = list(entity.get_points(format='xy'))
        if len(points) > 1 and points[0] == points[-1]:
            points = points[:-1]
        return points

    return None


def normalize_polygon_order(polygon):
    """
    标准化多边形顶点顺序：
      1. J1 = 左上角顶点（Y 最大；Y 相同取 X 最小）
      2. 方向 = 顺时针（DXF/CAD 坐标系中 Shoelace 面积 > 0）

    返回标准化后的顶点列表，原始坐标不变，只调整起始点和排列顺序。
    """
    pts = list(polygon)
    n = len(pts)

    # ── 1. 确保顺时针方向 ────────────────────────────────────────
    # Shoelace 公式：结果 > 0 → 顺时针（Y轴向上坐标系）
    signed_area = sum(
        pts[i][0] * pts[(i + 1) % n][1] - pts[(i + 1) % n][0] * pts[i][1]
        for i in range(n)
    ) / 2.0

    if signed_area > 0:
        # 逆时针 → 翻转为顺时针
        pts = pts[::-1]

    # ── 2. 找左上角顶点：Y 最大，Y 相同取 X 最小 ──────────────────
    start_idx = max(range(n), key=lambda i: (pts[i][1], -pts[i][0]))

    # ── 3. 旋转，使左上角顶点成为 J1 ─────────────────────────────
    pts = pts[start_idx:] + pts[:start_idx]

    return pts


def is_point_outside_polygon(point, polygon):
    """判断点是否在多边形外部"""
    x, y = point
    n = len(polygon)
    inside = False
    j = n - 1
    for i in range(n):
        xi, yi = polygon[i]
        xj, yj = polygon[j]
        if ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / (yj - yi) + xi):
            inside = not inside
        j = i
    return not inside


def is_on_edge(point, polygon, edge_radius):
    """判断点是否压线（距离任意边线小于 edge_radius）"""
    px, py = point
    n = len(polygon)
    for i in range(n):
        x1, y1 = polygon[i]
        x2, y2 = polygon[(i + 1) % n]
        dx = x2 - x1
        dy = y2 - y1
        d = math.sqrt(dx ** 2 + dy ** 2)
        if d < 1e-9:
            continue
        t = max(0, min(1, ((px - x1) * dx + (py - y1) * dy) / (d * d)))
        cx = x1 + t * dx
        cy = y1 + t * dy
        if math.sqrt((px - cx) ** 2 + (py - cy) ** 2) < edge_radius:
            return True
    return False


def get_polygon_center(polygon):
    """计算多边形质心（面积加权，比顶点平均更准确）"""
    n = len(polygon)
    cx = 0.0
    cy = 0.0
    area = 0.0
    for i in range(n):
        j = (i + 1) % n
        cross = polygon[i][0] * polygon[j][1] - polygon[j][0] * polygon[i][1]
        area += cross
        cx += (polygon[i][0] + polygon[j][0]) * cross
        cy += (polygon[i][1] + polygon[j][1]) * cross
    area /= 2.0
    if abs(area) < 1e-10:
        return (sum(p[0] for p in polygon) / n, sum(p[1] for p in polygon) / n)
    cx /= (6.0 * area)
    cy /= (6.0 * area)
    return (cx, cy)


def calc_scale(polygon):
    """计算多边形在A4图框内的缩放比例"""
    xs = [p[0] for p in polygon]
    ys = [p[1] for p in polygon]
    w = max(xs) - min(xs)
    h = max(ys) - min(ys)
    return min(297 * 0.8 / w, 210 * 0.8 / h)


def is_concave_vertex(vertex_idx, polygon):
    """判断顶点是否为凹角（顺时针多边形中的左转顶点）"""
    n = len(polygon)
    prev = polygon[(vertex_idx - 1) % n]
    curr = polygon[vertex_idx]
    next_pt = polygon[(vertex_idx + 1) % n]
    in_dx = curr[0] - prev[0]
    in_dy = curr[1] - prev[1]
    out_dx = next_pt[0] - curr[0]
    out_dy = next_pt[1] - curr[1]
    cross = in_dx * out_dy - in_dy * out_dx
    return cross > 0  # 顺时针多边形，叉积 > 0 = 左转 = 凹角


def concave_outer_bisector_global(vertex_idx, polygon):
    """
    计算凹角的外侧角平分线全局角度。

    外侧 = Jn→J(n-1) 与 Jn→J(n+1) 两条射线夹出的小扇形（多边形外侧）。
    角平分线 = 两条射线单位向量的和方向。
    """
    n = len(polygon)
    prev = polygon[(vertex_idx - 1) % n]
    curr = polygon[vertex_idx]
    next_pt = polygon[(vertex_idx + 1) % n]

    # Jn → J(n-1) 方向（入边的反向 = 外侧方向之一）
    dx1 = prev[0] - curr[0]
    dy1 = prev[1] - curr[1]
    len1 = math.sqrt(dx1 ** 2 + dy1 ** 2)

    # Jn → J(n+1) 方向（出边的反向 = 外侧方向之二）
    dx2 = next_pt[0] - curr[0]
    dy2 = next_pt[1] - curr[1]
    len2 = math.sqrt(dx2 ** 2 + dy2 ** 2)

    if len1 < 1e-9 or len2 < 1e-9:
        return 0.0

    # 单位向量和 = 角平分线方向
    bx = dx1 / len1 + dx2 / len2
    by = dy1 / len1 + dy2 / len2

    return math.degrees(math.atan2(by, bx))


def calculate_label_positions(polygon, offset_mm=5.0, scale=1.0):
    """
    计算多边形顶点的标注位置

    Args:
        polygon: 多边形顶点列表
        offset_mm: 标注偏移距离（mm）
        scale: 缩放比例（原始坐标 → A4坐标）

    Returns:
        labels: 标注列表
    """
    n = len(polygon)
    offset = offset_mm / scale  # 换算到原始坐标
    safe_dist = 3.0 / scale    # 最小间距（原始坐标）

    # ========== 第一阶段：为每个顶点生成所有合格候选点 ==========
    def normalize_line_angle(angle):
        """将角度归一化到 [0, 180) 范围"""
        angle = angle % 360
        if angle >= 180:
            angle -= 180
        return angle

    def get_edge_directions(vertex_idx, poly):
        """获取顶点相邻边的方向（角度），同一条直线归一化到同一角度"""
        n_poly = len(poly)
        prev_idx = (vertex_idx - 1) % n_poly
        next_idx = (vertex_idx + 1) % n_poly
        dx1 = poly[vertex_idx][0] - poly[prev_idx][0]
        dy1 = poly[vertex_idx][1] - poly[prev_idx][1]
        angle1 = normalize_line_angle(math.degrees(math.atan2(dy1, dx1)))
        dx2 = poly[next_idx][0] - poly[vertex_idx][0]
        dy2 = poly[next_idx][1] - poly[vertex_idx][1]
        angle2 = normalize_line_angle(math.degrees(math.atan2(dy2, dx2)))
        return angle1, angle2

    all_candidates = []

    for i in range(n):
        vertex = polygon[i]
        vertex_candidates = []

        # 预先计算凹角状态（候选生成需要用到）
        concave = is_concave_vertex(i, polygon)
        bisector_dir = concave_outer_bisector_global(i, polygon) if concave else 0.0

        # 生成16个方向的候选点
        for deg in [d * 22.5 for d in range(16)]:
            rad = math.radians(deg)
            cx = vertex[0] + offset * math.cos(rad)
            cy = vertex[1] + offset * math.sin(rad)

            if concave:
                # 凹角：只取角平分线 ±45° 扇形内的候选点
                bisector_diff = min(abs(deg - bisector_dir) % 360, 360 - abs(deg - bisector_dir) % 360)
                if bisector_diff > 45.0:
                    continue

            # 候选点必须在多边形外侧
            if not is_point_outside_polygon((cx, cy), polygon):
                continue

            if not concave:
                # 凸角：额外检查不压线（凹角跳过，因为90°扇形天然受邻边约束）
                if is_on_edge((cx, cy), polygon, offset * 0.3):
                    continue

            vertex_candidates.append((deg, cx, cy))

        # 计算评分
        center = get_polygon_center(polygon)
        radial_dx = vertex[0] - center[0]
        radial_dy = vertex[1] - center[1]
        radial_angle = math.degrees(math.atan2(radial_dy, radial_dx))

        edge_angle1, edge_angle2 = get_edge_directions(i, polygon)

        def calc_score(deg):
            """计算候选方向的得分"""
            def angle_diff(a1, a2):
                diff = abs(a1 - a2) % 360
                return min(diff, 360 - diff)

            radial_diff = angle_diff(deg, radial_angle)
            radial_score = max(0, 100 - radial_diff)

            perp_angle1 = (edge_angle1 + 90) % 360
            perp_angle2 = (edge_angle1 - 90) % 360
            perp_angle3 = (edge_angle2 + 90) % 360
            perp_angle4 = (edge_angle2 - 90) % 360

            min_perp_diff = min(
                angle_diff(deg, perp_angle1),
                angle_diff(deg, perp_angle2),
                angle_diff(deg, perp_angle3),
                angle_diff(deg, perp_angle4),
            )
            perp_score = max(0, 100 - min_perp_diff)

            if concave:
                bisector_diff = angle_diff(deg, bisector_dir)
                bisector_score = max(0, 100 - bisector_diff)
                return bisector_score * 0.65 + radial_score * 0.05 + perp_score * 0.30
            else:
                return radial_score * 0.20 + perp_score * 0.80

        if concave:
            # 凹角：主排序=评分，次排序=距角平分线角度（近者优先）
            vertex_candidates.sort(key=lambda x: (
                -calc_score(x[0]),
                min(abs(x[0] - bisector_dir) % 360, 360 - abs(x[0] - bisector_dir) % 360)
            ))
        else:
            vertex_candidates.sort(key=lambda x: -calc_score(x[0]))

        all_candidates.append(vertex_candidates)

    # ========== 第二阶段：逐个放置，每个顶点选择不冲突的最优方向 ==========
    labels = []

    def has_collision(pos, labels, safe_dist):
        """检查位置是否与已放置的标注冲突，返回 (是否冲突, 冲突对象id, 距离)"""
        for label in labels:
            dist = math.sqrt((pos[0] - label.position[0]) ** 2 + (pos[1] - label.position[1]) ** 2)
            if dist < safe_dist:
                return True, label.id, dist
        return False, None, None

    for i in range(n):
        vertex = polygon[i]
        label_id = f"J{i + 1}"
        vertex_candidates = all_candidates[i]

        best_pos = None
        best_angle = None

        if vertex_candidates:
            # 按优先级遍历候选方向，选第一个不冲突的
            for deg, cx, cy in vertex_candidates:
                coll, _, _ = has_collision((cx, cy), labels, safe_dist)
                if not coll:
                    best_pos = (cx, cy)
                    best_angle = deg
                    break

        if best_pos is None:
            # 所有候选都冲突，用径向方向
            center = get_polygon_center(polygon)
            dx = vertex[0] - center[0]
            dy = vertex[1] - center[1]
            d = math.sqrt(dx ** 2 + dy ** 2)
            if d > 0:
                dx /= d
                dy /= d
            best_pos = (vertex[0] + dx * offset, vertex[1] + dy * offset)
            best_angle = math.degrees(math.atan2(dy, dx))

        angle = math.degrees(math.atan2(best_pos[1] - vertex[1], best_pos[0] - vertex[0]))
        labels.append(Label(id=label_id, position=best_pos, vertex=vertex, angle=angle))

    # ========== 第三阶段：检测剩余重叠并微调 ==========

    overlap_log = []  # 记录重叠对
    for iteration in range(5):
        collision_pairs = []
        for i in range(len(labels)):
            for j in range(i + 1, len(labels)):
                d = math.sqrt(
                    (labels[i].position[0] - labels[j].position[0]) ** 2 +
                    (labels[i].position[1] - labels[j].position[1]) ** 2
                )
                if d < safe_dist:
                    collision_pairs.append((i, j, d))

        if not collision_pairs:
            break

        print(f"  迭代 {iteration + 1}: 检测到 {len(collision_pairs)} 个重叠")
        for i, j, d in collision_pairs:
            print(f"    重叠对: {labels[i].id} {labels[i].position} <-> {labels[j].id} {labels[j].position}, 距离={d:.2f}, 阈值={safe_dist:.2f}")

        # 按距离排序，先处理最近的碰撞
        collision_pairs.sort(key=lambda x: x[2])
        for i, j, d in collision_pairs:
            # 尝试调整 j（后放置的标签），选次优方向
            vertex_j = polygon[j]
            label_id_j = f"J{j + 1}"
            vertex_candidates_j = all_candidates[j]

            adjusted = False
            if vertex_candidates_j:
                for deg, cx, cy in vertex_candidates_j:
                    # 跳过当前方向
                    if (cx, cy) == labels[j].position:
                        continue
                    coll, _, _ = has_collision((cx, cy), [l for k, l in enumerate(labels) if k != j], safe_dist)
                    if not coll:
                        new_angle = math.degrees(math.atan2(cy - vertex_j[1], cx - vertex_j[0]))
                        labels[j] = Label(id=label_id_j, position=(cx, cy), vertex=vertex_j, angle=new_angle)
                        print(f"    调整 {label_id_j} 到 {deg}° 方向")
                        adjusted = True
                        break

            # 如果 j 无法调整，尝试调整 i
            if not adjusted:
                vertex_i = polygon[i]
                label_id_i = f"J{i + 1}"
                vertex_candidates_i = all_candidates[i]

                if vertex_candidates_i:
                    for deg, cx, cy in vertex_candidates_i:
                        if (cx, cy) == labels[i].position:
                            continue
                        coll, _, _ = has_collision((cx, cy), [l for k, l in enumerate(labels) if k != i], safe_dist)
                        if not coll:
                            new_angle = math.degrees(math.atan2(cy - vertex_i[1], cx - vertex_i[0]))
                            labels[i] = Label(id=label_id_i, position=(cx, cy), vertex=vertex_i, angle=new_angle)
                            print(f"    调整 {label_id_i} 到 {deg}° 方向")
                            break


    center = get_polygon_center(polygon)
    max_fix_attempts = 50

    for attempt in range(max_fix_attempts):
        # 计算每个标注位置的径向角度（相对于质心）
        label_angles = []
        for i, label in enumerate(labels):
            angle = math.atan2(label.position[1] - center[1],
                               label.position[0] - center[0])
            label_angles.append((i, angle))

        # 检查是否顺时针递减（当前角度应 > 下一个角度）
        order_correct = True
        swap_i = -1
        for i in range(len(label_angles) - 1):
            curr_angle = label_angles[i][1]
            next_angle = label_angles[i + 1][1]

            # 处理角度跨越 ±π 的情况
            diff = curr_angle - next_angle
            if diff > math.pi:
                diff -= 2 * math.pi
            if diff < -math.pi:
                diff += 2 * math.pi

            # 顺时针：curr_angle 应大于 next_angle（diff > 0）
            if diff < -0.1:  # 容忍 0.1 弧度（约 5.7°）
                order_correct = False
                swap_i = i
                break

        if order_correct:
            if attempt > 0:
                print(f"  顺序纠正完成，共 {attempt} 次交换")
            break

        if swap_i >= 0:
            i = label_angles[swap_i][0]
            j = label_angles[swap_i + 1][0]
            # 交换标注位置
            labels[i].position, labels[j].position = labels[j].position, labels[i].position
            # 重新计算 angle
            for k in (i, j):
                labels[k] = Label(
                    id=labels[k].id,
                    position=labels[k].position,
                    vertex=labels[k].vertex,
                    angle=math.degrees(math.atan2(
                        labels[k].position[1] - labels[k].vertex[1],
                        labels[k].position[0] - labels[k].vertex[0]
                    ))
                )
            print(f"    顺序纠正：交换 {labels[i].id} 和 {labels[j].id} 的标注位置")
        else:
            print(f"  顺序纠正：无法找到需要交换的标签")
            break
    else:
        print(f"  顺序纠正：达到最大尝试次数 {max_fix_attempts}，可能无法完全纠正")

    # ========== 第五阶段：扩展冲突图 + 暴力搜索最优解 ==========
    #
    # 关键洞察：贪心算法产生的冲突不仅是"当前标签重叠"，还包括
    # "A的候选点被B的标签位置堵死"。因此需要构建扩展冲突图：
    #   边(i,j) 存在 当且仅当：
    #     (1) i和j的当前标签重叠  OR
    #     (2) i有候选点与j的标签重叠（即j堵死了i的备选方向）
    #
    def build_extended_conflict_graph(labels, all_candidates, safe_dist):
        """构建扩展冲突图（当前重叠 + 候选被堵）"""
        n_labels = len(labels)
        graph = {i: set() for i in range(n_labels)}

        for i in range(n_labels):
            for j in range(i + 1, n_labels):
                # 条件1：当前标签重叠
                d = math.sqrt(
                    (labels[i].position[0] - labels[j].position[0]) ** 2 +
                    (labels[i].position[1] - labels[j].position[1]) ** 2
                )
                if d < safe_dist:
                    graph[i].add(j)
                    graph[j].add(i)
                    continue

                # 条件2：i的候选点是否被j的标签堵死
                for _, cx, cy in all_candidates[i]:
                    d = math.sqrt(
                        (cx - labels[j].position[0]) ** 2 +
                        (cy - labels[j].position[1]) ** 2
                    )
                    if d < safe_dist:
                        graph[i].add(j)
                        graph[j].add(i)
                        break

                # 条件2反向：j的候选点是否被i的标签堵死
                if j not in graph[i]:
                    for _, cx, cy in all_candidates[j]:
                        d = math.sqrt(
                            (cx - labels[i].position[0]) ** 2 +
                            (cy - labels[i].position[1]) ** 2
                        )
                        if d < safe_dist:
                            graph[i].add(j)
                            graph[j].add(i)
                            break

        return graph

    def find_components(graph):
        """DFS 找连通分量（只返回大小>1的簇）"""
        visited = set()
        components = []
        for node in graph:
            if node not in visited:
                comp = []
                stack = [node]
                while stack:
                    v = stack.pop()
                    if v not in visited:
                        visited.add(v)
                        comp.append(v)
                        stack.extend(graph[v] - visited)
                if len(comp) > 1:
                    components.append(sorted(comp))
        return components

    def brute_force_cluster(cluster_indices, labels, all_candidates, polygon, safe_dist):
        """对簇内顶点暴力搜索所有不重叠组合，返回最优解"""
        cluster_candidates = [all_candidates[idx] for idx in cluster_indices]
        if any(len(c) == 0 for c in cluster_candidates):
            return None

        external = [labels[i] for i in range(len(labels)) if i not in cluster_indices]

        best_solution = None
        best_min_dist = -1.0
        total_combos = 0

        def search(pos, assignments):
            nonlocal best_solution, best_min_dist, total_combos
            if pos == len(cluster_indices):
                total_combos += 1
                min_d = float('inf')
                for a in range(len(assignments)):
                    for b in range(a + 1, len(assignments)):
                        d = math.sqrt(
                            (assignments[a][1] - assignments[b][1]) ** 2 +
                            (assignments[a][2] - assignments[b][2]) ** 2
                        )
                        if d < min_d:
                            min_d = d
                if min_d > best_min_dist:
                    best_min_dist = min_d
                    best_solution = assignments[:]
                return

            idx = cluster_indices[pos]
            for deg, cx, cy in cluster_candidates[pos]:
                # 外部冲突检查
                ext_ok = True
                for el in external:
                    d = math.sqrt((cx - el.position[0]) ** 2 + (cy - el.position[1]) ** 2)
                    if d < safe_dist:
                        ext_ok = False
                        break
                if not ext_ok:
                    continue

                # 内部冲突检查
                int_ok = True
                for _, ax, ay in assignments:
                    d = math.sqrt((cx - ax) ** 2 + (cy - ay) ** 2)
                    if d < safe_dist:
                        int_ok = False
                        break
                if not int_ok:
                    continue

                assignments.append((deg, cx, cy))
                search(pos + 1, assignments)
                assignments.pop()

        search(0, [])
        if best_solution is not None:
            solution_map = {}
            for pos, idx in enumerate(cluster_indices):
                solution_map[idx] = best_solution[pos]
            return solution_map, best_min_dist, total_combos
        return None

    conflict_graph = build_extended_conflict_graph(labels, all_candidates, safe_dist)
    components = find_components(conflict_graph)

    if components:
        print(f"  检测到 {len(components)} 个冲突簇（含候选被堵），尝试暴力搜索")
        for comp in components:
            ids = [labels[i].id for i in comp]
            if len(comp) <= 6:
                print(f"    簇 {ids} ({len(comp)}个顶点)，暴力搜索中...")
                result = brute_force_cluster(comp, labels, all_candidates, polygon, safe_dist)
                if result is not None:
                    solution, min_d, combos = result
                    print(f"      搜索 {combos} 种有效组合，最优最小间距={min_d:.1f} (阈值={safe_dist:.1f})")
                    for idx, (deg, cx, cy) in solution.items():
                        vertex = polygon[idx]
                        labels[idx] = Label(
                            id=labels[idx].id,
                            position=(cx, cy),
                            vertex=vertex,
                            angle=math.degrees(math.atan2(cy - vertex[1], cx - vertex[0]))
                        )
                    applied = [f"{labels[i].id}→{solution[i][0]}°" for i in comp]
                    print(f"      已解决：{applied}")
                else:
                    print(f"      暴力搜索未找到解")
            else:
                print(f"    簇 {ids} ({len(comp)}个顶点)，超过6个，跳过暴力搜索")

    # ========== 第五阶段后：重新检查顺序（暴力搜索可能打乱顺序） ==========
    for attempt in range(max_fix_attempts):
        label_angles = []
        for i, label in enumerate(labels):
            angle = math.atan2(label.position[1] - center[1],
                               label.position[0] - center[0])
            label_angles.append((i, angle))

        order_correct = True
        swap_i = -1
        for i in range(len(label_angles) - 1):
            curr_angle = label_angles[i][1]
            next_angle = label_angles[i + 1][1]
            diff = curr_angle - next_angle
            if diff > math.pi:
                diff -= 2 * math.pi
            if diff < -math.pi:
                diff += 2 * math.pi
            if diff < -0.1:
                order_correct = False
                swap_i = i
                break

        if order_correct:
            if attempt > 0:
                print(f"  二次顺序纠正完成，共 {attempt} 次交换")
            break

        if swap_i >= 0:
            i = label_angles[swap_i][0]
            j = label_angles[swap_i + 1][0]
            labels[i].position, labels[j].position = labels[j].position, labels[i].position
            for k in (i, j):
                labels[k] = Label(
                    id=labels[k].id,
                    position=labels[k].position,
                    vertex=labels[k].vertex,
                    angle=math.degrees(math.atan2(
                        labels[k].position[1] - labels[k].vertex[1],
                        labels[k].position[0] - labels[k].vertex[0]
                    ))
                )
            print(f"    二次顺序纠正：交换 {labels[i].id} 和 {labels[j].id} 的标注位置")
        else:
            break

    return labels


def increment_iteration():
    """迭代计数器 +1"""
    iter_file = "out/iteration.txt"
    os.makedirs("out", exist_ok=True)
    if not os.path.exists(iter_file):
        with open(iter_file, 'w') as f:
            f.write("0")
        return 0
    with open(iter_file, 'r') as f:
        val = int(f.read().strip())
    val += 1
    with open(iter_file, 'w') as f:
        f.write(str(val))
    return val


# ========== 评估器 ==========

class LabelEvaluator:
    """标注评估器"""

    def __init__(self, polygon, labels, target_offset=5.0, scale=1.0):
        self.polygon = polygon
        self.labels = labels
        self.target_offset = target_offset
        self.scale = scale
        self.n = len(polygon)
        self.center = get_polygon_center(polygon)

    def evaluate(self):
        """执行完整评估"""
        order_score = self._eval_order()
        position_score = self._eval_position()
        overlap_score = self._eval_overlap()
        readability_score = self._eval_readability()
        total = (order_score * 0.65 + position_score * 0.20 +
                 overlap_score * 0.10 + readability_score * 0.10) * 100
        details = {
            'order': order_score * 100,
            'position': position_score * 100,
            'overlap': overlap_score * 100,
            'readability': readability_score * 100,
        }
        issues = self._collect_issues(order_score, position_score, overlap_score, readability_score)
        return EvalResult(
            total_score=total,
            order_score=order_score,
            position_score=position_score,
            overlap_score=overlap_score,
            readability_score=readability_score,
            details=details,
            issues=issues
        )

    def _eval_order(self):
        """评估顺序一致性 (0~1)"""
        if self.n == 0:
            return 1.0
        scores = []
        for i in range(self.n):
            label_curr = self.labels[i]
            label_prev = self.labels[(i - 1) % self.n]
            pos_curr = label_curr.position
            pos_prev = label_prev.position
            angle_curr = math.atan2(pos_curr[1] - self.center[1], pos_curr[0] - self.center[0])
            angle_prev = math.atan2(pos_prev[1] - self.center[1], pos_prev[0] - self.center[0])
            diff = angle_curr - angle_prev
            # 顺时针多边形：角度应递减
            if diff > math.pi:
                diff -= 2 * math.pi
            if diff < -math.pi:
                diff += 2 * math.pi
            # 顺时针：diff 应为负
            if diff > 0.1:
                scores.append(0.0)
            else:
                scores.append(1.0)
        return sum(scores) / len(scores) if scores else 1.0

    def _eval_position(self):
        """评估位置合理性 (0~1)"""
        if self.n == 0:
            return 1.0
        scores = []
        for i in range(self.n):
            label = self.labels[i]
            vertex = self.polygon[i]
            actual_dist = math.sqrt(
                (label.position[0] - vertex[0]) ** 2 +
                (label.position[1] - vertex[1]) ** 2
            )
            ratio = actual_dist / self.target_offset
            # 理想比例 0.9~1.1
            if 0.9 <= ratio <= 1.1:
                scores.append(1.0)
            elif 0.8 <= ratio <= 1.2:
                scores.append(0.8)
            elif 0.7 <= ratio <= 1.3:
                scores.append(0.5)
            else:
                scores.append(0.2)
        return sum(scores) / len(scores)

    def _eval_overlap(self):
        """评估重叠避免 (0~1)"""
        if self.n == 0:
            return 1.0
        safe_dist = 3.0 / self.scale
        collisions = 0
        for i in range(self.n):
            for j in range(i + 1, self.n):
                d = math.sqrt(
                    (self.labels[i].position[0] - self.labels[j].position[0]) ** 2 +
                    (self.labels[i].position[1] - self.labels[j].position[1]) ** 2
                )
                if d < safe_dist:
                    collisions += 1
        total_pairs = self.n * (self.n - 1) // 2
        if total_pairs == 0:
            return 1.0
        return 1.0 - collisions / total_pairs

    def _eval_readability(self):
        """评估可读性 (0~1)"""
        if self.n == 0:
            return 1.0
        angles = [label.angle for label in self.labels]
        # 角度标准差（越小越好）
        mean_angle = sum(angles) / len(angles)
        std = math.sqrt(sum((a - mean_angle) ** 2 for a in angles) / len(angles))
        # 标准差 < 30° → 1.0; > 90° → 0.0
        norm_std = max(0, min(1, 1 - (std - 30) / 60))
        # 正立比例（角度接近 0° 或 180°）
        upright = sum(1 for a in angles if abs(a) < 45 or abs(a - 180) < 45)
        upright_ratio = upright / len(angles)
        return norm_std * 0.5 + upright_ratio * 0.5

    def _collect_issues(self, order_s, position_s, overlap_s, readability_s):
        issues = []
        if order_s < 0.9:
            issues.append(f"顺序一致性较低: {order_s * 100:.1f}分")
        if position_s < 0.8:
            issues.append(f"位置合理性较低: {position_s * 100:.1f}分")
        if overlap_s < 1.0:
            issues.append(f"存在标注重叠: {overlap_s * 100:.1f}分")
        if readability_s < 0.5:
            issues.append(f"可读性较差: {readability_s * 100:.1f}分")
        return issues


def print_report(result):
    """打印评估报告"""
    print(f"  综合评分: {result.total_score:.1f}/100")
    print(f"  - 顺序一致性: {result.order_score * 100:.1f}/55")
    print(f"  - 位置合理性: {result.position_score * 100:.1f}/30")
    print(f"  - 重叠避免:   {result.overlap_score * 100:.1f}/15")
    print(f"  - 可读性:     {result.readability_score * 100:.1f}/10")
    if result.issues:
        print(f"  问题: {', '.join(result.issues)}")


# ========== DXF 可视化 ==========

def create_visualization_dxf(polygon, labels, output_path, offset_x=0, offset_y=0, doc=None, msp=None):
    """创建单个A4图框的DXF可视化"""
    if doc is None:
        doc = ezdxf.new('R2000')
        doc.header['$DWGCODEPAGE'] = 'ANSI_936'
        msp = doc.modelspace()
        doc.layers.add('FRAME', color=5)
        doc.layers.add('POLYGON', color=7)
        doc.layers.add('LABELS', color=3)
        doc.layers.add('POINTS', color=1)
        doc.layers.add('CONNECTIONS', color=8)
        doc.layers.add('CHECK_CIRCLE', color=6)
        doc.styles.add('DENG', font='dxftxt.shx|@hztxt2.shx|@txt.shx')

    A4_WIDTH = 297
    A4_HEIGHT = 210
    poly_x = [p[0] for p in polygon]
    poly_y = [p[1] for p in polygon]
    poly_min_x, poly_max_x = min(poly_x), max(poly_x)
    poly_min_y, poly_max_y = min(poly_y), max(poly_y)
    poly_width = poly_max_x - poly_min_x
    poly_height = poly_max_y - poly_min_y
    scale_x = (A4_WIDTH * 0.8) / poly_width if poly_width > 0 else 1
    scale_y = (A4_HEIGHT * 0.8) / poly_height if poly_height > 0 else 1
    scale = min(scale_x, scale_y)
    frame_offset_x = (A4_WIDTH - poly_width * scale) / 2
    frame_offset_y = (A4_HEIGHT - poly_height * scale) / 2

    def transform(point):
        x = (point[0] - poly_min_x) * scale + frame_offset_x + offset_x
        y = (point[1] - poly_min_y) * scale + frame_offset_y + offset_y
        return (x, y)

    # 绘制A4图框
    frame_points = [
        (offset_x, offset_y),
        (A4_WIDTH + offset_x, offset_y),
        (A4_WIDTH + offset_x, A4_HEIGHT + offset_y),
        (offset_x, A4_HEIGHT + offset_y),
        (offset_x, offset_y)
    ]
    msp.add_lwpolyline(frame_points, dxfattribs={'layer': 'FRAME', 'lineweight': 50})

    # 绘制多边形
    transformed_polygon = [transform(p) for p in polygon]
    polyline_points = transformed_polygon + [transformed_polygon[0]]
    msp.add_lwpolyline(polyline_points, dxfattribs={'layer': 'POLYGON', 'lineweight': 18})

    # 绘制顶点
    for i, point in enumerate(polygon):
        tp = transform(point)
        r_inner = 0.3
        r_outer = 0.6
        msp.add_circle(center=tp, radius=r_inner, dxfattribs={'layer': 'POINTS', 'color': 1})
        hatch = msp.add_hatch(color=1, dxfattribs={'layer': 'POINTS'})
        ep = hatch.paths.add_edge_path()
        ep.add_arc(tp, r_inner, 0, 360)
        msp.add_circle(center=tp, radius=r_outer, dxfattribs={'layer': 'POINTS', 'color': 1})

    # 绘制多边形中心十字标记（5mm × 5mm）
    center = get_polygon_center(polygon)
    tc = transform(center)
    half_cross = 2.5  # 半边长 2.5mm → 总长 5mm
    msp.add_line(
        start=(tc[0] - half_cross, tc[1]),
        end=(tc[0] + half_cross, tc[1]),
        dxfattribs={'layer': 'POINTS', 'color': 1}
    )
    msp.add_line(
        start=(tc[0], tc[1] - half_cross),
        end=(tc[0], tc[1] + half_cross),
        dxfattribs={'layer': 'POINTS', 'color': 1}
    )

    # 绘制标注
    for label in labels:
        tv = transform(label.vertex)
        tp = transform(label.position)
        msp.add_line(start=tv, end=tp, dxfattribs={'layer': 'CONNECTIONS'})
        check_radius = 1.0
        msp.add_circle(center=tp, radius=check_radius, dxfattribs={'layer': 'CHECK_CIRCLE', 'color': 6})
        text = msp.add_text(
            label.id,
            dxfattribs={
                'layer': 'LABELS',
                'style': 'DENG',
                'height': 2.0,
                'color': 3,
            }
        )
        text.set_placement(tp, align=ezdxf.enums.TextEntityAlignment.MIDDLE_CENTER)

    return doc, msp, scale, frame_offset_x, frame_offset_y


def create_triple_visualization_dxf(polygon1, labels1, polygon2, labels2, polygon3, labels3, output_path):
    """创建包含三个A4图框的DXF文件（横向排列）"""
    doc = ezdxf.new('R2000')
    doc.header['$DWGCODEPAGE'] = 'ANSI_936'
    msp = doc.modelspace()
    doc.layers.add('FRAME', color=5)
    doc.layers.add('POLYGON', color=7)
    doc.layers.add('LABELS', color=3)
    doc.layers.add('POINTS', color=1)
    doc.layers.add('CONNECTIONS', color=8)
    doc.layers.add('CHECK_CIRCLE', color=6)
    doc.styles.add('DENG', font='dxftxt.shx|@hztxt2.shx|@txt.shx')

    FRAME_SPACING = 13

    doc, msp, scale1, _, _ = create_visualization_dxf(
        polygon1, labels1, output_path, offset_x=0, offset_y=0, doc=doc, msp=msp
    )
    doc, msp, scale2, _, _ = create_visualization_dxf(
        polygon2, labels2, output_path, offset_x=297 + FRAME_SPACING, offset_y=0, doc=doc, msp=msp
    )
    doc, msp, scale3, _, _ = create_visualization_dxf(
        polygon3, labels3, output_path, offset_x=(297 + FRAME_SPACING) * 2, offset_y=0, doc=doc, msp=msp
    )
    doc.saveas(output_path)
    print(f"\n三图框可视化文件已保存: {output_path}")
    print(f"  图框1: test.dxf  (缩放={scale1:.4f})")
    print(f"  图框2: test1.dxf (缩放={scale2:.4f})")
    print(f"  图框3: test2.dxf (缩放={scale3:.4f})")


def main():
    """主函数"""
    iteration = increment_iteration()

    print("=" * 60)
    print(f"DXF 多边形标注可视化 - 迭代 #{iteration}")
    print("=" * 60)

    os.makedirs("out", exist_ok=True)

    sources = [
        ("test.dxf",  "多边形1"),
        ("test1.dxf", "多边形2"),
        ("test2.dxf", "多边形3"),
    ]

    polygons = []
    for path, name in sources:
        poly = read_polygon_from_dxf(path)
        if poly is None:
            print(f"错误: 未找到多边形 {path}")
            return
        poly = normalize_polygon_order(poly)
        print(f"\n读取{name} ({path}): {len(poly)}个顶点")
        print(f"  J1 = ({poly[0][0]:.3f}, {poly[0][1]:.3f})  [左上角，顺时针]")
        polygons.append(poly)

    polygon1, polygon2, polygon3 = polygons

    scale1 = calc_scale(polygon1)
    scale2 = calc_scale(polygon2)
    scale3 = calc_scale(polygon3)

    print(f"\n计算多边形1标注位置 (缩放={scale1:.4f})...")
    labels1 = calculate_label_positions(polygon1, offset_mm=4.5, scale=scale1)

    print(f"计算多边形2标注位置 (缩放={scale2:.4f})...")
    labels2 = calculate_label_positions(polygon2, offset_mm=4.5, scale=scale2)

    print(f"计算多边形3标注位置 (缩放={scale3:.4f})...")
    labels3 = calculate_label_positions(polygon3, offset_mm=4.5, scale=scale3)

    # 评估
    results = []
    eval_configs = [
        (polygon1, labels1, scale1, "多边形1 (test.dxf)"),
        (polygon2, labels2, scale2, "多边形2 (test1.dxf)"),
        (polygon3, labels3, scale3, "多边形3 (test2.dxf)"),
    ]
    for poly, labs, sc, title in eval_configs:
        print(f"\n{'=' * 60}")
        print(f"{title} 评估结果:")
        print('=' * 60)
        evaluator = LabelEvaluator(poly, labs, target_offset=4.5 / sc, scale=sc)
        result = evaluator.evaluate()
        print_report(result)
        results.append(result)

    result1, result2, result3 = results

    # 生成三图框DXF
    output_path = f"out/labels_iter{iteration}.dxf"
    create_triple_visualization_dxf(
        polygon1, labels1,
        polygon2, labels2,
        polygon3, labels3,
        output_path
    )

    # 保存评估报告
    report_path = f"out/report_iter{iteration}.txt"
    with open(report_path, 'w', encoding='utf-8') as f:
        f.write(f"迭代 #{iteration} 评估报告\n")
        f.write("=" * 50 + "\n\n")

        def write_result(f, title, result):
            f.write(f"【{title}】\n")
            f.write(f"综合评分: {result.total_score:.1f}/100\n\n")
            f.write(f"  顺序一致性: {result.order_score * 100:.1f}/55\n")
            f.write(f"  位置合理性: {result.position_score * 100:.1f}/30\n")
            f.write(f"  重叠避免:   {result.overlap_score * 100:.1f}/15\n")
            f.write(f"  可读性:     {result.readability_score * 100:.1f}/10\n\n")

        write_result(f, "多边形1 (test.dxf)", result1)
        write_result(f, "多边形2 (test1.dxf)", result2)
        write_result(f, "多边形3 (test2.dxf)", result3)

        avg = (result1.total_score + result2.total_score + result3.total_score) / 3
        f.write(f"三图框平均综合评分: {avg:.1f}/100\n")

    print(f"\n评估报告已保存: {report_path}")

    print("\n" + "=" * 60)
    print(f"完成! 迭代 #{iteration}")
    print(f"输出文件: {output_path}")
    print(f"评估报告: {report_path}")
    print("=" * 60)


if __name__ == "__main__":
    main()
