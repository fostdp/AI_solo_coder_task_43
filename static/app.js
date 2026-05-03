const API_BASE = '';

let isDrawing = false;
let lastX = 0;
let lastY = 0;
let brushSize = 15;
let historyStack = [];

let currentStroke = [];
let allStrokes = [];
let strokeStartTime = 0;

let currentDetailRecord = null;
let playbackAnimationId = null;
let playbackStartTime = 0;
let playbackDuration = 0;

const canvas = document.getElementById('drawingCanvas');
const ctx = canvas.getContext('2d');
const brushSizeInput = document.getElementById('brushSize');
const brushSizeValue = document.getElementById('brushSizeValue');
const clearBtn = document.getElementById('clearBtn');
const undoBtn = document.getElementById('undoBtn');
const recognizeBtn = document.getElementById('recognizeBtn');
const resultDisplay = document.getElementById('resultDisplay');
const historyList = document.getElementById('historyList');
const refreshHistoryBtn = document.getElementById('refreshHistoryBtn');
const clearHistoryBtn = document.getElementById('clearHistoryBtn');
const refreshStatsBtn = document.getElementById('refreshStatsBtn');
const loadingOverlay = document.getElementById('loadingOverlay');
const toast = document.getElementById('toast');
const classifierBadge = document.getElementById('classifierBadge');

const detailModal = document.getElementById('detailModal');
const modalOverlay = document.getElementById('modalOverlay');
const modalClose = document.getElementById('modalClose');
const modalBody = document.getElementById('modalBody');

function easeInOutQuad(t) {
    return t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2;
}

function easeInOutCubic(t) {
    return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
}

function initCanvas() {
    ctx.fillStyle = '#1a1a2e';
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.strokeStyle = '#ffffff';
    ctx.lineWidth = brushSize;
    ctx.lineCap = 'round';
    ctx.lineJoin = 'round';
    
    resetStrokeData();
    saveCanvasState();
}

function resetStrokeData() {
    currentStroke = [];
    allStrokes = [];
}

function saveCanvasState() {
    const imageData = canvas.toDataURL();
    historyStack.push({
        imageData: imageData,
        strokes: JSON.parse(JSON.stringify(allStrokes))
    });
    if (historyStack.length > 20) {
        historyStack.shift();
    }
}

function getCanvasCoordinates(e) {
    const rect = canvas.getBoundingClientRect();
    const scaleX = canvas.width / rect.width;
    const scaleY = canvas.height / rect.height;
    
    let clientX, clientY;
    
    if (e.touches && e.touches.length > 0) {
        clientX = e.touches[0].clientX;
        clientY = e.touches[0].clientY;
    } else if (e.changedTouches && e.changedTouches.length > 0) {
        clientX = e.changedTouches[0].clientX;
        clientY = e.changedTouches[0].clientY;
    } else {
        clientX = e.clientX;
        clientY = e.clientY;
    }
    
    return {
        x: (clientX - rect.left) * scaleX,
        y: (clientY - rect.top) * scaleY
    };
}

function startDrawing(e) {
    e.preventDefault();
    isDrawing = true;
    const coords = getCanvasCoordinates(e);
    lastX = coords.x;
    lastY = coords.y;
    
    strokeStartTime = performance.now();
    currentStroke = [{
        x: lastX,
        y: lastY,
        t: 0
    }];
    
    ctx.beginPath();
    ctx.arc(lastX, lastY, brushSize / 2, 0, Math.PI * 2);
    ctx.fillStyle = '#ffffff';
    ctx.fill();
    ctx.beginPath();
}

function draw(e) {
    if (!isDrawing) return;
    e.preventDefault();
    
    const coords = getCanvasCoordinates(e);
    const elapsed = performance.now() - strokeStartTime;
    
    currentStroke.push({
        x: coords.x,
        y: coords.y,
        t: elapsed
    });
    
    ctx.beginPath();
    ctx.moveTo(lastX, lastY);
    ctx.lineTo(coords.x, coords.y);
    ctx.strokeStyle = '#ffffff';
    ctx.lineWidth = brushSize;
    ctx.stroke();
    
    lastX = coords.x;
    lastY = coords.y;
}

