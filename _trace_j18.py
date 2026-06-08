import sys, math
sys.path.insert(0, '.')
from visualize_labels import *

pts = normalize_polygon_order(read_polygon_from_dxf('test1.dxf'))
scale = calc_scale(pts)
offset = 4.5 / scale
n = len(pts)
safe_dist = 3.0 / scale

# 候选点生成（简化）
def normalize_line_angle(angle):
    angle = angle % 360
    if angle >= 180: angle -= 180
    return angle

def is_point_outside_polygon(point, polygon):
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
    px, py = point
    n = len(polygon)
    for i in range(n):
        x1, y1 = polygon[i]
        x2, y2 = polygon[(i+1) % n]
        dx = x2 - x1; dy = y2 - y1
        d = math.sqrt(dx**2 + dy**2)
        if d < 1e-9: continue
        t = max(0, min(1, ((px-x1)*dx + (py-y1)*dy) / (d*d)))
        cx = x1 + t*dx; cy = y1 + t*dy
        if math.sqrt((px-cx)**2 + (py-cy)**2) < edge_radius:
            return True
    return False

def get_polygon_center(polygon):
    xs = [p[0] for p in polygon]; ys = [p[1] for p in polygon]
    return (sum(xs)/len(xs), sum(ys)/len(ys))

def angle_diff(a1, a2):
    diff = abs(a1 - a2) % 360
    return min(diff, 360 - diff)

# J18 凹角信息
idx = 17
vertex = pts[idx]
Jprev = pts[(idx-1)%n]; Jnext = pts[(idx+1)%n]
v0x = Jprev[0] - vertex[0]; v0y = Jprev[1] - vertex[1]
v1x = Jnext[0] - vertex[0]; v1y = Jnext[1] - vertex[1]
global_ref = math.degrees(math.atan2(v0y, v0x))
len1 = math.sqrt(v0x**2+v0y**2); len2 = math.sqrt(v1x**2+v1y**2)
bx = v0x/len1 + v1x/len2; by = v0y/len1 + v1y/len2
bisector_dir = math.degrees(math.atan2(by, bx))

center = get_polygon_center(pts)
radial_dx = vertex[0] - center[0]; radial_dy = vertex[1] - center[1]
radial_angle = math.degrees(math.atan2(radial_dy, radial_dx))

edge_angle1, edge_angle2 = (0, 0)

# J18 候选点
cands_j18 = []
for deg in [d * 22.5 for d in range(16)]:
    rad = math.radians(deg)
    cx = vertex[0] + offset * math.cos(rad)
    cy = vertex[1] + offset * math.sin(rad)
    if is_point_outside_polygon((cx, cy), pts) and not is_on_edge(cx, cy, pts, offset*0.3):
        bisector_diff = angle_diff(deg, bisector_dir)
        bisector_score = max(0, 100 - bisector_diff)
        radial_diff = angle_diff(deg, radial_angle)
        radial_score = max(0, 100 - radial_diff)
        score = bisector_score * 0.50 + radial_score * 0.25 + 25 * 0.25
        cands_j18.append((deg, cx, cy, score))

cands_j18.sort(key=lambda x: -x[3])

print(f'J18 候选点: safe_dist={safe_dist:.4f}')
print(f'  角平分线方向(全局)={bisector_dir:.1f}°')
print(f'  径向方向(全局)={radial_angle:.1f}°')
print()
for deg, cx, cy, sc in cands_j18:
    local_deg = (global_ref - deg) % 360
    print(f'  全局{deg:.1f}° 局部{local_deg:.1f}°  ({cx:.2f},{cy:.2f})  评分={sc:.1f}')

