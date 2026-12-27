#!/usr/bin/env python3
"""scripts/kaggle_rvc_launcher.py — تدريب بصمات Gemini الـ 4 على Kaggle GPU والاتصال بالتشغيل القائم دون إعادة هدر."""
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
import requests

_REPO_ROOT = Path(__file__).resolve().parent.parent
VOICES = ["alnilam", "orus", "algieba", "charon"]
RELEASE_TAG = "v5.0-gemini-rvc"


def notify_telegram(text: str):
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip() or os.getenv("TELEGRAM_REPORT_CHAT_ID", "").strip()
    if not token or not chat_id:
        return
    try:
        requests.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={"chat_id": chat_id, "text": text[:4000], "disable_web_page_preview": True},
            timeout=20,
        )
    except Exception:
        pass


def setup_kaggle_auth() -> str:
    user = os.getenv("KAGGLE_USERNAME", "").strip()
    tok = (os.getenv("KAGGLE_API_TOKEN") or os.getenv("KAGGLE_KEY") or "").strip()
    if not user or not tok:
        raise RuntimeError("❌ KAGGLE_USERNAME أو KAGGLE_API_TOKEN غير موجود")

    kdir = Path.home() / ".kaggle"
    kdir.mkdir(parents=True, exist_ok=True)
    kjson = kdir / "kaggle.json"
    acc = kdir / "access_token"

    if tok.upper().startswith("KGAT_"):
        kjson.unlink(missing_ok=True)
        os.environ.pop("KAGGLE_KEY", None)
        os.environ["KAGGLE_API_TOKEN"] = tok
        acc.write_text(tok, encoding="utf-8")
        os.chmod(acc, 0o600)
    else:
        acc.unlink(missing_ok=True)
        os.environ.pop("KAGGLE_API_TOKEN", None)
        os.environ["KAGGLE_KEY"] = tok
        kjson.write_text(json.dumps({"username": user, "key": tok}), encoding="utf-8")
        os.chmod(kjson, 0o600)
    return user


def wait_for_dataset_ready(dataset_ref: str):
    print(f"⏳ التحقق من جاهزية Dataset على Kaggle ({dataset_ref})...", flush=True)
    for _ in range(24):
        r = subprocess.run(["kaggle", "datasets", "status", dataset_ref], capture_output=True, text=True)
        out = (r.stdout + r.stderr).lower()
        if "ready" in out:
            print("✅ Dataset جاهز على Kaggle.", flush=True)
            return
        time.sleep(10)


