"""分析所有测试文件中的凹角，验证算法有效性"""
import math
import os
import sys
sys.path.insert(0, '.')
from visualize_labels import (
    read_polygon_from_dxf, normalize_polygon_order,
    is_concave_vertex, concave_outer_bisector_global,
)

def calc_interior_angle(i, polygon):
    """计算顶点i处的内角（度数）"""
    n = len(polygon)
    prev = polygon[(i - 1) % n]
    curr = polygon[i]
    next_p = polygon[(i + 1) % n]
    
    v1 = (prev[0] - curr[0], prev[1] - curr[1])
    v2 = (next_p[0] - curr[0], next_p[1] - curr[1])
    
    angle1 = math.atan2(v1[1], v1[0])
    angle2 = math.atan2(v2[1], v2[0])
    
    # 从v1到v2的逆时针转角
    diff = (angle2 - angle1) % (2 * math.pi)
    
    # 顺时针多边形中，diff < pi 表示左转（凹角）
    # 内角 = 360 - 转角（转折量）
    # 更直接：计算两个边向量的夹角
    dot = v1[0]*v2[0] + v1[1]*v2[1]
    cross_2d = v1[0]*v2[1] - v1[1]*v2[0]
    # 内角 = 两条边之间的最小夹角
    mag1 = math.hypot(v1[0], v1[1])
    mag2 = math.hypot(v2[0], v2[1])
    cos_a = dot / (mag1 * mag2) if mag1 * mag2 > 0 else 0
    cos_a = max(-1, min(1, cos_a))
    angle_between = math.degrees(math.acos(cos_a))
    
    # 对于凹角，内角 = 360 - 两条边之间的夹角（因为凹角的内角可能大于180）
    if is_concave_vertex(i, polygon):
        return 360 - angle_between
    else:
        return angle_between

def analyze_file(label, dxf_path):
    print(f"\n{'='*70}")
    print(f"📁 {label}: {dxf_path}")
    print(f"{'='*70}")
    
    polygon = read_polygon_from_dxf(dxf_path)
    polygon = normalize_polygon_order(polygon)
    n = len(polygon)
    
    print(f"  顶点数: {n}")
    
    concave_count = 0
    for i in range(n):
        if is_concave_vertex(i, polygon):
            concave_count += 1
            int_angle = calc_interior_angle(i, polygon)
            bisector = concave_outer_bisector_global(i, polygon)
            
            # 检查90°扇区内有多少22.5°方向
            in_sector = []
            for deg in [d * 22.5 for d in range(16)]:
                diff = min(abs(deg - bisector) % 360, 360 - abs(deg - bisector) % 360)
                if diff <= 45.0:
                    in_sector.append(deg)
            
            # 找出90°扇形中距角平分线最近的方向
            best_dir = min(in_sector, key=lambda d: min(abs(d - bisector) % 360, 360 - abs(d - bisector) % 360)) if in_sector else None
            best_err = min(abs(best_dir - bisector) % 360, 360 - abs(best_dir - bisector) % 360) if best_dir else None
            
            vertex = polygon[i]
            print(f"\n  J{i+1}: 内角={int_angle:.1f}°, 角平分线={bisector:.1f}°")
            print(f"    90°扇形内候选: {in_sector}")
            if best_dir:
                print(f"    最近方向: {best_dir:.1f}° (误差={best_err:.1f}°)")
            print(f"    坐标: ({vertex[0]:.3f}, {vertex[1]:.3f})")
    
    if concave_count == 0:
        print("  ✅ 无凹角")
    else:
        print(f"\n  📊 共 {concave_count} 个凹角")

    return concave_count

if __name__ == '__main__':
    base = os.path.dirname(os.path.abspath(__file__))
    total = 0
    total += analyze_file("test.dxf", os.path.join(base, "test.dxf"))
    total += analyze_file("test1.dxf", os.path.join(base, "test1.dxf"))
    total += analyze_file("test2.dxf", os.path.join(base, "test2.dxf"))
    print(f"\n{'='*70}")
    print(f"📊 总计 {total} 个凹角")