function stopDrawing(e) {
    if (!isDrawing) return;
    isDrawing = false;
    
    if (currentStroke.length > 0) {
        const elapsed = performance.now() - strokeStartTime;
        if (currentStroke.length === 1) {
            currentStroke[0].t = elapsed;
        }
        allStrokes.push({
            points: [...currentStroke],
            brushSize: brushSize
        });
    }
    
    currentStroke = [];
    saveCanvasState();
}

function clearCanvas() {
    ctx.fillStyle = '#1a1a2e';
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    resetStrokeData();
    saveCanvasState();
}

function undoCanvas() {
    if (historyStack.length <= 1) return;
    
    historyStack.pop();
    const lastState = historyStack[historyStack.length - 1];
    
    const img = new Image();
    img.onload = function() {
        ctx.clearRect(0, 0, canvas.width, canvas.height);
        ctx.drawImage(img, 0, 0);
    };
    img.src = lastState.imageData;
    
    allStrokes = JSON.parse(JSON.stringify(lastState.strokes));
}

function updateBrushSize(size) {
    brushSize = size;
    brushSizeValue.textContent = size;
    ctx.lineWidth = brushSize;
}

function showLoading(show) {
    if (show) {
        loadingOverlay.classList.remove('hidden');
    } else {
        loadingOverlay.classList.add('hidden');
    }
}

function showToast(message, type = 'default') {
    toast.textContent = message;
    toast.className = 'toast show ' + type;
    
    setTimeout(() => {
        toast.classList.remove('show');
        toast.classList.add('hidden');
    }, 3000);
}

async function loadConfig() {
    try {
        const response = await fetch(`${API_BASE}/api/config`);
        const data = await response.json();
        
        if (data.success) {
            updateClassifierBadge(data.classifier_type, data.onnx);
        }
    } catch (error) {
        console.error('加载配置失败:', error);
    }
}

function updateClassifierBadge(type, onnxInfo) {
    const badge = classifierBadge;
    const badgeIcon = badge.querySelector('.badge-icon');
    const badgeText = badge.querySelector('.badge-text');
    
    badge.className = 'header-badge ' + type;
    
    if (type === 'onnx') {
        badgeIcon.textContent = '🤖';
        badgeText.textContent = 'ONNX 模式';
        badge.title = '使用真实 ONNX 模型进行推理';
    } else {
        badgeIcon.textContent = '📐';
        badgeText.textContent = 'Mock 模式';
        badge.title = '使用基于规则的演示分类器';
    }
}

async function loadStatistics() {
    try {
        const response = await fetch(`${API_BASE}/api/stats`);
        const data = await response.json();
        
        if (data.success) {
            updateStatsDisplay(data);
        }
    } catch (error) {
        console.error('加载统计失败:', error);
    }
}

function updateStatsDisplay(stats) {
    document.getElementById('statTotal').textContent = stats.total_recognitions;
    document.getElementById('statLabeled').textContent = stats.labeled_count;
    
    if (stats.accuracy !== null) {
        document.getElementById('statAccuracy').textContent = (stats.accuracy * 100).toFixed(1) + '%';
    } else {
        document.getElementById('statAccuracy').textContent = '-';
    }
    
    document.getElementById('statCorrect').textContent = `${stats.correct_count} / ${stats.wrong_count}`;
}

async function recognizeDigit() {
    showLoading(true);
    
    try {
        const imageData = canvas.toDataURL('image/png');
        
        const strokeData = {
            strokes: allStrokes,
            canvasWidth: canvas.width,
            canvasHeight: canvas.height
        };
        
        const response = await fetch(`${API_BASE}/api/recognize`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                image: imageData,
                stroke_data: strokeData
            })
        });
        
        const data = await response.json();
        
        if (data.success) {
            displayResult(data);
            loadHistory();
            loadStatistics();
            loadConfig();
            showToast('识别完成！', 'success');
        } else {
            showToast(data.error || '识别失败', 'error');
        }
    } catch (error) {
        console.error('识别错误:', error);
        showToast('网络错误，请稍后重试', 'error');
    } finally {
        showLoading(false);
    }
}

