#!/usr/bin/env python3
"""scripts/gh_cpu_train_rvc.py — تدريب صوت RVC v2 (48kHz) على CPU في GitHub Actions مع حماية الوقت."""
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
import zipfile
from pathlib import Path
import numpy as np
import faiss


def sh(cmd: str, cwd: Path | None = None, check: bool = True):
    print(f"\n$ {cmd}", flush=True)
    p = subprocess.run(cmd, shell=True, cwd=str(cwd) if cwd else None, text=True)
    if check and p.returncode != 0:
        raise RuntimeError(f"Command failed ({p.returncode}): {cmd}")


def patch_rvc_for_cpu(rvc: Path):
    """يهيئ سكريبتات RVC 2.2.231006 للعمل بسلاسة على CPU و PyTorch 2.x بدون أخطاء cuda أو nccl أو av."""
    for pyf in rvc.rglob("*.py"):
        txt = pyf.read_text(encoding="utf-8", errors="ignore")
        orig = txt
        if "torch.load(" in txt and "weights_only" not in txt:
            txt = txt.replace('map_location="cpu")', 'map_location="cpu", weights_only=False)')
            txt = txt.replace("map_location='cpu')", "map_location='cpu', weights_only=False)")
        if pyf.name == "train.py":
            txt = txt.replace("n_gpus = torch.cuda.device_count()", "n_gpus = max(1, torch.cuda.device_count())")
            txt = txt.replace('"nccl"', '"gloo"').replace("'nccl'", "'gloo'")
            txt = txt.replace('init_method="env://"', 'init_method="env://?use_libuv=False"')
            txt = txt.replace("init_method='env://'", "init_method='env://?use_libuv=False'")
            txt = txt.replace("torch.cuda.set_device(rank)", "if torch.cuda.is_available(): torch.cuda.set_device(rank)")
            txt = re.sub(r"\.cuda\([^)]*\)", "", txt)
            txt = re.sub(r"device_ids\s*=\s*\[[^\]]*\]\s*,?\s*", "", txt)
            txt = re.sub(r"num_workers\s*=\s*\d+", "num_workers=0", txt)
            txt = re.sub(r"prefetch_factor\s*=\s*\d+", "prefetch_factor=None", txt)
            txt = txt.replace("persistent_workers=True", "persistent_workers=False")
            txt = txt.replace("pin_memory=True", "pin_memory=False")
        if pyf.name == "extract_f0_rmvpe.py":
            txt = txt.replace('"cuda:%s" % i_gpu', '"cpu"').replace("'cuda:%s' % i_gpu", '"cpu"')
            txt = txt.replace('f"cuda:{i_gpu}"', '"cpu"').replace("f'cuda:{i_gpu}'", '"cpu"')
            txt = txt.replace('"cuda:0"', '"cpu"').replace("'cuda:0'", '"cpu"')
            txt = txt.replace('device="cuda"', 'device="cpu"').replace("device='cuda'", "device='cpu'")
        if pyf.name == "audio.py" and pyf.parent.name == "lib":
            txt = r'''import platform
import subprocess
import numpy as np


def clean_path(path_str):
    if platform.system() == "Windows":
        path_str = path_str.replace("/", "\\")
    return path_str.strip(" ").strip('"').strip("\n").strip('"').strip(" ")


def load_audio(file, sr):
    file = clean_path(file)
    cmd = [
        "ffmpeg", "-nostdin", "-threads", "0", "-i", file,
        "-f", "f32le", "-acodec", "pcm_f32le", "-ac", "1", "-ar", str(int(sr)), "pipe:1",
    ]
    out = subprocess.run(cmd, capture_output=True, check=True).stdout
    return np.frombuffer(out, np.float32).flatten()
'''
        if txt != orig:
            pyf.write_text(txt, encoding="utf-8")


def run_train_with_guard(cmd: str, cwd: Path, max_wait_sec: int):
    """يشغّل train.py ويوقفه بلطف قبل انتهاء المهلة ليحفظ آخر وزن ويرفعه."""
    print(f"\n$ {cmd}  [حماية الوقت: {max_wait_sec // 60} دقيقة]", flush=True)
    proc = subprocess.Popen(cmd, shell=True, cwd=str(cwd), start_new_session=True)
    try:
        rc = proc.wait(timeout=max_wait_sec)
        if rc != 0:
            raise RuntimeError(f"Training failed ({rc}): {cmd}")
    except subprocess.TimeoutExpired:
        print("\n⏱️ اقتربت مهلة GitHub — إيقاف التدريب بلطف لأخذ آخر نسخة محفوظة ورفعها...", flush=True)
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
            proc.wait(timeout=10)
        except Exception:
            try:
                os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
            except Exception:
                pass