KAGGLE_TRAIN_SCRIPT = '''
import os, glob, shutil, subprocess, sys
from pathlib import Path

def sh(cmd, cwd=None, check=True):
    print(f"\\n$ {cmd}", flush=True)
    p = subprocess.run(cmd, shell=True, cwd=cwd, text=True)
    if check and p.returncode != 0:
        raise RuntimeError(f"Command failed ({p.returncode}): {cmd}")

sh("nvidia-smi", check=False)
sh('pip install -q "pip<24.1" "setuptools<70" wheel')
sh('pip install -q "omegaconf<2.1" "hydra-core<1.1" faiss-cpu praat-parselmouth pyworld torchcrepe tensorboardX')
sh('pip install -q fairseq==0.12.2 || pip install -q git+https://github.com/facebookresearch/fairseq.git')

WORK = Path("/kaggle/working")
RVC = WORK / "rvc"
OUT_DIR = WORK / "trained_out"
OUT_DIR.mkdir(parents=True, exist_ok=True)

if RVC.exists():
    shutil.rmtree(RVC)
sh(f"git clone --depth 1 https://github.com/RVC-Project/Retrieval-based-Voice-Conversion-WebUI.git {RVC}")

for pyf in RVC.rglob("*.py"):
    txt = pyf.read_text(encoding="utf-8", errors="ignore")
    if "torch.load(" in txt and "weights_only" not in txt:
        new_txt = txt.replace('map_location="cpu")', 'map_location="cpu", weights_only=False)')
        pyf.write_text(new_txt, encoding="utf-8")

os.environ["TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD"] = "1"

(RVC / "assets" / "hubert").mkdir(parents=True, exist_ok=True)
(RVC / "assets" / "rmvpe").mkdir(parents=True, exist_ok=True)
(RVC / "assets" / "pretrained_v2").mkdir(parents=True, exist_ok=True)

sh(f"wget -q https://huggingface.co/lj1995/VoiceConversionWebUI/resolve/main/hubert_base.pt -O {RVC}/assets/hubert/hubert_base.pt")
sh(f"wget -q https://huggingface.co/lj1995/VoiceConversionWebUI/resolve/main/rmvpe.pt -O {RVC}/assets/rmvpe/rmvpe.pt")
sh(f"wget -q https://huggingface.co/lj1995/VoiceConversionWebUI/resolve/main/pretrained_v2/f0G48k.pth -O {RVC}/assets/pretrained_v2/f0G48k.pth")
sh(f"wget -q https://huggingface.co/lj1995/VoiceConversionWebUI/resolve/main/pretrained_v2/f0D48k.pth -O {RVC}/assets/pretrained_v2/f0D48k.pth")

DS_ROOT = Path("/kaggle/input/malak-gemini-rvc-datasets")
VOICES = ["alnilam", "orus", "algieba", "charon"]

def find_voice_dir(slug: str) -> Path | None:
    direct = DS_ROOT / slug
    if direct.exists() and list(direct.glob("*.wav")):
        return direct
    for p in DS_ROOT.rglob("*.wav"):
        if p.parent.name.lower() == slug:
            return p.parent
    return None

import numpy as np
import faiss

for slug in VOICES:
    ds_dir = find_voice_dir(slug)
    if not ds_dir:
        print(f"⚠️ لم يتم العثور على بيانات {slug} في {DS_ROOT}", flush=True)
        continue

    print(f"\\n==========================================", flush=True)
    print(f"🚀 بدء تدريب بصمة Gemini: {slug}", flush=True)
    print(f"==========================================", flush=True)

    exp_dir = RVC / "logs" / slug
    exp_dir.mkdir(parents=True, exist_ok=True)

    sh(f"{sys.executable} infer/modules/train/preprocess.py {ds_dir} 48000 4 {exp_dir} False 3.7", cwd=str(RVC))
    sh(f"{sys.executable} infer/modules/train/extract/extract_f0_rmvpe.py 1 0 0 {exp_dir} False", cwd=str(RVC))
    sh(f"{sys.executable} infer/modules/train/extract_feature_print.py cuda:0 1 0 0 {exp_dir} v2 False", cwd=str(RVC))

    gt_dir = exp_dir / "0_gt_wavs"
    feat_dir = exp_dir / "3_feature768"
    f0_dir = exp_dir / "2a_f0"
    f0nsf_dir = exp_dir / "2b-f0nsf"

    names = sorted(
        {p.stem for p in gt_dir.glob("*.wav")}
        & {p.stem for p in feat_dir.glob("*.npy")}
        & {p.name[:-8] for p in f0_dir.glob("*.wav.npy")}
        & {p.name[:-8] for p in f0nsf_dir.glob("*.wav.npy")}
    )
    if not names:
        raise RuntimeError(f"❌ لا توجد ملفات صالحة بعد المعالجة لـ {slug}")

    lines = [
        f"{gt_dir}/{n}.wav|{feat_dir}/{n}.npy|{f0_dir}/{n}.wav.npy|{f0nsf_dir}/{n}.wav.npy|0"
        for n in names
    ]
    mute_wav = RVC / "logs" / "mute" / "0_gt_wavs" / "mute48k.wav"
    if mute_wav.exists():
        lines.append(
            f"{RVC}/logs/mute/0_gt_wavs/mute48k.wav|{RVC}/logs/mute/3_feature768/mute.npy|"
            f"{RVC}/logs/mute/2a_f0/mute.wav.npy|{RVC}/logs/mute/2b-f0nsf/mute.wav.npy|0"
        )
    (exp_dir / "filelist.txt").write_text("\\n".join(lines) + "\\n", encoding="utf-8")

    cfg_src = RVC / "configs" / "v2" / "48k.json"
    if not cfg_src.exists():
        cfg_src = RVC / "configs" / "48k.json"
    shutil.copy2(cfg_src, exp_dir / "config.json")

    sh(
        f"{sys.executable} infer/modules/train/train.py -e {slug} -sr 48k -f0 1 -bs 8 -g 0 "
        f"-te 55 -se 55 -pg assets/pretrained_v2/f0G48k.pth -pd assets/pretrained_v2/f0D48k.pth "
        f"-l 1 -c 1 -sw 1 -v v2",
        cwd=str(RVC),
    )

    w_file = RVC / "assets" / "weights" / f"{slug}.pth"
    if not w_file.exists():
        cands = sorted((RVC / "assets" / "weights").glob(f"{slug}*.pth"))
        if cands:
            w_file = cands[-1]
    if w_file.exists():
        shutil.copy2(w_file, OUT_DIR / f"g_{slug}.pth")
        print(f"✅ تم حفظ الموديل: g_{slug}.pth", flush=True)

    npys = [np.load(str(p)) for p in sorted(feat_dir.glob("*.npy"))]
    big_npy = np.concatenate(npys, 0).astype("float32")
    np.random.shuffle(big_npy)
    n_ivf = min(int(16 * np.sqrt(big_npy.shape[0])), max(1, big_npy.shape[0] // 39))
    if n_ivf >= 4 and big_npy.shape[0] >= n_ivf * 4:
        index = faiss.index_factory(768, f"IVF{n_ivf},Flat")
        index_ivf = faiss.extract_index_ivf(index)
        index_ivf.nprobe = 1
        index.train(big_npy)
    else:
        index = faiss.IndexFlatL2(768)
    index.add(big_npy)
    faiss.write_index(index, str(OUT_DIR / f"g_{slug}.index"))
    print(f"✅ تم بناء الفهرس: g_{slug}.index", flush=True)

    shutil.rmtree(exp_dir, ignore_errors=True)

shutil.rmtree(RVC, ignore_errors=True)
print("\\n🎉 انتهى تدريب جميع بصمات Gemini بنجاح!", flush=True)
'''


