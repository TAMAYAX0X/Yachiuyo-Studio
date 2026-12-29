# -*- coding: utf-8 -*-
"""
八千代 AI 绘卷工坊 · 国内直连高速多线程断点续传模型下载器 (ModelScope 魔搭直连)
- 强制绕过系统代理，纯国内直连阿里云/魔搭 CDN，不消耗代理流量
- 12 线程动态分片并发下载 + 断点续传 + 自动重试 + 完整性校验
- 实时写入 D:\huoban\data\model_download_status.json 供八千代工坊 UI 显示进度
"""
import os
import sys
import json
import time
import threading
import urllib.request
import urllib.parse
from concurrent.futures import ThreadPoolExecutor

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATUS_FILE = os.path.join(BASE_DIR, "data", "model_download_status.json")
COMFY_DIR = os.environ.get("COMFYUI_DIR") or (sys.argv[1] if len(sys.argv) > 1 else os.path.join(BASE_DIR, "ComfyUI"))
CHUNK_SIZE = 8 * 1024 * 1024  # 每个并发分片 8MB
MAX_WORKERS = 12
RETRIES = 6

# 双模型顶配清单（全部放入 D:\ComfyUI\models\ 原生目录，先下二次元神模，再下 Z-Image-Turbo 三件套）
DOWNLOAD_TASKS = [
    {
        "id": "wai_v16",
        "group": "anime_wai",
        "label": "WAI-Illustrious v16 (二次元画质巅峰)",
        "repo": "QWQ114514123/WAI-illustrious-SDXL-v16",
        "repo_path": "waiIllustriousSDXL_v160.safetensors",
        "dest": os.path.join(COMFY_DIR, "models", "checkpoints", "waiIllustriousSDXL_v160.safetensors"),
    },
    {
        "id": "z_vae",
        "group": "z_image_turbo",
        "label": "Z-Image-Turbo VAE (ae.safetensors)",
        "repo": "Comfy-Org/z_image_turbo",
        "repo_path": "split_files/vae/ae.safetensors",
        "dest": os.path.join(COMFY_DIR, "models", "vae", "ae.safetensors"),
    },
    {
        "id": "z_clip",
        "group": "z_image_turbo",
        "label": "Z-Image-Turbo 中文语言编码器 (Qwen3-4B)",
        "repo": "Comfy-Org/z_image_turbo",
        "repo_path": "split_files/text_encoders/qwen_3_4b.safetensors",
        "dest": os.path.join(COMFY_DIR, "models", "text_encoders", "qwen_3_4b.safetensors"),
    },
    {
        "id": "z_unet",
        "group": "z_image_turbo",
        "label": "Z-Image-Turbo 6B 主模型 (BF16 全精度)",
        "repo": "Comfy-Org/z_image_turbo",
        "repo_path": "split_files/diffusion_models/z_image_turbo_bf16.safetensors",
        "dest": os.path.join(COMFY_DIR, "models", "diffusion_models", "z_image_turbo_bf16.safetensors"),
    },
]


def make_direct_opener():
    """构建绕过所有代理的直连 opener"""
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    opener.addheaders = [
        ("User-Agent", "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"),
        ("Accept", "*/*"),
    ]
    return opener


def resolve_modelscope_file(repo: str, repo_path: str):
    """通过 ModelScope API 拿到最终 CDN URL 与精确文件字节数"""
    opener = make_direct_opener()
    # 先从文件列表 API 获取精确大小
    api_url = (
        f"https://www.modelscope.cn/api/v1/models/{repo}/repo/files"
        f"?Revision=master&Recursive=True"
    )
    expected_size = 0
    with opener.open(api_url, timeout=20) as r:
        data = json.loads(r.read().decode("utf-8"))
        for f in (data.get("Data") or {}).get("Files") or []:
            if f.get("Path") == repo_path:
                expected_size = int(f.get("Size") or 0)
                break

    # 再发一个 1 字节 Range 请求获取重定向后的真实直连 CDN 地址
    dl_url = (
        f"https://www.modelscope.cn/api/v1/models/{repo}/repo"
        f"?Revision=master&FilePath={urllib.parse.quote(repo_path)}"
    )
    req = urllib.request.Request(dl_url, headers={"Range": "bytes=0-0"})
    with opener.open(req, timeout=20) as r:
        real_url = r.geturl()
        cr = r.headers.get("Content-Range", "")
        if "/" in cr and expected_size == 0:
            try:
                expected_size = int(cr.split("/")[-1])
            except Exception:
                pass
    return real_url, expected_size


