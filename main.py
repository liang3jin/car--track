import argparse
from pathlib import Path

import cv2
import numpy as np

import tracker
from detector import Detector


FRAME_SIZE = (960, 540)
SOURCE_MASK_SIZE = (1920, 1080)
DEFAULT_CLASSES = ['person', 'bicycle', 'car', 'motorcycle', 'bus', 'truck']

BLUE_POLYGON = [
    [204, 305], [227, 431], [605, 522], [1101, 464], [1900, 601],
    [1902, 495], [1125, 379], [604, 437], [299, 375], [267, 289],
]

YELLOW_POLYGON = [
    [181, 305], [207, 442], [603, 544], [1107, 485], [1898, 625],
    [1893, 701], [1101, 568], [594, 637], [118, 483], [109, 303],
]


def parse_args():
    parser = argparse.ArgumentParser(
        description='YOLOv5 detection + DeepSORT tracking vehicle/person counter.'
    )
    parser.add_argument('--source', default='./video/test2.mp4', help='video path or camera index')
    parser.add_argument('--weights', default='./weights/yolov5m.pt', help='YOLOv5 weights path')
    parser.add_argument('--img-size', type=int, default=640, help='YOLOv5 inference image size')
    parser.add_argument('--conf-thres', type=float, default=0.3, help='YOLOv5 confidence threshold')
    parser.add_argument('--iou-thres', type=float, default=0.4, help='YOLOv5 NMS IoU threshold')
    parser.add_argument(
        '--classes',
        nargs='+',
        default=DEFAULT_CLASSES,
        help='class names to keep, e.g. car bus truck',
    )
    parser.add_argument('--frame-width', type=int, default=FRAME_SIZE[0], help='display/output width')
    parser.add_argument('--frame-height', type=int, default=FRAME_SIZE[1], help='display/output height')
    parser.add_argument('--y-offset-ratio', type=float, default=0.6, help='counting point y offset in bbox')
    parser.add_argument('--show-polygons', action='store_true', help='overlay counting polygons')
    parser.add_argument('--save-path', default='./output/result.mp4', help='output video path')
    parser.add_argument('--no-display', action='store_true', help='do not open cv2 preview window')
    parser.add_argument('--device', default='', help='cuda device, e.g. 0, or cpu')
    return parser.parse_args()


def open_source(source):
    if str(source).isdigit():
        return cv2.VideoCapture(int(source))
    return cv2.VideoCapture(source)


def build_counting_regions(frame_size):
    mask_blue = np.zeros((SOURCE_MASK_SIZE[1], SOURCE_MASK_SIZE[0]), dtype=np.uint8)
    mask_yellow = np.zeros_like(mask_blue)

    cv2.fillPoly(mask_blue, [np.array(BLUE_POLYGON, np.int32)], color=1)
    cv2.fillPoly(mask_yellow, [np.array(YELLOW_POLYGON, np.int32)], color=2)

    polygon_mask = cv2.resize(mask_blue + mask_yellow, frame_size, interpolation=cv2.INTER_NEAREST)

    blue_image = np.zeros((*mask_blue.shape, 3), dtype=np.uint8)
    yellow_image = np.zeros((*mask_yellow.shape, 3), dtype=np.uint8)
    blue_image[mask_blue == 1] = (255, 0, 0)
    yellow_image[mask_yellow == 2] = (0, 255, 255)
    color_polygons = cv2.resize(blue_image + yellow_image, frame_size, interpolation=cv2.INTER_NEAREST)

    return polygon_mask, color_polygons


def counting_point(bbox, frame_size, y_offset_ratio):
    x1, y1, x2, y2 = bbox
    x = int((x1 + x2) * 0.5)
    y = int(y1 + (y2 - y1) * y_offset_ratio)
    x = max(0, min(frame_size[0] - 1, x))
    y = max(0, min(frame_size[1] - 1, y))
    return x, y


