# -*- coding: utf-8 -*-
"""Flask 应用：候选画廊 + 选图推理 + 结果展示。"""

import os

from flask import Flask, abort, jsonify, render_template, request, send_from_directory

import config

app = Flask(__name__)

# Detector 单例，懒加载（首次推理时才加载 torch + 模型）
_detector = None


def get_detector():
    global _detector
    if _detector is None:
        from detector import Detector

        _detector = Detector()
    return _detector


def list_candidates():
    """扫描候选目录，返回合法图片文件名列表。"""
    if not os.path.isdir(config.CANDIDATES_DIR):
        return []
    names = []
    for fn in sorted(os.listdir(config.CANDIDATES_DIR)):
        ext = os.path.splitext(fn)[1].lower()
        if ext in config.ALLOWED_EXT and os.path.isfile(os.path.join(config.CANDIDATES_DIR, fn)):
            names.append(fn)
    return names


def safe_candidate_path(name):
    """校验文件名只在候选目录内，防路径穿越。返回绝对路径或 None。"""
    if not name or name != os.path.basename(name):
        return None
    if os.path.splitext(name)[1].lower() not in config.ALLOWED_EXT:
        return None
    path = os.path.join(config.CANDIDATES_DIR, name)
    if not os.path.isfile(path):
        return None
    return path


@app.route("/")
def index():
    return render_template("index.html", max_candidates=config.MAX_CANDIDATES)


@app.route("/api/candidates")
def api_candidates():
    return jsonify({"images": list_candidates(), "max": config.MAX_CANDIDATES})


@app.route("/candidates/<path:name>")
def serve_candidate(name):
    if safe_candidate_path(name) is None:
        abort(404)
    return send_from_directory(config.CANDIDATES_DIR, name)


@app.route("/outputs/<path:name>")
def serve_output(name):
    if name != os.path.basename(name):
        abort(404)
    return send_from_directory(config.OUTPUTS_DIR, name)


@app.route("/api/detect", methods=["POST"])
def api_detect():
    data = request.get_json(silent=True) or {}
    images = data.get("images", [])
    if not isinstance(images, list) or not images:
        return jsonify({"error": "请至少选择一张图片"}), 400
    if len(images) > config.MAX_CANDIDATES:
        return jsonify({"error": f"一次最多选择 {config.MAX_CANDIDATES} 张"}), 400

    paths = []
    for name in images:
        p = safe_candidate_path(name)
        if p is None:
            return jsonify({"error": f"非法或不存在的文件：{name}"}), 400
        paths.append(p)

    try:
        detector = get_detector()
    except Exception as e:
        return jsonify({"error": f"模型加载失败：{e}"}), 500

    results = detector.detect(paths)
    return jsonify({"results": results})


if __name__ == "__main__":
    print("[*] 启动 http://127.0.0.1:5000  （首次推理会加载模型，请稍候）")
    app.run(host="127.0.0.1", port=5000, debug=False)