function displayResult(data) {
    const confidencePercent = (data.confidence * 100).toFixed(1);
    const features = data.features || {};
    const classifierType = data.classifier_type || 'mock';
    
    let featureHtml = '';
    const featureNames = {
        'connected_components': '连通区域',
        'pixel_density': '像素密度',
        'center_x': '重心X',
        'center_y': '重心Y',
        'aspect_ratio': '宽高比',
        'foreground_pixels': '前景像素',
        'top_predictions': 'Top预测'
    };
    
    for (const [key, value] of Object.entries(features)) {
        if (key === 'all_probabilities' || key === 'classifier_type') continue;
        if (key === 'top_predictions') continue;
        
        let displayValue = value;
        if (typeof value === 'number') {
            displayValue = value.toFixed(3);
        } else if (Array.isArray(value)) {
            continue;
        }
        
        featureHtml += `
            <div class="feature-item">
                <span class="feature-label">${featureNames[key] || key}</span>
                <span class="feature-value">${displayValue}</span>
            </div>
        `;
    }
    
    resultDisplay.innerHTML = `
        <div class="result-content">
            <div class="result-digit">${data.digit}</div>
            <div class="result-meta">
                <span class="classifier-tag ${classifierType}">
                    ${classifierType === 'onnx' ? '🤖 ONNX' : '📐 Mock'}
                </span>
            </div>
            <div class="result-confidence">
                <div class="confidence-bar">
                    <div class="confidence-fill" style="width: ${confidencePercent}%"></div>
                </div>
                <div class="confidence-text">置信度: ${confidencePercent}%</div>
            </div>
            <div class="result-features">
                <h4>提取特征</h4>
                <div class="feature-grid">
                    ${featureHtml || '<div style="grid-column: 1/-1; text-align: center; color: var(--text-secondary); padding: 16px;">无特征数据</div>'}
                </div>
            </div>
        </div>
    `;
}

async function loadHistory() {
    try {
        const response = await fetch(`${API_BASE}/api/history`);
        const data = await response.json();
        
        if (data.success && data.history.length > 0) {
            renderHistory(data.history);
        } else {
            historyList.innerHTML = `
                <div class="empty-history">
                    暂无识别记录
                </div>
            `;
        }
    } catch (error) {
        console.error('加载历史失败:', error);
        showToast('加载历史记录失败', 'error');
    }
}

function renderHistory(history) {
    historyList.innerHTML = history.map((item) => {
        const time = new Date(item.timestamp);
        const timeStr = time.toLocaleString('zh-CN', {
            month: '2-digit',
            day: '2-digit',
            hour: '2-digit',
            minute: '2-digit'
        });
        const confidencePercent = (item.confidence * 100).toFixed(1);
        const classifierType = item.classifier_type || 'mock';
        
        let labelClass = '';
        let labelBadge = '';
        
        if (item.user_label === 'correct') {
            labelClass = 'label-correct';
            labelBadge = '<span class="history-label-badge correct">✓ 正确</span>';
        } else if (item.user_label === 'wrong') {
            labelClass = 'label-wrong';
            labelBadge = '<span class="history-label-badge wrong">✗ 错误</span>';
        }
        
        return `
            <div class="history-item ${labelClass}" data-id="${item.id}" onclick="openDetailModal(${item.id})">
                <div class="history-item-top">
                    <div class="history-digit">${item.predicted_digit}</div>
                    <div class="history-confidence">${confidencePercent}%</div>
                </div>
                <div class="history-meta">
                    <span class="history-classifier ${classifierType}">
                        ${classifierType === 'onnx' ? 'ONNX' : 'Mock'}
                    </span>
                    <span class="history-time">${timeStr}</span>
                </div>
                ${labelBadge}
            </div>
        `;
    }).join('');
}

async function openDetailModal(recordId) {
    try {
        showLoading(true);
        const response = await fetch(`${API_BASE}/api/history/${recordId}`);
        const data = await response.json();
        showLoading(false);
        
        if (data.success) {
            currentDetailRecord = data.record;
            renderDetailModal(currentDetailRecord);
            detailModal.classList.remove('hidden');
        } else {
            showToast('加载详情失败', 'error');
        }
    } catch (error) {
        showLoading(false);
        console.error('加载详情失败:', error);
        showToast('加载详情失败', 'error');
    }
}

