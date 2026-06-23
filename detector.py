# -*- coding: utf-8 -*-
"""YOLOv5 推理封装：支持图片和视频文件推理。"""

import contextlib
import math
import os
import subprocess
import time
from pathlib import Path

import config

import numpy as np
import torch

from models.common import DetectMultiBackend
from utils.augmentations import letterbox
from utils.general import check_img_size, cv2, non_max_suppression, scale_boxes
from utils.torch_utils import select_device, smart_inference_mode

try:
    # ultralytics 包提供画框工具（detect.py 同款）
    from ultralytics.utils.plotting import Annotator, colors
except Exception:  # 旧版回退
    from utils.plots import Annotator, colors


def media_type_for_path(path):
    """根据文件扩展名判断输入媒体类型。"""
    ext = Path(path).suffix.lower()
    if ext in config.IMAGE_EXT:
        return "image"
    if ext in config.VIDEO_EXT:
        return "video"
    return "unknown"


def video_detect_interval(source_fps, detect_fps):
    """把期望检测 fps 转成视频帧间隔。"""
    try:
        source_fps = float(source_fps)
        detect_fps = float(detect_fps)
    except (TypeError, ValueError):
        return 1
    if not math.isfinite(source_fps) or not math.isfinite(detect_fps) or source_fps <= 0 or detect_fps <= 0:
        return 1
    return max(1, int(round(source_fps / detect_fps)))


def make_browser_playable_video(input_path, output_path):
    """用 H.264/AVC 转码输出 MP4，确保浏览器 video 标签可以直接播放。"""
    input_path = Path(input_path)
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    command = [
        "ffmpeg",
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        str(input_path),
        "-an",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "23",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        str(output_path),
    ]
    try:
        completed = subprocess.run(command, check=False, capture_output=True, text=True)
    except FileNotFoundError as exc:
        raise RuntimeError("找不到 ffmpeg，无法生成浏览器可播放的视频结果。请安装 ffmpeg 后重试。") from exc
    if completed.returncode != 0:
        detail = (completed.stderr or completed.stdout or "").strip()
        raise RuntimeError(f"视频转码失败：{detail}")
    return output_path