def write_status(state: dict):
    try:
        os.makedirs(os.path.dirname(STATUS_FILE), exist_ok=True)
        tmp = STATUS_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(state, f, ensure_ascii=False, indent=2)
        os.replace(tmp, STATUS_FILE)
    except Exception:
        pass


def download_file_multithread(task: dict, global_state: dict):
    dest = task["dest"]
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    part_path = dest + ".part"
    meta_path = dest + ".meta.json"

    print(f"\n[准备] {task['label']} -> {dest}", flush=True)
    real_url, total_size = resolve_modelscope_file(task["repo"], task["repo_path"])
    if total_size <= 0:
        raise RuntimeError(f"无法获取文件大小: {task['repo']}/{task['repo_path']}")

    # 已完整存在则直接跳过
    if os.path.exists(dest) and os.path.getsize(dest) == total_size:
        print(f"[跳过] 已存在完整文件 ({total_size/1024**3:.2f} GB): {dest}", flush=True)
        return True

    num_chunks = (total_size + CHUNK_SIZE - 1) // CHUNK_SIZE
    done_chunks = set()

    # 读取断点续传元数据
    if os.path.exists(part_path) and os.path.exists(meta_path):
        try:
            with open(meta_path, "r", encoding="utf-8") as mf:
                meta = json.load(mf)
            if meta.get("total_size") == total_size and meta.get("chunk_size") == CHUNK_SIZE:
                done_chunks = set(meta.get("done_chunks", []))
        except Exception:
            done_chunks = set()

    # 预分配或打开 .part 文件
    if not os.path.exists(part_path) or os.path.getsize(part_path) != total_size:
        with open(part_path, "wb") as f:
            f.seek(total_size - 1)
            f.write(b"\0")
        done_chunks = set()

    pending = [i for i in range(num_chunks) if i not in done_chunks]
    already_bytes = sum(
        min(CHUNK_SIZE, total_size - i * CHUNK_SIZE) for i in done_chunks
    )
    print(
        f"[直连开始] 总计 {total_size/1024**3:.2f} GB | 分片 {len(done_chunks)}/{num_chunks} 已完成 | CDN: {real_url.split('/')[2]}",
        flush=True,
    )

    lock = threading.Lock()
    state_bytes = {"done": already_bytes, "session_bytes": 0, "url": real_url}
    t_start = time.time()
    last_print = [0.0]
    url_refresh_lock = threading.Lock()
    last_url_refresh = [time.time()]

    def refresh_cdn_url():
        with url_refresh_lock:
            if time.time() - last_url_refresh[0] < 10:
                return state_bytes["url"]
            try:
                new_url, _ = resolve_modelscope_file(task["repo"], task["repo_path"])
                state_bytes["url"] = new_url
                last_url_refresh[0] = time.time()
                return new_url
            except Exception:
                return state_bytes["url"]

    def save_meta():
        try:
            tmp_m = meta_path + ".tmp"
            with open(tmp_m, "w", encoding="utf-8") as mf:
                json.dump(
                    {
                        "total_size": total_size,
                        "chunk_size": CHUNK_SIZE,
                        "done_chunks": sorted(done_chunks),
                    },
                    mf,
                )
            os.replace(tmp_m, meta_path)
        except Exception:
            pass

    def report_progress(force=False):
        now = time.time()
        if not force and now - last_print[0] < 1.2:
            return
        last_print[0] = now
        elapsed = max(now - t_start, 0.1)
        speed_mbs = (state_bytes["session_bytes"] / 1024 / 1024) / elapsed
        pct = min(100.0, state_bytes["done"] * 100.0 / total_size)
        remain_mb = max(0.0, (total_size - state_bytes["done"]) / 1024 / 1024)
        eta_s = int(remain_mb / speed_mbs) if speed_mbs > 0.05 else 0

        global_state["current_file"] = task["label"]
        global_state["current_id"] = task["id"]
        global_state["current_group"] = task["group"]
        global_state["file_done_gb"] = round(state_bytes["done"] / 1024**3, 3)
        global_state["file_total_gb"] = round(total_size / 1024**3, 3)
        global_state["file_pct"] = round(pct, 1)
        global_state["speed_mbs"] = round(speed_mbs, 2)
        global_state["eta_seconds"] = eta_s
        global_state["updated_at"] = now
        write_status(global_state)
        print(
            f"  -> {task['id']}: {pct:5.1f}% ({state_bytes['done']/1024**3:.2f}/{total_size/1024**3:.2f} GB) | {speed_mbs:.2f} MB/s | ETA {eta_s//60}m{eta_s%60:02d}s",
            flush=True,
        )

    def fetch_chunk(idx: int):
        start = idx * CHUNK_SIZE
        end = min(total_size - 1, start + CHUNK_SIZE - 1)
        expected_len = end - start + 1
        opener = make_direct_opener()

        for attempt in range(RETRIES):
            try:
                cur_url = state_bytes["url"]
                req = urllib.request.Request(
                    cur_url, headers={"Range": f"bytes={start}-{end}"}
                )
                buf = bytearray()
                with opener.open(req, timeout=35) as r:
                    while True:
                        part = r.read(256 * 1024)
                        if not part:
                            break
                        buf.extend(part)
                        with lock:
                            state_bytes["done"] += len(part)
                            state_bytes["session_bytes"] += len(part)
                            report_progress()
                if len(buf) != expected_len:
                    # 回退已统计的残片字节并重试
                    with lock:
                        state_bytes["done"] -= len(buf)
                        state_bytes["session_bytes"] -= len(buf)
                    raise IOError(f"分片长度不匹配: {len(buf)} != {expected_len}")

                with open(part_path, "r+b") as wf:
                    wf.seek(start)
                    wf.write(buf)

                with lock:
                    done_chunks.add(idx)
                    if len(done_chunks) % 4 == 0:
                        save_meta()
                return True
            except Exception as e:
                if attempt >= 1:
                    refresh_cdn_url()
                if attempt == RETRIES - 1:
                    raise RuntimeError(f"分片 {idx} 下载失败: {e}")
                time.sleep(1.5 * (attempt + 1))

    report_progress(force=True)
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as ex:
        futs = [ex.submit(fetch_chunk, i) for i in pending]
        for fut in futs:
            fut.result()

    save_meta()
    report_progress(force=True)

    # 校验并原子落盘
    if os.path.getsize(part_path) != total_size:
        raise RuntimeError("最终文件大小校验失败！")
    os.replace(part_path, dest)
    if os.path.exists(meta_path):
        try:
            os.remove(meta_path)
        except Exception:
            pass
    print(f"[完成] {task['label']} 已完整落盘 -> {dest}", flush=True)
    return True


