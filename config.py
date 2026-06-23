# -*- coding: utf-8 -*-
"""集中配置：按需修改这里的路径与阈值。

本项目内置 YOLOv5 推理运行时的最小文件集，默认不依赖外部源码目录。
迁移到其他机器后，只要保留本目录结构并安装 requirements.txt 即可运行。
"""

import os

# 新项目根目录（本文件所在目录）
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# ----------------------------------------------------------------------------
# 训练权重路径。
# 默认使用随项目携带的 weights/best.pt；也可通过环境变量 TRAFFIC_WEIGHTS
# 临时覆盖，便于部署时替换模型而不改代码。
# ----------------------------------------------------------------------------
WEIGHTS = os.path.abspath(os.environ.get("TRAFFIC_WEIGHTS", os.path.join(BASE_DIR, "weights", "best.pt")))

# 候选图片目录（前端画廊从这里读取）
CANDIDATES_DIR = os.path.abspath(os.environ.get("TRAFFIC_CANDIDATES_DIR", os.path.join(BASE_DIR, "candidates")))

# 结果图片输出目录
OUTPUTS_DIR = os.path.abspath(os.environ.get("TRAFFIC_OUTPUTS_DIR", os.path.join(BASE_DIR, "outputs")))

# 推理参数（对应 detect.py 的 --img / --conf / --iou）
IMG_SIZE = 640
CONF_THRES = 0.25
IOU_THRES = 0.45
MAX_DET = 1000

# 设备："" 自动选择 / "cpu" / "0"（GPU 编号）
DEVICE = ""

# 半精度推理（仅 GPU 有效）
HALF = False

# 前端一次最多可勾选的候选图数量
MAX_CANDIDATES = 8

# 视频检测帧率：视频输入会按这个 fps 抽帧运行 YOLO，中间帧复用最近一次检测框。
VIDEO_DETECT_FPS = float(os.environ.get("TRAFFIC_VIDEO_DETECT_FPS", "24"))

# 允许的图片 / 视频扩展名
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
VIDEO_EXT = {".mp4", ".avi", ".mov", ".mkv", ".webm", ".m4v"}
ALLOWED_EXT = IMAGE_EXT | VIDEO_EXT
