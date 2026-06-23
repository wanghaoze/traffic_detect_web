# -*- coding: utf-8 -*-
"""YOLOv5 推理封装：复刻 detect.py::run 的核心流程，简化为对显式图片列表推理。"""

import os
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

    @smart_inference_mode()
    def detect_one(self, img_path):
        """对单张图片推理，返回结果 dict 与带框结果图（BGR ndarray）。"""
        im0 = cv2.imread(img_path)  # 原图 BGR
        if im0 is None:
            raise ValueError(f"无法读取图片：{img_path}")

        # 预处理：letterbox -> CHW -> RGB -> tensor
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
        annotator = Annotator(im0.copy(), line_width=3, example=str(self.names))
        detections = []
        if det is not None and len(det):
            det[:, :4] = scale_boxes(im.shape[2:], det[:, :4], im0.shape).round()
            for *xyxy, conf, cls in reversed(det):
                c = int(cls)
                name = self.names[c] if isinstance(self.names, (list, tuple)) else self.names.get(c, str(c))
                label = f"{name} {float(conf):.2f}"
                annotator.box_label(xyxy, label, color=colors(c, True))
                detections.append(
                    {
                        "cls": name,
                        "conf": round(float(conf), 4),
                        "xyxy": [int(v) for v in (xyxy[0], xyxy[1], xyxy[2], xyxy[3])],
                    }
                )

        result_img = annotator.result()
        return result_img, detections, speed_ms

    def detect(self, img_paths):
        """对图片列表推理，结果图写入 OUTPUTS_DIR，返回结果列表。"""
        os.makedirs(config.OUTPUTS_DIR, exist_ok=True)
        results = []
        for p in img_paths:
            stem = Path(p).stem
            out_name = f"{stem}_result.jpg"
            out_path = os.path.join(config.OUTPUTS_DIR, out_name)
            try:
                result_img, detections, speed_ms = self.detect_one(p)
                cv2.imwrite(out_path, result_img)
                results.append(
                    {
                        "input": Path(p).name,
                        "output": out_name,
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
                        "output": None,
                        "detections": [],
                        "count": 0,
                        "speed_ms": 0,
                        "error": str(e),
                    }
                )
        return results
