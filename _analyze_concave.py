import sys, math
sys.path.insert(0, '.')
from visualize_labels import *

pts = normalize_polygon_order(read_polygon_from_dxf('test1.dxf'))
scale = calc_scale(pts)
labels = calculate_label_positions(pts, offset_mm=4.5, scale=scale)
n = len(pts)

global_candidates = [i * 22.5 for i in range(16)]

for idx in [17, 24]:  # J18=17, J25=24
    Jprev = pts[(idx-1) % n]
    Jcurr = pts[idx]
    Jnext = pts[(idx+1) % n]

    in_dx = Jcurr[0] - Jprev[0]; in_dy = Jcurr[1] - Jprev[1]
    out_dx = Jnext[0] - Jcurr[0]; out_dy = Jnext[1] - Jcurr[1]
    turn_cross = in_dx * out_dy - in_dy * out_dx
    kind = '凹角' if turn_cross > 0 else '凸角'

    v0x = Jprev[0] - Jcurr[0]; v0y = Jprev[1] - Jcurr[1]
    global_ref = math.degrees(math.atan2(v0y, v0x))

    v1x = Jnext[0] - Jcurr[0]; v1y = Jnext[1] - Jcurr[1]
    dot = v0x*v1x + v0y*v1y; cross = v0x*v1y - v0y*v1x
    local_out = -math.degrees(math.atan2(cross, dot))

    mag0 = math.sqrt(v0x**2+v0y**2); mag1 = math.sqrt(v1x**2+v1y**2)
    interior = math.degrees(math.acos(max(-1,min(1, dot/(mag0*mag1)))))

    def global_to_local(g):
        return (global_ref - g) % 360

    def d(a,b):
        return abs((a-b+180)%360-180)

    bisector_local = local_out / 2
    bisector_global = (global_ref - bisector_local) % 360

    cands = [(gc, global_to_local(gc)) for gc in global_candidates]
    legal = [(gc, cl) for gc, cl in cands if -0.01 <= cl <= local_out + 0.01]

    poly_centroid = (sum(p[0] for p in pts)/n, sum(p[1] for p in pts)/n)
    radial_angle = math.degrees(math.atan2(
        Jcurr[1] - poly_centroid[1],
        Jcurr[0] - poly_centroid[0]
    ))

    def score(gc, cl):
        bd = d(cl, bisector_local)
        bs = max(0, 100 - bd)
        rd = d((global_ref - gc) % 360, 0)
        rs = max(0, 100 - rd)
        return bs * 0.50 + rs * 0.25

    legal_scored = [(gc, cl, score(gc, cl)) for gc, cl in legal]
    legal_scored.sort(key=lambda x: -x[2])

    lab = labels[idx]
    dx = lab.position[0] - Jcurr[0]; dy = lab.position[1] - Jcurr[1]
    global_label = math.degrees(math.atan2(dy, dx))
    local_label = global_to_local(global_label)

    print(f'========== J{idx+1}（{kind}）==========')
    print(f'  0°=J{idx+1}->J{idx}(全局{global_ref:.1f}°)  出边=局部{local_out:.1f}°')
    print(f'  内角={interior:.1f}°  外侧扇形=局部0°~{local_out:.1f}°')
    print(f'  角平分线=局部{bisector_local:.1f}°(全局{bisector_global:.1f}°)')
    print(f'  径向方向=全局{radial_angle:.1f}°  径向局部={(global_ref - radial_angle) % 360:.1f}°')
    print()
    print(f'  合法候选点 (按评分降序):')
    best_cl = None; best_gc = None
    for gc, cl, sc in legal_scored:
        bd = d(cl, bisector_local)
        m = ''
        if best_cl is None:
            best_cl = cl; best_gc = gc
            m = ' <-- 最高分'
        print(f'    局部{cl:6.1f}°(全局{gc:6.1f}°)  距角平分线{bd:5.1f}°  评分={sc:.1f}{m}')
    print()
    print(f'  实际选择: 局部{local_label:.1f}°(全局{global_label:.1f}°)')
    print(f'  实际距角平分线={d(local_label, bisector_local):.1f}°')
    print(f'  最优距角平分线={d(best_cl, bisector_local):.1f}°')
    if abs(local_label - best_cl) < 0.1:
        print(f'  => 已选最高分 ✓')
    else:
        print(f'  => 未选最高分！差了{abs(local_label-best_cl):.1f}°')
    print()