function renderDetailModal(record) {
    const time = new Date(record.timestamp);
    const timeStr = time.toLocaleString('zh-CN', {
        year: 'numeric',
        month: '2-digit',
        day: '2-digit',
        hour: '2-digit',
        minute: '2-digit',
        second: '2-digit'
    });
    const confidencePercent = (record.confidence * 100).toFixed(1);
    const classifierType = record.classifier_type || 'mock';
    
    let labelSection = '';
    if (record.user_label) {
        labelSection = `
            <div class="current-label ${record.user_label}">
                ${record.user_label === 'correct' ? '✓ 已标记为正确' : '✗ 已标记为错误'}
            </div>
        `;
    } else {
        labelSection = `
            <div class="label-buttons">
                <button class="btn btn-success" onclick="labelRecord(${record.id}, 'correct')">
                    ✓ 正确
                </button>
                <button class="btn btn-danger" onclick="labelRecord(${record.id}, 'wrong')">
                    ✗ 错误
                </button>
            </div>
        `;
    }
    
    let imageSection = '';
    if (record.image_data) {
        imageSection = `
            <div class="detail-image-section">
                <h4>原始图像</h4>
                <div class="detail-image-wrapper">
                    <img src="${record.image_data}" alt="手写数字">
                </div>
            </div>
        `;
    }
    
    let playbackSection = '';
    if (record.stroke_data && record.stroke_data.strokes && record.stroke_data.strokes.length > 0) {
        playbackSection = `
            <div class="detail-playback-section">
                <h4>笔迹回放</h4>
                <div class="playback-canvas-wrapper">
                    <canvas class="playback-canvas" id="playbackCanvas" width="280" height="280"></canvas>
                </div>
                <div class="playback-progress">
                    <div class="playback-progress-fill" id="playbackProgressFill"></div>
                </div>
                <div class="playback-controls">
                    <button class="btn btn-small btn-primary" id="playbackPlayBtn">
                        ▶ 播放
                    </button>
                    <button class="btn btn-small btn-secondary" id="playbackPauseBtn" disabled>
                        ⏸ 暂停
                    </button>
                    <button class="btn btn-small btn-secondary" id="playbackResetBtn">
                        ↺ 重置
                    </button>
                    <div class="playback-speed">
                        <span>速度:</span>
                        <select id="playbackSpeedSelect">
                            <option value="0.5">0.5x</option>
                            <option value="1" selected>1x</option>
                            <option value="2">2x</option>
                            <option value="3">3x</option>
                        </select>
                    </div>
                </div>
            </div>
        `;
    }
    
    modalBody.innerHTML = `
        <div class="detail-header">
            <div class="detail-digit">${record.predicted_digit}</div>
            <div class="detail-info">
                <div class="detail-confidence">
                    <div class="detail-confidence-bar">
                        <div class="detail-confidence-fill" style="width: ${confidencePercent}%"></div>
                    </div>
                    <div class="detail-confidence-text">置信度: ${confidencePercent}%</div>
                </div>
                <div class="detail-meta-row">
                    <div class="detail-meta-item">
                        <strong>分类器:</strong> 
                        <span class="classifier-tag ${classifierType}">
                            ${classifierType === 'onnx' ? 'ONNX' : 'Mock'}
                        </span>
                    </div>
                    <div class="detail-meta-item">
                        <strong>时间:</strong> ${timeStr}
                    </div>
                </div>
            </div>
        </div>
        
        ${imageSection}
        ${playbackSection}
        
        <div class="detail-label-section">
            <h4>标注结果</h4>
            ${labelSection}
        </div>
    `;
    
    if (record.stroke_data && record.stroke_data.strokes && record.stroke_data.strokes.length > 0) {
        initPlayback(record.stroke_data);
    }
}