def main():
    only_ids = set(sys.argv[1:]) if len(sys.argv) > 1 else None
    tasks = [t for t in DOWNLOAD_TASKS if (not only_ids or t["id"] in only_ids)]

    global_state = {
        "running": True,
        "source": "ModelScope 魔搭国内直连 CDN (免代理)",
        "total_tasks": len(tasks),
        "completed_tasks": 0,
        "completed_ids": [],
        "current_file": "",
        "current_id": "",
        "current_group": "",
        "file_done_gb": 0.0,
        "file_total_gb": 0.0,
        "file_pct": 0.0,
        "speed_mbs": 0.0,
        "eta_seconds": 0,
        "error": "",
        "updated_at": time.time(),
    }
    write_status(global_state)

    try:
        for t in tasks:
            download_file_multithread(t, global_state)
            global_state["completed_tasks"] += 1
            global_state["completed_ids"].append(t["id"])
            global_state["updated_at"] = time.time()
            write_status(global_state)

        global_state["running"] = False
        global_state["current_file"] = "全部双模型已下载完成！"
        global_state["file_pct"] = 100.0
        global_state["eta_seconds"] = 0
        global_state["updated_at"] = time.time()
        write_status(global_state)
        print("\n=== 全部模型下载校验完成！ ===", flush=True)
    except Exception as e:
        global_state["running"] = False
        global_state["error"] = str(e)
        global_state["updated_at"] = time.time()
        write_status(global_state)
        print(f"\n[ERROR] 下载中断: {e}", flush=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
