import streamlit as st
import cv2
import numpy as np
import tempfile
import os
from pathlib import Path

import tracker
from detector import Detector

# 页面配置
st.set_page_config(
    page_title="车辆计数系统",
    page_icon="🚗",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.title("🚗 车辆检测计数系统")
st.markdown("---")

# 侧边栏配置
with st.sidebar:
    st.header("⚙️ 系统配置")
    
    # 视频源选择
    video_source = st.radio(
        "选择视频源",
        options=["上传视频", "本地视频"],
        help="选择要处理的视频源"
    )
    
    # 处理参数
    st.subheader("处理参数")
    confidence_threshold = st.slider(
        "置信度阈值",
        min_value=0.0,
        max_value=1.0,
        value=0.5,
        step=0.05
    )
    
    frame_skip = st.slider(
        "跳帧处理",
        min_value=1,
        max_value=10,
        value=1,
        help="每N帧处理一次，1表示处理每一帧"
    )
    
    # 撞线检测参数
    st.subheader("撞线检测参数")
    y_offset_ratio = st.slider(
        "Y方向检测点偏移",
        min_value=0.0,
        max_value=1.0,
        value=0.6,
        step=0.05,
        help="从y1开始向下偏移的比例"
    )
    
    show_polygons = st.checkbox(
        "显示撞线多边形",
        value=True,
        help="在视频上显示撞线检测的多边形"
    )

# 主区域
col1, col2 = st.columns([3, 1])

with col1:
    st.subheader("📹 视频处理预览")
    video_placeholder = st.empty()
    frame_info = st.empty()

with col2:
    st.subheader("📊 统计信息")
    down_count_display = st.empty()
    up_count_display = st.empty()
    total_display = st.empty()
    stats_table = st.empty()

# 获取视频文件
video_file = None

if video_source == "上传视频":
    video_file = st.file_uploader(
        "上传视频文件",
        type=["mp4", "avi", "mov", "mkv"],
        help="支持MP4、AVI、MOV、MKV格式"
    )
    if video_file:
        # 保存上传的文件到临时目录
        temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=".mp4")
        temp_file.write(video_file.read())
        temp_file.close()
        video_path = temp_file.name
else:
    video_path = st.text_input(
        "输入视频文件路径",
        value="./video/test2.mp4",
        help="输入本地视频文件的完整路径"
    )
    if video_path and os.path.exists(video_path):
        video_file = True
    else:
        st.warning(f"⚠️ 视频文件不存在: {video_path}")
        video_file = None

# 处理按钮
if video_file:
    if st.button("▶️ 开始处理", use_container_width=True):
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
        capture = cv2.VideoCapture(video_path)
        
        # 获取视频信息
        total_frames = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
        fps = capture.get(cv2.CAP_PROP_FPS)
        
        # 进度条
        progress_bar = st.progress(0)
        status_text = st.empty()
        
        frame_count = 0
        processed_count = 0
        
        while True:
            ret, im = capture.read()
            if not ret:
                break
            
            frame_count += 1
            
            # 跳帧处理
            if frame_count % frame_skip != 0:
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
            #if show_polygons:
                #output_image_frame = cv2.addWeighted(output_image_frame, 0.7, color_polygons_image, 0.3, 0)
            
            # 撞线检测
            if len(list_bboxs) > 0:
                for item_bbox in list_bboxs:
                    x1, y1, x2, y2, label, track_id = item_bbox
                    
                    y1_offset = int(y1 + ((y2 - y1) * y_offset_ratio))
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
            
            # 转换BGR到RGB用于显示
            output_rgb = cv2.cvtColor(output_image_frame, cv2.COLOR_BGR2RGB)
            
            # 更新显示
            video_placeholder.image(output_rgb, use_column_width=True)
            
            # 更新统计信息
            with down_count_display.container():
                st.metric("⬇️ 下行(进入)", down_count, delta=None)
            
            with up_count_display.container():
                st.metric("⬆️ 上行(离开)", up_count, delta=None)
            
            with total_display.container():
                st.metric("📊 总计", down_count + up_count, delta=None)
            
            # 显示统计表格
            stats_data = {
                "指标": ["下行计数", "上行计数", "总计"],
                "数值": [down_count, up_count, down_count + up_count]
            }
            stats_table.table(stats_data)
            
            # 更新进度
            progress = processed_count / (total_frames / frame_skip)
            progress_bar.progress(min(progress, 1.0))
            status_text.text(f"处理进度: {processed_count}/{int(total_frames/frame_skip)} 帧 | 实时: {down_count}下行 {up_count}上行")
        
        capture.release()
        
        st.success(f"✅ 处理完成! 最终结果 - 下行: {down_count}, 上行: {up_count}")
        
        # 清理临时文件
        if video_source == "上传视频" and os.path.exists(video_path):
            os.unlink(video_path)

# 页脚
st.markdown("---")
st.markdown("""
### 📖 使用说明
- **上传视频**: 支持MP4、AVI、MOV、MKV格式
- **置信度阈值**: 调整目标检测的灵敏度
- **Y方向偏移**: 调整撞线检测点的位置
- **显示多边形**: 勾选以在视频上显示撞线区域

### 🔧 系统说明
本系统使用YOLOv5进行目标检测，DeepSort进行目标跟踪，通过多边形撞线检测实现车辆计数。
""")
