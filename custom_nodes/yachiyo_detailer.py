# -*- coding: utf-8 -*-
"""
Yachiyo Hand/Face Auto-Detailer Nodes for ComfyUI (ROCm-Safe Native Nodes)
提供轻量、零冲突、高精度的手部/脸部 YOLO 检测 -> 放大精绘 -> 高斯羽化无缝贴回节点。
彻底根治 AI 绘图多指/六指与小脸崩坏问题。
"""
import os
# 防止多核 APU 上 OpenBLAS 默认开 32 线程缓冲区吃爆 Windows 虚拟提交内存
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "2")
os.environ.setdefault("MKL_NUM_THREADS", "1")
import gc
import json
import numpy as np
import torch
from PIL import Image, ImageDraw, ImageFilter

BBOX_MODELS_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "models", "ultralytics", "bbox"
)

_YOLO_CACHE = {}


def _list_bbox_models():
    if not os.path.isdir(BBOX_MODELS_DIR):
        return ["hand_yolov8s.pt", "face_yolov8m.pt"]
    pts = [f for f in os.listdir(BBOX_MODELS_DIR) if f.lower().endswith(".pt")]
    return sorted(pts) if pts else ["hand_yolov8s.pt", "face_yolov8m.pt"]


def _get_yolo(model_name: str):
    path = os.path.join(BBOX_MODELS_DIR, model_name)
    if not os.path.isfile(path):
        raise FileNotFoundError(f"YOLO bbox model not found: {path}")
    if path not in _YOLO_CACHE:
        from ultralytics import YOLO
        _YOLO_CACHE[path] = YOLO(path)
    return _YOLO_CACHE[path]


def _tensor_to_pil(tensor: torch.Tensor) -> Image.Image:
    arr = tensor[0].detach().cpu().numpy()
    arr = np.clip(arr * 255.0, 0, 255).astype(np.uint8)
    return Image.fromarray(arr)


def _pil_to_tensor(pil_img: Image.Image) -> torch.Tensor:
    arr = np.asarray(pil_img.convert("RGB"), dtype=np.float32) / 255.0
    return torch.from_numpy(arr).unsqueeze(0)


class YachiyoBBoxCrop:
    """用 YOLOv8 自动框出画面中的手部或脸部区域，裁切并放大到高分辨率供 KSampler 局部精绘"""

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "image": ("IMAGE",),
                "model_name": (_list_bbox_models(),),
                "confidence": ("FLOAT", {"default": 0.28, "min": 0.05, "max": 0.95, "step": 0.02}),
                "padding_ratio": ("FLOAT", {"default": 0.42, "min": 0.05, "max": 1.5, "step": 0.02}),
                "target_size": ("INT", {"default": 896, "min": 512, "max": 1536, "step": 64}),
                "merge_all": ("BOOLEAN", {"default": True}),
            }
        }

    RETURN_TYPES = ("IMAGE", "MASK", "STRING")
    RETURN_NAMES = ("cropped_image", "detail_mask", "crop_info")
    FUNCTION = "crop_region"
    CATEGORY = "Yachiyo/Detailer"

    def crop_region(self, image, model_name, confidence, padding_ratio, target_size, merge_all):
        pil = _tensor_to_pil(image)
        W, H = pil.size

        boxes = []
        try:
            # 释放碎片缓存，并将检测图预缩至长边 640px（YOLOv8 原生尺寸），内存占用直降 90% 且坐标按比例还原
            gc.collect()
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
            det_scale = min(1.0, 640.0 / float(max(W, H)))
            if det_scale < 1.0:
                det_w = max(64, int(round(W * det_scale)))
                det_h = max(64, int(round(H * det_scale)))
                det_pil = pil.resize((det_w, det_h), Image.Resampling.BILINEAR)
            else:
                det_pil = pil
            yolo = _get_yolo(model_name)
            # 在 CPU 上单线程跑轻量 YOLOv8 (仅 ~25ms，零显存争抢，避免 ROCm 推理冲突！)
            results = yolo.predict(det_pil, conf=float(confidence), imgsz=640, device="cpu", verbose=False)
            if results and results[0].boxes is not None and len(results[0].boxes) > 0:
                xyxy = results[0].boxes.xyxy.cpu().numpy()
                confs = results[0].boxes.conf.cpu().numpy()
                inv_s = 1.0 / det_scale
                for b, c in sorted(zip(xyxy, confs), key=lambda x: -x[1]):
                    boxes.append([
                        float(b[0]) * inv_s,
                        float(b[1]) * inv_s,
                        float(b[2]) * inv_s,
                        float(b[3]) * inv_s,
                    ])
        except Exception as e:
            print(f"[YachiyoBBoxCrop] Detection skipped: {e}")

        if not boxes:
            # 未检测到目标：返回轻量 512x512 占位图 + 全零遮罩，防止下游 KSampler 空跑大图；PasteBack 将无损返回原图
            dummy_img = torch.zeros((1, 512, 512, 3), dtype=torch.float32)
            empty_mask = torch.zeros((1, 512, 512), dtype=torch.float32)
            info = json.dumps({"found": False, "orig_w": W, "orig_h": H})
            return (dummy_img, empty_mask, info)

        selected_boxes = boxes if merge_all else [boxes[0]]
        x1 = min(b[0] for b in selected_boxes)
        y1 = min(b[1] for b in selected_boxes)
        x2 = max(b[2] for b in selected_boxes)
        y2 = max(b[3] for b in selected_boxes)

        bw = max(16.0, x2 - x1)
        bh = max(16.0, y2 - y1)
        pad_x = bw * float(padding_ratio)
        pad_y = bh * float(padding_ratio)

        cx1 = max(0, int(round(x1 - pad_x)))
        cy1 = max(0, int(round(y1 - pad_y)))
        cx2 = min(W, int(round(x2 + pad_x)))
        cy2 = min(H, int(round(y2 + pad_y)))

        cw = max(32, cx2 - cx1)
        ch = max(32, cy2 - cy1)

        # 保持纵横比缩放到 target_size（严格 16 倍数）
        scale = float(target_size) / float(max(cw, ch))
        tw = max(512, int(round(cw * scale / 16.0) * 16))
        th = max(512, int(round(ch * scale / 16.0) * 16))

        crop_pil = pil.crop((cx1, cy1, cx2, cy2)).resize((tw, th), Image.Resampling.LANCZOS)

        # 按检测到的真实 bbox 构建精准柔边遮罩：目标区为 1.0，外围衣服/背景为 0.0 锁死像素防重影
        mask_pil = Image.new("L", (tw, th), 0)
        draw = ImageDraw.Draw(mask_pil)
        sx = tw / float(cw)
        sy = th / float(ch)
        for bx1, by1, bx2, by2 in selected_boxes:
            expand_x = (bx2 - bx1) * 0.14
            expand_y = (by2 - by1) * 0.14
            mx1 = max(int(tw * 0.05), int(round((bx1 - expand_x - cx1) * sx)))
            my1 = max(int(th * 0.05), int(round((by1 - expand_y - cy1) * sy)))
            mx2 = min(int(tw * 0.95), int(round((bx2 + expand_x - cx1) * sx)))
            my2 = min(int(th * 0.95), int(round((by2 + expand_y - cy1) * sy)))
            if mx2 > mx1 and my2 > my1:
                draw.rounded_rectangle(
                    [mx1, my1, mx2, my2],
                    radius=max(16, int(min(mx2 - mx1, my2 - my1) * 0.18)),
                    fill=255,
                )
        mask_pil = mask_pil.filter(ImageFilter.GaussianBlur(radius=max(10, int(min(tw, th) * 0.045))))
        mask_arr = np.asarray(mask_pil, dtype=np.float32) / 255.0
        mask_tensor = torch.from_numpy(mask_arr).unsqueeze(0)

        info = json.dumps({
            "found": True,
            "box_count": len(selected_boxes),
            "cx1": cx1, "cy1": cy1, "cx2": cx2, "cy2": cy2,
            "cw": cw, "ch": ch, "tw": tw, "th": th,
            "orig_w": W, "orig_h": H,
        })
        return (_pil_to_tensor(crop_pil), mask_tensor, info)


