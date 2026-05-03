from typing import List
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
import os
import base64
import io
from PIL import Image
import numpy as np

from database import (
    init_db, 
    save_recognition_result, 
    get_all_history, 
    get_history_by_id,
    clear_all_history, 
    update_user_label,
    get_statistics
)
from classifier import predict_digit as mock_predict_digit
from onnx_classifier import get_onnx_classifier, is_onnx_available, is_onnx_loaded

app = Flask(__name__, static_folder='static')
CORS(app)

init_db()


def image_data_to_pixels(image_data: str, size: int = 28) -> list:
    """
    将 base64 图像数据转换为灰度像素二维数组
    """
    if image_data.startswith('data:image'):
        image_data = image_data.split(',')[1]
    
    image_bytes = base64.b64decode(image_data)
    image = Image.open(io.BytesIO(image_bytes)).convert('L')
    
    image = image.resize((size, size), Image.LANCZOS)
    
    pixels = np.array(image).tolist()
    
    return pixels


def check_empty_canvas(pixels: List[List[int]]) -> bool:
    """
    检查画布是否为空（前景像素太少）
    背景是深色（低灰度值），前景是白色（高灰度值）
    返回 True 表示空画布
    """
    foreground_count = 0
    threshold = 200
    
    for row in pixels:
        for pixel in row:
            if pixel > threshold:
                foreground_count += 1
    
    return foreground_count < 10


def get_classifier_type() -> str:
    """
    获取当前使用的分类器类型
    """
    if is_onnx_loaded():
        return 'onnx'
    return 'mock'


def predict_with_best_classifier(pixels: List[List[int]]):
    """
    使用最优分类器进行预测
    优先使用 ONNX，回退到 Mock
    """
    classifier_type = get_classifier_type()
    
    if classifier_type == 'onnx':
        try:
            clf = get_onnx_classifier()
            digit, confidence, features = clf.predict(pixels)
            confidence = round(confidence, 3)
            return digit, confidence, features, 'onnx'
        except Exception as e:
            app.logger.warning(f"ONNX 推理失败，回退到 Mock: {e}")
    
    digit, confidence, features = mock_predict_digit(pixels)
    confidence = round(confidence, 3)
    return digit, confidence, features, 'mock'


@app.route('/')
def index():
    return send_from_directory(app.static_folder, 'index.html')


@app.route('/api/config', methods=['GET'])
def get_config():
    """
    获取系统配置和状态
    """
    try:
        onnx_status = {
            'available': is_onnx_available(),
            'loaded': False,
            'error': None,
            'model_path': None
        }
        
        if is_onnx_available():
            clf = get_onnx_classifier()
            status = clf.get_status()
            onnx_status['loaded'] = status['loaded']
            onnx_status['error'] = status['error']
            onnx_status['model_path'] = status['model_path']
        
        return jsonify({
            'success': True,
            'classifier_type': get_classifier_type(),
            'onnx': onnx_status
        })
    
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/recognize', methods=['POST'])
def recognize():
    """
    识别手写数字
    请求: { 
        "image": "base64图像数据",
        "stroke_data": { "strokes": [...], "brushSize": 15 } (可选)
    }
    """
    try:
        data = request.get_json()
        
        if not data or 'image' not in data:
            return jsonify({
                'success': False,
                'error': '缺少图像数据'
            }), 400
        
        image_data = data['image']
        stroke_data = data.get('stroke_data')
        
        pixels_28 = image_data_to_pixels(image_data, size=28)
        
        if check_empty_canvas(pixels_28):
            return jsonify({
                'success': False,
                'error': '请先在画布上书写数字'
            }), 400
        
        digit, confidence, features, classifier_type = predict_with_best_classifier(pixels_28)
        
        save_recognition_result(
            predicted_digit=digit,
            confidence=confidence,
            features=features,
            image_data=image_data,
            stroke_data=stroke_data,
            classifier_type=classifier_type
        )
        
        return jsonify({
            'success': True,
            'digit': digit,
            'confidence': confidence,
            'features': features,
            'classifier_type': classifier_type
        })
    
    except Exception as e:
        app.logger.error(f"识别错误: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/history/<int:record_id>', methods=['GET'])
def get_history_detail(record_id: int):
    """
    获取单条历史记录的详细信息
    """
    try:
        record = get_history_by_id(record_id)
        
        if record is None:
            return jsonify({
                'success': False,
                'error': '记录不存在'
            }), 404
        
        return jsonify({
            'success': True,
            'record': record
        })
    
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/history', methods=['GET'])
def get_history():
    """
    获取识别历史记录
    参数: limit (可选) - 返回记录数量限制
    """
    try:
        limit = request.args.get('limit', type=int)
        history = get_all_history(limit=limit)
        
        return jsonify({
            'success': True,
            'count': len(history),
            'history': history
        })
    
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/history', methods=['DELETE'])
def delete_history():
    """
    清空所有识别历史
    """
    try:
        deleted_count = clear_all_history()
        
        return jsonify({
            'success': True,
            'deleted_count': deleted_count
        })
    
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/history/<int:record_id>/label', methods=['POST'])
def label_history(record_id: int):
    """
    标注历史记录的对错
    请求: { "label": "correct" | "wrong" | null }
    """
    try:
        data = request.get_json()
        
        if not data or 'label' not in data:
            return jsonify({
                'success': False,
                'error': '缺少标注数据'
            }), 400
        
        label = data.get('label')
        
        if label is not None and label not in ['correct', 'wrong']:
            return jsonify({
                'success': False,
                'error': '无效的标注值'
            }), 400
        
        updated = update_user_label(record_id, label)
        
        if not updated:
            return jsonify({
                'success': False,
                'error': '记录不存在或更新失败'
            }), 404
        
        return jsonify({
            'success': True,
            'record_id': record_id,
            'label': label
        })
    
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/stats', methods=['GET'])
def get_stats():
    """
    获取统计信息，包含正确率
    """
    try:
        stats = get_statistics()
        
        return jsonify({
            'success': True,
            **stats
        })
    
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


if __name__ == '__main__':
    print("=" * 60)
    print("手写数字识别演示系统 v2.0")
    print("=" * 60)
    print(f"静态文件目录: {os.path.abspath(app.static_folder)}")
    print("访问地址: http://localhost:5000")
    print()
    print("--- 分类器状态 ---")
    if is_onnx_available():
        clf = get_onnx_classifier()
        status = clf.get_status()
        if status['loaded']:
            print(f"ONNX 模式: 已启用 (模型: {status['model_path']})")
        else:
            print(f"ONNX 模式: 未加载 - {status['error']}")
            print("Mock 模式: 已启用 (回退)")
    else:
        print("ONNX 模式: 不可用 (未安装 onnxruntime)")
        print("Mock 模式: 已启用")
    print("=" * 60)
    
    if not os.path.exists(app.static_folder):
        os.makedirs(app.static_folder)
    
    app.run(host='0.0.0.0', port=5000, debug=True)
