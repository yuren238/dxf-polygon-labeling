"""完整复现J18/J25的calc_score评分，找出为什么评分最低的候选点反而被选中"""
import sys, math
sys.path.insert(0, '.')
from visualize_labels import *

pts = normalize_polygon_order(read_polygon_from_dxf('test1.dxf'))
scale = calc_scale(pts)
labels = calculate_label_positions(pts, offset_mm=4.5, scale=scale)
n = len(pts)

def normalize_line_angle(angle):
    angle = angle % 360
    if angle >= 180: angle -= 180
    return angle

for idx in [17, 24]:
    # 复制 calc_score 内部逻辑
    polygon = pts
    i = idx
    
    # 计算几何中心
    centroid = (sum(p[0] for p in polygon)/n, sum(p[1] for p in polygon)/n)
    radial_angle = math.degrees(math.atan2(
        polygon[i][1] - centroid[1],
        polygon[i][0] - centroid[0]
    ))
    
    # 邻边方向（归一化）
    prev_idx = (i-1)%n; next_idx = (i+1)%n
    dx1 = polygon[i][0] - polygon[prev_idx][0]
    dy1 = polygon[i][1] - polygon[prev_idx][1]
    edge_angle1 = normalize_line_angle(math.degrees(math.atan2(dy1, dx1)))
    dx2 = polygon[next_idx][0] - polygon[i][0]
    dy2 = polygon[next_idx][1] - polygon[i][1]
    edge_angle2 = normalize_line_angle(math.degrees(math.atan2(dy2, dx2)))
    
    # 凹凸性
    in_dx = polygon[i][0] - polygon[prev_idx][0]
    in_dy = polygon[i][1] - polygon[prev_idx][1]
    out_dx = polygon[next_idx][0] - polygon[i][0]
    out_dy = polygon[next_idx][1] - polygon[i][1]
    concave = (in_dx * out_dy - in_dy * out_dx) > 0
    
    # 凹角：外侧角平分线
    if concave:
        prev_p = polygon[(i-1)%n]; curr_p = polygon[i]; next_p = polygon[(i+1)%n]
        dx1b = prev_p[0] - curr_p[0]; dy1b = prev_p[1] - curr_p[1]
        dx2b = next_p[0] - curr_p[0]; dy2b = next_p[1] - curr_p[1]
        l1 = math.sqrt(dx1b**2+dy1b**2); l2 = math.sqrt(dx2b**2+dy2b**2)
        bx = dx1b/l1 + dx2b/l2; by = dy1b/l1 + dy2b/l2
        bisector_dir = math.degrees(math.atan2(by, bx))
    
    # 局部坐标
    v0x = polygon[prev_idx][0] - polygon[i][0]
    v0y = polygon[prev_idx][1] - polygon[i][1]
    global_ref = math.degrees(math.atan2(v0y, v0x))
    
    kind = '凹角' if concave else '凸角'
    print(f'========== J{idx+1}（{kind}）==========')
    print(f'  edge_angle1={edge_angle1:.1f}°  edge_angle2={edge_angle2:.1f}°')
    print(f'  radial_angle={radial_angle:.1f}°')
    if concave:
        print(f'  bisector_dir={bisector_dir:.1f}°')
    print()
    
    def angle_diff(a1, a2):
        diff = abs(a1 - a2) % 360
        return min(diff, 360 - diff)
    
    def global_to_local(g):
        return (global_ref - g) % 360
    
    # 对16个候选点完整评分
    global_cands = [deg * 22.5 for deg in range(16)]
    
    scored = []
    for deg in global_cands:
        radial_diff = angle_diff(deg, radial_angle)
        radial_score = max(0, 100 - radial_diff)
        
        perp_angles = [
            (edge_angle1 + 90) % 360,
            (edge_angle1 - 90) % 360,
            (edge_angle2 + 90) % 360,
            (edge_angle2 - 90) % 360,
        ]
        min_perp_diff = min(angle_diff(deg, pa) for pa in perp_angles)
        perp_score = max(0, 100 - min_perp_diff)
        
        if concave:
            bisector_diff = angle_diff(deg, bisector_dir)
            bisector_score = max(0, 100 - bisector_diff)
            total = bisector_score * 0.50 + radial_score * 0.25 + perp_score * 0.25
        else:
            total = radial_score * 0.6 + perp_score * 0.4
        
        local = global_to_local(deg)
        scored.append((deg, local, total, radial_score, perp_score, 
                       bisector_score if concave else 0, 
                       angle_diff(deg, bisector_dir) if concave else 0))
    
    scored.sort(key=lambda x: -x[2])
    
    # 打印前8名
    print(f'  候选点评分排名 (TOP 8):')
    print(f'  {"全局":>7s} {"局部":>7s} {"总分":>7s} {"径向":>6s} {"垂直":>6s} {"角平分":>6s} {"距角分":>6s}')
    for deg, loc, tot, rs, ps, bs, bd in scored[:8]:
        print(f'  {deg:7.1f} {loc:7.1f} {tot:7.1f} {rs:6.1f} {ps:6.1f} {bs:6.1f} {bd:6.1f}')
    
    # 实际选择
    lab = labels[idx]
    dx = lab.position[0] - polygon[i][0]
    dy = lab.position[1] - polygon[i][1]
    actual_global = math.degrees(math.atan2(dy, dx))
    actual_local = global_to_local(actual_global)
    
    print()
    print(f'  实际选择: 全局{actual_global:.1f}° 局部{actual_local:.1f}°')
    
    # 在评分排名中找实际选择的位置
    for rank, (deg, loc, tot, rs, ps, bs, bd) in enumerate(scored):
        if abs(loc - actual_local) < 0.5:
            print(f'  实际选择在评分排名: #{rank+1}  评分={tot:.1f}')
            break
    
    # 合法候选点（在collect阶段过滤后的）
    legal = []
    for deg, loc, tot, rs, ps, bs, bd in scored:
        if 0 <= loc <= 90 + 0.01:
            legal.append((deg, loc, tot, rs, ps, bs, bd))
    
    if legal:
        legal.sort(key=lambda x: -x[2])
        best = legal[0]
        print(f'  合法候选点中评分最高: 局部{best[1]:.1f}° 评分={best[2]:.1f}')
        if abs(actual_local - best[1]) > 0.5:
            print(f'  ⚠ 实际选择了局部{actual_local:.1f}°(评分{scored[0][2] if scored else "?"})而非最高分{best[1]:.1f}°({best[2]:.1f})')
    print()