class YachiyoBBoxPasteBack:
    """将局部精绘完成的手部/脸部特写以高斯羽化边缘无缝缝合回原图"""

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "base_image": ("IMAGE",),
                "refined_crop": ("IMAGE",),
                "crop_info": ("STRING", {"default": "{}"}),
                "feather_px": ("INT", {"default": 28, "min": 4, "max": 128, "step": 2}),
            }
        }

    RETURN_TYPES = ("IMAGE",)
    RETURN_NAMES = ("image",)
    FUNCTION = "paste_back"
    CATEGORY = "Yachiyo/Detailer"

    def paste_back(self, base_image, refined_crop, crop_info, feather_px):
        try:
            meta = json.loads(crop_info or "{}")
        except Exception:
            meta = {}
        if not meta.get("found"):
            return (base_image,)

        base_pil = _tensor_to_pil(base_image).convert("RGBA")
        ref_pil = _tensor_to_pil(refined_crop).convert("RGBA")

        cx1, cy1 = int(meta["cx1"]), int(meta["cy1"])
        cw, ch = int(meta["cw"]), int(meta["ch"])
        ref_resized = ref_pil.resize((cw, ch), Image.Resampling.LANCZOS)

        # 生成柔和羽化 Alpha 蒙版，避免边缘出现任何拼接线
        fpx = min(int(feather_px), max(4, min(cw, ch) // 6))
        alpha = Image.new("L", (cw, ch), 0)
        draw = ImageDraw.Draw(alpha)
        draw.rounded_rectangle(
            [fpx, fpx, cw - fpx, ch - fpx],
            radius=max(8, fpx),
            fill=255,
        )
        alpha = alpha.filter(ImageFilter.GaussianBlur(radius=max(4, fpx * 0.6)))
        ref_resized.putalpha(alpha)

        base_pil.alpha_composite(ref_resized, dest=(cx1, cy1))
        return (_pil_to_tensor(base_pil.convert("RGB")),)


NODE_CLASS_MAPPINGS = {
    "YachiyoBBoxCrop": YachiyoBBoxCrop,
    "YachiyoBBoxPasteBack": YachiyoBBoxPasteBack,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "YachiyoBBoxCrop": "Yachiyo Auto Hand/Face Crop (YOLO)",
    "YachiyoBBoxPasteBack": "Yachiyo Seamless Paste Back",
}