function initPlayback(strokeData) {
    const playbackCanvas = document.getElementById('playbackCanvas');
    if (!playbackCanvas) return;
    
    const playbackCtx = playbackCanvas.getContext('2d');
    const playBtn = document.getElementById('playbackPlayBtn');
    const pauseBtn = document.getElementById('playbackPauseBtn');
    const resetBtn = document.getElementById('playbackResetBtn');
    const speedSelect = document.getElementById('playbackSpeedSelect');
    const progressFill = document.getElementById('playbackProgressFill');
    
    let isPlaying = false;
    let isPaused = false;
    let animationId = null;
    let startTime = 0;
    let pausedTime = 0;
    let playbackSpeed = 1;
    let totalDuration = 0;
    
    const strokes = strokeData.strokes;
    const originalWidth = strokeData.canvasWidth || 280;
    const originalHeight = strokeData.canvasHeight || 280;
    
    const scaleX = playbackCanvas.width / originalWidth;
    const scaleY = playbackCanvas.height / originalHeight;
    
    for (const stroke of strokes) {
        if (stroke.points.length > 0) {
            const lastPoint = stroke.points[stroke.points.length - 1];
            if (lastPoint.t > totalDuration) {
                totalDuration = lastPoint.t;
            }
        }
    }
    
    if (totalDuration < 500) {
        totalDuration = 1000;
    }
    
    function clearPlaybackCanvas() {
        playbackCtx.fillStyle = '#1a1a2e';
        playbackCtx.fillRect(0, 0, playbackCanvas.width, playbackCanvas.height);
    }
    
    function renderToProgress(progress) {
        clearPlaybackCanvas();
        
        const targetTime = progress * totalDuration;
        let elapsedTime = 0;
        
        for (const stroke of strokes) {
            const points = stroke.points;
            if (points.length === 0) continue;
            
            const strokeStart = points[0].t;
            const strokeEnd = points[points.length - 1].t;
            
            if (strokeStart > targetTime) break;
            
            playbackCtx.beginPath();
            playbackCtx.strokeStyle = '#ffffff';
            playbackCtx.lineWidth = stroke.brushSize * Math.min(scaleX, scaleY);
            playbackCtx.lineCap = 'round';
            playbackCtx.lineJoin = 'round';
            
            let started = false;
            
            for (let i = 0; i < points.length; i++) {
                const point = points[i];
                const x = point.x * scaleX;
                const y = point.y * scaleY;
                
                if (point.t <= targetTime) {
                    if (!started) {
                        playbackCtx.beginPath();
                        playbackCtx.arc(x, y, (stroke.brushSize * Math.min(scaleX, scaleY)) / 2, 0, Math.PI * 2);
                        playbackCtx.fillStyle = '#ffffff';
                        playbackCtx.fill();
                        playbackCtx.beginPath();
                        playbackCtx.moveTo(x, y);
                        started = true;
                    } else {
                        playbackCtx.lineTo(x, y);
                    }
                } else {
                    if (i > 0) {
                        const prevPoint = points[i - 1];
                        const prevX = prevPoint.x * scaleX;
                        const prevY = prevPoint.y * scaleY;
                        
                        const segmentDuration = point.t - prevPoint.t;
                        if (segmentDuration > 0) {
                            const ratio = (targetTime - prevPoint.t) / segmentDuration;
                            const easedRatio = easeInOutCubic(ratio);
                            const midX = prevX + (x - prevX) * easedRatio;
                            const midY = prevY + (y - prevY) * easedRatio;
                            
                            if (started) {
                                playbackCtx.lineTo(midX, midY);
                            }
                        }
                    }
                    break;
                }
            }
            
            playbackCtx.stroke();
        }
        
        progressFill.style.width = (progress * 100) + '%';
    }
    
    function animate(currentTime) {
        if (!isPlaying) return;
        
        const elapsed = (currentTime - startTime) * playbackSpeed;
        const progress = Math.min(elapsed / totalDuration, 1);
        
        renderToProgress(easeInOutQuad(progress));
        
        if (progress >= 1) {
            isPlaying = false;
            playBtn.disabled = false;
            pauseBtn.disabled = true;
            return;
        }
        
        animationId = requestAnimationFrame(animate);
    }
    
    function play() {
        if (isPlaying) return;
        
        isPlaying = true;
        isPaused = false;
        playBtn.disabled = true;
        pauseBtn.disabled = false;
        
        if (pausedTime > 0) {
            startTime = performance.now() - (pausedTime / playbackSpeed);
        } else {
            startTime = performance.now();
        }
        
        animationId = requestAnimationFrame(animate);
    }
    
    function pause() {
        if (!isPlaying) return;
        
        isPlaying = false;
        isPaused = true;
        playBtn.disabled = false;
        pauseBtn.disabled = true;
        
        if (animationId) {
            cancelAnimationFrame(animationId);
            pausedTime = (performance.now() - startTime) * playbackSpeed;
        }
    }
    
    function reset() {
        isPlaying = false;
        isPaused = false;
        playBtn.disabled = false;
        pauseBtn.disabled = true;
        
        if (animationId) {
            cancelAnimationFrame(animationId);
        }
        
        pausedTime = 0;
        renderToProgress(0);
    }
    
    function updateSpeed() {
        playbackSpeed = parseFloat(speedSelect.value);
        
        if (isPlaying) {
            const currentProgress = (performance.now() - startTime) * playbackSpeed / totalDuration;
            startTime = performance.now() - (currentProgress * totalDuration) / playbackSpeed;
        }
    }
    
    playBtn.addEventListener('click', play);
    pauseBtn.addEventListener('click', pause);
    resetBtn.addEventListener('click', reset);
    speedSelect.addEventListener('change', updateSpeed);
    
    clearPlaybackCanvas();
    renderToProgress(0);
}