class Detector:
    """加载一次模型，供多次请求复用。"""

    def __init__(self):
        weights = config.WEIGHTS
        if not os.path.isfile(weights):
            raise FileNotFoundError(
                f"找不到权重文件：{weights}\n"
                "请把训练好的 best.pt 放到本项目 weights/best.pt，或设置环境变量 "
                "TRAFFIC_WEIGHTS 指向实际存在的权重文件。"
            )

        self.device = select_device(config.DEVICE)
        self.model = DetectMultiBackend(weights, device=self.device, fp16=config.HALF)
        self.stride = self.model.stride
        self.names = self.model.names
        self.pt = self.model.pt
        self.imgsz = check_img_size((config.IMG_SIZE, config.IMG_SIZE), s=self.stride)
        # 预热
        self.model.warmup(imgsz=(1, 3, *self.imgsz))

    def _class_name(self, cls_id):
        return self.names[cls_id] if isinstance(self.names, (list, tuple)) else self.names.get(cls_id, str(cls_id))

    def _predict_frame(self, im0):
        """对 BGR ndarray 单帧推理，返回检测框和耗时。"""
        im = letterbox(im0, self.imgsz, stride=self.stride, auto=self.pt)[0]
        im = im.transpose((2, 0, 1))[::-1]  # HWC->CHW, BGR->RGB
        im = np.ascontiguousarray(im)
        im = torch.from_numpy(im).to(self.model.device)
        im = im.half() if self.model.fp16 else im.float()
        im /= 255.0
        if len(im.shape) == 3:
            im = im[None]

        # 推理 + NMS
        t0 = time.time()
        pred = self.model(im, augment=False, visualize=False)
        pred = non_max_suppression(
            pred, config.CONF_THRES, config.IOU_THRES, classes=None,
            agnostic=False, max_det=config.MAX_DET,
        )
        speed_ms = (time.time() - t0) * 1000

        det = pred[0]
        detections = []
        if det is not None and len(det):
            det[:, :4] = scale_boxes(im.shape[2:], det[:, :4], im0.shape).round()
            for *xyxy, conf, cls in reversed(det):
                c = int(cls)
                name = self._class_name(c)
                detections.append(
                    {
                        "cls": name,
                        "conf": round(float(conf), 4),
                        "cls_id": c,
                        "xyxy": [int(v) for v in (xyxy[0], xyxy[1], xyxy[2], xyxy[3])],
                    }
                )
        return detections, speed_ms

    def _annotate_frame(self, im0, detections):
        """把检测框画到当前帧上。"""
        annotator = Annotator(im0.copy(), line_width=3, example=str(self.names))
        for item in detections:
            label = f"{item['cls']} {float(item['conf']):.2f}"
            annotator.box_label(item["xyxy"], label, color=colors(int(item.get("cls_id", 0)), True))
        result_img = annotator.result()
        return result_img

    @smart_inference_mode()
    def detect_one(self, img_path):
        """对单张图片推理，返回结果 dict 与带框结果图（BGR ndarray）。"""
        im0 = cv2.imread(img_path)  # 原图 BGR
        if im0 is None:
            raise ValueError(f"无法读取图片：{img_path}")

        detections, speed_ms = self._predict_frame(im0)
        result_img = self._annotate_frame(im0, detections)
        return result_img, detections, speed_ms

    @smart_inference_mode()
    def detect_video(self, video_path, out_path, video_detect_fps):
        """对视频按指定检测帧率抽帧推理，并输出带框视频。"""
        out_path = Path(out_path)
        raw_out_path = out_path.with_name(f"{out_path.stem}_opencv_tmp{out_path.suffix}")
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            raise ValueError(f"无法打开视频：{video_path}")

        source_fps = cap.get(cv2.CAP_PROP_FPS)
        if not math.isfinite(source_fps) or source_fps <= 0:
            source_fps = 25.0
        interval = video_detect_interval(source_fps, video_detect_fps)

        writer = None
        last_detections = []
        frame_count = 0
        detected_frames = 0
        total_speed_ms = 0.0
        class_stats = {}
        started = time.time()

        try:
            while True:
                ok, frame = cap.read()
                if not ok:
                    break

                if writer is None:
                    height, width = frame.shape[:2]
                    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
                    writer = cv2.VideoWriter(str(raw_out_path), fourcc, source_fps, (width, height))
                    if not writer.isOpened():
                        raise ValueError(f"无法创建输出视频：{raw_out_path}")

                if frame_count % interval == 0:
                    last_detections, speed_ms = self._predict_frame(frame)
                    detected_frames += 1
                    total_speed_ms += speed_ms
                    for item in last_detections:
                        cls_name = item["cls"]
                        stat = class_stats.setdefault(cls_name, {"cls": cls_name, "count": 0, "conf": 0.0})
                        stat["count"] += 1
                        stat["conf"] = max(stat["conf"], item["conf"])

                writer.write(self._annotate_frame(frame, last_detections))
                frame_count += 1
        finally:
            cap.release()
            if writer is not None:
                writer.release()

        if frame_count == 0:
            raise ValueError(f"视频没有可读取帧：{video_path}")

        make_browser_playable_video(raw_out_path, out_path)
        with contextlib.suppress(OSError):
            raw_out_path.unlink()

        summary = sorted(class_stats.values(), key=lambda item: (-item["count"], item["cls"]))
        elapsed_ms = (time.time() - started) * 1000
        return {
            "detections": summary,
            "count": sum(item["count"] for item in summary),
            "frames": frame_count,
            "detected_frames": detected_frames,
            "source_fps": round(source_fps, 2),
            "video_detect_fps": float(video_detect_fps),
            "detect_interval": interval,
            "speed_ms": round(total_speed_ms / detected_frames, 1) if detected_frames else 0,
            "elapsed_ms": round(elapsed_ms, 1),
        }

    def detect(self, img_paths, video_detect_fps=None):
        """对图片/视频列表推理，结果写入 OUTPUTS_DIR，返回结果列表。"""
        os.makedirs(config.OUTPUTS_DIR, exist_ok=True)
        results = []
        video_detect_fps = float(video_detect_fps or config.VIDEO_DETECT_FPS)
        for p in img_paths:
            stem = Path(p).stem
            media_type = media_type_for_path(p)
            out_name = f"{stem}_result.mp4" if media_type == "video" else f"{stem}_result.jpg"
            out_path = os.path.join(config.OUTPUTS_DIR, out_name)
            try:
                if media_type == "video":
                    video_result = self.detect_video(p, out_path, video_detect_fps)
                    video_result.update(
                        {
                            "input": Path(p).name,
                            "output": out_name,
                            "media_type": "video",
                            "error": None,
                        }
                    )
                    results.append(video_result)
                else:
                    result_img, detections, speed_ms = self.detect_one(p)
                    cv2.imwrite(out_path, result_img)
                    results.append(
                        {
                            "input": Path(p).name,
                            "output": out_name,
                            "media_type": "image",
                            "detections": detections,
                            "count": len(detections),
                            "speed_ms": round(speed_ms, 1),
                            "error": None,
                        }
                    )
            except Exception as e:
                results.append(
                    {
                        "input": Path(p).name,
                        "media_type": media_type,
                        "output": None,
                        "detections": [],
                        "count": 0,
                        "speed_ms": 0,
                        "error": str(e),
                    }
                )
        return results
