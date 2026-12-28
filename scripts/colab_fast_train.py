import shutil
import subprocess
import zipfile
from pathlib import Path


def sh(cmd, cwd=None, check=True):
    print(f"\n$ {cmd}", flush=True)
    p = subprocess.run(cmd, shell=True, cwd=cwd, text=True)
    if check and p.returncode != 0:
        raise RuntimeError(f"Command failed ({p.returncode}): {cmd}")


def main():
    sh("nvidia-smi")
    sh("pip install -q uv")

    work = Path("/content")
    py_dir = work / "rvc310"
    if not (py_dir / "bin" / "python").exists():
        sh(f"uv venv {py_dir} --python 3.10 --seed")
    py = str(py_dir / "bin" / "python")

    sh(f'{py} -m pip install -q "pip<24.1" "setuptools<70" wheel')
    sh(f"{py} -m pip install -q torch==2.5.1 torchvision==0.20.1 torchaudio==2.5.1 --index-url https://download.pytorch.org/whl/cu121")
    sh(f'{py} -m pip install -q "numpy==1.26.4" scipy librosa==0.10.2 soundfile "omegaconf<2.1" "hydra-core<1.1" faiss-cpu==1.7.3 praat-parselmouth pyworld torchcrepe tensorboardX fairseq==0.12.2')

    ds_zip = work / "datasets.zip"
    ds_dir = work / "ds"
    shutil.rmtree(ds_dir, ignore_errors=True)
    sh(f"wget -q --show-progress https://github.com/qamarsyria/malak-factory/releases/download/temp-rvc-ds/datasets.zip -O {ds_zip}")
    with zipfile.ZipFile(ds_zip, "r") as zf:
        zf.extractall(ds_dir)

    rvc = work / "rvc"
    shutil.rmtree(rvc, ignore_errors=True)
    sh(f"git clone --depth 1 https://github.com/RVC-Project/Retrieval-based-Voice-Conversion-WebUI.git {rvc}")
    for pyf in rvc.rglob("*.py"):
        t = pyf.read_text(encoding="utf-8", errors="ignore")
        if "torch.load(" in t and "weights_only" not in t:
            pyf.write_text(t.replace('map_location="cpu")', 'map_location="cpu", weights_only=False)'), encoding="utf-8")

    (rvc / "assets" / "hubert").mkdir(parents=True, exist_ok=True)
    (rvc / "assets" / "rmvpe").mkdir(parents=True, exist_ok=True)
    (rvc / "assets" / "pretrained_v2").mkdir(parents=True, exist_ok=True)
    sh(f"wget -q https://huggingface.co/lj1995/VoiceConversionWebUI/resolve/main/hubert_base.pt -O {rvc}/assets/hubert/hubert_base.pt")
    sh(f"wget -q https://huggingface.co/lj1995/VoiceConversionWebUI/resolve/main/rmvpe.pt -O {rvc}/assets/rmvpe/rmvpe.pt")
    sh(f"wget -q https://huggingface.co/lj1995/VoiceConversionWebUI/resolve/main/pretrained_v2/f0G48k.pth -O {rvc}/assets/pretrained_v2/f0G48k.pth")
    sh(f"wget -q https://huggingface.co/lj1995/VoiceConversionWebUI/resolve/main/pretrained_v2/f0D48k.pth -O {rvc}/assets/pretrained_v2/f0D48k.pth")

    out_dir = work / "trained_out"
    out_dir.mkdir(parents=True, exist_ok=True)

    idx_helper = (
        "import sys, numpy as np, faiss\n"
        "from pathlib import Path\n"
        "feat_dir, out_idx = Path(sys.argv[1]), sys.argv[2]\n"
        "npys = [np.load(str(p)) for p in sorted(feat_dir.glob('*.npy'))]\n"
        "big = np.concatenate(npys, 0).astype('float32')\n"
        "np.random.shuffle(big)\n"
        "n_ivf = min(int(16 * np.sqrt(big.shape[0])), max(1, big.shape[0] // 39))\n"
        "if n_ivf >= 4 and big.shape[0] >= n_ivf * 4:\n"
        "    idx = faiss.index_factory(768, f'IVF{n_ivf},Flat')\n"
        "    faiss.extract_index_ivf(idx).nprobe = 1\n"
        "    idx.train(big)\n"
        "else:\n"
        "    idx = faiss.IndexFlatL2(768)\n"
        "idx.add(big)\n"
        "faiss.write_index(idx, out_idx)\n"
    )
    (work / "build_idx.py").write_text(idx_helper, encoding="utf-8")

    def find_voice_dir(slug):
        if (ds_dir / slug).exists() and list((ds_dir / slug).glob("*.wav")):
            return ds_dir / slug
        for p in ds_dir.rglob("*.wav"):
            if p.parent.name.lower() == slug:
                return p.parent
        return None

    for slug in ["alnilam", "orus", "algieba", "charon"]:
        v_dir = find_voice_dir(slug)
        if not v_dir:
            raise RuntimeError(f"❌ لم توجد ملفات {slug}")
        print(f"\n🔥 بدء تدريب بصمة: {slug}", flush=True)
        exp = rvc / "logs" / slug
        exp.mkdir(parents=True, exist_ok=True)
        sh(f"{py} infer/modules/train/preprocess.py {v_dir} 48000 2 {exp} False 3.7", cwd=str(rvc))
        sh(f"{py} infer/modules/train/extract/extract_f0_rmvpe.py 1 0 0 {exp} False", cwd=str(rvc))
        sh(f"{py} infer/modules/train/extract_feature_print.py cuda:0 1 0 0 {exp} v2 False", cwd=str(rvc))

        gt, ft, f0, f0n = exp / "0_gt_wavs", exp / "3_feature768", exp / "2a_f0", exp / "2b-f0nsf"
        names = sorted({p.stem for p in gt.glob("*.wav")} & {p.stem for p in ft.glob("*.npy")} & {p.name[:-8] for p in f0.glob("*.wav.npy")} & {p.name[:-8] for p in f0n.glob("*.wav.npy")})
        lines = [f"{gt}/{n}.wav|{ft}/{n}.npy|{f0}/{n}.wav.npy|{f0n}/{n}.wav.npy|0" for n in names]
        if (rvc / "logs/mute/0_gt_wavs/mute48k.wav").exists():
            lines.append(f"{rvc}/logs/mute/0_gt_wavs/mute48k.wav|{rvc}/logs/mute/3_feature768/mute.npy|{rvc}/logs/mute/2a_f0/mute.wav.npy|{rvc}/logs/mute/2b-f0nsf/mute.wav.npy|0")
        (exp / "filelist.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
        cfg = rvc / "configs/v2/48k.json"
        shutil.copy2(cfg if cfg.exists() else rvc / "configs/48k.json", exp / "config.json")

        sh(f"{py} infer/modules/train/train.py -e {slug} -sr 48k -f0 1 -bs 8 -g 0 -te 55 -se 55 -pg assets/pretrained_v2/f0G48k.pth -pd assets/pretrained_v2/f0D48k.pth -l 1 -c 1 -sw 1 -v v2", cwd=str(rvc))

        wf = rvc / "assets/weights" / f"{slug}.pth"
        if not wf.exists():
            wf = sorted((rvc / "assets/weights").glob(f"{slug}*.pth"))[-1]
        shutil.copy2(wf, out_dir / f"g_{slug}.pth")
        sh(f"{py} {work}/build_idx.py {ft} {out_dir}/g_{slug}.index")
        shutil.rmtree(exp, ignore_errors=True)
        print(f"✅ تم تجهيز g_{slug}.pth + g_{slug}.index", flush=True)

    shutil.make_archive(str(work / "malak_gemini_rvc_v5"), "zip", str(out_dir))
    print("\n🎉🎉 تم التدريب وحفظ malak_gemini_rvc_v5.zip بنجاح!", flush=True)


if __name__ == "__main__":
    main()