async function labelRecord(recordId, label) {
    try {
        const response = await fetch(`${API_BASE}/api/history/${recordId}/label`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                label: label
            })
        });
        
        const data = await response.json();
        
        if (data.success) {
            showToast(label === 'correct' ? '已标记为正确' : '已标记为错误', 'success');
            closeDetailModal();
            loadHistory();
            loadStatistics();
        } else {
            showToast('标注失败: ' + data.error, 'error');
        }
    } catch (error) {
        console.error('标注失败:', error);
        showToast('标注失败，请稍后重试', 'error');
    }
}

function closeDetailModal() {
    detailModal.classList.add('hidden');
    currentDetailRecord = null;
    
    if (playbackAnimationId) {
        cancelAnimationFrame(playbackAnimationId);
        playbackAnimationId = null;
    }
}

async function clearAllHistory() {
    if (!confirm('确定要清空所有历史记录吗？')) return;
    
    try {
        const response = await fetch(`${API_BASE}/api/history`, {
            method: 'DELETE'
        });
        const data = await response.json();
        
        if (data.success) {
            loadHistory();
            loadStatistics();
            showToast(`已清空 ${data.deleted_count} 条记录`, 'success');
        } else {
            showToast('清空失败: ' + data.error, 'error');
        }
    } catch (error) {
        console.error('清空历史失败:', error);
        showToast('清空失败，请稍后重试', 'error');
    }
}

function bindEvents() {
    canvas.addEventListener('mousedown', startDrawing);
    canvas.addEventListener('mousemove', draw);
    canvas.addEventListener('mouseup', stopDrawing);
    canvas.addEventListener('mouseout', stopDrawing);
    
    canvas.addEventListener('touchstart', startDrawing, { passive: false });
    canvas.addEventListener('touchmove', draw, { passive: false });
    canvas.addEventListener('touchend', stopDrawing);
    canvas.addEventListener('touchcancel', stopDrawing);
    
    brushSizeInput.addEventListener('input', (e) => {
        updateBrushSize(parseInt(e.target.value));
    });
    
    clearBtn.addEventListener('click', clearCanvas);
    undoBtn.addEventListener('click', undoCanvas);
    recognizeBtn.addEventListener('click', recognizeDigit);
    
    refreshHistoryBtn.addEventListener('click', loadHistory);
    clearHistoryBtn.addEventListener('click', clearAllHistory);
    
    if (refreshStatsBtn) {
        refreshStatsBtn.addEventListener('click', loadStatistics);
    }
    
    modalOverlay.addEventListener('click', closeDetailModal);
    modalClose.addEventListener('click', closeDetailModal);
    
    document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape') {
            if (!detailModal.classList.contains('hidden')) {
                closeDetailModal();
            } else {
                clearCanvas();
            }
            return;
        }
        
        if (e.key === 'z' && (e.ctrlKey || e.metaKey)) {
            e.preventDefault();
            undoCanvas();
        }
        if (e.key === 'Enter') {
            recognizeDigit();
        }
    });
}

function init() {
    initCanvas();
    bindEvents();
    loadConfig();
    loadHistory();
    loadStatistics();
    updateBrushSize(brushSize);
    
    console.log('手写数字识别演示应用 v2.0 已初始化');
}

document.addEventListener('DOMContentLoaded', init);
