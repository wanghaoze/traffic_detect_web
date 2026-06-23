# 交通目标检测 Web Demo

轻量级 Flask 前后端，用本项目内置的 YOLOv5 v7.0 推理运行时执行图片目标检测：

```bash
python app.py
```

交互流程：从服务端候选目录展示缩略图 -> 勾选若干张（最多 8 张）-> 点「确定开始」-> 后端逐张推理 -> 页面展示带框结果图与检测明细。

## 目录结构

```text
traffic_detect_web/
├── app.py                  # Flask 应用（路由 + 启动）
├── detector.py             # YOLOv5 推理封装
├── config.py               # 路径、阈值、设备等配置
├── requirements.txt
├── templates/index.html
├── static/{style.css, app.js}
├── models/                 # YOLOv5 推理运行时（最小 models 子集）
├── utils/                  # YOLOv5 推理运行时（最小 utils 子集）
├── weights/best.pt         # 默认交通检测权重
├── candidates/             # 候选图片
└── outputs/                # 结果图输出（运行时生成）
```

本项目已经摆脱对外部源码目录的依赖；`models/`、`utils/` 只保留 Web 推理链路需要的运行时文件，不包含训练脚本、导出入口、分类/分割入口或 WBF 多模型融合流程。

## 安装

```bash
cd traffic_detect_web
pip install -r requirements.txt
```

建议使用 Python 3.8+。如果需要 GPU 推理，请按本机 CUDA 版本安装匹配的 `torch` 和 `torchvision`。

## 配置

默认配置位于 `config.py`：

- `WEIGHTS`：默认 `weights/best.pt`。可用环境变量 `TRAFFIC_WEIGHTS` 临时覆盖。
- `CANDIDATES_DIR`：默认 `candidates/`。可用环境变量 `TRAFFIC_CANDIDATES_DIR` 覆盖。
- `OUTPUTS_DIR`：默认 `outputs/`。可用环境变量 `TRAFFIC_OUTPUTS_DIR` 覆盖。
- `IMG_SIZE=640`、`CONF_THRES=0.25`、`IOU_THRES=0.45`：对应原检测命令的图片尺寸和阈值。
- `DEVICE=""`：自动选择；也可设为 `"cpu"` 或 `"0"`。

## 准备候选图片

把测试图片放进 `candidates/` 目录，支持 `.jpg/.jpeg/.png/.bmp/.webp`。项目默认带有两张示例图，便于启动后直接验证页面和推理流程。

## 运行

```bash
python app.py
```

浏览器打开 [http://127.0.0.1:5000](http://127.0.0.1:5000)。

- 首页显示候选画廊，点击缩略图勾选；
- 点「确定开始」运行检测（首次会加载模型，需几秒）；
- 结果区展示每张图的「原图 / 结果图」、检出目标数、推理耗时与类别置信度列表。

## 说明

- 单进程懒加载模型：首次推理时加载一次，之后复用。
- 后端对所选文件名做了校验，仅允许候选目录内的图片，避免路径穿越。
- 本 Demo 只做图片检测，不含训练、导出、视频流、分割/分类入口或 WBF 多模型融合。
