from typing import List, Tuple, Dict, Any
import math


def binarize_image(pixels: List[List[int]], threshold: int = 128) -> List[List[int]]:
    """将灰度图二值化，0为背景，1为前景"""
    height = len(pixels)
    width = len(pixels[0]) if height > 0 else 0
    binary = []
    
    for y in range(height):
        row = []
        for x in range(width):
            row.append(1 if pixels[y][x] < threshold else 0)
        binary.append(row)
    
    return binary


def count_connected_components(binary: List[List[int]], connectivity: int = 4) -> Tuple[int, List[List[int]]]:
    """
    统计二值图像的连通区域数量
    connectivity: 4 或 8 连通
    返回: (连通区域数量, 标记矩阵)
    """
    height = len(binary)
    width = len(binary[0]) if height > 0 else 0
    
    labels = [[0 for _ in range(width)] for _ in range(height)]
    current_label = 1
    
    if connectivity == 4:
        neighbors = [(-1, 0), (0, -1)]
    else:
        neighbors = [(-1, -1), (-1, 0), (-1, 1), (0, -1)]
    
    parent = {}
    
    def find(x: int) -> int:
        if parent.get(x, x) != x:
            parent[x] = find(parent[x])
        return parent.get(x, x)
    
    def union(x: int, y: int):
        parent[find(x)] = find(y)
    
    for y in range(height):
        for x in range(width):
            if binary[y][x] == 1:
                neighbor_labels = []
                for dy, dx in neighbors:
                    ny, nx = y + dy, x + dx
                    if 0 <= ny < height and 0 <= nx < width and labels[ny][nx] > 0:
                        neighbor_labels.append(labels[ny][nx])
                
                if not neighbor_labels:
                    labels[y][x] = current_label
                    current_label += 1
                else:
                    min_label = min(neighbor_labels)
                    labels[y][x] = min_label
                    for label in neighbor_labels:
                        if label != min_label:
                            union(label, min_label)
    
    new_labels = {}
    next_label = 1
    for y in range(height):
        for x in range(width):
            if labels[y][x] > 0:
                root = find(labels[y][x])
                if root not in new_labels:
                    new_labels[root] = next_label
                    next_label += 1
                labels[y][x] = new_labels[root]
    
    num_components = len(new_labels)
    return num_components, labels


def calculate_pixel_stats(binary: List[List[int]]) -> Dict[str, float]:
    """计算像素统计特征"""
    height = len(binary)
    width = len(binary[0]) if height > 0 else 0
    
    total_pixels = height * width
    foreground_pixels = sum(sum(row) for row in binary)
    
    density = foreground_pixels / total_pixels if total_pixels > 0 else 0
    
    center_x = 0
    center_y = 0
    for y in range(height):
        for x in range(width):
            if binary[y][x] == 1:
                center_x += x
                center_y += y
    
    if foreground_pixels > 0:
        center_x /= foreground_pixels
        center_y /= foreground_pixels
    
    normalized_center_x = center_x / width if width > 0 else 0.5
    normalized_center_y = center_y / height if height > 0 else 0.5
    
    return {
        'density': density,
        'center_x': normalized_center_x,
        'center_y': normalized_center_y,
        'foreground_pixels': foreground_pixels
    }


def get_bounding_box(binary: List[List[int]]) -> Tuple[int, int, int, int]:
    """获取前景像素的包围框 (min_x, min_y, max_x, max_y)"""
    height = len(binary)
    width = len(binary[0]) if height > 0 else 0
    
    min_x, min_y = width, height
    max_x, max_y = -1, -1
    
    for y in range(height):
        for x in range(width):
            if binary[y][x] == 1:
                min_x = min(min_x, x)
                min_y = min(min_y, y)
                max_x = max(max_x, x)
                max_y = max(max_y, y)
    
    if max_x < 0:
        return 0, 0, 0, 0
    
    return min_x, min_y, max_x, max_y


def predict_digit(pixels: List[List[int]]) -> Tuple[int, float, Dict[str, Any]]:
    """
    Mock 数字识别器 - 基于规则的简单分类
    
    规则：
    - 连通区域数量优先
    - 3个连通区域 -> 8 (置信度高)
    - 2个连通区域 -> 可能是 0,4,6,9
    - 1个连通区域 -> 可能是 1,2,3,5,7
    
    输入: pixels - 灰度图二维数组
    返回: (预测数字, 置信度, 特征字典)
    """
    binary = binarize_image(pixels, threshold=200)
    
    num_components, labels = count_connected_components(binary, connectivity=4)
    
    stats = calculate_pixel_stats(binary)
    
    min_x, min_y, max_x, max_y = get_bounding_box(binary)
    
    box_width = max_x - min_x + 1 if max_x >= min_x else 0
    box_height = max_y - min_y + 1 if max_y >= min_y else 0
    
    aspect_ratio = box_width / box_height if box_height > 0 else 1.0
    
    features = {
        'connected_components': num_components,
        'pixel_density': stats['density'],
        'center_x': stats['center_x'],
        'center_y': stats['center_y'],
        'aspect_ratio': aspect_ratio,
        'foreground_pixels': stats['foreground_pixels']
    }
    
    if stats['foreground_pixels'] < 10:
        return 0, 0.1, features
    
    predicted_digit = 0
    confidence = 0.5
    
    if num_components == 3:
        predicted_digit = 8
        confidence = 0.95
    
    elif num_components == 2:
        if stats['center_y'] > 0.55:
            predicted_digit = 6
            confidence = 0.85
        elif stats['center_y'] < 0.45:
            predicted_digit = 9
            confidence = 0.85
        elif aspect_ratio < 0.4:
            predicted_digit = 4
            confidence = 0.75
        else:
            predicted_digit = 0
            confidence = 0.8
    
    else:
        if aspect_ratio < 0.35:
            predicted_digit = 1
            confidence = 0.9
        elif stats['density'] > 0.35:
            predicted_digit = 3
            confidence = 0.7
        elif 0.4 < stats['center_x'] < 0.6:
            predicted_digit = 5
            confidence = 0.65
        elif stats['center_y'] < 0.5:
            predicted_digit = 7
            confidence = 0.75
        else:
            predicted_digit = 2
            confidence = 0.6
    
    confidence *= (0.8 + 0.2 * min(1.0, stats['foreground_pixels'] / 500))
    
    confidence = max(0.1, min(1.0, confidence))
    
    return predicted_digit, round(confidence, 3), features