# 实际跑一遍完整放置过程，看 J18 到底选了谁
labels_so_far = []
for i in range(n):
    vertex_i = pts[i]
    cands_i = []
    for dg in [d * 22.5 for d in range(16)]:
        rad = math.radians(dg)
        cx = vertex_i[0] + offset * math.cos(rad)
        cy = vertex_i[1] + offset * math.sin(rad)
        if is_point_outside_polygon((cx, cy), pts) and not is_on_edge(cx, cy, pts, offset*0.3):
            # 简化评分：凹角用角平分线，凸角用径向
            c = (pts[(i-1)%n][0] - vertex_i[0])*(pts[(i+1)%n][0] - vertex_i[0]) + \
                (pts[(i-1)%n][1] - vertex_i[1])*(pts[(i+1)%n][1] - vertex_i[1])
            # 用叉积判断
            in_dx = vertex_i[0] - pts[(i-1)%n][0]; in_dy = vertex_i[1] - pts[(i-1)%n][1]
            out_dx = pts[(i+1)%n][0] - vertex_i[0]; out_dy = pts[(i+1)%n][1] - vertex_i[1]
            is_concave = (in_dx*out_dy - in_dy*out_dx) > 0
            
            if is_concave:
                Jp = pts[(i-1)%n]; Jn = pts[(i+1)%n]
                v0x_i = Jp[0] - vertex_i[0]; v0y_i = Jp[1] - vertex_i[1]
                v1x_i = Jn[0] - vertex_i[0]; v1y_i = Jn[1] - vertex_i[1]
                l1 = math.sqrt(v0x_i**2+v0y_i**2); l2 = math.sqrt(v1x_i**2+v1y_i**2)
                bx_i = v0x_i/l1 + v1x_i/l2; by_i = v0y_i/l1 + v1y_i/l2
                bd = math.degrees(math.atan2(by_i, bx_i))
                bisect_diff = angle_diff(dg, bd)
                bisect_sc = max(0, 100 - bisect_diff)
                rad_i = math.degrees(math.atan2(vertex_i[1]-center[1], vertex_i[0]-center[0]))
                rad_diff = angle_diff(dg, rad_i)
                rad_sc = max(0, 100 - rad_diff)
                sc = bisect_sc * 0.50 + rad_sc * 0.25 + 25 * 0.25
            else:
                rad_i = math.degrees(math.atan2(vertex_i[1]-center[1], vertex_i[0]-center[0]))
                rad_diff = angle_diff(dg, rad_i)
                rad_sc = max(0, 100 - rad_diff)
                sc = rad_sc * 0.6 + 25 * 0.4
            
            cands_i.append((dg, cx, cy, sc))
    
    cands_i.sort(key=lambda x: -x[3])
    
    placed = False
    for dg, cx, cy, sc in cands_i:
        collision = False
        for lab in labels_so_far:
            dist = math.sqrt((cx - lab[0])**2 + (cy - lab[1])**2)
            if dist < safe_dist:
                collision = True
                break
        if not collision:
            labels_so_far.append((cx, cy, dg))
            placed = True
            if i == idx:
                local_sel = (global_ref - dg) % 360
                print(f'\n>>> J18 放置结果: 全局{dg:.1f}° 局部{local_sel:.1f}° ({cx:.2f},{cy:.2f}) 评分={sc:.1f}')
                print(f'  是否最优候选? {dg == cands_j18[0][0]}')
                if dg != cands_j18[0][0]:
                    print(f'  最优候选({cands_j18[0][0]}°)因碰撞被跳过!')
                    # 检查最优候选和谁的标签碰撞了
                    best_dg, best_cx, best_cy, _ = cands_j18[0]
                    for lab in labels_so_far[:-1]:  # 排除刚加的J18
                        d = math.sqrt((best_cx-lab[0])**2 + (best_cy-lab[1])**2)
                        if d < safe_dist:
                            print(f'  碰撞对象: ({lab[0]:.2f},{lab[1]:.2f}) 距离={d:.3f} < {safe_dist:.3f}')
            break
    
    if not placed:
        labels_so_far.append((0, 0, 0))
        if i == idx:
            print(f'\n>>> J18 所有候选碰撞，fallback!')
