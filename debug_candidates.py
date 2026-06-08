"""
调试候选位置 - 只显示合格的候选点，格式为 J3-1, J3-2
放到A4图框中，使用正式的坐标转换
"""
import math
import ezdxf
from visualize_labels import (
    read_polygon_from_dxf,
    get_polygon_center,
    is_point_outside_polygon,
)


def point_to_segment_distance(px, py, x1, y1, x2, y2):
    """计算点到线段的最短距离"""
    dx = x2 - x1
    dy = y2 - y1
    if dx == 0 and dy == 0:
        return math.sqrt((px - x1)**2 + (py - y1)**2)
    t = max(0, min(1, ((px - x1) * dx + (py - y1) * dy) / (dx * dx + dy * dy)))
    proj_x = x1 + t * dx
    proj_y = y1 + t * dy
    return math.sqrt((px - proj_x)**2 + (py - proj_y)**2)


def is_on_edge(x, y, polygon, radius=1.0):
    """判断点是否压线（圆与边相交）"""
    n = len(polygon)
    for i in range(n):
        x1, y1 = polygon[i]
        x2, y2 = polygon[(i + 1) % n]
        dist = point_to_segment_distance(x, y, x1, y1, x2, y2)
        if dist <= radius:
            return True
    return False


def transform(point, poly_min, scale, offset):
    """坐标变换：多边形坐标 -> A4图框坐标"""
    x = (point[0] - poly_min[0]) * scale + offset[0]
    y = (point[1] - poly_min[1]) * scale + offset[1]
    return (x, y)


def debug_candidates():
    """调试J3和J4的候选位置，放到A4图框中"""
    dxf_path = "test1.dxf"
    polygon = read_polygon_from_dxf(dxf_path)
    if not polygon:
        return

    center = get_polygon_center(polygon)
    print(f"多边形质心: ({center[0]:.2f}, {center[1]:.2f})")

    # 计算scale
    poly_x = [p[0] for p in polygon]
    poly_y = [p[1] for p in polygon]
    poly_w = max(poly_x) - min(poly_x)
    poly_h = max(poly_y) - min(poly_y)
    scale = min(297 * 0.8 / poly_w, 210 * 0.8 / poly_h)

    # 调试顶点
    debug_vertices = [1, 3]  # J2, J4 (test1.dxf)
    TEXT_HEIGHT = 2.0 / scale
    CANDIDATE_DISTANCE = 4.5 / scale

    # 16个方向
    angles_16 = [0, 22.5, -22.5, 45, -45, 67.5, -67.5, 90, -90, 112.5, -112.5, 135, -135, 157.5, -157.5, 180]

    # 计算图框参数
    frame_w = 297
    frame_h = 210
    offset_x = (frame_w - poly_w * scale) / 2
    offset_y = (frame_h - poly_h * scale) / 2
    poly_min = (min(poly_x), min(poly_y))
    transform_offset = (offset_x, offset_y)

    # 创建DXF文档
    doc = ezdxf.new('R2000')
    doc.header['$DWGCODEPAGE'] = 'ANSI_936'
    msp = doc.modelspace()

    # 创建图层
    doc.layers.add('FRAME', color=7)
    doc.layers.add('POLYGON', color=5)
    doc.layers.add('POINTS', color=3)
    doc.layers.add('LABELS', color=2)
    doc.layers.add('CONNECTIONS', color=8)

    # 绘制A4图框 (297mm x 210mm)
    msp.add_lwpolyline(
        [(0, 0), (frame_w, 0), (frame_w, frame_h), (0, frame_h), (0, 0)],
        close=True,
        dxfattribs={'layer': 'FRAME', 'lineweight': 50}
    )

    # 记录所有合格候选点
    all_valid_candidates = []  # [(vertex_idx, label_id, position)]

    for vertex_idx in debug_vertices:
        x, y = polygon[vertex_idx]
        print(f"\nJ{vertex_idx+1} 顶点: ({x:.2f}, {y:.2f})")

        valid_candidates = []

        for angle_deg in angles_16:
            angle_rad = math.radians(angle_deg)
            direction = (math.cos(angle_rad), math.sin(angle_rad))

            # 计算候选位置
            cx = x + direction[0] * CANDIDATE_DISTANCE
            cy = y + direction[1] * CANDIDATE_DISTANCE

            # 1. 检查是否在外侧
            if not is_point_outside_polygon((cx, cy), polygon):
                continue

            # 2. 检查是否压线
            if is_on_edge(cx, cy, polygon, TEXT_HEIGHT / 2):
                continue

            # 合格
            valid_candidates.append((angle_deg, cx, cy))
            label_id = f"J{vertex_idx+1}-{len(valid_candidates)}"
            all_valid_candidates.append((vertex_idx, label_id, (cx, cy)))
            print(f"  {label_id} ({angle_deg}°): ({cx:.2f}, {cy:.2f})")

        if not valid_candidates:
            print(f"  无合格候选点")

    # 转换并绘制多边形
    transformed = [transform(p, poly_min, scale, transform_offset) for p in polygon]
    transformed.append(transformed[0])  # 闭合
    msp.add_lwpolyline(transformed, dxfattribs={'layer': 'POLYGON'})

    # 绘制界址点（实心圆 + 外环）
    for i, p in enumerate(polygon):
        px, py = transform(p, poly_min, scale, transform_offset)
        # 实心圆（半径1mm）
        msp.add_circle(center=(px, py), radius=1.0, dxfattribs={'layer': 'POINTS'})
        # 外环（半径1.5mm）
        msp.add_circle(center=(px, py), radius=1.5, dxfattribs={'layer': 'POINTS'})

    # 绘制合格候选点和标注
    colors = {2: 1, 3: 3}  # J3红，J4绿

    for vertex_idx, label_id, pos in all_valid_candidates:
        tx, ty = transform(pos, poly_min, scale, transform_offset)
        vx, vy = transform(polygon[vertex_idx], poly_min, scale, transform_offset)
        color = colors.get(vertex_idx, 7)

        # 候选点（小圆）
        msp.add_circle(center=(tx, ty), radius=0.8, dxfattribs={'layer': 'POINTS', 'color': color})

        # 引线
        msp.add_line((vx, vy), (tx, ty), dxfattribs={'layer': 'CONNECTIONS', 'color': color})

        # 标注（J3-1, J3-2 格式）
        text = msp.add_text(
            label_id,
            dxfattribs={'layer': 'LABELS', 'height': 2.0, 'color': color}
        )
        text.set_placement((tx, ty), align=ezdxf.enums.TextEntityAlignment.MIDDLE_CENTER)

    # 保存
    output_path = "out/debug_candidates.dxf"
    doc.saveas(output_path)
    print(f"\n已保存: {output_path}")
    print(f"共 {len(all_valid_candidates)} 个合格候选点")


if __name__ == "__main__":
    debug_candidates()
