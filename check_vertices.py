"""精确查询指定顶点的角度属性"""
import sys, os
import math
sys.path.insert(0, '.')
from visualize_labels import (
    read_polygon_from_dxf, normalize_polygon_order,
    is_concave_vertex, concave_outer_bisector_global,
)

def check_vertex(label, dxf_path, indices):
    polygon = read_polygon_from_dxf(dxf_path)
    polygon = normalize_polygon_order(polygon)
    n = len(polygon)
    print(f"\n{'='*60}")
    print(f"{label}")
    print(f"  顶点数: {n}")
    print(f"{'='*60}")
    
    for idx in indices:
        i = idx - 1  # 1-based → 0-based
        if i < 0 or i >= n:
            print(f"  J{idx}: ❌ 索引越界 (共{n}个顶点)")
            continue
        
        vertex = polygon[i]
        concave = is_concave_vertex(i, polygon)
        bisector = concave_outer_bisector_global(i, polygon) if concave else None
        
        # 计算内角
        prev = polygon[(i-1)%n]
        curr = polygon[i]
        next_p = polygon[(i+1)%n]
        v1 = (prev[0]-curr[0], prev[1]-curr[1])
        v2 = (next_p[0]-curr[0], next_p[1]-curr[1])
        dot = v1[0]*v2[0] + v1[1]*v2[1]
        mag1 = math.hypot(v1[0], v1[1])
        mag2 = math.hypot(v2[0], v2[1])
        cos_a = dot/(mag1*mag2) if mag1*mag2 > 0 else 0
        cos_a = max(-1, min(1, cos_a))
        angle_between = math.degrees(math.acos(cos_a))
        interior = (360 - angle_between) if concave else angle_between
        
        # 外角（候选扇形开角）
        exterior = 360 - interior
        
        kind = "凹角" if concave else "凸角"
        extra = ""
        if concave and abs(interior - 270.0) < 1.0:
            extra = " ← 90°凹角（直角凹角）"
        elif concave:
            extra = f" ← 非270°凹角（外角={exterior:.1f}°）"
        
        print(f"\n  J{idx} [{kind}]{extra}")
        print(f"    内角 = {interior:.2f}°, 外角 = {exterior:.2f}°")
        print(f"    坐标: ({vertex[0]:.3f}, {vertex[1]:.3f})")
        if concave:
            print(f"    角平分线方向: {bisector:.2f}°")
            # 90°扇形内的候选
            in_sector = []
            for deg in [d*22.5 for d in range(16)]:
                diff = min(abs(deg-bisector)%360, 360-abs(deg-bisector)%360)
                if diff <= 45.0:
                    in_sector.append(deg)
            print(f"    90°扇形内候选: {in_sector}")
            best = min(in_sector, key=lambda d: min(abs(d-bisector)%360, 360-abs(d-bisector)%360)) if in_sector else None
            if best:
                err = min(abs(best-bisector)%360, 360-abs(best-bisector)%360)
                print(f"    ⭐ 最近候选: {best:.1f}° (误差={err:.2f}°)")

check_vertex("test1.dxf", os.path.join(os.path.dirname(__file__), "test1.dxf"), [5, 6, 10, 11])
check_vertex("test2.dxf", os.path.join(os.path.dirname(__file__), "test2.dxf"), [5, 6])
