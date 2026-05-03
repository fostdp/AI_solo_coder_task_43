import os
from typing import List, Tuple, Dict, Any, Optional
import numpy as np

try:
    import onnxruntime as ort
    ONNX_AVAILABLE = True
except ImportError:
    ort = None
    ONNX_AVAILABLE = False


MODEL_PATHS = [
    'mnist_model.onnx',
    'models/mnist_model.onnx',
    'model/mnist.onnx',
    os.path.expanduser('~/.mnist/mnist_model.onnx'),
]


class ONNXClassifier:
    def __init__(self, model_path: Optional[str] = None):
        self.model_path = model_path
        self.session: Optional[ort.InferenceSession] = None
        self.input_name: Optional[str] = None
        self.output_name: Optional[str] = None
        self.is_loaded = False
        self.load_error: Optional[str] = None
        
        self._find_and_load_model()
    
    def _find_and_load_model(self):
        if not ONNX_AVAILABLE:
            self.load_error = "onnxruntime 未安装，请运行: pip install onnxruntime"
            return
        
        paths_to_try = []
        if self.model_path:
            paths_to_try.append(self.model_path)
        paths_to_try.extend(MODEL_PATHS)
        
        env_model_path = os.environ.get('MNIST_MODEL_PATH')
        if env_model_path:
            paths_to_try.insert(0, env_model_path)
        
        for path in paths_to_try:
            if os.path.exists(path):
                try:
                    self._load_model(path)
                    return
                except Exception as e:
                    self.load_error = f"加载模型失败: {str(e)}"
                    continue
        
        self.load_error = "未找到 ONNX 模型文件。请将模型文件放在以下位置之一:\n" + \
                          "\n".join([f"  - {p}" for p in paths_to_try[:5]]) + \
                          "\n或设置环境变量 MNIST_MODEL_PATH"
    
    def _load_model(self, path: str):
        try:
            providers = ['CPUExecutionProvider']
            try:
                if 'CUDAExecutionProvider' in ort.get_available_providers():
                    providers.insert(0, 'CUDAExecutionProvider')
            except Exception:
                pass
            
            self.session = ort.InferenceSession(path, providers=providers)
            self.input_name = self.session.get_inputs()[0].name
            self.output_name = self.session.get_outputs()[0].name
            self.model_path = path
            self.is_loaded = True
            self.load_error = None
        except Exception as e:
            raise RuntimeError(f"模型加载失败: {str(e)}")
    
    def get_status(self) -> Dict[str, Any]:
        return {
            'available': ONNX_AVAILABLE,
            'loaded': self.is_loaded,
            'model_path': self.model_path,
            'error': self.load_error,
            'providers': ort.get_available_providers() if ONNX_AVAILABLE else []
        }
    
    def preprocess(self, pixels: List[List[int]]) -> np.ndarray:
        """
        预处理图像数据，适配 MNIST 模型输入
        输入: 28x28 的灰度值二维数组 (0-255, 0是黑色背景?)
        输出: (1, 1, 28, 28) 或 (1, 28, 28, 1) 的归一化数组
        """
        arr = np.array(pixels, dtype=np.float32)
        
        arr = (255.0 - arr) / 255.0
        
        input_shape = self.session.get_inputs()[0].shape
        expected_dims = len(input_shape)
        
        if expected_dims == 4:
            if input_shape[1] == 1:
                arr = arr.reshape(1, 1, 28, 28)
            elif input_shape[3] == 1:
                arr = arr.reshape(1, 28, 28, 1)
            else:
                arr = arr.reshape(1, 1, 28, 28)
        elif expected_dims == 3:
            arr = arr.reshape(1, 28, 28)
        elif expected_dims == 2:
            arr = arr.reshape(1, 784)
        
        return arr
    
    def predict(self, pixels: List[List[int]]) -> Tuple[int, float, Dict[str, Any]]:
        """
        使用 ONNX 模型进行推理
        返回: (预测数字, 置信度, 特征字典)
        """
        if not self.is_loaded:
            raise RuntimeError(f"ONNX 模型未加载: {self.load_error}")
        
        input_data = self.preprocess(pixels)
        
        outputs = self.session.run([self.output_name], {self.input_name: input_data})
        
        logits = outputs[0]
        
        if len(logits.shape) == 2:
            logits = logits[0]
        
        exp_logits = np.exp(logits - np.max(logits))
        probabilities = exp_logits / np.sum(exp_logits)
        
        predicted_digit = int(np.argmax(probabilities))
        confidence = float(probabilities[predicted_digit])
        
        top_predictions = []
        sorted_indices = np.argsort(probabilities)[::-1]
        for idx in sorted_indices[:3]:
            top_predictions.append({
                'digit': int(idx),
                'probability': float(probabilities[idx])
            })
        
        features = {
            'classifier_type': 'onnx',
            'top_predictions': top_predictions,
            'all_probabilities': [float(p) for p in probabilities]
        }
        
        confidence = round(confidence, 3)
        
        return predicted_digit, confidence, features


_onnx_classifier_instance: Optional[ONNXClassifier] = None


def get_onnx_classifier(model_path: Optional[str] = None) -> ONNXClassifier:
    global _onnx_classifier_instance
    if _onnx_classifier_instance is None:
        _onnx_classifier_instance = ONNXClassifier(model_path)
    return _onnx_classifier_instance


def is_onnx_available() -> bool:
    return ONNX_AVAILABLE


def is_onnx_loaded() -> bool:
    if not ONNX_AVAILABLE:
        return False
    try:
        clf = get_onnx_classifier()
        return clf.is_loaded
    except Exception:
        return False