def update_counts(tracked_boxes, polygon_mask, frame_size, y_offset_ratio, state):
    active_ids = set()

    for x1, y1, x2, y2, label, track_id in tracked_boxes:
        active_ids.add(track_id)
        x, y = counting_point((x1, y1, x2, y2), frame_size, y_offset_ratio)
        region = int(polygon_mask[y, x])

        if region == 1:
            state['blue_ids'].add(track_id)
            if track_id in state['yellow_ids'] and track_id not in state['counted_up']:
                state['up_count'] += 1
                state['counted_up'].add(track_id)
                state['yellow_ids'].discard(track_id)
                print(f'class: {label} | id: {track_id} | UP | total up: {state["up_count"]}')

        elif region == 2:
            state['yellow_ids'].add(track_id)
            if track_id in state['blue_ids'] and track_id not in state['counted_down']:
                state['down_count'] += 1
                state['counted_down'].add(track_id)
                state['blue_ids'].discard(track_id)
                print(f'class: {label} | id: {track_id} | DOWN | total down: {state["down_count"]}')

    state['blue_ids'].intersection_update(active_ids)
    state['yellow_ids'].intersection_update(active_ids)


def draw_status(frame, down_count, up_count):
    text = f'DOWN: {down_count}  UP: {up_count}'
    cv2.putText(
        frame,
        text,
        (int(frame.shape[1] * 0.01), int(frame.shape[0] * 0.06)),
        cv2.FONT_HERSHEY_SIMPLEX,
        1,
        (255, 255, 255),
        2,
        cv2.LINE_AA,
    )
    return frame


def create_writer(save_path, capture, frame_size):
    if not save_path:
        return None

    fps = capture.get(cv2.CAP_PROP_FPS)
    if not fps or fps <= 0:
        fps = 25

    Path(save_path).parent.mkdir(parents=True, exist_ok=True)
    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    return cv2.VideoWriter(save_path, fourcc, fps, frame_size)


def main():
    args = parse_args()
    frame_size = (args.frame_width, args.frame_height)

    polygon_mask, color_polygons_image = build_counting_regions(frame_size)
    detector = Detector(
        weights=args.weights,
        img_size=args.img_size,
        conf_thres=args.conf_thres,
        iou_thres=args.iou_thres,
        classes=args.classes,
        device=args.device,
    )

    capture = open_source(args.source)
    if not capture.isOpened():
        raise RuntimeError(f'Cannot open video source: {args.source}')

    writer = create_writer(args.save_path, capture, frame_size)
    state = {
        'blue_ids': set(),
        'yellow_ids': set(),
        'counted_up': set(),
        'counted_down': set(),
        'down_count': 0,
        'up_count': 0,
    }

    while True:
        ok, frame = capture.read()
        if not ok or frame is None:
            break

        frame = cv2.resize(frame, frame_size)
        detections = detector.detect(frame)

        if detections:
            tracked_boxes = tracker.update(detections, frame)
            output_frame = tracker.draw_bboxes(frame.copy(), tracked_boxes, line_thickness=None)
        else:
            tracked_boxes = []
            output_frame = frame.copy()

        if args.show_polygons:
            output_frame = cv2.addWeighted(output_frame, 0.75, color_polygons_image, 0.25, 0)

        if tracked_boxes:
            update_counts(tracked_boxes, polygon_mask, frame_size, args.y_offset_ratio, state)
        else:
            state['blue_ids'].clear()
            state['yellow_ids'].clear()

        output_frame = draw_status(output_frame, state['down_count'], state['up_count'])

        if writer is not None:
            writer.write(output_frame)

        if not args.no_display:
            cv2.imshow('YOLOv5 + DeepSORT', output_frame)
            if cv2.waitKey(1) & 0xFF in (27, ord('q')):
                break

    capture.release()
    if writer is not None:
        writer.release()
    if not args.no_display:
        cv2.destroyAllWindows()


if __name__ == '__main__':
    main()
