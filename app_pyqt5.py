import sys
import cv2
import numpy as np
import threading
from pathlib import Path
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QSlider, QSpinBox, QCheckBox, QFileDialog,
    QComboBox, QGroupBox, QGridLayout, QProgressBar, QTableWidget,
    QTableWidgetItem, QMessageBox
)
from PyQt5.QtCore import Qt, QTimer, pyqtSignal, QThread, QMutex
from PyQt5.QtGui import QImage, QPixmap, QFont
from PyQt5.QtChart import QChart, QChartView, QLineSeries
from PyQt5.QtCore import QPointF

import tracker
from detector import Detector


class VideoProcessThread(QThread):
    """视频处理线程"""
    frame_ready = pyqtSignal(object)  # 发送处理后的帧
    stats_ready = pyqtSignal(dict)    # 发送统计数据
    progress_updated = pyqtSignal(int, int)  # 发送进度
    finished_signal = pyqtSignal()  # 处理完成
    error_signal = pyqtSignal(str)  # 错误信号
    
    def __init__(self, video_path, config):
        super().__init__()
        self.video_path = video_path
        self.config = config
        self.is_running = True
        self.is_paused = False
        self.mutex = QMutex()
    
    def run(self):
        try:
            # 初始化多边形
            mask_image_temp = np.zeros((1080, 1920), dtype=np.uint8)
            
            # 蓝色polygon
            list_pts_blue = [[204, 305], [227, 431], [605, 522], [1101, 464], [1900, 601], 
                             [1902, 495], [1125, 379], [604, 437], [299, 375], [267, 289]]
            ndarray_pts_blue = np.array(list_pts_blue, np.int32)
            polygon_blue_value_1 = cv2.fillPoly(mask_image_temp.copy(), [ndarray_pts_blue], color=1)
            polygon_blue_value_1 = polygon_blue_value_1[:, :, np.newaxis]
            
            # 黄色polygon
            mask_image_temp = np.zeros((1080, 1920), dtype=np.uint8)
            list_pts_yellow = [[181, 305], [207, 442], [603, 544], [1107, 485], [1898, 625], 
                               [1893, 701], [1101, 568], [594, 637], [118, 483], [109, 303]]
            ndarray_pts_yellow = np.array(list_pts_yellow, np.int32)
            polygon_yellow_value_2 = cv2.fillPoly(mask_image_temp.copy(), [ndarray_pts_yellow], color=2)
            polygon_yellow_value_2 = polygon_yellow_value_2[:, :, np.newaxis]
            
            polygon_mask_blue_and_yellow = polygon_blue_value_1 + polygon_yellow_value_2
            polygon_mask_blue_and_yellow = cv2.resize(polygon_mask_blue_and_yellow, (960, 540))
            
            # 创建彩色多边形图像
            blue_color_plate = [255, 0, 0]
            blue_image = np.array(polygon_blue_value_1 * blue_color_plate, np.uint8)
            
            yellow_color_plate = [0, 255, 255]
            yellow_image = np.array(polygon_yellow_value_2 * yellow_color_plate, np.uint8)
            
            color_polygons_image = blue_image + yellow_image
            color_polygons_image = cv2.resize(color_polygons_image, (960, 540))
            
            # 初始化计数变量
            list_overlapping_blue_polygon = []
            list_overlapping_yellow_polygon = []
            down_count = 0
            up_count = 0
            
            # 初始化检测器
            detector = Detector()
            
            # 打开视频
            capture = cv2.VideoCapture(self.video_path)
            total_frames = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
            
            frame_count = 0
            processed_count = 0
            
            while self.is_running:
                if self.is_paused:
                    self.msleep(100)
                    continue
                
                ret, im = capture.read()
                if not ret:
                    break
                
                frame_count += 1
                
                if frame_count % self.config['frame_skip'] != 0:
                    continue
                
                processed_count += 1
                
                # 缩放图像
                im = cv2.resize(im, (960, 540))
                
                # 目标检测
                list_bboxs = []
                bboxes = detector.detect(im)
                
                if len(bboxes) > 0:
                    list_bboxs = tracker.update(bboxes, im)
                    output_image_frame = tracker.draw_bboxes(im, list_bboxs, line_thickness=None)
                else:
                    output_image_frame = im.copy()
                
                # 添加多边形
                if self.config['show_polygons']:
                    output_image_frame = cv2.addWeighted(output_image_frame, 0.7, color_polygons_image, 0.3, 0)
                
                # 撞线检测
                if len(list_bboxs) > 0:
                    for item_bbox in list_bboxs:
                        x1, y1, x2, y2, label, track_id = item_bbox
                        
                        y1_offset = int(y1 + ((y2 - y1) * self.config['y_offset_ratio']))
                        y = y1_offset
                        x = x1
                        
                        if polygon_mask_blue_and_yellow[y, x] == 1:
                            if track_id not in list_overlapping_blue_polygon:
                                list_overlapping_blue_polygon.append(track_id)
                            
                            if track_id in list_overlapping_yellow_polygon:
                                up_count += 1
                                list_overlapping_yellow_polygon.remove(track_id)
                        
                        elif polygon_mask_blue_and_yellow[y, x] == 2:
                            if track_id not in list_overlapping_yellow_polygon:
                                list_overlapping_yellow_polygon.append(track_id)
                            
                            if track_id in list_overlapping_blue_polygon:
                                down_count += 1
                                list_overlapping_blue_polygon.remove(track_id)
                    
                    # 清除无用ID
                    list_overlapping_all = list_overlapping_yellow_polygon + list_overlapping_blue_polygon
                    for id1 in list_overlapping_all[:]:
                        is_found = False
                        for _, _, _, _, _, bbox_id in list_bboxs:
                            if bbox_id == id1:
                                is_found = True
                                break
                        
                        if not is_found:
                            if id1 in list_overlapping_yellow_polygon:
                                list_overlapping_yellow_polygon.remove(id1)
                            if id1 in list_overlapping_blue_polygon:
                                list_overlapping_blue_polygon.remove(id1)
                    
                    list_bboxs.clear()
                else:
                    list_overlapping_blue_polygon.clear()
                    list_overlapping_yellow_polygon.clear()
                
                # 绘制计数
                font_draw_number = cv2.FONT_HERSHEY_SIMPLEX
                draw_text_postion = (int(960 * 0.01), int(540 * 0.05))
                text_draw = f'DOWN: {down_count} , UP: {up_count}'
                output_image_frame = cv2.putText(
                    img=output_image_frame,
                    text=text_draw,
                    org=draw_text_postion,
                    fontFace=font_draw_number,
                    fontScale=1,
                    color=(255, 255, 255),
                    thickness=2
                )
                
                # 转换BGR到RGB
                output_rgb = cv2.cvtColor(output_image_frame, cv2.COLOR_BGR2RGB)
                
                # 发送帧
                self.frame_ready.emit(output_rgb)
                
                # 发送统计数据
                self.stats_ready.emit({
                    'down_count': down_count,
                    'up_count': up_count,
                    'total': down_count + up_count
                })
                
                # 发送进度
                self.progress_updated.emit(processed_count, total_frames // self.config['frame_skip'])
            
            capture.release()
            self.finished_signal.emit()
        
        except Exception as e:
            self.error_signal.emit(str(e))
    
    def pause(self):
        self.is_paused = True
    
    def resume(self):
        self.is_paused = False
    
    def stop(self):
        self.is_running = False


class CarCountingApp(QMainWindow):
    """主应用窗口"""
    
    def __init__(self):
        super().__init__()
        self.setWindowTitle("🚗 车辆检测计数系统")
        self.setGeometry(100, 100, 1600, 900)
        
        self.video_path = None
        self.processing_thread = None
        self.is_processing = False
        
        self.init_ui()
    
    def init_ui(self):
        """初始化UI"""
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        # 主布局
        main_layout = QHBoxLayout(central_widget)
        
        # 左侧：视频显示
        left_layout = QVBoxLayout()
        self.video_label = QLabel("等待视频...")
        self.video_label.setStyleSheet("border: 2px solid #ccc; background-color: #000;")
        self.video_label.setMinimumSize(800, 600)
        left_layout.addWidget(self.video_label)
        
        # 进度条
        self.progress_bar = QProgressBar()
        self.progress_bar.setStyleSheet("""
            QProgressBar {
                border: 2px solid grey;
                border-radius: 5px;
                text-align: center;
            }
            QProgressBar::chunk {
                background-color: #4CAF50;
            }
        """)
        left_layout.addWidget(self.progress_bar)
        
        main_layout.addLayout(left_layout, 3)
        
        # 右侧：控制面板
        right_layout = QVBoxLayout()
        
        # ============ 视频源选择 ============
        video_group = QGroupBox("📹 视频源选择")
        video_layout = QVBoxLayout(video_group)
        
        self.video_path_label = QLabel("未选择视频")
        video_layout.addWidget(self.video_path_label)
        
        self.select_button = QPushButton("📂 选择视频")
        self.select_button.clicked.connect(self.select_video)
        video_layout.addWidget(self.select_button)
        
        right_layout.addWidget(video_group)
        
        # ============ 处理参数 ============
        params_group = QGroupBox("⚙️ 处理参数")
        params_layout = QGridLayout(params_group)
        
        # 置信度阈值
        params_layout.addWidget(QLabel("置信度阈值:"), 0, 0)
        self.confidence_slider = QSlider(Qt.Horizontal)
        self.confidence_slider.setRange(0, 100)
        self.confidence_slider.setValue(50)
        self.confidence_label = QLabel("0.50")
        self.confidence_slider.valueChanged.connect(
            lambda v: self.confidence_label.setText(f"{v/100:.2f}")
        )
        params_layout.addWidget(self.confidence_slider, 0, 1)
        params_layout.addWidget(self.confidence_label, 0, 2)
        
        # 跳帧处理
        params_layout.addWidget(QLabel("跳帧处理:"), 1, 0)
        self.frame_skip_spin = QSpinBox()
        self.frame_skip_spin.setRange(1, 30)
        self.frame_skip_spin.setValue(1)
        params_layout.addWidget(self.frame_skip_spin, 1, 1)
        params_layout.addWidget(QLabel("每N帧处理一次"), 1, 2)
        
        # Y偏移比例
        params_layout.addWidget(QLabel("Y方向偏移:"), 2, 0)
        self.y_offset_slider = QSlider(Qt.Horizontal)
        self.y_offset_slider.setRange(0, 100)
        self.y_offset_slider.setValue(60)
        self.y_offset_label = QLabel("0.60")
        self.y_offset_slider.valueChanged.connect(
            lambda v: self.y_offset_label.setText(f"{v/100:.2f}")
        )
        params_layout.addWidget(self.y_offset_slider, 2, 1)
        params_layout.addWidget(self.y_offset_label, 2, 2)
        
        # 显示多边形
        self.show_polygons_check = QCheckBox("显示撞线多边形")
        self.show_polygons_check.setChecked(True)
        params_layout.addWidget(self.show_polygons_check, 3, 0)
        
        right_layout.addWidget(params_group)
        
        # ============ 控制按钮 ============
        button_layout = QHBoxLayout()
        
        self.start_button = QPushButton("▶️ 开始处理")
        self.start_button.setStyleSheet("background-color: #4CAF50; color: white; font-weight: bold;")
        self.start_button.clicked.connect(self.start_processing)
        button_layout.addWidget(self.start_button)
        
        self.pause_button = QPushButton("⏸️ 暂停")
        self.pause_button.setEnabled(False)
        self.pause_button.clicked.connect(self.pause_processing)
        button_layout.addWidget(self.pause_button)
        
        self.stop_button = QPushButton("⏹️ 停止")
        self.stop_button.setEnabled(False)
        self.stop_button.setStyleSheet("background-color: #f44336; color: white;")
        self.stop_button.clicked.connect(self.stop_processing)
        button_layout.addWidget(self.stop_button)
        
        right_layout.addLayout(button_layout)
        
        # ============ 统计信息 ============
        stats_group = QGroupBox("📊 统计信息")
        stats_layout = QGridLayout(stats_group)
        
        # 下行计数
        self.down_label = QLabel("0")
        self.down_label.setFont(QFont("Arial", 24, QFont.Bold))
        self.down_label.setStyleSheet("color: #2196F3;")
        stats_layout.addWidget(QLabel("⬇️ 下行(进入):"), 0, 0)
        stats_layout.addWidget(self.down_label, 0, 1)
        
        # 上行计数
        self.up_label = QLabel("0")
        self.up_label.setFont(QFont("Arial", 24, QFont.Bold))
        self.up_label.setStyleSheet("color: #FF9800;")
        stats_layout.addWidget(QLabel("⬆️ 上行(离开):"), 1, 0)
        stats_layout.addWidget(self.up_label, 1, 1)
        
        # 总计
        self.total_label = QLabel("0")
        self.total_label.setFont(QFont("Arial", 24, QFont.Bold))
        self.total_label.setStyleSheet("color: #4CAF50;")
        stats_layout.addWidget(QLabel("📈 总计:"), 2, 0)
        stats_layout.addWidget(self.total_label, 2, 1)
        
        right_layout.addWidget(stats_group)
        
        # ============ 状态标签 ============
        self.status_label = QLabel("就绪")
        self.status_label.setStyleSheet("color: #666; font-style: italic;")
        right_layout.addWidget(self.status_label)
        
        right_layout.addStretch()
        
        main_layout.addLayout(right_layout, 1)
    
    def select_video(self):
        """选择视频文件"""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "选择视频文件",
            "",
            "视频文件 (*.mp4 *.avi *.mov *.mkv);;所有文件 (*.*)"
        )
        
        if file_path:
            self.video_path = file_path
            self.video_path_label.setText(f"已选择: {Path(file_path).name}")
            self.status_label.setText("视频已加载，点击'开始处理'开始")
    
    def get_config(self):
        """获取当前配置"""
        return {
            'confidence': self.confidence_slider.value() / 100,
            'frame_skip': self.frame_skip_spin.value(),
            'y_offset_ratio': self.y_offset_slider.value() / 100,
            'show_polygons': self.show_polygons_check.isChecked()
        }
    
    def start_processing(self):
        """开始处理"""
        if not self.video_path:
            QMessageBox.warning(self, "警告", "请先选择视频文件！")
            return
        
        if self.is_processing:
            return
        
        self.is_processing = True
        self.start_button.setEnabled(False)
        self.pause_button.setEnabled(True)
        self.stop_button.setEnabled(True)
        self.select_button.setEnabled(False)
        self.status_label.setText("处理中...")
        
        # 创建处理线程
        self.processing_thread = VideoProcessThread(self.video_path, self.get_config())
        self.processing_thread.frame_ready.connect(self.update_frame)
        self.processing_thread.stats_ready.connect(self.update_stats)
        self.processing_thread.progress_updated.connect(self.update_progress)
        self.processing_thread.finished_signal.connect(self.on_processing_finished)
        self.processing_thread.error_signal.connect(self.on_processing_error)
        self.processing_thread.start()
    
    def pause_processing(self):
        """暂停处理"""
        if self.processing_thread:
            self.processing_thread.pause()
            self.pause_button.setText("▶️ 继续")
            self.pause_button.clicked.disconnect()
            self.pause_button.clicked.connect(self.resume_processing)
            self.status_label.setText("已暂停")
    
    def resume_processing(self):
        """继续处理"""
        if self.processing_thread:
            self.processing_thread.resume()
            self.pause_button.setText("⏸️ 暂停")
            self.pause_button.clicked.disconnect()
            self.pause_button.clicked.connect(self.pause_processing)
            self.status_label.setText("处理中...")
    
    def stop_processing(self):
        """停止处理"""
        if self.processing_thread:
            self.processing_thread.stop()
            self.processing_thread.wait()
            self.is_processing = False
            self.start_button.setEnabled(True)
            self.pause_button.setEnabled(False)
            self.stop_button.setEnabled(False)
            self.select_button.setEnabled(True)
            self.status_label.setText("已停止")
    
    def update_frame(self, frame):
        """更新视频帧"""
        h, w, ch = frame.shape
        bytes_per_line = 3 * w
        q_img = QImage(frame.data, w, h, bytes_per_line, QImage.Format_RGB888)
        
        # 缩放到标签大小
        pixmap = QPixmap.fromImage(q_img)
        scaled_pixmap = pixmap.scaledToWidth(self.video_label.width(), Qt.SmoothTransformation)
        self.video_label.setPixmap(scaled_pixmap)
    
    def update_stats(self, stats):
        """更新统计信息"""
        self.down_label.setText(str(stats['down_count']))
        self.up_label.setText(str(stats['up_count']))
        self.total_label.setText(str(stats['total']))
    
    def update_progress(self, current, total):
        """更新进度条"""
        if total > 0:
            progress = int((current / total) * 100)
            self.progress_bar.setValue(progress)
            self.status_label.setText(f"处理中: {current}/{total} 帧")
    
    def on_processing_finished(self):
        """处理完成"""
        self.is_processing = False
        self.start_button.setEnabled(True)
        self.pause_button.setEnabled(False)
        self.stop_button.setEnabled(False)
        self.select_button.setEnabled(True)
        self.status_label.setText("✅ 处理完成！")
        self.progress_bar.setValue(100)
        QMessageBox.information(self, "成功", "视频处理完成！")
    
    def on_processing_error(self, error_msg):
        """处理错误"""
        self.is_processing = False
        self.start_button.setEnabled(True)
        self.pause_button.setEnabled(False)
        self.stop_button.setEnabled(False)
        self.select_button.setEnabled(True)
        self.status_label.setText("❌ 出错！")
        QMessageBox.critical(self, "错误", f"处理出错: {error_msg}")


if __name__ == '__main__':
    app = QApplication(sys.argv)
    window = CarCountingApp()
    window.show()
    sys.exit(app.exec_())
