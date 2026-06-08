"""
评估器测试脚本

测试不同标注场景的评分效果
"""

import sys
import os

# 添加当前目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from label_evaluator import Label, LabelEvaluator, print_report


def test_case_1_simple_polygon():
    """测试用例1：简单五边形，顺序正确"""
    print("\n" + "=" * 60)
    print("测试用例1：简单五边形 - 顺序正确")
    print("=" * 60)

    polygon = [
        (0, 0),
        (10, 0),
        (12, 8),
        (5, 12),
        (-2, 8)
    ]

    # 标注位置在外侧，顺序正确
    labels = [
        Label("j1", (-1, -1), (0, 0)),
        Label("j2", (11, -1), (10, 0)),
        Label("j3", (13, 9), (12, 8)),
        Label("j4", (5, 13), (5, 12)),
        Label("j5", (-3, 9), (-2, 8)),
    ]

    evaluator = LabelEvaluator(polygon, labels)
    result = evaluator.evaluate()
    print_report(result)
    return result


def test_case_2_reversed_order():
    """测试用例2：顺序颠倒"""
    print("\n" + "=" * 60)
    print("测试用例2：顺序颠倒")
    print("=" * 60)

    polygon = [
        (0, 0),
        (10, 0),
        (12, 8),
        (5, 12),
        (-2, 8)
    ]

    # 故意颠倒顺序
    labels = [
        Label("j1", (-1, -1), (0, 0)),
        Label("j2", (5, 13), (5, 12)),    # 跳到j4的位置
        Label("j3", (11, -1), (10, 0)),   # 跳到j2的位置
        Label("j4", (13, 9), (12, 8)),
        Label("j5", (-3, 9), (-2, 8)),
    ]

    evaluator = LabelEvaluator(polygon, labels)
    result = evaluator.evaluate()
    print_report(result)
    return result


def test_case_3_overlap():
    """测试用例3：标注重叠"""
    print("\n" + "=" * 60)
    print("测试用例3：标注重叠")
    print("=" * 60)

    polygon = [
        (0, 0),
        (10, 0),
        (12, 8),
        (5, 12),
        (-2, 8)
    ]

    # 标注位置重叠
    labels = [
        Label("j1", (-1, -1), (0, 0)),
        Label("j2", (11, -1), (10, 0)),
        Label("j3", (11.5, -0.5), (12, 8)),  # 与j2重叠
        Label("j4", (5, 13), (5, 12)),
        Label("j5", (-3, 9), (-2, 8)),
    ]

    evaluator = LabelEvaluator(polygon, labels)
    result = evaluator.evaluate()
    print_report(result)
    return result


def test_case_4_inside_polygon():
    """测试用例4：标注在多边形内部"""
    print("\n" + "=" * 60)
    print("测试用例4：标注在多边形内部")
    print("=" * 60)

    polygon = [
        (0, 0),
        (10, 0),
        (12, 8),
        (5, 12),
        (-2, 8)
    ]

    # 标注在内部
    labels = [
        Label("j1", (1, 1), (0, 0)),
        Label("j2", (9, 1), (10, 0)),
        Label("j3", (11, 7), (12, 8)),
        Label("j4", (5, 11), (5, 12)),
        Label("j5", (-1, 7), (-2, 8)),
    ]

    evaluator = LabelEvaluator(polygon, labels)
    result = evaluator.evaluate()
    print_report(result)
    return result


def test_case_5_triangle():
    """测试用例5：三角形"""
    print("\n" + "=" * 60)
    print("测试用例5：三角形")
    print("=" * 60)

    polygon = [
        (0, 0),
        (10, 0),
        (5, 8)
    ]

    labels = [
        Label("j1", (-1, -1), (0, 0)),
        Label("j2", (11, -1), (10, 0)),
        Label("j3", (5, 9), (5, 8)),
    ]

    evaluator = LabelEvaluator(polygon, labels)
    result = evaluator.evaluate()
    print_report(result)
    return result


def test_case_6_compare_algorithms():
    """测试用例6：对比不同算法效果"""
    print("\n" + "=" * 60)
    print("测试用例6：算法对比")
    print("=" * 60)

    polygon = [
        (0, 0),
        (10, 0),
        (12, 8),
        (5, 12),
        (-2, 8)
    ]

    # 算法A：角平分线外偏
    labels_a = [
        Label("j1", (-1, -1), (0, 0)),
        Label("j2", (11, -1), (10, 0)),
        Label("j3", (13, 9), (12, 8)),
        Label("j4", (5, 13), (5, 12)),
        Label("j5", (-3, 9), (-2, 8)),
    ]

    # 算法B：均匀分布
    labels_b = [
        Label("j1", (-1, -1), (0, 0)),
        Label("j2", (12, 0), (10, 0)),
        Label("j3", (14, 8), (12, 8)),
        Label("j4", (5, 14), (5, 12)),
        Label("j5", (-4, 8), (-2, 8)),
    ]

    print("\n算法A：角平分线外偏")
    evaluator_a = LabelEvaluator(polygon, labels_a)
    result_a = evaluator_a.evaluate()
    print_report(result_a)

    print("\n算法B：均匀分布")
    evaluator_b = LabelEvaluator(polygon, labels_b)
    result_b = evaluator_b.evaluate()
    print_report(result_b)

    print("\n对比结果：")
    print(f"算法A综合得分: {result_a.total_score:.1f}")
    print(f"算法B综合得分: {result_b.total_score:.1f}")

    if result_a.total_score > result_b.total_score:
        print("算法A更优")
    elif result_b.total_score > result_a.total_score:
        print("算法B更优")
    else:
        print("两者相当")


def main():
    """运行所有测试"""
    print("\n" + "=" * 60)
    print("标注效果评估器 - 测试套件")
    print("=" * 60)

    # 运行测试用例
    test_case_1_simple_polygon()
    test_case_2_reversed_order()
    test_case_3_overlap()
    test_case_4_inside_polygon()
    test_case_5_triangle()
    test_case_6_compare_algorithms()

    print("\n" + "=" * 60)
    print("所有测试完成")
    print("=" * 60)


if __name__ == "__main__":
    main()