def main():
    if len(sys.argv) < 2:
        raise SystemExit("Usage: python gh_cpu_train_rvc.py <slug>")
    t_start = time.monotonic()
    slug = sys.argv[1].strip().lower()
    epochs = int(os.getenv("RVC_TRAIN_EPOCHS", "20"))
    max_job_min = int(os.getenv("RVC_MAX_JOB_MINUTES", "318"))
    repo = os.getenv("GITHUB_REPOSITORY", "qamarsyria/malak-factory")

    work = Path("/tmp/rvc_cpu_work")
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)

    ds_zip = work / "datasets.zip"
    ds_dir = work / "ds"
    sh(f"wget --tries=3 --timeout=30 -q https://github.com/{repo}/releases/download/temp-rvc-ds/datasets.zip -O {ds_zip}")
    with zipfile.ZipFile(ds_zip, "r") as zf:
        zf.extractall(ds_dir)

    rvc = work / "rvc"
    sh(f"git clone --branch 2.2.231006 --depth 1 https://github.com/RVC-Project/Retrieval-based-Voice-Conversion-WebUI.git {rvc}")
    patch_rvc_for_cpu(rvc)
    os.environ["TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD"] = "1"
    os.environ["USE_LIBUV"] = "0"
    os.environ["OMP_NUM_THREADS"] = "4"
    os.environ["MKL_NUM_THREADS"] = "4"

    (rvc / "assets" / "hubert").mkdir(parents=True, exist_ok=True)
    (rvc / "assets" / "rmvpe").mkdir(parents=True, exist_ok=True)
    (rvc / "assets" / "pretrained_v2").mkdir(parents=True, exist_ok=True)
    sh(f"wget --tries=3 -q https://huggingface.co/lj1995/VoiceConversionWebUI/resolve/main/hubert_base.pt -O {rvc}/assets/hubert/hubert_base.pt")
    sh(f"wget --tries=3 -q https://huggingface.co/lj1995/VoiceConversionWebUI/resolve/main/rmvpe.pt -O {rvc}/assets/rmvpe/rmvpe.pt")
    sh(f"wget --tries=3 -q https://huggingface.co/lj1995/VoiceConversionWebUI/resolve/main/pretrained_v2/f0G48k.pth -O {rvc}/assets/pretrained_v2/f0G48k.pth")
    sh(f"wget --tries=3 -q https://huggingface.co/lj1995/VoiceConversionWebUI/resolve/main/pretrained_v2/f0D48k.pth -O {rvc}/assets/pretrained_v2/f0D48k.pth")
    shutil.copy2(rvc / "assets/rmvpe/rmvpe.pt", rvc / "rmvpe.pt")
    shutil.copy2(rvc / "assets/hubert/hubert_base.pt", rvc / "hubert_base.pt")

    v_dir = ds_dir / slug
    if not v_dir.exists() or not list(v_dir.glob("*.wav")):
        v_dir = next((p.parent for p in ds_dir.rglob("*.wav") if p.parent.name.lower() == slug), None)
    if not v_dir:
        raise RuntimeError(f"❌ لم توجد ملفات {slug}")

    exp = rvc / "logs" / slug
    gt, w16, ft, f0, f0n = exp / "0_gt_wavs", exp / "1_16k_wavs", exp / "3_feature768", exp / "2a_f0", exp / "2b-f0nsf"
    gt.mkdir(parents=True, exist_ok=True)
    w16.mkdir(parents=True, exist_ok=True)

    from scipy.io import wavfile
    wav_files = sorted(v_dir.glob("*.wav"))
    print(f"🎙️ تجهيز {len(wav_files)} مقطع لصوت {slug}...", flush=True)
    for i, wf in enumerate(wav_files):
        nm = f"0_{i:04d}"
        for sr, out_d in ((48000, gt), (16000, w16)):
            raw_b = subprocess.run(
                ["ffmpeg", "-y", "-loglevel", "error", "-i", str(wf), "-ar", str(sr), "-ac", "1", "-f", "f32le", "pipe:1"],
                capture_output=True, check=True,
            ).stdout
            arr = np.frombuffer(raw_b, np.float32).copy()
            mx = float(np.abs(arr).max()) if arr.size else 0.0
            if mx > 0:
                arr = arr / mx * 0.95 if mx > 1.0 else (arr / mx * (0.95 * 0.8)) + (0.2 * arr)
            wavfile.write(str(out_d / f"{nm}.wav"), sr, arr.astype(np.float32))

    sh(f"{sys.executable} infer/modules/train/extract/extract_f0_rmvpe.py 1 0 0 {exp} False", cwd=rvc)
    sh(f"{sys.executable} infer/modules/train/extract_feature_print.py cpu 1 0 0 {exp} v2 False", cwd=rvc)

    names = sorted({p.stem for p in gt.glob("*.wav")} & {p.stem for p in ft.glob("*.npy")} & {p.name[:-8] for p in f0.glob("*.wav.npy")} & {p.name[:-8] for p in f0n.glob("*.wav.npy")})
    if not names:
        raise RuntimeError(f"❌ لا توجد ميزات مستخرجة لـ {slug}")
    lines = [f"{gt}/{n}.wav|{ft}/{n}.npy|{f0}/{n}.wav.npy|{f0n}/{n}.wav.npy|0" for n in names]
    if (rvc / "logs/mute/0_gt_wavs/mute48k.wav").exists():
        lines.append(f"{rvc}/logs/mute/0_gt_wavs/mute48k.wav|{rvc}/logs/mute/3_feature768/mute.npy|{rvc}/logs/mute/2a_f0/mute.wav.npy|{rvc}/logs/mute/2b-f0nsf/mute.wav.npy|0")
    (exp / "filelist.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")

    cfg_src = rvc / "configs/v2/48k.json"
    cfg_data = json.loads((cfg_src if cfg_src.exists() else rvc / "configs/48k.json").read_text(encoding="utf-8"))
    cfg_data["train"]["fp16_run"] = False
    (exp / "config.json").write_text(json.dumps(cfg_data, indent=2), encoding="utf-8")

    remaining_sec = max(600, int(max_job_min * 60 - (time.monotonic() - t_start)))
    print(f"🔥 بدء تدريب {slug} ({epochs} epoch | حفظ كل 3 epoch)...", flush=True)
    train_cmd = (
        f"{sys.executable} infer/modules/train/train.py -e {slug} -sr 48k -f0 1 -bs 4 -g 0 "
        f"-te {epochs} -se 3 -pg assets/pretrained_v2/f0G48k.pth -pd assets/pretrained_v2/f0D48k.pth "
        f"-l 1 -c 0 -sw 1 -v v2"
    )
    run_train_with_guard(train_cmd, cwd=rvc, max_wait_sec=remaining_sec)

    out_dir = Path("trained_out")
    out_dir.mkdir(parents=True, exist_ok=True)
    w_cands = sorted((rvc / "assets/weights").glob(f"{slug}*.pth"), key=lambda p: p.stat().st_mtime)
    if not w_cands:
        raise RuntimeError(f"❌ لم يتم توليد ملف .pth لـ {slug}")
    print(f"📦 اعتماد أحدث وزن محفوظ: {w_cands[-1].name}", flush=True)
    shutil.copy2(w_cands[-1], out_dir / f"g_{slug}.pth")

    npys = [np.load(str(p)) for p in sorted(ft.glob("*.npy"))]
    big = np.concatenate(npys, 0).astype("float32")
    np.random.shuffle(big)
    n_ivf = min(int(16 * np.sqrt(big.shape[0])), max(1, big.shape[0] // 39))
    if n_ivf >= 4 and big.shape[0] >= n_ivf * 4:
        idx = faiss.index_factory(768, f"IVF{n_ivf},Flat")
        faiss.extract_index_ivf(idx).nprobe = 1
        idx.train(big)
    else:
        idx = faiss.IndexFlatL2(768)
    idx.add(big)
    faiss.write_index(idx, str(out_dir / f"g_{slug}.index"))
    print(f"✅ اكتمل التدريب بنجاح: g_{slug}.pth + g_{slug}.index", flush=True)


if __name__ == "__main__":
    main()