def main():
    kuser = setup_kaggle_auth()
    ds_ref = f"{kuser}/malak-gemini-rvc-datasets"
    wait_for_dataset_ready(ds_ref)

    kernel_slug = "malak-gemini-rvc-batch-trainer"
    kernel_ref = f"{kuser}/{kernel_slug}"

    # فحص حالة النوتبوك الحالي على Kaggle أولاً (للاتصال به إذا كان شغالاً أو مكتمل!)
    chk = subprocess.run(["kaggle", "kernels", "status", kernel_ref], capture_output=True, text=True)
    chk_txt = (chk.stdout + chk.stderr).strip()
    chk_low = chk_txt.lower()
    print(f"🔎 حالة التدريب الحالية على Kaggle ({kernel_ref}): {chk_txt}", flush=True)

    need_push = True
    if chk.returncode == 0 and any(w in chk_low for w in ("running", "queued", "complete")):
        print("♻️ تم العثور على جلسة تدريب قائمة على Kaggle — متابعة نفس الجلسة دون إعادة التشغيل!", flush=True)
        need_push = False

    if need_push:
        kdir = _REPO_ROOT / "kaggle_kernel_tmp"
        if kdir.exists():
            shutil.rmtree(kdir)
        kdir.mkdir(parents=True)

        (kdir / "train_batch.py").write_text(KAGGLE_TRAIN_SCRIPT.strip() + "\n", encoding="utf-8")
        kmeta = {
            "id": kernel_ref,
            "title": "Malak Gemini RVC Batch Trainer",
            "code_file": "train_batch.py",
            "language": "python",
            "kernel_type": "script",
            "is_private": "true",
            "enable_gpu": "true",
            "enable_internet": "true",
            "dataset_sources": [ds_ref],
            "competition_sources": [],
            "kernel_sources": [],
        }
        (kdir / "kernel-metadata.json").write_text(json.dumps(kmeta, indent=2), encoding="utf-8")

        print(f"🚀 دفع وتشغيل Notebook التدريب على Kaggle GPU ({kernel_ref})...", flush=True)
        push_res = subprocess.run(["kaggle", "kernels", "push", "-p", str(kdir)], capture_output=True, text=True)
        print(push_res.stdout, push_res.stderr, flush=True)
        if push_res.returncode != 0:
            raise RuntimeError(f"❌ فشل تشغيل Kaggle Kernel: {push_res.stderr}")
        if m := re.search(r"kaggle\.com/code/[^/\s]+/([^\s/]+)", push_res.stdout):
            kernel_ref = f"{kuser}/{m.group(1)}"

    for step in range(1, 160):
        st = subprocess.run(["kaggle", "kernels", "status", kernel_ref], capture_output=True, text=True)
        out_txt = (st.stdout + st.stderr).strip()
        print(f"   [{step}] حالة Kaggle GPU: {out_txt}", flush=True)
        low = out_txt.lower()
        if "complete" in low:
            break
        if "error" in low or "cancel" in low:
            out_dl = _REPO_ROOT / "trained_models"
            out_dl.mkdir(parents=True, exist_ok=True)
            subprocess.run(["kaggle", "kernels", "output", kernel_ref, "-p", str(out_dl)], check=False)
            for logf in out_dl.rglob("*.log"):
                print(logf.read_text(encoding="utf-8", errors="ignore")[-3000:], flush=True)
            raise RuntimeError(f"❌ توقف تدريب Kaggle بحالة خطأ: {out_txt}")
        time.sleep(45)
    else:
        raise TimeoutError("❌ انتهت مهلة انتظار تدريب Kaggle.")

    out_dl = _REPO_ROOT / "trained_models"
    if out_dl.exists():
        shutil.rmtree(out_dl)
    out_dl.mkdir(parents=True)
    subprocess.run(["kaggle", "kernels", "output", kernel_ref, "-p", str(out_dl)], check=True)

    files = list(out_dl.rglob("g_*.pth")) + list(out_dl.rglob("g_*.index"))
    if not files:
        for logf in out_dl.rglob("*.log"):
            print(logf.read_text(encoding="utf-8", errors="ignore")[-3000:], flush=True)
        raise RuntimeError("❌ لم يتم العثور على ملفات .pth أو .index في مخرجات Kaggle!")

    print(f"📦 تم تنزيل {len(files)} ملف من Kaggle: {[f.name for f in files]}", flush=True)

    env = os.environ.copy()
    gh_chk = subprocess.run(["gh", "release", "view", RELEASE_TAG], env=env, capture_output=True, text=True)
    if gh_chk.returncode != 0:
        subprocess.run(
            ["gh", "release", "create", RELEASE_TAG, "--title", "Gemini RVC Voices v5.0",
             "--notes", "4 clean studio Gemini RVC voices trained for Quranic Madd"],
            env=env, check=True,
        )

    subprocess.run(
        ["gh", "release", "upload", RELEASE_TAG, *[str(f) for f in files], "--clobber"],
        env=env, check=True,
    )
    print(f"🎉 تم رفع جميع البصمات بنجاح إلى Release {RELEASE_TAG}!", flush=True)
    notify_telegram(
        f"🧠🎙️✅ تم تدريب بصمات Gemini الـ 4 بنجاح على Kaggle GPU ورفعها إلى {RELEASE_TAG}:\n"
        + "\n".join(f"• {f.name}" for f in sorted(files, key=lambda x: x.name))
    )


if __name__ == "__main__":
    main()
