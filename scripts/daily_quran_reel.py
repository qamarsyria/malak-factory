Playground
tokens

1:39 PM
1:39 PM
1:39 PM
1:39 PM
1:39 PM
1:39 PM
1:39 PM
اسمع بدك تركز معي وتكون علامة السلامة نهج سلفي بحت وتكون مبرمبج خارق لانو مليت من كتر التجارب
وبيدي تجمع البرمجه والدين بهاد الشغل تعرف الحلال والحرام والمكروه والمشكوك فيه وتحط قواعد اسلاميه صارمة للجميني
name: "🚀 مصنع الشرائح المباشر (يدوي + مرتبط بـ Gemini)"
on:
workflow_dispatch:
inputs:
batch_size:
description: "عدد الشرائح في هذه الدفعة (افتراضي 12)"
required: false
default: "12"
batch_mode:
description: "نوع الدفعة (gemini لطلبات الآيات / auto / stock / wrath / miracles / overlay)"
required: false
default: "gemini"
type: choice
options:
- gemini
- auto
- stock
- wrath
- miracles
- overlay
rebuild_wrath:
description: "إعادة بناء شرائح الجحيم والغضب وسفينة نوح السابقة بشرائح نظيفة وصوت مضبوط"
required: false
default: false
type: boolean
reset_bank:
description: "تصفير فهرس البنك المحلي بالكامل للبدء من الصفر بشرائح نظيفة بدون لوجو"
required: false
default: false
type: boolean
enable_sync_audio:
description: "إضافة صوت طبيعي مفحوص للشرائح (Freesound / Wikimedia + Gemini Audio)"
required: false
default: true
type: boolean
concurrency:
group: api-bank-factory
cancel-in-progress: false
permissions:
contents: write
jobs:
fill_telegram_bank_direct:
runs-on: ubuntu-24.04
timeout-minutes: 55
steps:
- name: "📥 سحب المستودع"
uses: actions/checkout@v4
Code
- name: "🐍 إعداد Python"
    uses: actions/setup-python@v5
    with:
      python-version: "3.11"

  - name: "📦 تثبيت مكتبات التشغيل وكاشف الأشخاص والكتابات والأرقام"
    run: |
      pip install --upgrade -q pip
      pip install -q requests gradio_client huggingface_hub pillow numpy opencv-python-headless
      for attempt in 1 2 3; do
        sudo apt-get clean
        if sudo apt-get update && sudo apt-get install -y --no-install-recommends ffmpeg pango1.0-tools fonts-hosny-amiri tesseract-ocr tesseract-ocr-eng tesseract-ocr-ara; then
          break
        fi
        echo "⚠️ إعادة محاولة تثبيت الحزم ($attempt/3)..."
        sleep 5
      done
      fc-cache -f

  - name: "🎬 توليد/استيراد الشرائح النظيفة وفحصها ورفعها لتلجرام"
    env:
      TELEGRAM_BOT_TOKEN: ${{ secrets.TELEGRAM_BOT_TOKEN }}
      TELEGRAM_BANK_CHAT_ID: ${{ secrets.TELEGRAM_BANK_CHAT_ID }}
      TELEGRAM_REPORT_CHAT_ID: ${{ secrets.TELEGRAM_REPORT_CHAT_ID }}
      TELEGRAM_CHAT_ID: ${{ secrets.TELEGRAM_CHAT_ID }}
      GEMINI_API_KEY: ${{ secrets.GEMINI_API_KEY }}
      GEMINI_API_KEYS: ${{ secrets.GEMINI_API_KEYS }}
      HF_TOKEN: ${{ secrets.HF_TOKEN }}
      HF_TOKENS: ${{ secrets.HF_TOKENS }}
      DEAPI_API_KEY: ${{ secrets.DEAPI_API_KEY }}
      PIXABAY_API_KEY: ${{ secrets.PIXABAY_API_KEY }}
      PIXABAY_KEY: ${{ secrets.PIXABAY_API_KEY || secrets.PIXABAY_KEY }}
      FREESOUND_API_KEY: ${{ secrets.FREESOUND_API_KEY }}
      PEXELS_API_KEY: ${{ secrets.PEXELS_API_KEY }}
      API_BANK_BATCH_SIZE: ${{ inputs.batch_size || '12' }}
      API_BATCH_MODE: ${{ inputs.batch_mode || 'gemini' }}
      API_REBUILD_WRATH: ${{ (github.event_name == 'workflow_dispatch' && (inputs.rebuild_wrath == true || github.event.inputs.rebuild_wrath == 'true')) && '1' || '0' }}
      API_RESET_BANK: ${{ (github.event_name == 'workflow_dispatch' && (inputs.reset_bank == true || github.event.inputs.reset_bank == 'true')) && '1' || '0' }}
      API_ENABLE_SYNC_AUDIO: ${{ (github.event_name == 'workflow_dispatch' && (inputs.enable_sync_audio == false || github.event.inputs.enable_sync_audio == 'false')) && '0' || '1' }}
    run: |
      python -u scripts/api_bank_worker.py
      python -u scripts/telegram_bank.py status

  - name: "💾 حفظ فهرس بنك تلجرام المحدّث"
    run: |
      git config --global http.version HTTP/1.1
      git config user.name "github-actions[bot]"
      git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
      for f in state/bank_manifest.json state/telegram_bank.json state/gemini_bank_catalog.json; do
        [ -f "$f" ] && git add -f "$f"
      done
      if ! git diff --staged --quiet; then
        git commit -m "chore(bank): update bank index from direct api [skip ci]"
        for attempt in 1 2 3; do
          echo "🔄 محاولة حفظ الفهرس ($attempt/3)..."
          if ! git pull --rebase --autostash; then
            git rebase --abort || true
            sleep $((attempt * 8))
            continue
          fi
          if git push; then
            echo "✅ تم حفظ فهرس بنك تلجرام بنجاح"
            exit 0
          fi
          sleep $((attempt * 10))
        done
        echo "⚠️ تعذر git push بعد 3 محاولات"
        exit 1
      fi
name: "🕌 ريل قرآني يومي مهيب (ملاك المعرفة + المعيقلي)"
on:
schedule:
# يعمل تلقائياً كل يوم الساعة 06:00 مساءً بتوقيت دمشق ومكة (15:00 UTC)
- cron: "0 15 * * *"
workflow_dispatch:
inputs:
reciter:
description: "قارئ نسخة ملاك المعرفة (auto يختاره Gemini حسب الآيات | نسخة الحوقلة دائماً المعيقلي)"
required: true
default: "auto"
type: choice
options:
- auto
- dussary
- muaiqly
- sudais
- abdulbasit
- qatami
preset:
description: "نوع المشاهد (auto للتنويع التلقائي بين العذاب وسير الأنبياء والمطمئنة)"
required: true
default: "auto"
type: choice
options:
- auto
- random
- hellfire
- thunder
- rain
- wind
- earthquake
- flood
- cosmos
- stories
- paradise
sfx_vol:
description: "مستوى صوت المؤثرات الطبيعية بالخلفية (0.0 صامت إلى 0.40، الافتراضي 0.10)"
required: false
default: "0.10"
skip_bank:
description: "تخطي بنك تلجرام والسحب من المواقع مباشرة (اتركه غير مفعّل لاستخدام مستودعك)"
required: false
default: false
type: boolean
surah:
description: "رقم سورة مخصص (اختياري — اتركه 0 للاختيار التلقائي)"
required: false
default: "0"
start_ayah:
description: "آية البداية المخصصة (اختياري — اتركه 0 للاختيار التلقائي)"
required: false
default: "0"
concurrency:
group: daily-quran-reel
cancel-in-progress: false
permissions:
contents: write
jobs:
build_daily_quran_reel:
runs-on: ubuntu-24.04
timeout-minutes: 45
outputs:
has_gemini_requests: ${{ steps.check_req.outputs.has_req }}
steps:
- name: "📥 سحب المستودع"
uses: actions/checkout@v4
Code
- name: "🐍 إعداد Python"
    uses: actions/setup-python@v5
    with:
      python-version: "3.11"

  - name: "📦 تثبيت أدوات المونتاج والرسم والخط وكاشف الكتابة"
    run: |
      pip install --upgrade -q pip
      pip install -q requests gradio_client huggingface_hub pillow numpy opencv-python-headless
      for attempt in 1 2 3; do
        sudo apt-get clean
        if sudo apt-get update && sudo apt-get install -y --no-install-recommends ffmpeg pango1.0-tools fonts-hosny-amiri tesseract-ocr tesseract-ocr-eng tesseract-ocr-ara; then
          break
        fi
        echo "⚠️ إعادة محاولة تثبيت الحزم ($attempt/3)..."
        sleep 5
      done
      fc-cache -f

  - name: "🎨🎙️ رسم الشرائح + إنتاج نسختي الريل + تخزين ووسم الشرائح بالبنك"
    env:
      TELEGRAM_BOT_TOKEN: ${{ secrets.TELEGRAM_BOT_TOKEN }}
      TELEGRAM_BANK_CHAT_ID: ${{ secrets.TELEGRAM_BANK_CHAT_ID }}
      TELEGRAM_REPORT_CHAT_ID: ${{ secrets.TELEGRAM_REPORT_CHAT_ID }}
      TELEGRAM_CHAT_ID: ${{ secrets.TELEGRAM_CHAT_ID }}
      GEMINI_API_KEY: ${{ secrets.GEMINI_API_KEY }}
      GEMINI_API_KEYS: ${{ secrets.GEMINI_API_KEYS }}
      HF_TOKEN: ${{ secrets.HF_TOKEN }}
      HF_TOKENS: ${{ secrets.HF_TOKENS }}
      DEAPI_API_KEY: ${{ secrets.DEAPI_API_KEY }}
      PIXABAY_API_KEY: ${{ secrets.PIXABAY_API_KEY }}
      PIXABAY_KEY: ${{ secrets.PIXABAY_API_KEY || secrets.PIXABAY_KEY }}
      FREESOUND_API_KEY: ${{ secrets.FREESOUND_API_KEY }}
      PEXELS_API_KEY: ${{ secrets.PEXELS_API_KEY }}
    run: |
      EXTRA_FLAGS=""
      if [ "${{ inputs.skip_bank }}" = "true" ]; then
        EXTRA_FLAGS="--skip-bank"
      fi
      python -u scripts/daily_quran_reel.py \
        --preset "${{ inputs.preset || 'auto' }}" \
        --reciter "${{ inputs.reciter || 'auto' }}" \
        --surah "${{ inputs.surah || '0' }}" \
        --start-ayah "${{ inputs.start_ayah || '0' }}" \
        --sfx-vol "${{ inputs.sfx_vol || '0.10' }}" \
        --target-dur "60" \
        $EXTRA_FLAGS \
        --out-prefix "daily_quran_reel"

  - name: "🔍 فحص هل بقيت رسومات معلقة لم تُستكمل بعد"
    id: check_req
    run: |
      python - << 'PY'
      import json, os
      from pathlib import Path
      cat_p = Path("state/gemini_bank_catalog.json")
      bank_p = Path("state/telegram_bank.json")
      cat_tags = set()
      if cat_p.exists():
          d = json.loads(cat_p.read_text(encoding="utf-8"))
          cat_tags = {it["tag"] for it in (d.get("items") or []) if it.get("tag")}
      bank_tags = set()
      if bank_p.exists():
          b = json.loads(bank_p.read_text(encoding="utf-8"))
          bank_tags = set((b.get("clips") or {}).keys())
      pending = sorted(cat_tags - bank_tags)
      print(f"طلبات Gemini المعلقة: {len(pending)} -> {pending}")
      with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
          f.write(f"has_req={'true' if pending else 'false'}\n")
      PY

  - name: "📦 إرفاق النسختين في GitHub Artifacts"
    if: "!cancelled()"
    uses: actions/upload-artifact@v4
    with:
      name: "daily-quran-reels-${{ github.run_number }}"
      path: "daily_quran_reel_*.mp4"
      if-no-files-found: ignore

  - name: "💾 حفظ سجل التدوير ومنع التكرار وفهرس البنك"
    run: |
      git config --global http.version HTTP/1.1
      git config user.name "github-actions[bot]"
      git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
      for f in state/quran_daily_state.json state/telegram_bank.json state/gemini_bank_catalog.json state/bank_manifest.json; do
        [ -f "$f" ] && git add -f "$f"
      done
      if ! git diff --staged --quiet; then
        git commit -m "chore(quran): update rotation, drawings & bank index [skip ci]"
        for attempt in 1 2 3; do
          echo "🔄 محاولة الحفظ ($attempt/3)..."
          if ! git pull --rebase --autostash; then
            git rebase --abort || true
            sleep $((attempt * 5))
            continue
          fi
          if git push; then
            echo "✅ تم حفظ السجل وفهرس البنك بنجاح"
            exit 0
          fi
          sleep $((attempt * 8))
        done
        echo "❌ تعذر git push بعد 3 محاولات"
        exit 1
      fi
fulfill_gemini_scenes:
needs: build_daily_quran_reel
if: needs.build_daily_quran_reel.outputs.has_gemini_requests == 'true' && !cancelled()
runs-on: ubuntu-24.04
timeout-minutes: 45
steps:
- name: "📥 سحب المستودع"
uses: actions/checkout@v4
Code
- name: "🐍 إعداد Python"
    uses: actions/setup-python@v5
    with:
      python-version: "3.11"

  - name: "📦 تثبيت مكتبات مصنع الشرائح"
    run: |
      pip install --upgrade -q pip
      pip install -q requests gradio_client huggingface_hub pillow numpy opencv-python-headless
      for attempt in 1 2 3; do
        sudo apt-get clean
        if sudo apt-get update && sudo apt-get install -y --no-install-recommends ffmpeg pango1.0-tools fonts-hosny-amiri tesseract-ocr tesseract-ocr-eng tesseract-ocr-ara; then
          break
        fi
        sleep 5
      done
      fc-cache -f

  - name: "🧠🎬 استكمال رسم أي مشاهد متبقية بالبنك"
    env:
      TELEGRAM_BOT_TOKEN: ${{ secrets.TELEGRAM_BOT_TOKEN }}
      TELEGRAM_BANK_CHAT_ID: ${{ secrets.TELEGRAM_BANK_CHAT_ID }}
      TELEGRAM_REPORT_CHAT_ID: ${{ secrets.TELEGRAM_REPORT_CHAT_ID }}
      TELEGRAM_CHAT_ID: ${{ secrets.TELEGRAM_CHAT_ID }}
      GEMINI_API_KEY: ${{ secrets.GEMINI_API_KEY }}
      GEMINI_API_KEYS: ${{ secrets.GEMINI_API_KEYS }}
      HF_TOKEN: ${{ secrets.HF_TOKEN }}
      HF_TOKENS: ${{ secrets.HF_TOKENS }}
      DEAPI_API_KEY: ${{ secrets.DEAPI_API_KEY }}
      PIXABAY_API_KEY: ${{ secrets.PIXABAY_API_KEY }}
      PIXABAY_KEY: ${{ secrets.PIXABAY_API_KEY || secrets.PIXABAY_KEY }}
      FREESOUND_API_KEY: ${{ secrets.FREESOUND_API_KEY }}
      PEXELS_API_KEY: ${{ secrets.PEXELS_API_KEY }}
      API_BANK_BATCH_SIZE: "10"
      API_BATCH_MODE: "gemini"
      API_ENABLE_SYNC_AUDIO: "1"
    run: |
      python -u scripts/api_bank_worker.py
      python -u scripts/telegram_bank.py status

  - name: "💾 حفظ فهرس البنك المحدّث"
    run: |
      git config --global http.version HTTP/1.1
      git config user.name "github-actions[bot]"
      git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
      for f in state/bank_manifest.json state/telegram_bank.json state/gemini_bank_catalog.json; do
        [ -f "$f" ] && git add -f "$f"
      done
      if ! git diff --staged --quiet; then
        git commit -m "chore(bank): fulfill remaining gemini scenes [skip ci]"
        for attempt in 1 2 3; do
          if ! git pull --rebase --autostash; then git rebase --abort || true; sleep $((attempt * 8)); continue; fi
          if git push; then exit 0; fi
          sleep $((attempt * 10))
        done
        exit 1
      fi
المشروع شغال وبينتج بس جودة ومستوى الرسم سيئ جدا عم يرسم أشياء غير منطقية والصوت على الشرائح كمان غيرمنطقي ابدا
بدي الرسم مطابق الآيات 100% ينعي يقول نبع بدو يطلع نبع
مثلا انشقاق القمر مو بعملي القمر نصين متباعدبن بدي يجمع المعلومات من الآيات والتفسير والسنة والغقه ومن كل الموارد المتاحة ليكون تخيل الآية القرانيه صح لانو ما عم يفهم الايه ابدا ويحط كل شريحة بعيدة كل البعد عن المعنى
التجسيد ممنوع نهائيا بس الكفار وعءابهم ويكون بمنتهى البشاعة
ولا تنسى الضوابط الشرعيه والصوت الصوت الصوت يلي عم يتركب للشريحة لازم يكون مطابق الها ومنطقي ومابدي شرائح فيها كتب او دفاتر أو كتابه غير كتب وكتابات المحتوى الاسلامي
صوت الشرائح حصرا طبيعي مو ذكاء صناعي
1:39 PM
Model 1:39 PM

Thought
وعليكم السلام ورحمة الله وبركاته.  
أهلاً بك يا أخي. لقد راجعت جميع الملفات التي أرسلتها سطراً بسطر، واكتشفت **الأسباب الجذرية الحقيقية** التي جعلت الرسم مشوّهاً وغير مطابق للآيات، والصوت غير منطقي، مع وجود ثغرات شرعية يجب إغلاقها فوراً وفق **النهج السلفي الصحيح (منهج أهل السنة والجماعة)**.

---

### أولاً: تشخيص الأسباب البرمجية والشرعية لما كان يحدث في مشروعك

1. **لماذا كان الرسم غير منطقي وبعيداً عن معنى الآية؟**
   - **كارثة `MAGICAL_PALETTES` في `api_bank_worker.py`:** السكربت كان يحقن تلقائياً جملاً ثابتة داخل **كل** برومبت غير غضب مثل: *"فوانيس نحاسية وزهور لوتس وهلال وشفق قطبي"*! فحتى لو كانت الآية عن نبع ماء أو صحراء أو ناقة، كان الذكاء الاصطناعي يرسم فوانيس ولوتس!
   - **غياب التفسير الحقيقي للآيات:** ملف `daily_quran_reel.py` كان يعطي Gemini نص الآية فقط دون **التفسير المعتمد (ابن كثير والسعدي)**، فيخمن المعنى أو يصف انشقاق القمر كنصفين متباعدين في الفضاء بدلاً مما ثبت في الصحيحين (`رُئِيَ حِرَاءٌ بَيْنَهُمَا` فوق جبل مكة ليلاً).
   - **غياب الفحص البصري المزدوج للرسم:** عند توليد الصورة المفتاحية بـ `FLUX` أو الفيديو بـ `deAPI/HF` لم يكن هناك فحص من **Gemini Vision** للصورة قبل تحريكها ولا للفيديو بعدها، فكانت تمر الرسومات المشوهة أو المظلمة أو المحتوية على كتب ودفاتر وأشخاص.
   - **الـ Fallback الكارثي في `daily_quran_reel.py`:** السطر القديم كان يقفز احتياطياً إلى `["cosmos", "earthquake", "thunder", "hellfire", "paradise"]` فيضع مشاهد زلزال أو جهنم على آية رحمة أو ماء!

2. **لماذا كان الصوت غير منطقي ومزعجاً؟**
   - كان الصوت يُجلب بناءً على "تصنيف عام" مثل `stories` (الذي يركب صوت **أمواج بحر** أو **رياح** على آية نبع أو نار!) أو `paradise` (يركب شلالاً هادراً على بساتين هادئة!).
   - لم يكن هناك فلترة تمنع **الأصوات المصطنعة والمُوَلَّدة بالذكاء الاصطناعي والـ Synth/Trailer Booms** في Freesound، ولم يكن Gemini Audio يتحقق هل الصوت تسجيل طبيعي حقيقي وهل يطابق ما يُرى في الشريحة فعلياً.

3. **المخالفات والضوابط الشرعية (وفق المنهج السلفي الصحيح):**
   - **تحريم التجسيد والتصوير:** يحرم قطعاً تجسيد الذات الإلهية بأي رمز أو نور، والملائكة (لا أجنحة ولا هيئات نورانية/بشرية)، والأنبياء والصحابة والمؤمنين وأهل الجنة، وكذلك في `bank_manifest.py` يجب إزالة مشاهد العشاق والنساء السافرات والأيدي المتبرجة، وإزالة مشاهد الكتب والدفاتر والكتابات العشوائية (واستبعاد أي كتاب مشوه الخط؛ فالكتابة في الريل هي القرآن الكريم فقط بخط `Amiri` الصافي فوق الفيديو).
   - **الاستثناء الوحيد للتجسيد (كما طلبت):** تصوير **الكفار والطغاة في جهنم وعذابهم أو هلاكهم** (أجساد متفحمة، وجوه كالحة، سلاسل 70 ذراعاً، سرابيل القطران، جيش فرعون الغارق، يأجوج ومأجوج) بأبشع صورة منفرة مع ستر العورات المغلظة، وعدم خلطهم بأي رمز قدسي.
   - **المعازف والأصوات:** منع أي موسيقى أو آلات أو إيقاعات أو مؤثرات هوليوودية موسيقية (`Drone / Pad / Synth / AI Audio`)، والاقتصار على **التسجيلات الطبيعية الحقيقية (Field Recordings)** المطابقة 100% للمشهد المرئي، وإلا فالصمت أولى وأسلم (Fail-Closed).

---

### ثانياً: التعديلات الكاملة والمُحكمة للملفات

#### 1) ملف `scripts/bank_manifest.py`
*(تم تنقيح جميع الشرائح من التجسيد المحرم، وتصحيح انشقاق القمر حسب الصحيحين، وإزالة الكتب والدفاتر ومشاهد التبرج والعشاق، وتوضيح الإضاءة في مشاهد العذاب حتى لا تخرج سوداء معتمة).*

```python
#!/usr/bin/env python3
"""
scripts/bank_manifest.py
========================
الماسح الشامل وباني كتالوج «بنك الشرائح الموحّد» المنضبط بالضوابط الشرعية السلفية:
- منع تجسيد الذات الإلهية والملائكة والأنبياء والصحابة وأهل الجنة، ومنع التبرج.
- إباحة تجسيد عذاب الكفار والطواغيت وهلاكهم بأبشع صورة مع ستر العورة.
- منع الكتب والدفاتر والكتابات العشوائية في الشرائح.
"""
from __future__ import annotations

import importlib.util
import json
import re
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent
MANIFEST_FILE = _REPO_ROOT / "state" / "bank_manifest.json"
BANK_STATE_FILE = _REPO_ROOT / "state" / "telegram_bank.json"
GEMINI_CATALOG_FILE = _REPO_ROOT / "state" / "gemini_bank_catalog.json"

NATURAL_BOY = "a real-life natural 7-year-old Middle Eastern boy with smooth clean-shaven child face, neat dark hair, realistic expressive dark brown eyes, wearing a modest long-sleeved ivory linen tunic shirt and dark full trousers"
NATURAL_NOUR = "a real-life natural 6-year-old Middle Eastern girl wearing a neat modest ivory-white hijab headscarf completely covering all her hair and neck and a modest long-sleeved cream embroidered dress"
NATURAL_MAYAR = "a real-life natural 6-year-old Middle Eastern girl with sweet dimples and bright dark eyes, wearing a neat modest pastel teal-and-ivory hijab headscarf completely covering all her hair and neck and a modest long-sleeved cream dress"

EPIC_CINEMA_TAIL = "shot on IMAX 70mm film ARRI Alexa 65 lens, real-world monumental physical realism, clear natural lighting and rich visible details, vertical 9:16 portrait composition, no humans, no faces, no books, no notebooks, no writing, no cartoon, no 3D render look, no text, no watermark"
WRATH_CINEMA_TAIL = "shot on IMAX 70mm film ARRI Alexa 65 low-angle monumental camera, terrifying apocalyptic physical realism, well-exposed dramatic rim lighting from fire and lightning so every rock, flame and foreground detail is clearly visible (never pitch-black solid darkness), vertical 9:16 portrait composition, no books, no notebooks, no cartoon, no bright cheerful colors, no text, no watermark"
CHAR_CINEMA_TAIL = "raw live-action ARRI Alexa 50mm cinema footage, gentle natural breathing and subtle fabric motion in breeze, 100% natural photorealistic skin and modest linen fabric textures, warm real sunlight, vertical 9:16 portrait composition, no books, no notebooks, no cartoon, no CGI, no text, no watermark"

SHARED_WORLDS = [
    {"tag": "world_enchanted_forest", "scope": "shared", "kind": "world", "audio_profile": "none", "keywords_ar": "غابة، أشجار، وادي، خضراء، أوراق، زهور، طبيعة، بستان", "prompt_en": f"Colossal ancient emerald forest valley with towering canopy trees swaying in breeze, wild forest blossoms and volumetric morning sunbeams piercing deep misty woods, uninhabited nature, {EPIC_CINEMA_TAIL}"},
    {"tag": "world_crystal_waterfall", "scope": "shared", "kind": "world", "audio_profile": "waterfall", "keywords_ar": "شلال، ماء، نهر، جدول، عين، ينبوع، صفاء", "prompt_en": f"Monumental towering crystal-clear waterfall plunging forcefully from mossy emerald basalt cliffs into a deep turquoise gorge framed by swaying ferns, drifting mist spray and golden morning sunrays, no people, {EPIC_CINEMA_TAIL}"},
    {"tag": "world_desert_oasis", "scope": "shared", "kind": "world", "audio_profile": "water_spring", "keywords_ar": "واحة، صحراء، نخيل، رمال، تمر، قافلة، مدين، مكة", "prompt_en": f"Expansive golden Arabian desert oasis with tall date palm trees swaying in desert wind over rippling clear natural spring pools, towering natural sandstone cliffs, no people, {EPIC_CINEMA_TAIL}"},
    {"tag": "world_desert_sunrise", "scope": "shared", "kind": "world", "audio_profile": "none", "keywords_ar": "فجر، شروق، صحراء، جبال، رحلة، سفر، أفق", "prompt_en": f"Vast endless desert sand dunes and majestic towering canyon peaks bathed in dramatic sunrise light, fine sand blowing across sharp dune ridges in desert wind, sweeping aerial glide, no people, {EPIC_CINEMA_TAIL}"},
    {"tag": "world_ocean_day", "scope": "shared", "kind": "world", "audio_profile": "flood", "keywords_ar": "بحر، شاطئ، أمواج، ساحل، نهار", "prompt_en": f"Vast radiant deep turquoise ocean coastline with rolling white-capped waves crashing onto pristine wild rocks and sunlit sand, drifting ocean spray, no people, {EPIC_CINEMA_TAIL}"},
    {"tag": "world_ocean_night", "scope": "shared", "kind": "world", "audio_profile": "flood", "keywords_ar": "بحر، ليل، قمر، ظلمات، حوت، أمواج، يونس", "prompt_en": f"Breathtaking deep dark moonlit ocean horizon under a vast starry night sky with swelling dark sapphire waves and clear silver moonlight reflections moving across deep sea, no people, {EPIC_CINEMA_TAIL}"},
    {"tag": "world_starry_aurora", "scope": "shared", "kind": "world", "audio_profile": "none", "keywords_ar": "نجوم، سماء، ليل، قمر، هلال، دعاء، نوم، تفكر", "prompt_en": f"Infinite deep night cosmos sky filled with sharp Milky Way stars, glowing crescent moon and shimmering emerald aurora curtains flowing above dark jagged mountain peaks, smooth camera pan, no people, {EPIC_CINEMA_TAIL}"},
    {"tag": "world_mosque_courtyard", "scope": "shared", "kind": "world", "audio_profile": "none", "keywords_ar": "مسجد، فقه، حديث، صلاة، وضوء، علم، خشوع، رواق، إسلام", "prompt_en": f"Grand serene historic Islamic marble courtyard with carved limestone arches, rippling stone water basin and golden morning sunlight streaming across tall pillars with floating dust motes, smooth camera glide, no people, {EPIC_CINEMA_TAIL}"},
    {"tag": "world_tasbih_beads", "scope": "shared", "kind": "world", "audio_profile": "none", "keywords_ar": "مسبحة، تسبيح، ذكر، دعاء، استغفار", "prompt_en": f"Macro close-up tracking shot of polished dark amber prayer beads (Tasbih) resting gently on carved white mosque marble beside warm morning sunlight shafts and floating dust motes, no books, no text, no people, {EPIC_CINEMA_TAIL}"},
    {"tag": "world_lantern_courtyard", "scope": "shared", "kind": "world", "audio_profile": "none", "keywords_ar": "فانوس، بيت، ليل، أمانة، بر، عائلة", "prompt_en": f"Historic Middle Eastern limestone courtyard veranda at twilight with warm glowing ornate brass lanterns swaying gently, white jasmine vines moving in evening breeze under starry sky, no people, {EPIC_CINEMA_TAIL}"},
    {"tag": "world_fruit_orchard", "scope": "shared", "kind": "world", "audio_profile": "water_spring", "keywords_ar": "بستان، جنة، عنب، تين، رمان، فاكهة، رزق", "prompt_en": f"Vast lush paradise orchard overflowing with sunlit grapevines, date palms, ripe pomegranate trees swaying in warm breeze beside clear flowing stone brooks and golden light motes, no people, {EPIC_CINEMA_TAIL}"},
    {"tag": "world_golden_wheat", "scope": "shared", "kind": "world", "audio_profile": "wind", "keywords_ar": "قمح، سنابل، مزرعة، أرض، حصاد، خير، بركة", "prompt_en": f"Infinite rolling waves of golden wheat fields rippling continuously in warm sunset wind toward sunlit mountains with ancient olive trees, low sweeping camera shot, no people, {EPIC_CINEMA_TAIL}"},
    {"tag": "world_rainy_mist", "scope": "shared", "kind": "world", "audio_profile": "rain", "keywords_ar": "مطر، سحاب، غيث، رحمة، صبر، فرج، غار", "prompt_en": f"Heavy silver rainstorms pouring forcefully through storm clouds over vast misty mountain cliffs and glistening wet dark forests, clearly lit by overcast storm daylight, no people, {EPIC_CINEMA_TAIL}"},
    {"tag": "world_calm_river", "scope": "shared", "kind": "world", "audio_profile": "water_spring", "keywords_ar": "نهر، نيل، ضفاف، قصب، ماء، هدوء، لوتس", "prompt_en": f"Wide majestic river flowing steadily through lush emerald reed beds swaying in dawn wind and blooming lotus blossoms under drifting morning mist, aerial glide, no people, {EPIC_CINEMA_TAIL}"},
    {"tag": "world_volcano_canyon", "scope": "shared", "kind": "world", "audio_profile": "volcano", "keywords_ar": "بركان، نار، صخور، قوة، عبرة، وادي، جبال", "prompt_en": f"Terrifying volcanic basalt canyon at night lit brightly by violent rivers of glowing orange-crimson molten magma surging below, shooting glowing sparks and dense ash smoke past sheer jagged volcanic cliffs, no people, {WRATH_CINEMA_TAIL}"},
]

SHARED_FX_OVERLAYS = [
    {"tag": "fx_butterflies_glass", "scope": "shared", "kind": "overlay", "keywords_ar": "فراشات، أجنحة زجاجية، أزهار", "prompt_en": "Photorealistic shimmering translucent butterflies fluttering gracefully across the frame trailing fine golden pollen dust, isolated on a pure solid pitch black background, cinema VFX overlay"},
    {"tag": "fx_golden_fireflies", "scope": "shared", "kind": "overlay", "keywords_ar": "يراعات، نور، ذهب، ليل، غابة، سكينة", "prompt_en": "Luminous warm golden dust motes and gentle fireflies drifting upward in depth-of-field bokeh arcs, isolated on a pure solid pitch black background, cinema VFX overlay"},
    {"tag": "fx_flower_petals", "scope": "shared", "kind": "overlay", "keywords_ar": "بتلات، ورد، أزهار، ربيع", "prompt_en": "Delicate photorealistic ivory and rose petals drifting gently across frame in light breeze, isolated on a pure solid pitch black background, cinema VFX overlay"},
    {"tag": "fx_sunbeams_dust", "scope": "shared", "kind": "overlay", "keywords_ar": "أشعة، شمس، نور، فجر، هدوء، مسجد", "prompt_en": "Dramatic volumetric golden sunlight shafts slanting diagonally with microscopic dust motes floating actively in air, isolated on a pure solid pitch black background, cinema VFX overlay"},
    {"tag": "fx_stardust_shimmer", "scope": "shared", "kind": "overlay", "keywords_ar": "نجوم، لمعان، سماء، ليل", "prompt_en": "Twinkling delicate silver and gold stardust sparkles swirling slowly across the frame, isolated on a pure solid pitch black background, cinema VFX overlay"},
    {"tag": "fx_soft_mist", "scope": "shared", "kind": "overlay", "keywords_ar": "ضباب، غيم، سحاب، صباح، جبال", "prompt_en": "Silky translucent silver-grey storm mist wisps drifting across the frame, isolated on a pure solid pitch black background, cinema VFX overlay"},
    {"tag": "fx_fire_embers_sparks", "scope": "shared", "kind": "overlay", "keywords_ar": "نار، شرار، أخدود، بركان، جحيم", "prompt_en": "Intense furious glowing crimson-orange fire embers and blazing hot ash sparks swirling violently upward in storm wind, isolated on a pure solid pitch black background, cinema VFX overlay"},
]

ISLAMIC_ARCHIVE_WORLDS = [
    {"tag": "islamic_paradise_gates", "scope": "islamic", "kind": "world", "audio_profile": "water_spring", "keywords_ar": "جنة، نعيم، أنهار، ثواب، فردوس", "prompt_en": f"Monumental luminous white-marble and gold palaces and arches opening onto endless lush emerald valleys with crystal rivers flowing smoothly beneath soaring sunlit shade trees, zero human figures, zero angels, {EPIC_CINEMA_TAIL}"},
    {"tag": "islamic_angels_light", "scope": "islamic", "kind": "world", "audio_profile": "none", "keywords_ar": "وحي، نور، سماء، رحمة، سكينة، تنزل", "prompt_en": f"Awe-inspiring natural shafts of bright white-gold sunlight piercing dynamically through fast-parting storm clouds toward silent desert peaks, pure natural sky and light majesty with zero human figures, zero winged beings, zero angels, {EPIC_CINEMA_TAIL}"},
    {"tag": "islamic_hellfire_warning", "scope": "islamic", "kind": "world", "audio_profile": "hellfire", "keywords_ar": "نار، جهنم، عذاب، قيامة، إنذار، جحيم، سعير", "prompt_en": f"Terrifying bottomless chasm of Hellfire with towering roaring dark-crimson and glowing amber-black flames leaping 400 feet upward past jagged obsidian volcanic cliffs, thick billowing black Yahmum smoke plumes lit by fierce fiery rim-light, zero people, {WRATH_CINEMA_TAIL}"},
    {"tag": "islamic_okhdood_trench", "scope": "islamic", "kind": "world", "audio_profile": "hellfire", "keywords_ar": "أصحاب الأخدود، أخدود، نار، ثبات", "prompt_en": f"Deep terrifying canyon trench in desert basalt split open by massive roaring walls of furious high orange-crimson flames and dense black smoke billowing into a night sky, clearly illuminated by intense fire glow, zero people, {WRATH_CINEMA_TAIL}"},
    {"tag": "islamic_battle_horizon", "scope": "islamic", "kind": "world", "audio_profile": "wind", "keywords_ar": "معركة، غزوة، بدر، أحد، خندق، فتح", "prompt_en": f"Wide barren desert canyon horizon at orange dawn with thick swirling windblown dust clouds and weathered torn dark cloth standards snapping fiercely in desert wind, zero human figures, zero faces, {WRATH_CINEMA_TAIL}"},
    {"tag": "islamic_martyrs_ascension", "scope": "islamic", "kind": "world", "audio_profile": "birds", "keywords_ar": "شهداء، طير أخضر، جنة، قناديل", "prompt_en": f"Serene majestic emerald valley bathed in radiant golden morning sunbeams where iridescent emerald-green birds soar freely high toward sunlit clouds beside warm glowing golden lanterns hanging from lush branches, zero human figures, {EPIC_CINEMA_TAIL}"},
    {"tag": "islamic_pharaoh_palace", "scope": "islamic", "kind": "world", "audio_profile": "wind", "keywords_ar": "فرعون، مصر، قصر، ظلم، طغيان، أهرام", "prompt_en": f"Colossal ancient Egyptian sandstone temple colonnade with towering weathered obelisks beside the dark Nile under ominous storm thunderclouds and swirling desert dust storms, clearly visible stone details, no people, no idols, {WRATH_CINEMA_TAIL}"},
    {"tag": "islamic_nimrod_babylon", "scope": "islamic", "kind": "world", "audio_profile": "wind", "keywords_ar": "النمرود، بابل، طغيان، ملك، برج", "prompt_en": f"Towering ancient Babylonian stone fortress rising starkly into dark rolling thunderclouds lit by fierce torch fires along the walls across windswept desert plains, no people, {WRATH_CINEMA_TAIL}"},
    {"tag": "islamic_bilqis_sheba", "scope": "islamic", "kind": "world", "audio_profile": "water_spring", "keywords_ar": "بلقيس، سبأ، سليمان، صرح، مملكة", "prompt_en": f"Magnificent sunlit ancient Sabaean royal stone palace terrace floored with crystal-clear gleaming glass panels revealing flowing water underneath towering golden-stone arches, smooth camera push-in, no people, {EPIC_CINEMA_TAIL}"},
    {"tag": "islamic_ababil_elephant", "scope": "islamic", "kind": "world", "audio_profile": "birds", "keywords_ar": "أصحاب الفيل، أبابيل، كعبة، أبرهة، مكة", "prompt_en": f"Apocalyptic darkened canyon sky filled with immense terrifying swarms of swift dark birds diving rapidly through turbulent crimson-lit dust clouds raining blazing baked-clay stones down on shattered barren desert ground, no people, {WRATH_CINEMA_TAIL}"},
    {"tag": "islamic_cave_sleepers", "scope": "islamic", "kind": "world", "audio_profile": "none", "keywords_ar": "أهل الكهف، كهف، كلب، شمس، غار", "prompt_en": f"Massive ancient rocky mountain cave mouth in rugged sunlit cliffs with golden sunbeams shifting gently across jagged stone and wild desert vines, a calm brown guard dog resting quietly near the entrance shadow, no people, {EPIC_CINEMA_TAIL}"},
    {"tag": "islamic_sea_parting", "scope": "islamic", "kind": "world", "audio_profile": "flood", "keywords_ar": "موسى، بحر، انشقاق، يقين، نجاة، فرعون", "prompt_en": f"Terrifying awe-inspiring low-angle shot looking down a dry rocky seabed corridor between two colossal 200-foot vertical towering walls of churning dark turquoise ocean water roaring with white mist spray under dramatic thunderclouds, no people, {WRATH_CINEMA_TAIL}"},
    {"tag": "islamic_ark_flood", "scope": "islamic", "kind": "world", "audio_profile": "flood", "keywords_ar": "نوح، سفينة، طوفان، موج، قيامة", "prompt_en": f"Colossal monumental city-sized ancient dark-oak wooden Ark rising like an immense wooden fortress amidst mountain-high 150-foot raging black storm waves lit brightly by jagged silver lightning bolts and torrential deluge rain, strictly bare monumental wooden ship hull with ZERO flags, ZERO banners, ZERO pennants, no rainbow, no people, {WRATH_CINEMA_TAIL}"},
    {"tag": "islamic_desert_spring", "scope": "islamic", "kind": "world", "audio_profile": "water_spring", "keywords_ar": "زمزم، نبع، عين ماء، شفاء، سعي", "prompt_en": f"Pure crystal-clear sparkling natural water spring gushing upward directly out of barren dark desert stone into a fast-flowing stream framed by rugged sunlit Makkah granite cliffs, no people, {EPIC_CINEMA_TAIL}"},
    {"tag": "islamic_fire_to_roses", "scope": "islamic", "kind": "world", "audio_profile": "none", "keywords_ar": "إبراهيم، بردا وسلاما، نار، ورد، سلام", "prompt_en": f"Dramatic transition from dying dark volcanic smoke into a vast cool dewy blooming garden of deep crimson roses swaying in gentle morning wind bathed in serene golden light, no people, {EPIC_CINEMA_TAIL}"},
    {"tag": "islamic_stone_well", "scope": "islamic", "kind": "world", "audio_profile": "none", "keywords_ar": "يوسف، بئر، جب، صحراء، صبر", "prompt_en": f"Deep ancient weathered desert stone well surrounded by barren windswept sand dunes and rocky ridges beneath dramatic twilight clouds, ominous lonely depth, no people, {EPIC_CINEMA_TAIL}"},
    {"tag": "islamic_river_basket", "scope": "islamic", "kind": "world", "audio_profile": "water_spring", "keywords_ar": "موسى، تابوت، صندوق، نيل، نهر، حفظ", "prompt_en": f"Small sealed woven reed chest drifting steadily along a wide dark misty Nile river between tall swaying riverbank reeds at early blue dawn, no people, {EPIC_CINEMA_TAIL}"},
]

ISLAMIC_COSMIC_WRATH_HELLFIRE = [
    {"tag": "islamic_hellfire_black_darkness", "scope": "islamic", "kind": "world", "allow_disbelievers_torment": True, "audio_profile": "hellfire", "keywords_ar": "جهنم، سوداء مظلمة، شهيق، زفير، تغيظ، تفور، قعر، هاوية، سقر", "prompt_en": f"Nightmarish bottomless abyss of Hellfire burned black with monstrous roaring walls of blackened dark-crimson flame and intensely glowing molten ember fissures boiling like a raging beast, chiaroscuro fiery rim-lighting revealing jagged obsidian rock and thick ash smoke clearly, zero people, {WRATH_CINEMA_TAIL}"},
    {"tag": "islamic_hellfire_sparks_smoke", "scope": "islamic", "kind": "world", "allow_disbelievers_torment": True, "audio_profile": "hellfire", "keywords_ar": "شرر كالقصر، جمالت صفر، ظل ذي ثلاث شعب، يحموم، دخان، لهب، مرسلات، واقعة", "prompt_en": f"Terrifying apocalyptic inferno sky choked by a colossal pitch-black three-branched storm column of suffocating scalding Yahmum smoke while castle-sized glowing amber-yellow fire sparks erupt upward like giant embers from the roaring fiery chasm below, clearly visible fiery contrast, zero people, {WRATH_CINEMA_TAIL}"},
    {"tag": "islamic_hellfire_chains_abyss", "scope": "islamic", "kind": "world", "allow_disbelievers_torment": True, "audio_profile": "hellfire", "keywords_ar": "عذاب النار، جهنم، سلاسل، أغلال، سبعون ذراعا، جحيم، سقر، هاوية، معذبين", "prompt_en": f"Horrifying terrifying pit of Hellfire where hideous charred disfigured condemned disbelievers in tattered blackened tar garments are bound in colossal 70-cubit red-hot glowing iron chains and iron neck collars, dragged in agony across scalding scorched rocks beneath roaring walls of black-crimson inferno fire and choking ash smoke, intense glowing firelight illuminating the horror clearly, {WRATH_CINEMA_TAIL}"},
    {"tag": "islamic_hellfire_faces_tar", "scope": "islamic", "kind": "world", "allow_disbelievers_torment": True, "audio_profile": "hellfire", "keywords_ar": "تلفح وجوههم النار، كالحون، سرابيلهم من قطران، حميم، مقامع، حديد، عذاب الكفار", "prompt_en": f"Terrifying dark cinematic horror inside Hellfire depicting hideous scorched condemned disbelievers clad completely in boiling black liquid pitch and tar garments with blackened grimacing agonized faces seared by blasts of crimson inferno fire, scalding boiling liquid pouring amidst massive glowing iron maces and flying sparks, vivid horror visibility, {WRATH_CINEMA_TAIL}"},
    {"tag": "islamic_hellfire_zaqqum_boiling", "scope": "islamic", "kind": "world", "allow_disbelievers_torment": True, "audio_profile": "hellfire", "keywords_ar": "زقوم، شجرة الزقوم، حميم، مهل، غليان، نار، جحيم، عذاب", "prompt_en": f"Nightmarish chasm at the bottom of Hellfire lit by fierce crimson lava glow where the horrifying gnarled charred-black thorny Zaqqum tree grows with grotesque monstrous devil-head fruits glowing with embers beside violently boiling rivers of molten black Muhl oil and scalding steam, {WRATH_CINEMA_TAIL}"},
    {"tag": "islamic_hellfire_gates_zamharir", "scope": "islamic", "kind": "world", "allow_disbelievers_torment": True, "audio_profile": "hellfire", "keywords_ar": "أبواب جهنم، مؤصدة، عمد ممددة، زمهرير، غساق، همزة، حطمة", "prompt_en": f"Colossal terrifying black iron-forged vault gates of Hellfire slamming shut between towering pillars of glowing red-hot molten iron over roaring crushing flames and swirling freezing black ash mist, fiery glow illuminating iron details clearly, {WRATH_CINEMA_TAIL}"},
    {"tag": "islamic_yajuj_majuj_swarm", "scope": "islamic", "kind": "world", "allow_disbelievers_torment": True, "audio_profile": "wind", "keywords_ar": "يأجوج ومأجوج، السد، من كل حدب ينسلون، ردم، كفار، شر، خراب", "prompt_en": f"Apocalyptic terrifying horde of grotesque hideous wicked corrupted legions swarming down relentlessly from every jagged dark mountain slope in endless dark silhouettes beneath storm-lit crimson clouds, shattering a colossal iron-and-copper barrier wall amidst swirling dust and fires, {WRATH_CINEMA_TAIL}"},
    {"tag": "islamic_pharaoh_army_drowning", "scope": "islamic", "kind": "world", "allow_disbelievers_torment": True, "audio_profile": "flood", "keywords_ar": "فرعون، جنود فرعون، غرق، يم، طاغية، كفار، موسى", "prompt_en": f"Cataclysmic terrifying ocean collapse as two 200-foot vertical black walls of raging sea water crash together violently over Pharaoh's panicked chariots and armored evil army in the deep seabed abyss amidst blinding lightning bolts and roaring white sea foam, {WRATH_CINEMA_TAIL}"},
    {"tag": "islamic_cosmic_explosion", "scope": "islamic", "kind": "world", "audio_profile": "none", "keywords_ar": "انفجار كوني، يوم القيامة، انشقاق السماء، كواكب، مجرة، كون، نفخ في الصور", "prompt_en": f"Apocalyptic cataclysm tearing the sky apart like crimson molten oil (wardatan ka-dihan), colossal crimson and molten-gold cosmic shockwaves ripping open dark heavens amidst shattering stars and blazing plasma arcs, {WRATH_CINEMA_TAIL}"},
    {"tag": "islamic_stars_planets_collision", "scope": "islamic", "kind": "world", "audio_profile": "none", "keywords_ar": "تصادم النجوم، تصادم الكواكب، انكدرت، انتثرت، نيازك، شهب، قيامة", "prompt_en": f"Terrifying cosmic end-of-days cataclysm where dying dark stars and burning planets collide and scatter across pitch-black space, raining blazing meteor fireballs downward toward a storm-lit earth horizon, {WRATH_CINEMA_TAIL}"},
    {"tag": "islamic_solar_flare_collapse", "scope": "islamic", "kind": "world", "audio_profile": "none", "keywords_ar": "انفجار شمسي، تكوير الشمس، شمس، لهب كوني، نار السماء، قيامة", "prompt_en": f"Terrifying view of a colossal dying sun collapsing inward and dimming as violent thousand-mile crimson plasma flares erupt and spiral into dark space, {WRATH_CINEMA_TAIL}"},
    {"tag": "islamic_volcano_eruption", "scope": "islamic", "kind": "world", "audio_profile": "volcano", "keywords_ar": "براكين، بركان، حمم، نار، سُجرت، غضب، عذاب، زلزال", "prompt_en": f"Cataclysmic supervolcano explosion blowing apart a jagged mountain peak, shooting thousand-foot fountains of bright orange molten magma into towering ash plumes struck repeatedly by bright volcanic lightning bolts, {WRATH_CINEMA_TAIL}"},
    {"tag": "islamic_earthquake_earth_split", "scope": "islamic", "kind": "world", "audio_profile": "earthquake", "keywords_ar": "زلزال، زلازل، انشقاق الأرض، خسف، زلزلت الأرض، أخرجت أثقالها، قيامة", "prompt_en": f"Terrifying mega-earthquake violently ripping barren rocky ground wide open into a smoking bottomless glowing fissure chasm as colossal stone cliffs and rock slabs heave upward and plunge into roaring dust and subterranean fire under storm clouds, no modern cities or highways, {WRATH_CINEMA_TAIL}"},
    {"tag": "islamic_mountains_crumbling", "scope": "islamic", "kind": "world", "audio_profile": "earthquake", "keywords_ar": "دك الجبال، جبال تدك دكا، العهن المنفوش، بس، نسفت، قيامة، زلزال", "prompt_en": f"Colossal towering granite mountain range violently crumbling and blowing away like weightless carded wool into catastrophic avalanches of pulverized boulders and billowing grey dust clouds against a dramatic storm-lit sky, {WRATH_CINEMA_TAIL}"},
    {"tag": "islamic_tsunami_boiling_seas", "scope": "islamic", "kind": "world", "audio_profile": "flood", "keywords_ar": "تسونامي، بحار، موج كالجبال، تفجير البحار، تسجير، فيضان، غرق، غضب", "prompt_en": f"Terrifying monstrous 300-foot dark ocean tsunami wave mountain-high crashing down with apocalyptic force across boiling stormy seas lit vividly by blinding jagged lightning bolts and glowing horizon fire, {WRATH_CINEMA_TAIL}"},
    {"tag": "islamic_super_tornado_hurricane", "scope": "islamic", "kind": "world", "audio_profile": "wind", "keywords_ar": "أعاصير، إعصار، ريح عقيم، عاد، عاصفة، دمار، غضب", "prompt_en": f"Colossal mile-wide dark supercell tornado vortex tearing violently from menacing storm clouds across shattered desert plains, uprooting boulders and ancient hollow palm trunks with bright lightning flashing inside the funnel, {WRATH_CINEMA_TAIL}"},
    {"tag": "islamic_thunderstorm_saiqah", "scope": "islamic", "kind": "world", "audio_profile": "thunder", "keywords_ar": "عاصفة رعدية، صاعقة، برق، رعد، صيحة، ثمود، مدين، إنذار", "prompt_en": f"Violent terrifying supercell thunderstorm with blinding jagged fork lightning bolts striking jagged rocky desert cliffs repeatedly amidst torrential windblown rain and churning dark storm clouds, {WRATH_CINEMA_TAIL}"},
    {"tag": "islamic_blizzard_hailstorm", "scope": "islamic", "kind": "world", "audio_profile": "wind", "keywords_ar": "عواصف ثلجية، ثلج، برد، زمهرير، رياح عاتية، شتاء، خندق", "prompt_en": f"Fierce howling frozen blizzard hurricane blasting blinding freezing snow squalls violently sideways across jagged icy obsidian cliffs under storm-lit skies, {WRATH_CINEMA_TAIL}"},
    {"tag": "islamic_sandstorm_sarsar", "scope": "islamic", "kind": "world", "audio_profile": "wind", "keywords_ar": "عاصفة رملية، صرصر، ريح عاتية، غبار، صحراء، عاد، هلاك", "prompt_en": f"Towering apocalyptic thousand-foot wall of amber-dark desert sandstorm haboob swallowing daylight as violent howling gale winds rip across barren desert canyons and uprooted hollow palm trunks, {WRATH_CINEMA_TAIL}"},
    {"tag": "islamic_kingdom_ruins_collapse", "scope": "islamic", "kind": "world", "audio_profile": "earthquake", "keywords_ar": "انهيار مدن، ممالك، إرم، دمار، آثار، عاقبة الظالمين، قرية", "prompt_en": f"Cataclysmic earthquake collapsing monumental ancient carved stone city pillars and palaces crashing down in blinding clouds of dust amidst storm lightning and collapsing desert cliffs, {WRATH_CINEMA_TAIL}"},
]

ISLAMIC_PROPHETS_QURAN_CONQUESTS = [
    # تصحيح انشقاق القمر حسب الصحيحين: رُئي جبل حراء بين فلقتي القمر فوق مكة ليلاً لا انفصال في فراغ فضائي
    {"tag": "islamic_moon_splitting", "scope": "islamic", "kind": "world", "audio_profile": "none", "keywords_ar": "انشقاق القمر، القمر، معجزة، محمد، مكة، سماء، ليل، حراء", "prompt_en": f"Dramatic clear starry night sky above jagged dark Mount Hira rocky mountain summit in Makkah: a luminous silver full moon directly above the peak splits cleanly into two distinct separated halves with Mount Hira rocky summit visible right between the two halves (one half on each side of the mountain peak), photorealistic moonlight illuminating the desert mountains below, no people, {EPIC_CINEMA_TAIL}"},
    {"tag": "islamic_adam_clay_garden", "scope": "islamic", "kind": "world", "audio_profile": "water_spring", "keywords_ar": "آدم، خلق، طين، صلصال، سجود، جنة، بداية الخلق", "prompt_en": f"Pure primeval valley where soft morning sunlight rays fall gently onto glistening dark wet river clay beside clear flowing springs and ancient primeval trees, strictly zero human figures, zero angels, {EPIC_CINEMA_TAIL}"},
    {"tag": "islamic_idris_celestial_wisdom", "scope": "islamic", "kind": "world", "audio_profile": "none", "keywords_ar": "إدريس، مكانا عليا، فلك، نجوم، سماء", "prompt_en": f"Soaring aerial view high above sunlit silver clouds ascending toward deep starry heavens, no people, {EPIC_CINEMA_TAIL}"},
    {"tag": "islamic_hud_wind_columns", "scope": "islamic", "kind": "world", "audio_profile": "wind", "keywords_ar": "هود، عاد، إرم ذات العماد، عماد، ريح، أحقاف", "prompt_en": f"Colossal ancient towering carved sandstone pillars of Iram standing starkly in a darkened red desert canyon as ferocious howling desert sandstorms tear violently between the mighty columns, no people, {WRATH_CINEMA_TAIL}"},
    {"tag": "islamic_salih_stone_camel", "scope": "islamic", "kind": "world", "audio_profile": "earthquake", "keywords_ar": "صالح، ثمود، الحجر، صخرة، ناقة، جبل، بيوت منحوتة", "prompt_en": f"Monumental ancient rock-cut facades carved into towering weathered Hegra sandstone cliffs under dramatic storm clouds as a massive cliff boulder splits open beside a desert spring, no people, {EPIC_CINEMA_TAIL}"},
    {"tag": "islamic_lut_upside_stones", "scope": "islamic", "kind": "world", "audio_profile": "earthquake", "keywords_ar": "لوط، سجيل، حجارة، سدوم، عذاب، فجر", "prompt_en": f"Ominous dawn storm sky raining blazing meteors and marked clay fire-stones streaking violently down onto desolate upturned shattered stone ruins beside a dead dark sea, clearly visible firelight, no people, {WRATH_CINEMA_TAIL}"},
    {"tag": "islamic_ibrahim_stars_moon_sun", "scope": "islamic", "kind": "world", "audio_profile": "none", "keywords_ar": "إبراهيم، كوكب، قمر، شمس، أفول، تفكر، توحيد", "prompt_en": f"Dramatic desert mountain horizon at twilight transition showing a brilliant fading star, a setting silver crescent moon, and a rising golden sun over silent valleys, no people, {EPIC_CINEMA_TAIL}"},
    {"tag": "islamic_ibrahim_birds_four_hills", "scope": "islamic", "kind": "world", "audio_profile": "birds", "keywords_ar": "إبراهيم، طيور، أربعة، جبال، إحياء، يقين", "prompt_en": f"Four towering misty mountain peaks separated by deep valleys as four flocks of white birds fly swiftly toward the sunlit horizon, no people, {EPIC_CINEMA_TAIL}"},
    {"tag": "islamic_yusuf_dream_stars", "scope": "islamic", "kind": "world", "audio_profile": "none", "keywords_ar": "يوسف، رؤيا، أحد عشر كوكبا، شمس، قمر، سماء", "prompt_en": f"Deep cosmic night sky where eleven luminous glowing celestial planets, a silver crescent moon and a radiant golden sun align in deep space above dark desert mountains, no people, {EPIC_CINEMA_TAIL}"},
    {"tag": "islamic_yusuf_egypt_granaries", "scope": "islamic", "kind": "world", "audio_profile": "wind", "keywords_ar": "يوسف، مصر، سنابل، خزائن الأرض، قمح، سبع سنين", "prompt_en": f"Grand ancient stone courtyard storehouses overflowing with golden sheaves of ripe wheat beside Nile canals and sunlit green fields stretching to the horizon, no people, {EPIC_CINEMA_TAIL}"},
    {"tag": "islamic_ayyub_healing_spring", "scope": "islamic", "kind": "world", "audio_profile": "water_spring", "keywords_ar": "أيوب، صبر، مغتسل بارد، شراب، شفاء، عين ماء، رحمة", "prompt_en": f"Pure crystal-clear icy turquoise spring water gushing up fresh directly from dark desert bedrock surrounded by wild desert herbs and cool morning mist, no people, {EPIC_CINEMA_TAIL}"},
    {"tag": "islamic_musa_burning_bush_tur", "scope": "islamic", "kind": "world", "audio_profile": "none", "keywords_ar": "موسى، طور، طوى، شجرة، نار، نور، وحي", "prompt_en": f"Sacred silent rocky desert valley at Mount Sinai at dusk where a solitary wild green desert bush radiates bright golden light without burning its leaves, awe-inspiring silence, strictly zero people, {EPIC_CINEMA_TAIL}"},
    {"tag": "islamic_musa_staff_serpent", "scope": "islamic", "kind": "world", "audio_profile": "none", "keywords_ar": "موسى، عصا، حية، ثعبان، سحرة، برهان، معجزة", "prompt_en": f"Grand shadowed ancient Egyptian stone temple floor lit by dramatic sunbeams as a colossal dark golden-scaled serpent coils forcefully across the stone floor amidst rising dust, strictly zero human faces or bodies, {WRATH_CINEMA_TAIL}"},
    {"tag": "islamic_musa_twelve_springs", "scope": "islamic", "kind": "world", "audio_profile": "water_spring", "keywords_ar": "موسى، اثنتا عشرة عينا، حجر، ماء، نبع، صحراء، سقيا", "prompt_en": f"Massive desert granite boulder splitting cleanly as twelve distinct crystal-clear water springs gush and flow outward into twelve bright streams across warm Sinai sands, strictly zero people, {EPIC_CINEMA_TAIL}"},
    {"tag": "islamic_musa_manna_salwa", "scope": "islamic", "kind": "world", "audio_profile": "birds", "keywords_ar": "من وسلوى، طيور، ندى، رزق، غمام", "prompt_en": f"Tranquil desert valley shaded by soft white drifting clouds at dawn while flocks of gentle quail birds glide low over dewy ground, no people, {EPIC_CINEMA_TAIL}"},
    {"tag": "islamic_khidr_two_seas", "scope": "islamic", "kind": "world", "audio_profile": "flood", "keywords_ar": "الخضر، موسى، مجمع البحرين، بحران، سفينة", "prompt_en": f"Aerial breathtaking shot of two vast oceans meeting cleanly side by side—one deep dark sapphire and one emerald turquoise—with a weathered bare wooden boat gliding along the turbulent current line between them, no people, {EPIC_CINEMA_TAIL}"},
    {"tag": "islamic_dawud_iron_mountains", "scope": "islamic", "kind": "world", "audio_profile": "birds", "keywords_ar": "داود، تسبيح الجبال، أوبي، طير، حديد", "prompt_en": f"Majestic towering granite mountain peaks glowing in dawn light surrounded by circling flocks of birds over echoing canyon valleys, no people, {EPIC_CINEMA_TAIL}"},
    {"tag": "islamic_sulaiman_glass_palace", "scope": "islamic", "kind": "world", "audio_profile": "water_spring", "keywords_ar": "سليمان، صرح ممرد، قوارير، زجاج، سمك، ماء", "prompt_en": f"Monumental royal stone palace hall floored completely with crystal-clear polished glass panels revealing deep ocean water and swimming fish flowing underneath towering stone arches, no people, {EPIC_CINEMA_TAIL}"},
    {"tag": "islamic_sulaiman_ant_valley", "scope": "islamic", "kind": "world", "audio_profile": "none", "keywords_ar": "سليمان، وادي النمل، نملة، مساكن", "prompt_en": f"Wild sunlit canyon valley floor seen from a dramatic low macro perspective showing natural earthen ant-hill paths and shimmering morning dew on tall wild grass swaying in wind, no people, {EPIC_CINEMA_TAIL}"},
    {"tag": "islamic_yunus_whale_depths", "scope": "islamic", "kind": "world", "audio_profile": "flood", "keywords_ar": "يونس، ذو النون، حوت، ظلمات ثلاث، بحر", "prompt_en": f"Deep terrifying sapphire ocean abyss pierced by a silver light shaft illuminating a colossal dark whale swimming through murky underwater depths beneath churning surface waves, no people, {WRATH_CINEMA_TAIL}"},
    {"tag": "islamic_uzair_hundred_years", "scope": "islamic", "kind": "world", "audio_profile": "none", "keywords_ar": "عزير، مائة عام، قرية خاوية، تين، عنب", "prompt_en": f"Ancient ruined stone village overgrown with silent dry vines gradually illuminated by golden sunrise mist as green fig branches sway in dawn wind, no people, {EPIC_CINEMA_TAIL}"},
    {"tag": "islamic_zakariya_mihrab_light", "scope": "islamic", "kind": "world", "audio_profile": "none", "keywords_ar": "زكريا، محراب، رزق، فاكهة، رمان، تين", "prompt_en": f"Tranquil sunlit carved limestone temple sanctuary alcove (mihrab) bathed in golden morning light shafts with woven baskets of fresh figs and pomegranates on stone steps, no people, {EPIC_CINEMA_TAIL}"},
    {"tag": "islamic_maryam_palm_dates", "scope": "islamic", "kind": "world", "audio_profile": "water_spring", "keywords_ar": "مريم، نخلة، رطب جني، سري، عيسى", "prompt_en": f"Tall solitary desert date palm tree in a silent valley gently swaying in morning breeze dropping ripe golden dates above a pure crystal water stream flowing beneath its roots, no people, {EPIC_CINEMA_TAIL}"},
    {"tag": "islamic_isa_table_heaven", "scope": "islamic", "kind": "world", "audio_profile": "none", "keywords_ar": "عيسى، مائدة من السماء، نور، بركة", "prompt_en": f"Serene ancient olive grove terrace at dawn bathed in warm golden sunlight descending through parted clouds over a clean white stone table with fresh bread and fruit, no people, {EPIC_CINEMA_TAIL}"},
    {"tag": "islamic_dhul_qarnayn_iron_wall", "scope": "islamic", "kind": "world", "audio_profile": "volcano", "keywords_ar": "ذو القرنين، السدين، يأجوج ومأجوج، زبر الحديد، نحاس، ردم", "prompt_en": f"Colossal monumental wall forged of dark iron blocks sealed with glowing streams of poured molten copper between two towering sheer dark granite mountain cliffs beneath ominous storm clouds, no people, {WRATH_CINEMA_TAIL}"},
    {"tag": "islamic_saba_gardens_dam", "scope": "islamic", "kind": "world", "audio_profile": "flood", "keywords_ar": "سبأ، سد مأرب، سيل العرم، جنتين، فيضان", "prompt_en": f"Massive ancient stone mountain dam bursting open under dark storm clouds as ferocious muddy floodwaters roar violently down a rocky canyon valley, no people, {WRATH_CINEMA_TAIL}"},
    {"tag": "islamic_sabbath_fishers", "scope": "islamic", "kind": "world", "audio_profile": "flood", "keywords_ar": "أصحاب السبت، صيد، سمك، حيتان، بحر", "prompt_en": f"Rocky coastal cove under ominous dawn clouds where dark ocean waves crash against ancient stone sea walls teeming with darting silver fish, no people, {EPIC_CINEMA_TAIL}"},
    {"tag": "islamic_qarun_swallowed_earth", "scope": "islamic", "kind": "world", "allow_disbelievers_torment": True, "audio_profile": "earthquake", "keywords_ar": "قارون، كنوز، مفاتيح، خسف، أرض، غرور", "prompt_en": f"Opulent ancient stone palace piled with overflowing golden treasure chests violently splitting apart and plunging down into a smoking bottomless earthquake chasm tearing the earth open amidst falling masonry and blinding dust clouds, {WRATH_CINEMA_TAIL}"},
    {"tag": "islamic_owner_two_gardens", "scope": "islamic", "kind": "world", "audio_profile": "thunder", "keywords_ar": "صاحب الجنتين، عنب، نخيل، حسبان، بستان", "prompt_en": f"Lush vineyard orchard suddenly struck by ferocious black storm winds and blinding lightning bolts illuminating blackened storm clouds on the horizon, no people, {WRATH_CINEMA_TAIL}"},
    {"tag": "islamic_badr_angel_aid", "scope": "islamic", "kind": "world", "audio_profile": "wind", "keywords_ar": "غزوة بدر، بدر، نصر، مدد، فرقان", "prompt_en": f"Sweeping desert plain of Badr at breaking dawn as bright pillars of natural morning light pierce parted clouds amidst windblown sand and fluttering green-ivory cloth banners, zero human figures, zero angels, {EPIC_CINEMA_TAIL}"},
    {"tag": "islamic_uhud_mountain_archers", "scope": "islamic", "kind": "world", "audio_profile": "wind", "keywords_ar": "غزوة أحد، جبل أحد، ثبات", "prompt_en": f"Majestic towering rose-red Mount Uhud rising starkly over Madinah desert plains bathed in dusty dawn light with swirling windblown sand, zero human figures, {EPIC_CINEMA_TAIL}"},
    {"tag": "islamic_khandaq_trench_storm", "scope": "islamic", "kind": "world", "audio_profile": "wind", "keywords_ar": "غزوة الخندق، الأحزاب، خندق، ريح، حصار", "prompt_en": f"Deep rocky defensive trench cut across volcanic basalt ground at night as violent freezing gale winds scatter blazing embers from campfires beneath stormy skies, zero people, {WRATH_CINEMA_TAIL}"},
    {"tag": "islamic_hudaybiyyah_tree_oath", "scope": "islamic", "kind": "world", "audio_profile": "none", "keywords_ar": "الحديبية، شجرة، صلح، سكينة", "prompt_en": f"Ancient solitary acacia tree in a serene sun-drenched desert plain bathed in calm golden afternoon light shafts with gentle dust motes, no people, {EPIC_CINEMA_TAIL}"},
    {"tag": "islamic_fath_makkah_banners", "scope": "islamic", "kind": "world", "audio_profile": "none", "keywords_ar": "فتح مكة، مكة، مشاعل، نصر", "prompt_en": f"Breathtaking night panorama of rugged dark mountain ridges around Makkah glowing with thousands of distant warm torch fires under starry sky toward dawn, zero people, {EPIC_CINEMA_TAIL}"},
    {"tag": "islamic_qadisiyyah_yarmouk_conquests", "scope": "islamic", "kind": "world", "audio_profile": "wind", "keywords_ar": "الفتوحات، اليرموك، القادسية، رايات، عدل", "prompt_en": f"Vast sweeping plains and canyon valley at fiery sunrise with tall dark-emerald and ivory silk banners fluttering in gale wind over swirling horizon dust, zero people, {EPIC_CINEMA_TAIL}"},
    {"tag": "islamic_isra_buraq_jerusalem", "scope": "islamic", "kind": "world", "audio_profile": "none", "keywords_ar": "الإسراء والمعراج، المسجد الأقصى، قدس، معراج، سماء", "prompt_en": f"Breathtaking moonlit aerial view of historic Jerusalem Old City and Al-Aqsa compound shining peacefully under a deep starry night sky, zero human figures, zero angels, {EPIC_CINEMA_TAIL}"},
    {"tag": "islamic_sidrat_al_muntaha", "scope": "islamic", "kind": "world", "audio_profile": "none", "keywords_ar": "سدرة المنتهى، سماء سابعة، جنة المأوى، لؤلؤ", "prompt_en": f"Transcendent breathtaking cosmic canopy of shimmering golden-emerald light above high sunlit clouds and cosmic stars, zero human figures, zero winged beings, {EPIC_CINEMA_TAIL}"},
    {"tag": "islamic_quran_night_qadr", "scope": "islamic", "kind": "world", "audio_profile": "none", "keywords_ar": "ليلة القدر، سلام، فجر، قرآن، رمضان، رحمة", "prompt_en": f"Ultra-serene luminous crystal-clear night sky pouring gentle silver starlight down upon tranquil olive groves and calm waters until serene golden dawn breaks on the horizon, zero human figures, zero angels, {EPIC_CINEMA_TAIL}"},
    {"tag": "islamic_grave_garden_light", "scope": "islamic", "kind": "world", "audio_profile": "water_spring", "keywords_ar": "القبر، روضة من رياض الجنة، برزخ، نور", "prompt_en": f"Dark silent stone chamber opening onto an infinite glowing green valley filled with flowing clear spring water and radiant golden sunlight beams, no people, {EPIC_CINEMA_TAIL}"},
    {"tag": "islamic_sirat_bridge_light", "scope": "islamic", "kind": "world", "allow_disbelievers_torment": True, "audio_profile": "hellfire", "keywords_ar": "الصراط، يوم القيامة، حشر، جهنم", "prompt_en": f"Terrifying razor-thin luminous bridge spanning high across a bottomless fiery chasm of Hellfire filled with black swirling smoke, colossal red-hot iron hooks (kalalib) and roaring crimson inferno sparks surging from below, clearly lit by fireglow, zero righteous figures, {WRATH_CINEMA_TAIL}"},
]

# تم تنقية مشاهد دمشق من التبرج والعشاق والأيدي المكشوفة وفق الضوابط الشرعية
ROMANCE_DAMASCUS_SCENES = [
    {"tag": "romance_damascus_rain_alley", "scope": "romance", "kind": "world", "audio_profile": "rain", "keywords_ar": "دمشق القديمة، حارة، مطر، ياسمين، فوانيس", "prompt_en": f"Poetic Old Damascus cobblestone alley during real evening rain, historic limestone arches and wooden Mashrabiya windows glowing with warm brass lanterns, wet white jasmine and crimson Damask roses swaying in rain with rippling puddles, no people, {EPIC_CINEMA_TAIL}"},
    {"tag": "romance_damascus_courtyard", "scope": "romance", "kind": "world", "audio_profile": "rain", "keywords_ar": "أرض الديار، دمشق، بحرة، ياسمين، نارنج، مطر", "prompt_en": f"Historic Old Damascus courtyard house at twilight under falling rain, octagonal marble fountain rippling actively with raindrops, swaying bitter-orange trees and jasmine vines beside glowing lanterns reflecting on wet stone tiles, no people, {EPIC_CINEMA_TAIL}"},
    {"tag": "romance_rose_arch_rain", "scope": "romance", "kind": "world", "audio_profile": "rain", "keywords_ar": "ورود، أزهار، مطر، قوس، ربيع", "prompt_en": f"Ancient stone garden archway draped in thousands of crimson Damask roses and ivory jasmine blossoms swaying in falling evening rain, warm lantern bokeh lights shimmering through mist, no people, {EPIC_CINEMA_TAIL}"},
    {"tag": "romance_puddle_lanterns", "scope": "romance", "kind": "world", "audio_profile": "rain", "keywords_ar": "قطرات، مطر، انعكاس، أضواء، ليل", "prompt_en": f"Low-angle real macro cinema shot of silver raindrops splashing and creating concentric ripples in a wet Old Damascus stone puddle reflecting warm golden lanterns and drifting crimson rose petals, no people, {EPIC_CINEMA_TAIL}"},
    {"tag": "romance_love_fairies_garden", "scope": "romance", "kind": "world", "audio_profile": "none", "keywords_ar": "حديقة، أزهار، ليل، ياسمين، سحر", "prompt_en": f"Mesmerizing twilight rose garden where tiny glowing golden fireflies dance gently amidst swaying Damask roses and drifting petals in soft mist, no people, {EPIC_CINEMA_TAIL}"},
    {"tag": "fx_butterflies_colorful", "scope": "romance", "kind": "overlay", "keywords_ar": "فراشات ملونة، ألوان، أجنحة", "prompt_en": "Multicolored iridescent butterflies in sapphire blue, emerald and gold fluttering actively across the frame trailing fine sparkling dust, isolated on a pure solid pitch black background, cinema VFX overlay"},
    {"tag": "fx_fairy_lights_dance", "scope": "romance", "kind": "overlay", "keywords_ar": "أضواء سحرية، لمعان، نور", "prompt_en": "Graceful tiny glowing golden light-wisps dancing softly in spiral trails, isolated on a pure solid pitch black background, cinema VFX overlay"},
    {"tag": "fx_romantic_rain_bokeh", "scope": "romance", "kind": "overlay", "keywords_ar": "مطر، أضواء، دمشق، ليل", "prompt_en": "Fine shimmering silver evening rain streaks falling fast illuminated by warm amber floating bokeh droplets, isolated on a pure solid pitch black background, cinema VFX overlay"},
]

KIDS_STORY_ELEMENTS = [
    {"tag": "story_ant_leaf", "scope": "kids", "kind": "story_elem", "audio_profile": "none", "keywords_ar": "نملة، سليمان، وادي، حشرة، تحذير", "prompt_en": f"Hyper-detailed real macro documentary shot of a glistening brown ant walking steadily along a swaying emerald leaf covered in sparkling morning dewdrops against a sunlit wildflower valley, {EPIC_CINEMA_TAIL}"},
    {"tag": "story_hoopoe_flight", "scope": "kids", "kind": "story_elem", "audio_profile": "birds", "keywords_ar": "هدهد، طير، طيور، سليمان، سبأ، طيران", "prompt_en": f"Photorealistic hoopoe bird with feathered crest flapping its wings and soaring swiftly across a golden sunlit desert oasis and flowing waterfalls, camera tracking flight, {EPIC_CINEMA_TAIL}"},
    {"tag": "story_whale_ocean", "scope": "kids", "kind": "story_elem", "audio_profile": "flood", "keywords_ar": "حوت، يونس، أعماق، تسبيح، بحر", "prompt_en": f"Real colossal gentle whale swimming gracefully through deep luminous turquoise ocean waters pierced by shimmering silver light shafts and drifting underwater bubbles, {EPIC_CINEMA_TAIL}"},
    {"tag": "story_elephants_valley", "scope": "kids", "kind": "story_elem", "audio_profile": "wind", "keywords_ar": "فيل، أبرهة، طير أبابيل، كعبة، حماية", "prompt_en": f"Real majestic elephant walking slowly and pausing in a vast golden desert canyon beneath moving sunlit clouds and flocks of birds soaring high above, {EPIC_CINEMA_TAIL}"},
    {"tag": "story_crow_hillside", "scope": "kids", "kind": "story_elem", "audio_profile": "birds", "keywords_ar": "غراب، تعلم، تراب، جبل، صخور", "prompt_en": f"Real sleek black crow landing softly and hopping on rocky hillside moss overlooking a misty mountain valley and flowing waterfall at dawn, {EPIC_CINEMA_TAIL}"},
    {"tag": "story_kitten_fountain", "scope": "kids", "kind": "story_elem", "audio_profile": "water_spring", "keywords_ar": "قطة، هرة، رفق، حيوان", "prompt_en": f"Real fluffy tabby kitten lapping water gently beside a rippling carved stone courtyard fountain surrounded by swaying jasmine in warm golden sunbeams, {EPIC_CINEMA_TAIL}"},
    {"tag": "story_songbirds_garden", "scope": "kids", "kind": "story_elem", "audio_profile": "birds", "keywords_ar": "عصفور، نغير، طيور، حديقة، مواساة", "prompt_en": f"Real colorful delicate songbirds hopping and fluttering wings on a sunlit blooming almond branch in a lush flower garden with drifting petals, {EPIC_CINEMA_TAIL}"},
    {"tag": "story_dog_oasis", "scope": "kids", "kind": "story_elem", "audio_profile": "water_spring", "keywords_ar": "كلب، عطشان، بئر، سقيا، كهف، وفي", "prompt_en": f"Real gentle loyal brown dog drinking water beside a cool crystal oasis stone basin shaded by swaying palm trees in warm golden light, {EPIC_CINEMA_TAIL}"},
    {"tag": "story_sheep_meadow", "scope": "kids", "kind": "story_elem", "audio_profile": "none", "keywords_ar": "غنم، أغنام، بقرة، مرعى، مدين، رعي", "prompt_en": f"Real flock of fluffy white sheep walking and grazing across sunlit emerald hills dotted with swaying wildflowers beneath sweeping mountain peaks, {EPIC_CINEMA_TAIL}"},
    {"tag": "story_camel_canyon", "scope": "kids", "kind": "story_elem", "audio_profile": "none", "keywords_ar": "ناقة، إبل، جمل، صالح، ثمود، ماء", "prompt_en": f"Real majestic gentle camel walking calmly beside a rippling desert canyon spring pool bathed in warm sunset light, {EPIC_CINEMA_TAIL}"},
    {"tag": "story_wooden_boat", "scope": "kids", "kind": "story_elem", "audio_profile": "flood", "keywords_ar": "قارب، سفينة، خشبة، بحر، الخضر، سفر", "prompt_en": f"Real full-sized weathered bare wooden dhow sailboat gliding smoothly across rippling turquoise ocean waves toward a glowing golden horizon, zero flags, {EPIC_CINEMA_TAIL}"},
    {"tag": "story_fruit_picnic", "scope": "kids", "kind": "story_elem", "audio_profile": "none", "keywords_ar": "طعام، تمر، فاكهة، بسم الله، صدقة، إيثار", "prompt_en": f"Woven baskets overflowing with glistening ripe dates, figs, pomegranates and fresh fruit on a sunlit garden mat beneath swaying olive tree shadows and drifting sunlight motes, no people, {EPIC_CINEMA_TAIL}"},
]

KIDS_CHARACTER_ACTIONS = [
    {"tag": "char_zayd_hook_base", "scope": "kids", "kind": "char_portrait", "role": "boy", "keywords_ar": "زيد، ترويسة، بورتريه، كلام", "prompt_en": f"Close-up chest-up front-facing live-action cinema portrait of {NATURAL_BOY}, blinking naturally and looking warmly at the camera with a gentle natural smile, {CHAR_CINEMA_TAIL}"},
    {"tag": "char_nour_hook_base", "scope": "kids", "kind": "char_portrait", "role": "girl", "keywords_ar": "نور، ترويسة، بورتريه، كلام، محجبة", "prompt_en": f"Close-up chest-up front-facing live-action cinema portrait of {NATURAL_NOUR}, blinking naturally and looking warmly at the camera with a sweet natural smile, {CHAR_CINEMA_TAIL}"},
    {"tag": "char_mayar_hook_base", "scope": "kids", "kind": "char_portrait", "role": "mayar", "keywords_ar": "ميار، ترويسة، بورتريه، كلام، محجبة", "prompt_en": f"Close-up chest-up front-facing live-action cinema portrait of {NATURAL_MAYAR}, blinking naturally and looking warmly at the camera with a cheerful natural smile, {CHAR_CINEMA_TAIL}"},
    {"tag": "char_kids_seashore_play", "scope": "kids", "kind": "char_action", "role": "all", "keywords_ar": "بحر، شاطئ، لعب، رحلة، أمواج، ماء", "prompt_en": f"Medium wide live-action shot of {NATURAL_BOY} and {NATURAL_MAYAR} walking joyfully along a sunlit turquoise seashore beside rolling gentle waves and glowing sunset sky, {CHAR_CINEMA_TAIL}"},
    {"tag": "char_kids_boat_ride", "scope": "kids", "kind": "char_action", "role": "all", "keywords_ar": "قارب، بحر، نهر، رحلة، سفينة", "prompt_en": f"Medium live-action shot of {NATURAL_BOY} and {NATURAL_NOUR} sitting safely in a wooden boat gliding forward across rippling sunlit turquoise water framed by lush green islands, {CHAR_CINEMA_TAIL}"},
    {"tag": "char_kids_garden_walk", "scope": "kids", "kind": "char_action", "role": "all", "keywords_ar": "مشي، حديقة، بستان، غابة، طريق", "prompt_en": f"Medium wide live-action shot of {NATURAL_BOY}, {NATURAL_NOUR}, and {NATURAL_MAYAR} walking happily along a stone path through a sunlit green forest garden with drifting golden fireflies, {CHAR_CINEMA_TAIL}"},
    {"tag": "char_kids_stargazing_wonder", "scope": "kids", "kind": "char_action", "role": "all", "keywords_ar": "نجوم، سماء، ليل، قمر، تأمل، دهشة", "prompt_en": f"Medium live-action shot of {NATURAL_BOY} and {NATURAL_MAYAR} standing on a stone balcony glowing with warm brass lanterns looking up in wonder at a starry night sky, {CHAR_CINEMA_TAIL}"},
    {"tag": "char_kids_sharing_courtyard", "scope": "kids", "kind": "char_action", "role": "all", "keywords_ar": "عطاء، صدقة، مشاركة، بيت، بر، طعام، فاكهة", "prompt_en": f"Warm medium live-action shot of {NATURAL_NOUR} and {NATURAL_MAYAR} happily handing ripe dates and apples to {NATURAL_BOY} in a sunlit blooming stone courtyard, {CHAR_CINEMA_TAIL}"},
    {"tag": "char_zayd_pointing_wonder", "scope": "kids", "kind": "char_action", "role": "boy", "keywords_ar": "زيد، دهشة، إشارة، تأمل، حديقة", "prompt_en": f"Medium live-action shot of {NATURAL_BOY} standing in a sunlit wildflower valley pointing up in wonder toward colorful birds flying beneath cascading waterfalls, {CHAR_CINEMA_TAIL}"},
    {"tag": "char_mayar_butterfly_finger", "scope": "kids", "kind": "char_action", "role": "mayar", "keywords_ar": "ميار، فراشة، إصبع، زهور، حديقة، يد", "prompt_en": f"Close-up medium live-action shot of {NATURAL_MAYAR} smiling with pure joy as a shimmering butterfly lands delicately on her outstretched fingertip amidst blooming garden flowers, {CHAR_CINEMA_TAIL}"},
    {"tag": "char_kids_playing_birds", "scope": "kids", "kind": "char_action", "role": "all", "keywords_ar": "طيور، عصافير، لعب، يد، حديقة، رفق", "prompt_en": f"Heartwarming medium live-action shot of {NATURAL_BOY} and {NATURAL_NOUR} gently extending their hands in a sunlit flower meadow as colorful little songbirds flutter joyfully around their fingers, {CHAR_CINEMA_TAIL}"},
    {"tag": "char_mayar_react_garden", "scope": "kids", "kind": "char_action", "role": "mayar", "keywords_ar": "ميار، ابتسامة، زهور، فراشات، حديقة", "prompt_en": f"Medium live-action shot of {NATURAL_MAYAR} smiling joyfully while watching shimmering butterflies flutter around blooming garden flowers in golden sunbeams, {CHAR_CINEMA_TAIL}"},
    {"tag": "char_nour_courtyard_bloom", "scope": "kids", "kind": "char_action", "role": "girl", "keywords_ar": "نور، تأمل، حديقة، بستان، هدوء", "prompt_en": f"Medium live-action shot of {NATURAL_NOUR} sitting gracefully on a sunlit wooden bench overlooking a blooming green orchard and clear brook, no books, {CHAR_CINEMA_TAIL}"},
]


def _load_gemini_catalog_items() -> list[dict]:
    if not GEMINI_CATALOG_FILE.exists():
        return []
    try:
        data = json.loads(GEMINI_CATALOG_FILE.read_text(encoding="utf-8"))
        items = data.get("items", []) if isinstance(data, dict) else (data if isinstance(data, list) else [])
        return [it for it in items if isinstance(it, dict) and it.get("tag") and it.get("prompt_en")]
    except Exception:
        return []


def _load_kids_topics() -> list[dict]:
    ks_path = _REPO_ROOT / "scripts" / "kids_story.py"
    if not ks_path.exists():
        return []
    spec = importlib.util.spec_from_file_location("kids_story_scan", str(ks_path))
    if not spec or not spec.loader:
        return []
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
        return list(getattr(mod, "KIDS_STORY_TOPICS", []))
    except Exception:
        return []


def _map_topic_to_tags(topic: dict, all_items: list[dict]) -> list[str]:
    text_blob = " ".join([
        str(topic.get("series", "")), str(topic.get("title", "")),
        str(topic.get("lesson", "")), str(topic.get("plot_hint", "")), str(topic.get("setting", "")),
    ]).lower()
    matched = []
    for item in all_items:
        if item.get("scope") == "romance" or item.get("kind") == "char_portrait":
            continue
        kws = [k.strip().lower() for k in re.split(r"[،,]+", item.get("keywords_ar", "")) if k.strip()]
        if any(kw in text_blob for kw in kws):
            matched.append(item["tag"])
    return matched[:6] if matched else ["world_enchanted_forest"]


def build_manifest() -> dict:
    all_items = (
        SHARED_WORLDS + SHARED_FX_OVERLAYS + ISLAMIC_ARCHIVE_WORLDS + ISLAMIC_COSMIC_WRATH_HELLFIRE
        + ISLAMIC_PROPHETS_QURAN_CONQUESTS + ROMANCE_DAMASCUS_SCENES + KIDS_STORY_ELEMENTS + KIDS_CHARACTER_ACTIONS
    )
    seen_tags = {it["tag"] for it in all_items}
    gemini_items = _load_gemini_catalog_items()
    for g_it in gemini_items:
        if g_it["tag"] not in seen_tags:
            all_items.append(g_it)
            seen_tags.add(g_it["tag"])

    topic_coverage = {t["id"]: {"title": t.get("title", ""), "recommended_tags": _map_topic_to_tags(t, all_items)} for t in _load_kids_topics()}
    existing_bank = {}
    if BANK_STATE_FILE.exists():
        try:
            existing_bank = json.loads(BANK_STATE_FILE.read_text(encoding="utf-8")).get("clips", {})
        except Exception:
            existing_bank = {}
    pending = [it["tag"] for it in all_items if it["tag"] not in existing_bank]

    manifest = {
        "version": 10,
        "total_clips": len(all_items),
        "gemini_custom_count": len(gemini_items),
        "existing_in_telegram": len(existing_bank),
        "pending_count": len(pending),
        "pending_tags": pending,
        "items": all_items,
        "kids_65_coverage": topic_coverage,
    }
    MANIFEST_FILE.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST_FILE.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest


def main():
    m = build_manifest()
    print(f"✅ تم فحص {len(m['kids_65_coverage'])} قصة + الأرشيف الإسلامي + {m['gemini_custom_count']} مشهد مخصص من Gemini!", flush=True)
    print(f"📦 إجمالي الشرائح المطلوبة: {m['total_clips']} | المخزّن: {m['existing_in_telegram']} | المتبقي: {m['pending_count']}", flush=True)


if __name__ == "__main__":
    main()
```

---

#### 2) ملف `scripts/telegram_bank.py`
*(إضافة دعم حفظ `audio_profile` في السجل مع بقاء التوافق التام، وتفادي تسجيل الشرائح المحذوفة).*

```python
#!/usr/bin/env python3
"""
scripts/telegram_bank.py
========================
مدير «بنك الشرائح الموحّد» على تلجرام لجميع المشاريع:
1) يتحقق صامتاً من بقاء كل شريحة منشورة فعلياً في قناة المخزن (ويحذف المحذوف تلقائياً).
2) يقرأ الفهرس المثبّت (Pinned bank_index.json) بعد فلترة أي رسائل محذوفة.
3) يلتقط أي شرائح مرفوعة يدوياً عبر getUpdates.
4) يمنع التكرار بحفظ بصمات (file_id / file_unique_id / md5 / stock_id).
5) يحفظ الوسم الصوتي المطابق (audio_profile) لكل شريحة.
"""

from __future__ import annotations

import hashlib
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import requests

_REPO_ROOT = Path(__file__).resolve().parent.parent
MANIFEST_FILE = _REPO_ROOT / "state" / "bank_manifest.json"
BANK_STATE_FILE = _REPO_ROOT / "state" / "telegram_bank.json"

VIDEO_W = 720
VIDEO_H = 1280
FPS = 24


def _get_bot_token() -> str:
    return (os.getenv("TELEGRAM_BANK_BOT_TOKEN") or os.getenv("TELEGRAM_BOT_TOKEN") or "").strip()


def _get_bank_chat_id() -> str:
    return (os.getenv("TELEGRAM_BANK_CHAT_ID") or os.getenv("TELEGRAM_CHAT_ID") or "").strip()


def _normalize_ar(text: str) -> str:
    if not text:
        return ""
    text = re.sub(r"[\u064B-\u065F\u0670]", "", text)
    text = text.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا")
    text = text.replace("ة", "ه").replace("ى", "ي")
    return text.lower().strip()


def _file_md5(path: Path) -> str:
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _get_media_dur(path: Path, fallback: float = 5.0) -> float:
    try:
        r = subprocess.run(
            [
                "ffprobe", "-v", "error", "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1", str(path),
            ],
            capture_output=True, text=True, timeout=15,
        )
        v = float(r.stdout.strip() or 0)
        return v if v > 0 else fallback
    except Exception:
        return fallback


def _has_audio_stream(path: Path) -> bool:
    try:
        r = subprocess.run(
            [
                "ffprobe", "-v", "error", "-select_streams", "a",
                "-show_entries", "stream=codec_type", "-of", "csv=p=0", str(path),
            ],
            capture_output=True, text=True, timeout=15,
        )
        return "audio" in (r.stdout or "").lower()
    except Exception:
        return False


def load_bank_state() -> dict:
    if BANK_STATE_FILE.exists():
        try:
            data = json.loads(BANK_STATE_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                data.setdefault("clips", {})
                data.setdefault("last_update_id", 0)
                return data
        except Exception:
            pass
    return {"clips": {}, "last_update_id": 0}


def save_bank_state(state: dict):
    BANK_STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    BANK_STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def reset_bank_state():
    save_bank_state({"clips": {}, "last_update_id": 0})
    print("🧹 تم تصفير state/telegram_bank.json بالكامل.", flush=True)


def get_used_media_fingerprints(state: dict | None = None) -> tuple[set[str], set[str], set[str]]:
    st = state if state is not None else load_bank_state()
    f_uids: set[str] = set()
    md5s: set[str] = set()
    stock_ids: set[str] = set()
    for entries in (st.get("clips") or {}).values():
        if isinstance(entries, dict):
            entries = [entries]
        for e in entries:
            if e.get("file_unique_id"):
                f_uids.add(str(e["file_unique_id"]))
            if e.get("md5"):
                md5s.add(str(e["md5"]))
            if e.get("stock_id"):
                stock_ids.add(str(e["stock_id"]))
    return f_uids, md5s, stock_ids


def _load_extra_catalog_items() -> list[dict]:
    try:
        scripts_dir = str(Path(__file__).resolve().parent)
        if scripts_dir not in sys.path:
            sys.path.insert(0, scripts_dir)
        import bank_extra_catalog
        return bank_extra_catalog.get_extra_items()
    except Exception:
        return []


def _load_manifest_items() -> list[dict]:
    items: list[dict] = []
    if MANIFEST_FILE.exists():
        try:
            items = json.loads(MANIFEST_FILE.read_text(encoding="utf-8")).get("items", [])
        except Exception:
            items = []

    seen_tags = {it.get("tag") for it in items if it.get("tag")}
    for extra in _load_extra_catalog_items():
        tg = extra.get("tag")
        if tg and tg not in seen_tags:
            items.append(extra)
            seen_tags.add(tg)
    return items


def is_telegram_clip_alive(
    tok: str,
    bank_cid: str,
    msg_id: int = 0,
    file_id: str = "",
    session: requests.Session | None = None,
) -> bool:
    if not tok:
        return True
    sess = session or requests

    if bank_cid and int(msg_id or 0) > 0:
        for attempt in range(2):
            try:
                r = sess.post(
                    f"https://api.telegram.org/bot{tok}/editMessageReplyMarkup",
                    json={
                        "chat_id": bank_cid,
                        "message_id": int(msg_id),
                        "reply_markup": {"inline_keyboard": []},
                    },
                    timeout=12,
                )
                if r.status_code == 200:
                    return True
                if r.status_code == 429 and attempt == 0:
                    wait_s = min(10, int((r.json().get("parameters") or {}).get("retry_after", 3)))
                    time.sleep(wait_s)
                    continue
                desc = (r.json().get("description") or "").lower()
                if "message is not modified" in desc or "not enough rights" in desc:
                    return True
                if any(k in desc for k in ("not found", "message_id_invalid", "deleted", "identifier is not specified")):
                    return False
                return True
            except Exception:
                return True

    if file_id:
        try:
            r2 = sess.get(
                f"https://api.telegram.org/bot{tok}/getFile",
                params={"file_id": file_id},
                timeout=12,
            )
            if r2.status_code == 200 and r2.json().get("ok"):
                return True
            desc2 = (r2.json().get("description") or "").lower()
            if "file is too big" in desc2:
                return True
            if any(k in desc2 for k in ("wrong file_id", "invalid file_id", "file not found")):
                return False
        except Exception:
            return True

    return True


def prune_deleted_clips() -> int:
    tok = _get_bot_token()
    bank_cid = _get_bank_chat_id()
    if not tok or not bank_cid:
        return 0

    state = load_bank_state()
    clips = state.get("clips", {})
    if not clips:
        return 0

    removed = 0
    sess = requests.Session()
    try:
        for tag in list(clips.keys()):
            entries = clips.get(tag)
            if isinstance(entries, dict):
                entries = [entries]
            if not entries:
                del clips[tag]
                continue
            kept = []
            for e in entries:
                mid = int(e.get("msg_id") or 0)
                fid = str(e.get("file_id") or "")
                if is_telegram_clip_alive(tok, bank_cid, msg_id=mid, file_id=fid, session=sess):
                    kept.append(e)
                else:
                    removed += 1
            if kept:
                clips[tag] = kept
            else:
                del clips[tag]
    finally:
        sess.close()

    if removed > 0:
        save_bank_state(state)
        print(f"🧹 [تنظيف المخزن] تم إزالة {removed} شريحة محذوفة من قناة تلجرام.", flush=True)
    return removed


def register_clip_entry(
    state: dict,
    tag: str,
    file_id: str,
    msg_id: int = 0,
    duration: float = 5.0,
    source: str = "api_bank",
    replace: bool = False,
    file_unique_id: str = "",
    media_md5: str = "",
    stock_id: str = "",
    audio_profile: str = "",
):
    clips = state.setdefault("clips", {})
    new_entry = {
        "file_id": file_id,
        "msg_id": int(msg_id or 0),
        "duration": round(float(duration or 5.0), 2),
        "source": source,
    }
    if file_unique_id:
        new_entry["file_unique_id"] = file_unique_id
    if media_md5:
        new_entry["md5"] = media_md5
    if stock_id:
        new_entry["stock_id"] = stock_id
    if audio_profile:
        new_entry["audio_profile"] = audio_profile

    if replace:
        clips[tag] = [new_entry]
        return

    entries = clips.setdefault(tag, [])
    if isinstance(entries, dict):
        entries = [entries]
        clips[tag] = entries
    if any(
        e.get("file_id") == file_id
        or (file_unique_id and e.get("file_unique_id") == file_unique_id)
        for e in entries
    ):
        return
    entries.append(new_entry)


def upload_clip_to_bank(
    video_path: str | Path,
    tag: str,
    scope: str = "shared",
    kind: str = "world",
    duration: float = 5.0,
    source: str = "api_bank",
    save_state: bool = True,
    replace: bool = True,
    stock_id: str = "",
    audio_profile: str = "",
) -> dict | None:
    tok = _get_bot_token()
    cid = _get_bank_chat_id()
    vp = Path(video_path)
    if not tok or not cid or not vp.exists() or vp.stat().st_size < 10000:
        print("⚠️ تعذر الرفع للبنك: تأكد من TELEGRAM_BOT_TOKEN و TELEGRAM_BANK_CHAT_ID وملف الفيديو.", flush=True)
        return None

    clean_tag = re.sub(r"[^a-zA-Z0-9_]", "", tag.strip())
    caption = f"#{clean_tag} | scope:{scope} | kind:{kind} | src:{source}" + (f" | sfx:{audio_profile}" if audio_profile else "")
    media_md5 = _file_md5(vp)

    for attempt in range(3):
        try:
            with open(vp, "rb") as vf:
                r = requests.post(
                    f"https://api.telegram.org/bot{tok}/sendVideo",
                    data={"chat_id": cid, "caption": caption, "supports_streaming": "true"},
                    files={"video": vf},
                    timeout=120,
                )
            if r.status_code == 429 and attempt < 2:
                wait_s = min(20, int((r.json().get("parameters") or {}).get("retry_after", 5)))
                time.sleep(wait_s)
                continue
            data = r.json() if r.status_code == 200 else {}
            if not data.get("ok"):
                print(f"❌ فشل رفع الشريحة ({clean_tag}): {r.text[:160]}", flush=True)
                return None

            msg = data["result"]
            vid_obj = msg.get("video") or msg.get("document") or {}
            file_id = vid_obj.get("file_id")
            file_uid = vid_obj.get("file_unique_id") or ""
            msg_id = msg.get("message_id", 0)
            vid_dur = float(vid_obj.get("duration") or duration or 5.0)
            if not file_id:
                return None

            if save_state:
                state = load_bank_state()
                register_clip_entry(
                    state,
                    clean_tag,
                    file_id,
                    msg_id=msg_id,
                    duration=vid_dur,
                    source=source,
                    replace=replace,
                    file_unique_id=file_uid,
                    media_md5=media_md5,
                    stock_id=stock_id,
                    audio_profile=audio_profile,
                )
                save_bank_state(state)

            print(f"   ☁️ [Bank Upload] #{clean_tag} -> file_id محفوظ ({vid_dur:.1f}ث)", flush=True)
            return {
                "tag": clean_tag,
                "file_id": file_id,
                "file_unique_id": file_uid,
                "md5": media_md5,
                "stock_id": stock_id,
                "audio_profile": audio_profile,
                "msg_id": msg_id,
                "duration": vid_dur,
                "source": source,
            }
        except Exception as e:
            if attempt < 2:
                time.sleep(3)
                continue
            print(f"⚠️ خطأ أثناء رفع {clean_tag} لتلجرام: {str(e)[:100]}", flush=True)
            return None
    return None


def merge_uploaded_records(records: list[dict], replace_older: bool = False, verify_alive: bool = False) -> int:
    if not records:
        return 0
    tok = _get_bot_token()
    bank_cid = _get_bank_chat_id()
    state = load_bank_state()
    added = 0
    sess = requests.Session() if verify_alive else None
    try:
        for rec in records:
            tag = rec.get("tag")
            fid = rec.get("file_id")
            mid = int(rec.get("msg_id") or 0)
            if not tag or not fid:
                continue
            if verify_alive and tok and bank_cid:
                if not is_telegram_clip_alive(tok, bank_cid, msg_id=mid, file_id=fid, session=sess):
                    continue
            existing_entries = state.get("clips", {}).get(tag, [])
            already_has = any(
                e.get("file_id") == fid
                for e in (existing_entries if isinstance(existing_entries, list) else [existing_entries])
            )
            register_clip_entry(
                state,
                tag=tag,
                file_id=fid,
                msg_id=mid,
                duration=rec.get("duration", 5.0),
                source=rec.get("source", "api_bank"),
                replace=replace_older,
                file_unique_id=str(rec.get("file_unique_id") or ""),
                media_md5=str(rec.get("md5") or ""),
                stock_id=str(rec.get("stock_id") or ""),
                audio_profile=str(rec.get("audio_profile") or ""),
            )
            if not already_has:
                added += 1
    finally:
        if sess is not None:
            sess.close()

    if added > 0:
        save_bank_state(state)
    return added


def download_file_id(file_id: str, out_path: Path) -> bool:
    tok = _get_bot_token()
    if not tok or not file_id:
        return False
    for attempt in range(3):
        try:
            r = requests.get(
                f"https://api.telegram.org/bot{tok}/getFile",
                params={"file_id": file_id},
                timeout=20,
            )
            if r.status_code != 200 or not r.json().get("ok"):
                return False
            fpath = (r.json().get("result") or {}).get("file_path")
            if not fpath:
                return False

            dl = requests.get(f"https://api.telegram.org/file/bot{tok}/{fpath}", timeout=60, stream=True)
            if dl.status_code != 200:
                continue
            out_path.parent.mkdir(parents=True, exist_ok=True)
            with open(out_path, "wb") as f:
                for chunk in dl.iter_content(32768):
                    f.write(chunk)
            if out_path.exists() and out_path.stat().st_size > 10:
                return True
        except Exception as e:
            if attempt == 2:
                print(f"⚠️ تعذر تنزيل الملف من تلجرام: {str(e)[:80]}", flush=True)
            time.sleep(2)
    return False


def sync_pinned_index_from_telegram() -> int:
    tok = _get_bot_token()
    bank_cid = _get_bank_chat_id()
    if not tok or not bank_cid:
        return 0

    try:
        r = requests.get(
            f"https://api.telegram.org/bot{tok}/getChat",
            params={"chat_id": bank_cid},
            timeout=20,
        )
        if r.status_code != 200 or not r.json().get("ok"):
            return 0
        pinned = (r.json().get("result") or {}).get("pinned_message") or {}
        doc = pinned.get("document") or {}
        fid = doc.get("file_id")
        fname = (doc.get("file_name") or "").lower()
        if not fid or "bank_index" not in fname:
            return 0

        tmp_dir = Path(tempfile.mkdtemp(prefix="tg_idx_"))
        try:
            idx_path = tmp_dir / "bank_index.json"
            if not download_file_id(fid, idx_path):
                return 0
            data = json.loads(idx_path.read_text(encoding="utf-8"))
            recs = data if isinstance(data, list) else data.get("records", [])
            return merge_uploaded_records(recs, verify_alive=True)
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)
    except Exception as e:
        print(f"⚠️ فشل قراءة الفهرس المثبّت: {str(e)[:80]}", flush=True)
        return 0


def sync_from_bot_updates(prune_deleted: bool = True) -> int:
    if prune_deleted:
        prune_deleted_clips()

    added = sync_pinned_index_from_telegram()

    tok = _get_bot_token()
    bank_cid = _get_bank_chat_id()
    if not tok:
        return added

    state = load_bank_state()
    offset = int(state.get("last_update_id") or 0)
    if offset > 0:
        offset += 1

    try:
        r = requests.get(
            f"https://api.telegram.org/bot{tok}/getUpdates",
            params={"offset": offset, "limit": 100, "allowed_updates": json.dumps(["channel_post", "message"])},
            timeout=20,
        )
        if r.status_code != 200 or not r.json().get("ok"):
            return added
        updates = r.json().get("result", [])
        for upd in updates:
            uid = int(upd.get("update_id", 0))
            if uid > state.get("last_update_id", 0):
                state["last_update_id"] = uid
            msg = upd.get("channel_post") or upd.get("message") or {}
            chat_id = str((msg.get("chat") or {}).get("id", ""))
            if bank_cid and chat_id != bank_cid:
                continue
            vid_obj = msg.get("video") or msg.get("document")
            if not vid_obj:
                continue
            fid = vid_obj.get("file_id")
            fuid = vid_obj.get("file_unique_id") or ""
            cap = msg.get("caption") or ""
            tags = re.findall(r"#([a-zA-Z0-9_]+)", cap)
            sfx_m = re.search(r"sfx:([a-zA-Z0-9_]+)", cap)
            sfx_p = sfx_m.group(1) if sfx_m else ""
            if fid and tags:
                for tg in tags:
                    entries = state.get("clips", {}).get(tg, [])
                    already = any(
                        e.get("file_id") == fid or (fuid and e.get("file_unique_id") == fuid)
                        for e in (entries if isinstance(entries, list) else [entries])
                    )
                    register_clip_entry(
                        state,
                        tag=tg,
                        file_id=fid,
                        msg_id=msg.get("message_id", 0),
                        duration=float(vid_obj.get("duration") or 5.0),
                        source="telegram_sync",
                        replace=True,
                        file_unique_id=fuid,
                        audio_profile=sfx_p,
                    )
                    if not already:
                        added += 1
        save_bank_state(state)
    except Exception as e:
        print(f"⚠️ فشل مزامنة تحديثات تلجرام: {str(e)[:80]}", flush=True)
    return added


def fetch_clip_by_tag(
    tag: str,
    out_path: str | Path,
    used_file_ids: set[str] | None = None,
    cache_dir: Path | None = None,
) -> Path | None:
    state = load_bank_state()
    entries = state.get("clips", {}).get(tag)
    if isinstance(entries, dict):
        entries = [entries]
    if not entries:
        return None

    used = used_file_ids if used_file_ids is not None else set()
    fresh = [e for e in entries if e.get("file_id") and e["file_id"] not in used]
    pool = fresh or [e for e in entries if e.get("file_id")]
    if not pool:
        return None

    chosen = random.choice(pool)
    fid = chosen["file_id"]
    out_p = Path(out_path)

    if cache_dir:
        cache_dir.mkdir(parents=True, exist_ok=True)
        fid_hash = hashlib.md5(fid.encode("utf-8")).hexdigest()[:12]
        cached = cache_dir / f"bank_{fid_hash}.mp4"
        if cached.exists() and cached.stat().st_size > 10000:
            shutil.copy2(cached, out_p)
            used.add(fid)
            return out_p
        if download_file_id(fid, cached) and cached.stat().st_size > 10000:
            shutil.copy2(cached, out_p)
            used.add(fid)
            return out_p
        return None

    if download_file_id(fid, out_p) and out_p.stat().st_size > 10000:
        used.add(fid)
        return out_p
    return None


def fetch_by_keywords(
    text_ar: str,
    out_path: str | Path,
    allowed_scopes: tuple[str, ...] = ("shared",),
    allowed_kinds: tuple[str, ...] = ("world",),
    used_file_ids: set[str] | None = None,
    cache_dir: Path | None = None,
    tag_prefixes: tuple[str, ...] | None = None,
) -> tuple[str | None, Path | None]:
    state = load_bank_state()
    available_tags = set(state.get("clips", {}).keys())
    if not available_tags:
        return None, None

    items = _load_manifest_items()
    candidates = [
        it for it in items
        if it.get("tag") in available_tags
        and it.get("scope") in allowed_scopes
        and it.get("kind") in allowed_kinds
        and (not tag_prefixes or str(it.get("tag", "")).startswith(tag_prefixes))
    ]
    if not candidates:
        if "world" in allowed_kinds:
            fallback_prefixes = tag_prefixes or (("islamic_",) if "islamic" in allowed_scopes else ("world_",))
            pool_tags = [t for t in available_tags if t.startswith(fallback_prefixes)]
            if pool_tags:
                tg = random.choice(pool_tags)
                p = fetch_clip_by_tag(tg, out_path, used_file_ids=used_file_ids, cache_dir=cache_dir)
                return (tg, p) if p else (None, None)
        return None, None

    text_norm = _normalize_ar(text_ar or "")
    scored: list[tuple[int, dict]] = []
    for it in candidates:
        kws = [_normalize_ar(k) for k in re.split(r"[،,]+", it.get("keywords_ar", "")) if k.strip()]
        score = sum(1 for kw in kws if kw and kw in text_norm)
        scored.append((score, it))

    max_score = max(s for s, _ in scored)
    best_pool = [it for s, it in scored if s == max_score]
    chosen_item = random.choice(best_pool)
    tg = chosen_item["tag"]
    p = fetch_clip_by_tag(tg, out_path, used_file_ids=used_file_ids, cache_dir=cache_dir)
    return (tg, p) if p else (None, None)


def fetch_islamic_sacred(
    text_ar: str,
    out_path: str | Path,
    category: str = "any",
    used_file_ids: set[str] | None = None,
    cache_dir: Path | None = None,
) -> tuple[str | None, Path | None]:
    return fetch_by_keywords(
        text_ar=text_ar,
        out_path=out_path,
        allowed_scopes=("islamic", "shared"),
        allowed_kinds=("world",),
        used_file_ids=used_file_ids,
        cache_dir=cache_dir,
        tag_prefixes=None,
    )


def fetch_miracle_world(
    text_ar: str,
    out_path: str | Path,
    used_file_ids: set[str] | None = None,
    cache_dir: Path | None = None,
) -> tuple[str | None, Path | None]:
    return fetch_by_keywords(
        text_ar=text_ar,
        out_path=out_path,
        allowed_scopes=("shared",),
        allowed_kinds=("world",),
        used_file_ids=used_file_ids,
        cache_dir=cache_dir,
        tag_prefixes=("world_miracle_",),
    )


def compose_world_with_fx(
    world_mp4: str | Path,
    out_mp4: str | Path,
    target_dur: float,
    fx_mp4: str | Path | None = None,
    fx_opacity: float = 0.72,
    w: int = VIDEO_W,
    h: int = VIDEO_H,
    fps: int = FPS,
    keep_audio: bool = True,
) -> bool:
    wp = Path(world_mp4)
    op = Path(out_mp4)
    if not wp.exists():
        return False

    try:
        w_dur = _get_media_dur(wp, 5.0)
        has_aud = keep_audio and _has_audio_stream(wp)
        fade_out_st = max(0.0, target_dur - 0.25)

        if w_dur >= target_dur - 0.10:
            bg_expr = f"[0:v]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps={fps},format=gbrp[bg]"
            aud_expr = (
                f"[0:a]atrim=0:{target_dur:.3f},asetpts=PTS-STARTPTS,"
                f"afade=t=in:st=0:d=0.10,afade=t=out:st={fade_out_st:.3f}:d=0.25[a]"
            )
        elif target_dur <= w_dur * 1.35:
            pts_f = target_dur / w_dur
            tempo_f = max(0.5, min(2.0, 1.0 / pts_f))
            bg_expr = f"[0:v]setpts={pts_f:.4f}*PTS,scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps={fps},format=gbrp[bg]"
            aud_expr = (
                f"[0:a]atempo={tempo_f:.4f},atrim=0:{target_dur:.3f},asetpts=PTS-STARTPTS,"
                f"afade=t=in:st=0:d=0.10,afade=t=out:st={fade_out_st:.3f}:d=0.25[a]"
            )
        else:
            bg_expr = (
                f"[0:v]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps={fps},format=gbrp[fwd];"
                f"[fwd]split[a][b];[b]reverse[rev];[a][rev]concat=n=2:v=1:a=0[pp];"
                f"[pp]loop=loop=-1:size=32767:start=0[bg]"
            )
            aud_expr = (
                f"[0:a]aloop=loop=-1:size=2000000000,atrim=0:{target_dur:.3f},asetpts=PTS-STARTPTS,"
                f"afade=t=in:st=0:d=0.10,afade=t=out:st={fade_out_st:.3f}:d=0.25[a]"
            )

        if fx_mp4 and Path(fx_mp4).exists():
            fx_dur = _get_media_dur(Path(fx_mp4), 5.0)
            if fx_dur >= target_dur - 0.10:
                fx_expr = (
                    f"[1:v]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps={fps},format=gbrp,"
                    f"colorchannelmixer=rr={fx_opacity:.2f}:gg={fx_opacity:.2f}:bb={fx_opacity:.2f}[fx]"
                )
            else:
                fx_expr = (
                    f"[1:v]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps={fps},format=gbrp,"
                    f"colorchannelmixer=rr={fx_opacity:.2f}:gg={fx_opacity:.2f}:bb={fx_opacity:.2f}[fxf];"
                    f"[fxf]split[fa][fb];[fb]reverse[fxr];[fa][fxr]concat=n=2:v=1:a=0[fxp];"
                    f"[fxp]loop=loop=-1:size=32767:start=0[fx]"
                )
            fc = f"{bg_expr};{fx_expr};[bg][fx]blend=all_mode=screen:shortest=1,format=yuv420p,setsar=1[v]"
            inputs = ["-i", str(wp), "-i", str(fx_mp4)]
        else:
            fc = f"{bg_expr};[bg]format=yuv420p,setsar=1[v]"
            inputs = ["-i", str(wp)]

        if has_aud:
            fc = f"{fc};{aud_expr}"
            cmd = [
                "ffmpeg", "-y", "-loglevel", "error",
                *inputs,
                "-filter_complex", fc, "-map", "[v]", "-map", "[a]", "-t", f"{target_dur:.3f}",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-fps_mode", "cfr",
                "-c:a", "aac", "-b:a", "160k", "-ar", "44100", str(op),
            ]
        else:
            cmd = [
                "ffmpeg", "-y", "-loglevel", "error",
                *inputs,
                "-filter_complex", fc, "-map", "[v]", "-t", f"{target_dur:.3f}",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-fps_mode", "cfr", "-an", str(op),
            ]

        subprocess.run(cmd, check=True, capture_output=True, timeout=120)
        return op.exists() and op.stat().st_size > 15000
    except Exception as e:
        print(f"⚠️ فشل دمج الخلفية مع المؤثرات: {str(e)[:80]}", flush=True)
        return False


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    if cmd == "reset":
        reset_bank_state()
    elif cmd in ("prune", "verify"):
        rem = prune_deleted_clips()
        st = load_bank_state()
        print(f"🧹 تم التحقق من القناة: حُذف {rem} سجل غير موجود | المتبقي الفعلي: {len(st.get('clips', {}))} وسم", flush=True)
    elif cmd == "sync":
        added = sync_from_bot_updates(prune_deleted=True)
        st = load_bank_state()
        print(f"🔄 تمت المزامنة: +{added} شريحة جديدة | إجمالي الوسوم المخزنة: {len(st.get('clips', {}))}", flush=True)
    elif cmd == "catalog":
        items = _load_manifest_items()
        print(f"📚 إجمالي الشرائح في الكتالوج الكلي: {len(items)}", flush=True)
        for it in items:
            print(f"   • #{it.get('tag')} [{it.get('scope')}/{it.get('kind')}]", flush=True)
    else:
        st = load_bank_state()
        clips = st.get("clips", {})
        total_files = sum(len(v) if isinstance(v, list) else 1 for v in clips.values())
        print(f"📊 حالة بنك تلجرام: {len(clips)} وسم جاهز | {total_files} شريحة مخزنة", flush=True)
        for tg, vals in sorted(clips.items()):
            cnt = len(vals) if isinstance(vals, list) else 1
            print(f"   • #{tg}: {cnt} نسخة", flush=True)


if __name__ == "__main__":
    main()
```

---

#### 3) ملف `scripts/api_bank_worker.py`
*(إزالة `MAGICAL_PALETTES` العشوائي، إضافة فحص Gemini Vision على الصورة المفتاحية قبل التحريك + فحص الفيديو بعد التوليد، حظر الكتب والدفاتر والأوراق، وفحص الصوت الطبيعي الصارم ضد الأصوات المصطنعة بالذكاء الاصطناعي وتعارض الأصوات).*

```python
#!/usr/bin/env python3
"""
scripts/api_bank_worker.py
==========================
مصنع الشرائح الهجين لمخزن تلجرام:
- بدون حقن ألوان أو فوانيس عشوائية (كل مشهد يطابق وصفه الدقيق 100%).
- فحص بصري مزدوج عبر Gemini Vision (للصورة المفتاحية قبل التحريك + إطارات الفيديو النهائي).
- حظر تام للكتب والدفاتر والكتابات والتجسيد المحرم (باستثناء عذاب الكفار البشع المنفر).
- فحص سمعي إجباري (Fail-Closed) لقبول تسجيلات طبيعية حقيقية مطابقة للمشهد فقط ومنع أي صوت موسيقي أو ذكاء صناعي.
"""
from __future__ import annotations

import base64, hashlib, inspect, io, json, multiprocessing, os, random, re, shutil, subprocess, sys, tempfile, time
from pathlib import Path
import requests

_REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_REPO_ROOT))
sys.path.insert(0, str(_REPO_ROOT / "scripts"))

import bank_manifest
import telegram_bank

try:
    import bank_extra_catalog
except Exception:
    bank_extra_catalog = None
try:
    from config import PIXABAY_KEY as _CFG_PIXABAY_KEY, FREESOUND_API_KEY as _CFG_FREESOUND_KEY
except Exception:
    _CFG_PIXABAY_KEY, _CFG_FREESOUND_KEY = "", ""
try:
    from filters_loader import is_safe_tag as _repo_is_safe_tag
except Exception:
    _repo_is_safe_tag = None

UA_HEADER = {"User-Agent": "MalakAlMarifa/9.5 (https://github.com/qamarsyria/malak-factory)"}
DEAPI_BASE = "https://api.deapi.ai"
DEAPI_MODEL = os.getenv("DEAPI_VIDEO_MODEL", "Ltx2_5_22B_Dist_INT8").strip()
BATCH_SIZE = max(1, min(40, int(os.getenv("API_BANK_BATCH_SIZE", "12"))))
BATCH_MODE = os.getenv("API_BATCH_MODE", "auto").strip().lower()
REBUILD_WRATH = os.getenv("API_REBUILD_WRATH", "0").strip().lower() in ("1", "true", "yes")
ENABLE_SYNC_AUDIO = os.getenv("API_ENABLE_SYNC_AUDIO", "1").strip().lower() in ("1", "true", "yes")
RESET_BANK = os.getenv("API_RESET_BANK", "0").strip().lower() in ("1", "true", "yes")
HF_SPACE_TIMEOUT_SEC = max(60, int(os.getenv("HF_HARD_TIMEOUT_SEC", "105")))

WORK_DIR = Path(tempfile.mkdtemp(prefix="api_bank_"))
BANK_INDEX_FILE = WORK_DIR / "bank_index.json"
HF_I2V_SPACES = ["zerogpu-aoti/wan2-2-fp8da-aoti-faster", "r3gm/wan2-2-fp8da-aoti-preview", "Lightricks/LTX-2-3", "dream2589632147/Dream-wan2-2-fp8da-aoti-preview-2", "multimodalart/wan2-1-fast"]
HF_T2V_SPACES = ["Lightricks/LTX-2-3"]

STOCK_QUERY_MAP: dict[str, list[str]] = {
    "islamic_volcano_eruption": ["lava eruption", "molten lava", "volcano eruption"],
    "world_volcano_canyon": ["lava eruption", "molten lava", "volcano eruption"],
    "islamic_hellfire_warning": ["wildfire forest", "forest wildfire", "lava eruption"],
    "islamic_okhdood_trench": ["wildfire forest", "lava eruption", "molten lava"],
    "islamic_earthquake_earth_split": ["cracked dry earth", "volcanic fissure", "cracked canyon"],
    "islamic_mountains_crumbling": ["avalanche mountain", "rockslide cliff", "landslide rocks"],
    "islamic_lut_upside_stones": ["avalanche rocks", "volcanic ash eruption"],
    "islamic_kingdom_ruins_collapse": ["ancient desert ruins", "ruins sandstorm"],
    "islamic_thunderstorm_saiqah": ["lightning storm", "thunderstorm lightning", "lightning bolt"],
    "islamic_tsunami_boiling_seas": ["tsunami wave", "stormy ocean waves", "giant ocean wave"],
    "islamic_sea_parting": ["stormy ocean waves", "crashing ocean waves"],
    "islamic_saba_gardens_dam": ["raging flood", "flood water", "waterfall storm"],
    "islamic_super_tornado_hurricane": ["tornado storm", "hurricane storm"],
    "islamic_sandstorm_sarsar": ["sandstorm desert", "dust storm"],
    "islamic_hud_wind": ["sandstorm desert", "desert dust storm"],
    "islamic_blizzard_hailstorm": ["blizzard snow", "snowstorm mountains"],
    "islamic_cosmic_explosion": ["galaxy nebula", "supernova space"],
    "islamic_stars_planets_collision": ["asteroid meteor", "deep space stars"],
    "islamic_solar_flare_collapse": ["solar eclipse", "sun space"],
    "islamic_fire_to_roses": ["red roses garden", "blooming roses"],
    "islamic_paradise_gates": ["emerald waterfall forest", "sunbeams forest stream"],
    "islamic_angels_light": ["sunbeams clouds sky", "golden light rays"],
    "islamic_desert_spring": ["desert oasis", "spring water"],
    "islamic_ayyub_healing_spring": ["mountain spring", "forest stream"],
    "islamic_adam_clay_garden": ["forest river", "flowing stream", "misty river"],
    "islamic_ibrahim_stars_moon_sun": ["moonlight desert", "sunrise mountains"],
    "islamic_quran_night_qadr": ["starry night", "milky way"],
    "islamic_yusuf_egypt_granaries": ["golden wheat", "nile river"],
    "islamic_uhud_mountain_archers": ["red mountains", "desert mountains"],
    "islamic_hudaybiyyah_tree_oath": ["acacia tree", "desert tree"],
    "world_enchanted_forest": ["sunbeams forest", "misty forest"],
    "world_crystal_waterfall": ["waterfall forest", "crystal waterfall"],
    "world_desert_oasis": ["desert oasis", "palm oasis"],
    "world_desert_sunrise": ["desert dunes", "sand dunes"],
    "world_ocean_day": ["turquoise ocean", "ocean waves"],
    "world_ocean_night": ["moonlight ocean", "night ocean"],
    "world_starry_aurora": ["aurora lights", "milky way"],
    "world_mosque_courtyard": ["mosque courtyard", "islamic architecture"],
    "world_tasbih_beads": ["prayer beads", "islamic beads"],
    "world_lantern_courtyard": ["islamic lantern", "brass lantern"],
    "world_fruit_orchard": ["grapevine orchard", "pomegranate garden"],
    "world_golden_wheat": ["golden wheat", "wheat sunset"],
    "world_rainy_mist": ["heavy rain", "rainstorm forest"],
    "world_calm_river": ["calm river", "lotus river"],
    "story_ant_leaf": ["ant leaf", "insect dew"],
    "story_hoopoe_flight": ["bird flying", "colorful bird"],
    "story_whale_ocean": ["whale ocean", "humpback whale"],
    "story_elephants_valley": ["elephant savannah", "wild elephant"],
    "story_crow_hillside": ["black crow", "raven nature"],
    "story_kitten_fountain": ["kitten garden", "tabby kitten"],
    "story_songbirds_garden": ["songbird blossoms", "small bird"],
    "story_dog_oasis": ["brown dog", "dog water"],
    "story_sheep_meadow": ["flock sheep", "sheep meadow"],
    "story_camel_canyon": ["camel desert", "camels dunes"],
    "story_wooden_boat": ["wooden sailboat", "sailboat ocean"],
    "story_fruit_picnic": ["dates figs", "pomegranates fruit"],
    "romance_puddle_lanterns": ["raindrops puddle", "rain night"],
    "romance_rose_arch_rain": ["red roses", "roses raindrops"],
}

TAG_REQUIRED_WORDS: dict[str, set[str]] = {
    "islamic_volcano_eruption": {"lava", "volcano", "volcanic", "magma", "eruption", "crater"},
    "world_volcano_canyon": {"lava", "volcano", "volcanic", "magma", "eruption", "crater"},
    "islamic_hellfire_warning": {"wildfire", "lava", "volcano", "volcanic", "magma", "eruption", "bushfire"},
    "islamic_okhdood_trench": {"wildfire", "lava", "volcano", "volcanic", "magma", "eruption"},
    "islamic_earthquake_earth_split": {"earthquake", "cracked", "fissure", "canyon", "desert", "dry", "ground"},
    "islamic_mountains_crumbling": {"avalanche", "rockslide", "landslide", "rocks", "cliff", "mountain"},
    "islamic_lut_upside_stones": {"avalanche", "rockslide", "rocks", "volcano", "ash", "eruption"},
    "islamic_thunderstorm_saiqah": {"lightning", "thunder", "thunderstorm", "bolt", "storm"},
    "islamic_tsunami_boiling_seas": {"tsunami", "wave", "waves", "ocean", "sea", "storm"},
    "islamic_sea_parting": {"wave", "waves", "ocean", "sea", "storm"},
    "islamic_saba_gardens_dam": {"flood", "waterfall", "raging", "river", "storm", "water"},
    "islamic_super_tornado_hurricane": {"tornado", "hurricane", "cyclone", "twister", "storm"},
    "islamic_sandstorm_sarsar": {"sandstorm", "dust", "desert", "sand", "storm"},
    "islamic_hud_wind": {"sandstorm", "dust", "desert", "sand", "storm"},
    "islamic_blizzard_hailstorm": {"blizzard", "snowstorm", "snow", "storm"},
    "islamic_cosmic_explosion": {"space", "galaxy", "nebula", "supernova", "cosmos", "stars"},
    "islamic_stars_planets_collision": {"space", "asteroid", "meteor", "stars", "galaxy", "planet"},
    "islamic_solar_flare_collapse": {"eclipse", "sun", "solar", "space"},
}
NON_NATURE_STOCK_TAGS = {"islamic_volcano_eruption", "islamic_cosmic_explosion", "islamic_stars_planets_collision", "islamic_solar_flare_collapse", "islamic_super_tornado_hurricane", "world_volcano_canyon", "world_mosque_courtyard", "world_tasbih_beads", "world_lantern_courtyard", "story_wooden_boat", "story_fruit_picnic", "islamic_okhdood_trench", "islamic_kingdom_ruins_collapse"}
TAG_EXTRA_FORBIDDEN: dict[str, set[str]] = {
    "islamic_volcano_eruption": {"fuji", "snow", "glacier", "winter", "ice", "tourist", "hiking"},
    "world_volcano_canyon": {"fuji", "snow", "glacier", "winter", "ice", "tourist", "hiking"},
    "islamic_hellfire_warning": {"fuji", "snow", "flower", "rose", "sunset", "sunrise"},
    "islamic_okhdood_trench": {"fuji", "snow", "flower", "rose"},
    "islamic_earthquake_earth_split": {"excavator", "construction", "road", "car", "farm", "tractor"},
    "islamic_mountains_crumbling": {"ski", "snowboard", "climber", "hiker", "tourist", "fuji"},
    "islamic_tsunami_boiling_seas": {"surfer", "surfing", "yacht", "cruise", "beach", "resort", "bikini", "swim", "pool", "calm"},
    "islamic_sea_parting": {"surfer", "surfing", "yacht", "cruise", "beach", "resort", "bikini", "swim", "pool"},
    "islamic_thunderstorm_saiqah": {"city", "skyline", "building", "traffic", "highway", "neon"},
    "islamic_cosmic_explosion": {"astronaut", "rocket", "satellite", "iss", "spaceship", "ufo", "sci-fi", "sdo", "nasa", "hud"},
    "islamic_stars_planets_collision": {"astronaut", "rocket", "satellite", "iss", "spaceship", "ufo", "sci-fi", "sdo", "nasa"},
    "islamic_solar_flare_collapse": {"astronaut", "rocket", "satellite", "iss", "spaceship", "ufo", "sdo", "nasa", "wavelength"},
}
BAD_STOCK_WORDS = set("text title intro outro logo subscribe watermark news graphic chart infographic banner template promo typography letter word alphabet font subtitle caption sign billboard screen laptop phone animation cartoon 3d render briefing interview press military army soldier exercise idf war weapon satellite radar map forecast reporter bonfire campfire fireplace hearth candle candles wax wick match matches matchstick lighter sparkler firework fireworks cigarette cigar incense torch bbq grill kitchen stove macro closeup close-up birthday romantic cozy toy miniature model city traffic street car highway skyscraper office countdown timer number numbers digits clock sdo nasa book books notebook notepad diary journal paper pages library desk study pen pencil writing handwriting newspaper magazine".split())

# منع تام لأي موسيقى أو أصوات اصطناعية أو مولدة بالذكاء الاصطناعي
BAD_AUDIO_GLOBAL = set("music song singing melody guitar piano synth synthesized synthetic artificial ai generated pad drone chord loop vocal speech talking voice choir violin flute orchestra instrumental spoken pronunciation wiktionary narrator narration announcer woman female male girl boy man child baby laugh scream crowd people en-us- en-uk- en-gb- de- fr- es- ll-q tts reading alarm siren kitchen sink toilet bathtub glass tram relax sleep meditation cozy asmr morning ambient soundscape cinematic score soundtrack ost bgm theme epic horror spooky meditative healing hz binaural tone chime bell bells gong harp cello string strings brass organ percussion rhythm bpm track album band concert symphony sonata prelude nocturne jazz rock pop electronic techno lofi chill jingle musical melodic harmonic trailer impact boom sub fx sfx foley simulated digital oscillator".split())
KNOWN_2CHAR_BADGES = {"4K", "8K", "2K", "HD", "SD", "TV", "CH", "FX", "AI", "3D", "2D", "VS", "NO", "ID"}
STROKE_NOISE_CHARS = set("Il1|i!.,-_'\";:ا١")

AUDIO_PROFILES: dict[str, dict] = {
    "hellfire": {"queries": ["wildfire field recording", "fire crackling natural", "forest fire roar"], "required": {"fire", "flame", "flames", "inferno", "wildfire", "blaze", "burning", "crackling"}, "forbidden": {"bird", "birds", "chirp", "water", "river", "stream", "rain", "ocean", "sea", "wave", "waterfall", "frog", "cricket", "campfire", "bonfire", "fireplace", "kitchen", "candle", "wind", "synth", "drone", "ai"}, "wiki_cats": ["Category:Sounds of burning"], "spectral_mode": "fire_low", "post_af": "lowpass=f=1800,bass=g=4:f=80"},
    "volcano": {"queries": ["volcano eruption real", "lava eruption field recording"], "required": {"volcano", "volcanic", "lava", "magma", "eruption"}, "forbidden": {"bird", "birds", "chirp", "water", "ocean", "wave", "river", "stream", "waterfall", "rain", "forest", "nature", "splash", "steam", "bubble", "kettle", "fountain", "wind", "synth", "drone", "ai"}, "wiki_cats": [], "spectral_mode": "deep_rumble", "post_af": "lowpass=f=700,bass=g=6:f=65"},
    "earthquake": {"queries": ["rockslide field recording", "avalanche rocks real", "landslide rocks"], "required": {"earthquake", "avalanche", "rockslide", "landslide", "rocks", "rumble"}, "forbidden": {"bird", "birds", "chirp", "water", "rain", "ocean", "river", "stream", "waterfall", "forest", "nature", "car", "train", "traffic", "wind", "synth", "drone", "ai", "boom"}, "wiki_cats": [], "spectral_mode": "deep_rumble", "post_af": "lowpass=f=550,bass=g=6:f=60"},
    "thunder": {"queries": ["thunderclap field recording", "thunderstorm natural", "real thunder"], "required": {"thunder", "thunderstorm", "thunderclap", "lightning"}, "forbidden": {"bird", "birds", "chirp", "tweet", "gentle", "nature", "forest", "chime", "cricket", "frog", "city", "traffic", "synth", "ai"}, "wiki_cats": ["Category:Audio files of thunder"], "spectral_mode": "deep_rumble", "post_af": "lowpass=f=1500,bass=g=4:f=80"},
    "rain": {"queries": ["heavy rain field recording", "rainstorm outdoor", "pouring rain real"], "required": {"rain", "rainfall", "rainstorm", "downpour", "pouring"}, "forbidden": {"bird", "birds", "chirp", "forest", "morning", "umbrella", "car", "traffic", "indoor", "window", "gentle", "synth", "ai"}, "wiki_cats": ["Category:Sounds of rain"], "spectral_mode": "broad_clean", "post_af": "lowpass=f=3800"},
    "wind": {"queries": ["howling wind field recording", "desert wind natural", "strong wind storm"], "required": {"wind", "gale", "howl", "howling", "hurricane", "tornado", "blizzard", "sandstorm"}, "forbidden": {"bird", "birds", "chirp", "water", "rain", "chime", "forest", "pine", "leaves", "cricket", "synth", "drone", "ai"}, "wiki_cats": ["Category:Recordings of wind"], "spectral_mode": "deep_rumble", "post_af": "lowpass=f=1400"},
    "flood": {"queries": ["ocean waves field recording", "storm sea waves real"], "required": {"ocean", "wave", "waves", "sea", "surf", "tsunami", "flood"}, "forbidden": {"bird", "birds", "gull", "seagull", "chirp", "fire", "fountain", "stream", "creek", "brook", "trickle", "dripping", "tap", "sink", "toilet", "synth", "ai"}, "wiki_cats": [], "spectral_mode": "ocean_surf", "post_af": "lowpass=f=2800,bass=g=4:f=90"},
    "water_spring": {"queries": ["brook stream field recording", "gentle river flowing water", "forest creek real"], "required": {"stream", "brook", "creek", "river", "spring", "water"}, "forbidden": {"bird", "birds", "chirp", "frog", "cricket", "insect", "fire", "volcano", "city", "traffic", "crowd", "ocean", "sea", "toilet", "sink", "tap", "synth", "ai"}, "wiki_cats": ["Category:Sounds of rivers and streams"], "spectral_mode": "broad_clean", "post_af": "lowpass=f=3200"},
    "waterfall": {"queries": ["waterfall field recording", "real waterfall nature"], "required": {"waterfall", "cascade"}, "forbidden": {"bird", "birds", "chirp", "frog", "cricket", "insect", "fire", "volcano", "city", "traffic", "crowd", "synth", "ai"}, "wiki_cats": ["Category:Audio files of waterfalls"], "spectral_mode": "broad_clean", "post_af": "lowpass=f=3400"},
    "birds": {"queries": ["birds flock field recording", "wild songbirds outdoor"], "required": {"bird", "birds", "songbird", "songbirds", "flock"}, "forbidden": {"fire", "hell", "volcano", "earthquake", "thunder", "city", "traffic", "car", "crowd", "synth", "ai"}, "wiki_cats": [], "spectral_mode": "broad_clean", "post_af": "anull"},
}
# توافق خلفي لأي كود يستدعي water_stream
AUDIO_PROFILES["water_stream"] = AUDIO_PROFILES["water_spring"]

WRATH_KEYWORDS = ("hellfire", "zaqqum", "cosmic_explosion", "stars_planets", "solar_flare", "volcano", "earthquake", "mountains_crumbling", "tsunami", "tornado", "thunderstorm", "blizzard", "sandstorm", "ruins_collapse", "lut_upside", "qarun", "okhdood", "khandaq", "ark_flood", "sea_parting", "saba_gardens", "hud_wind", "yunus_whale", "sirat_bridge", "ababil", "yajuj", "pharaoh_army")


class _GeminiBankInspector:
    def __init__(self):
        raw = "\n".join([os.getenv("GEMINI_API_KEYS", ""), os.getenv("GEMINI_API_KEY", ""), os.getenv("GOOGLE_API_KEY", "")])
        self.keys = list(dict.fromkeys(k.strip() for k in re.split(r"[\s,;]+", raw) if len(k.strip()) > 20))
        self.idx, self.cooldowns, self.dead, self.dead_models = 0, {}, set(), set()
        self.models = ["gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.5-flash-lite", "gemini-2.5-flash-lite"]

    def available(self) -> bool:
        return len(self.keys) > len(self.dead)

    def _call(self, parts: list[dict]) -> dict | None:
        if not self.available():
            return None
        now = time.time()
        for _ in range(max(len(self.keys), 2)):
            key = None
            for _ in range(len(self.keys)):
                k = self.keys[self.idx]; self.idx = (self.idx + 1) % len(self.keys)
                if k not in self.dead and now >= self.cooldowns.get(k, 0.0):
                    key = k; break
            if not key:
                break
            for m in self.models:
                if m in self.dead_models:
                    continue
                try:
                    r = requests.post(
                        f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent",
                        headers={"Content-Type": "application/json", "x-goog-api-key": key},
                        json={"contents": [{"role": "user", "parts": parts}], "generationConfig": {"responseMimeType": "application/json"}},
                        timeout=25,
                    )
                    if r.status_code in (401, 403):
                        self.dead.add(key); break
                    if r.status_code == 404:
                        self.dead_models.add(m); continue
                    if r.status_code == 429:
                        self.cooldowns[key] = time.time() + 30.0; break
                    if r.status_code == 200 and (txt := (((r.json().get("candidates") or [{}])[0].get("content") or {}).get("parts") or [{}])[0].get("text", "").strip()):
                        return json.loads(re.sub(r"^```json\s*|\s*```$", "", txt, flags=re.S).strip())
                except Exception:
                    continue
        return None

    def is_pure_natural_sfx(self, audio_path: Path, prof_name: str, scene_desc: str = "") -> bool:
        if not self.available():
            return False
        tmp_mp3 = WORK_DIR / f"gchk_{audio_path.stem}.mp3"
        try:
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(audio_path), "-t", "8", "-ac", "1", "-ar", "22050", "-c:a", "libmp3lame", "-b:a", "64k", str(tmp_mp3)], check=True, timeout=20)
            if not tmp_mp3.exists() or tmp_mp3.stat().st_size < 3000:
                return False
            b64 = base64.b64encode(tmp_mp3.read_bytes()).decode("ascii")
            prompt = (
                f"Listen carefully to this audio clip intended ONLY as raw authentic nature SFX for '{prof_name}' ({scene_desc[:120]}).\n"
                f"STRICT ISLAMIC & REALISM RULES:\n"
                f"- has_music: true if ANY music, instrument, melody, singing, humming, chime, bell, drum.\n"
                f"- has_speech: true if ANY human voice, speech, talking.\n"
                f"- is_artificial_or_ai: true if synthesized, AI-generated, cinematic trailer boom, sci-fi synth pad, drone, or studio artificial effect instead of a real outdoor field recording.\n"
                f"- has_birds: true if ANY birds heard.\n- has_water: true if ANY rain, ocean, river, waterfall, water.\n- has_fire: true if ANY fire/crackling.\n"
                f"- matches_theme: true ONLY if it is a pure natural recording that 100% logically matches '{prof_name}' (water_spring=gentle stream/spring NOT heavy waterfall/ocean; waterfall=waterfall; flood=ocean/flood waves; hellfire=fire; volcano=volcanic rumble/lava; earthquake=rockfall/rumble; thunder=thunder; rain=rain; wind=wind).\n"
                f'JSON: {{"has_music": true, "has_speech": false, "is_artificial_or_ai": true, "has_birds": false, "has_water": false, "has_fire": false, "matches_theme": false, "heard": "short"}}'
            )
            res = self._call([{"text": prompt}, {"inlineData": {"mimeType": "audio/mp3", "data": b64}}])
            if not isinstance(res, dict) or res.get("has_music") is not False or res.get("has_speech") is not False or res.get("is_artificial_or_ai") is not False or res.get("matches_theme") is not True:
                print(f"   🚫🎵 رُفض صوت ({prof_name}): {res.get('heard', res) if isinstance(res, dict) else 'invalid'}", flush=True); return False
            if prof_name != "birds" and res.get("has_birds") is not False:
                print(f"   🚫🐦 رُفض صوت لوجود طيور ({prof_name}): {res.get('heard', '')}", flush=True); return False
            if prof_name in ("hellfire", "volcano", "earthquake", "thunder", "wind") and res.get("has_water") is not False:
                print(f"   🚫💧 رُفض صوت ماء لمشهد {prof_name}: {res.get('heard', '')}", flush=True); return False
            if prof_name in ("flood", "rain", "water_spring", "water_stream", "waterfall") and res.get("has_fire") is not False:
                print(f"   🚫🔥 رُفض صوت نار لمشهد {prof_name}: {res.get('heard', '')}", flush=True); return False
            print(f"   ✅🔊 صوت طبيعي نقي مطابق ({prof_name}): {res.get('heard', '')}", flush=True); return True
        except Exception:
            return False
        finally:
            tmp_mp3.unlink(missing_ok=True)

    def inspect_visual_media(self, img_or_frames: list[Path], task: dict) -> tuple[bool, str]:
        if not self.available() or not img_or_frames:
            return True, ""
        try:
            from PIL import Image
            if len(img_or_frames) == 1:
                with Image.open(img_or_frames[0]) as im:
                    rgb = im.convert("RGB"); rgb.thumbnail((720, 1280), Image.Resampling.BILINEAR)
                    buf = io.BytesIO(); rgb.save(buf, "JPEG", quality=84)
            else:
                grid = Image.new("RGB", (540, 960), (0, 0, 0))
                for i, p in enumerate(img_or_frames[:4]):
                    with Image.open(p) as im:
                        grid.paste(im.convert("RGB").resize((270, 480), Image.Resampling.BILINEAR), ((i % 2) * 270, (i // 2) * 480))
                buf = io.BytesIO(); grid.save(buf, "JPEG", quality=80)

            allow_t = bool(task.get("allow_disbelievers_torment"))
            allow_kids = task.get("kind") in ("char_portrait", "char_action")
            if allow_t:
                h_rule = "Torment/wicked enemies scene ONLY: grotesque disbelievers being tormented or wicked armies are allowed; REJECT any prophet, angel, winged being, or calm modern people."
            elif allow_kids:
                h_rule = "Kids educational scene: modest clothed children are expected; REJECT uncovered adult women or inappropriate poses."
            else:
                h_rule = "has_forbidden_humans MUST be true if ANY human, person, face, silhouette, hand, angel, winged creature, or statue appears."

            prompt = (
                f"Strict Quality & Salafi Sharia Visual QA for scene tag '{task.get('tag')}'.\n"
                f"Expected physical visual scene: {str(task.get('prompt_en', ''))[:550]}\n"
                f"STRICT CHECKS:\n"
                f"1. matches_description: true ONLY if the image/frames accurately and logically depict the expected physical elements (e.g., if spring water from rock -> clear spring from rock; if split moon over mountain -> split moon with mountain peak between halves; if hellfire -> clearly visible flames/torment).\n"
                f"2. has_books_or_writing: true if ANY book, notebook, diary, paper, scroll, random writing, text, letters, numbers, watermark, or logo appears.\n"
                f"3. has_forbidden_humans: {h_rule}\n"
                f"4. is_too_dark_or_deformed: true if mostly pitch-black solid darkness where details cannot be seen, or badly deformed/nonsensical AI anatomy/objects.\n"
                f'JSON: {{"matches_description": true, "has_books_or_writing": false, "has_forbidden_humans": false, "is_too_dark_or_deformed": false, "fix_hint": "short English correction if rejected"}}'
            )
            res = self._call([{"text": prompt}, {"inlineData": {"mimeType": "image/jpeg", "data": base64.b64encode(buf.getvalue()).decode("ascii")}}])
            if not isinstance(res, dict):
                return True, ""
            if res.get("has_books_or_writing") or res.get("has_forbidden_humans") or res.get("is_too_dark_or_deformed") or (res.get("matches_description") is False):
                hint = str(res.get("fix_hint") or res)
                print(f"   👁️🚫 رُفضت بصرياً (#{task.get('tag')}): {hint[:140]}", flush=True)
                return False, hint
            return True, ""
        except Exception:
            return True, ""


_GEMINI = _GeminiBankInspector()


def _stable_idx(tag: str, modulo: int) -> int:
    return int(hashlib.md5(tag.encode("utf-8")).hexdigest()[:8], 16) % modulo


def _file_md5(path: Path) -> str:
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _is_wrath_or_hellfire(tag: str) -> bool:
    return any(k in tag.lower() for k in WRATH_KEYWORDS)


def _is_wrath_task(task: dict) -> bool:
    return bool(task.get("is_wrath")) or _is_wrath_or_hellfire(str(task.get("tag", "")))


def _audio_profile_for_task(task: dict) -> str | None:
    if task.get("kind") in ("overlay", "char_portrait"):
        return None
    exp = str(task.get("audio_profile") or "").strip().lower()
    if exp == "none":
        return None
    if exp in AUDIO_PROFILES:
        return exp
    tag = str(task.get("tag", "")).lower()
    if "volcano" in tag: return "volcano"
    if any(k in tag for k in ("hellfire", "zaqqum", "okhdood", "sirat")): return "hellfire"
    if any(k in tag for k in ("earthquake", "earth_split", "mountains_crumbling", "ruins_collapse", "qarun", "lut_upside")): return "earthquake"
    if any(k in tag for k in ("thunder", "saiqah", "owner_two_gardens")): return "thunder"
    if any(k in tag for k in ("rain", "puddle")): return "rain"
    if any(k in tag for k in ("tornado", "sandstorm", "hud_wind", "blizzard", "khandaq", "yajuj")): return "wind"
    if any(k in tag for k in ("tsunami", "sea_parting", "ark_flood", "saba_gardens", "ocean", "sabbath", "pharaoh_army")): return "flood"
    if "waterfall" in tag: return "waterfall"
    if any(k in tag for k in ("spring", "ayyub", "twelve_springs", "calm_river", "paradise_gates", "oasis", "orchard")): return "water_spring"
    if any(k in tag for k in ("ababil", "hoopoe", "songbird")): return "birds"
    return None


def _is_space_dead_error(err_low: str) -> bool:
    return any(k in err_low for k in ("not found", "404", "sleep", "runtime error", "runtime_error", "invalid state", "build error", "build_error", "paused", "no endpoints"))


def _is_token_quota_error(err_low: str) -> bool:
    return any(k in err_low for k in ("quota", "exceeded", "zerogpu", "429", "401", "unauthorized", "invalid token"))


def _mask_secrets(text: str) -> str:
    return re.sub(r"hf_[A-Za-z0-9]+", "hf_***", str(text or ""))


def _parse_hf_tokens() -> list[str]:
    return list(dict.fromkeys(re.findall(r"hf_[A-Za-z0-9]+", "\n".join([os.getenv("HF_TOKENS", ""), os.getenv("HF_TOKEN", "")]))))


def _get_pixabay_key() -> str: return (os.getenv("PIXABAY_API_KEY") or os.getenv("PIXABAY_KEY") or _CFG_PIXABAY_KEY or "").strip()
def _get_freesound_key() -> str: return (os.getenv("FREESOUND_API_KEY") or _CFG_FREESOUND_KEY or "").strip()
def _get_pexels_key() -> str: return (os.getenv("PEXELS_API_KEY") or os.getenv("PEXELS_KEY") or "").strip()


def _send_report(text: str):
    safe_txt = _mask_secrets(text)
    bot_tok = (os.getenv("TELEGRAM_BANK_BOT_TOKEN") or os.getenv("TELEGRAM_BOT_TOKEN") or "").strip()
    bank_cid = (os.getenv("TELEGRAM_BANK_CHAT_ID") or "").strip()
    print(f"📣 {safe_txt}", flush=True)
    if bot_tok and bank_cid:
        try:
            requests.post(f"https://api.telegram.org/bot{bot_tok}/sendMessage", json={"chat_id": bank_cid, "text": safe_txt[:3900], "disable_web_page_preview": True}, timeout=15)
        except Exception:
            pass


def _publish_pinned_index():
    bot_tok, bank_cid = (os.getenv("TELEGRAM_BANK_BOT_TOKEN") or os.getenv("TELEGRAM_BOT_TOKEN") or "").strip(), (os.getenv("TELEGRAM_BANK_CHAT_ID") or "").strip()
    if not bot_tok or not bank_cid:
        return
    clips, records = telegram_bank.load_bank_state().get("clips", {}), []
    for tag, entries in clips.items():
        if str(tag).startswith(("asma_", "nabawi_")):
            continue
        for e in (entries if isinstance(entries, list) else [entries]):
            if e.get("file_id"):
                records.append({"tag": tag, "file_id": e["file_id"], "file_unique_id": e.get("file_unique_id", ""), "md5": e.get("md5", ""), "stock_id": e.get("stock_id", ""), "audio_profile": e.get("audio_profile", ""), "msg_id": e.get("msg_id", 0), "duration": e.get("duration", 5.0), "source": e.get("source", "api_bank")})
    if not records:
        return
    try:
        BANK_INDEX_FILE.write_text(json.dumps({"records": records}, ensure_ascii=False, indent=2), encoding="utf-8")
        for attempt in range(3):
            with open(BANK_INDEX_FILE, "rb") as df:
                r = requests.post(f"https://api.telegram.org/bot{bot_tok}/sendDocument", data={"chat_id": bank_cid, "caption": f"📦 فهرس بنك تلجرام ({len(records)} شريحة)", "disable_notification": "true"}, files={"document": df}, timeout=45)
            if r.status_code == 429 and attempt < 2:
                time.sleep(min(20, int((r.json().get("parameters") or {}).get("retry_after", 4)))); continue
            if r.status_code == 200 and r.json().get("ok"):
                requests.post(f"https://api.telegram.org/bot{bot_tok}/pinChatMessage", data={"chat_id": bank_cid, "message_id": r.json()["result"]["message_id"], "disable_notification": "true"}, timeout=20)
            break
    except Exception:
        pass


def _purge_removed_sacred_tags():
    state = telegram_bank.load_bank_state(); clips = state.get("clips", {})
    removed = [tg for tg in list(clips.keys()) if str(tg).startswith(("asma_", "nabawi_"))]
    if removed:
        for tg in removed: del clips[tg]
        telegram_bank.save_bank_state(state)


def _is_clean_stock_metadata(text_blob: str, tag: str = "", no_people: bool = True) -> bool:
    low = (text_blob or "").lower()
    if _repo_is_safe_tag and text_blob:
        try:
            if not _repo_is_safe_tag(text_blob): return False
        except Exception: pass
    for bad in BAD_STOCK_WORDS | TAG_EXTRA_FORBIDDEN.get(tag, set()):
        if re.search(rf"\b{re.escape(bad)}\b", low): return False
    req = TAG_REQUIRED_WORDS.get(tag)
    if req and not (set(re.findall(r"[a-z]+", low)) & req) and not any(rw in low for rw in req): return False
    if no_people:
        for pw in ("woman", "girl", "man", "boy", "child", "kid", "bikini", "model", "selfie", "party", "beer", "wine", "alcohol", "crowd", "concert", "people", "person", "human", "face", "portrait", "couple", "hand", "finger"):
            if re.search(rf"\b{pw}\b", low): return False
    return True


def _extract_check_frames(mp4_path: Path) -> list[Path]:
    tmp_dir = mp4_path.parent / f"chk_{mp4_path.stem}_{random.randint(10,99)}"; tmp_dir.mkdir(parents=True, exist_ok=True)
    try:
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp4_path), "-vf", "fps=0.8,scale=480:-1", "-frames:v", "4", str(tmp_dir / "f_%02d.jpg")], check=True, timeout=25)
        return sorted(tmp_dir.glob("f_*.jpg"))
    except Exception:
        return []


def _contains_human_or_face(mp4_path: Path) -> bool:
    try: import cv2
    except Exception: return False
    tmp_dir = mp4_path.parent / f"cv_{mp4_path.stem}"; tmp_dir.mkdir(parents=True, exist_ok=True)
    try:
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp4_path), "-vf", "fps=1,scale=480:-1", "-frames:v", "4", str(tmp_dir / "f_%02d.jpg")], check=True, timeout=25)
        fc = cv2.CascadeClassifier(str(Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml"))
        pc = cv2.CascadeClassifier(str(Path(cv2.data.haarcascades) / "haarcascade_profileface.xml"))
        hog = cv2.HOGDescriptor(); hog.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())
        for p in sorted(tmp_dir.glob("f_*.jpg")):
            if (img := cv2.imread(str(p))) is None: continue
            g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            if len(fc.detectMultiScale(g, 1.15, 5, minSize=(36, 36))) > 0 or len(pc.detectMultiScale(g, 1.15, 5, minSize=(36, 36))) > 0: return True
            b, w = hog.detectMultiScale(img, winStride=(8, 8), padding=(8, 8), scale=1.05)
            if len(b) > 0 and any(float(x) > 0.70 for x in w): return True
        return False
    except Exception: return False
    finally: shutil.rmtree(tmp_dir, ignore_errors=True)


def _contains_burned_text(mp4_path: Path) -> bool:
    if not shutil.which("tesseract"): return False
    tmp_dir = mp4_path.parent / f"ocr_{mp4_path.stem}"; tmp_dir.mkdir(parents=True, exist_ok=True)
    try:
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp4_path), "-vf", "fps=0.8,scale=720:-1", "-frames:v", "3", str(tmp_dir / "t_%02d.png")], check=True, timeout=20)
        langs = subprocess.run(["tesseract", "--list-langs"], capture_output=True, text=True, timeout=8).stdout or ""
        ocr_lang, cross = ("eng+ara" if "ara" in langs else "eng"), {}
        for f_idx, img_p in enumerate(sorted(tmp_dir.glob("t_*.png"))):
            res = subprocess.run(["tesseract", str(img_p), "stdout", "-l", ocr_lang, "--psm", "11", "tsv"], capture_output=True, text=True, timeout=12)
            aligned = []
            for line in (res.stdout or "").splitlines()[1:]:
                cols = line.split("\t")
                if len(cols) < 12: continue
                try: conf, y_px, w_px, h_px = float(cols[10]), int(cols[7]), int(cols[8]), int(cols[9])
                except Exception: continue
                raw = cols[11].strip(); c = re.sub(r"[^A-Za-z0-9\u0600-\u06FF]", "", raw)
                if len(c) < 2 or h_px < 12 or w_px < 8 or all(ch in STROKE_NOISE_CHARS for ch in c): continue
                if conf >= 86.0 and w_px >= 20 and (re.fullmatch(r"[A-Za-z\u0600-\u06FF]{3,}", c) or re.fullmatch(r"[0-9\u0660-\u0669]{3,}", c) or c.upper() in KNOWN_2CHAR_BADGES): return True
                if conf >= 76.0 and w_px >= 16 and re.search(r"[A-Za-z\u0600-\u06FF]{2,}", c): aligned.append({"raw": raw, "yc": y_px + h_px / 2.0, "h": h_px})
                if len(c) >= 3 and re.fullmatch(r"[a-z\u0600-\u06ff]{3,}", c.lower()) and conf >= 74.0:
                    cross.setdefault(c.lower(), set()).add(f_idx)
                    if len(cross[c.lower()]) >= 2: return True
            for i, t1 in enumerate(aligned):
                if sum(1 for j, t2 in enumerate(aligned) if i != j and abs(t1["yc"] - t2["yc"]) <= max(t1["h"], t2["h"]) * 0.7) >= 1: return True
        return False
    except Exception: return False
    finally: shutil.rmtree(tmp_dir, ignore_errors=True)


def _is_visible_wrath_clip(mp4_path: Path) -> bool:
    try:
        import numpy as np
        from PIL import Image
        tmp_dir = mp4_path.parent / f"dark_{mp4_path.stem}"; tmp_dir.mkdir(parents=True, exist_ok=True)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp4_path), "-vf", "fps=1,scale=160:284", "-frames:v", "3", str(tmp_dir / "d_%02d.png")], check=True, timeout=20)
        vals = [float(np.mean(np.asarray(Image.open(p).convert("L"), dtype=np.float32))) for p in sorted(tmp_dir.glob("d_*.png"))]
        stds = [float(np.std(np.asarray(Image.open(p).convert("L"), dtype=np.float32))) for p in sorted(tmp_dir.glob("d_*.png"))]
        shutil.rmtree(tmp_dir, ignore_errors=True)
        return not vals or (16.0 <= (sum(vals) / len(vals)) <= 190.0 and (sum(stds) / len(stds)) >= 9.0)
    except Exception: return True


def _download_valid_stock_mp4(url: str, out_raw: Path, task: dict, no_people: bool = True, is_wrath: bool = False, used_md5s: set[str] | None = None) -> bool:
    tmp_dl = WORK_DIR / f"dl_{out_raw.stem}.mp4"
    try:
        r = requests.get(url, headers=UA_HEADER, timeout=50, stream=True)
        if r.status_code != 200: return False
        with open(tmp_dl, "wb") as f:
            for ch in r.iter_content(65536): f.write(ch)
        if not tmp_dl.exists() or tmp_dl.stat().st_size < 70000: return False
        dl_md5 = _file_md5(tmp_dl)
        if used_md5s is not None and dl_md5 in used_md5s: return False
        info = json.loads(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height:format=duration", "-of", "json", str(tmp_dl)], capture_output=True, text=True, timeout=15).stdout or "{}")
        dur, st0 = float((info.get("format") or {}).get("duration") or 0), (info.get("streams") or [{}])[0]
        if dur < 3.8 or max(int(st0.get("width") or 0), int(st0.get("height") or 0)) < 720: return False
        ss = 1.0 if dur >= 7.0 else (0.4 if dur >= 5.8 else 0.0)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{ss:.2f}", "-i", str(tmp_dl), "-t", "5.20", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-an", str(out_raw)], check=True, timeout=60)
        if not out_raw.exists() or out_raw.stat().st_size < 35000 or (no_people and _contains_human_or_face(out_raw)) or _contains_burned_text(out_raw) or (is_wrath and not _is_visible_wrath_clip(out_raw)):
            out_raw.unlink(missing_ok=True); return False
        frames = _extract_check_frames(out_raw)
        vis_ok, _ = _GEMINI.inspect_visual_media(frames, task)
        if frames:
            shutil.rmtree(frames[0].parent, ignore_errors=True)
        if not vis_ok:
            out_raw.unlink(missing_ok=True); return False
        if used_md5s is not None: used_md5s.add(dl_md5)
        return True
    except Exception: return False
    finally: tmp_dl.unlink(missing_ok=True)


def _fetch_open_stock_clip(task: dict, out_raw: Path, used_urls: set[str], used_stock_ids: set[str], used_md5s: set[str]) -> tuple[bool, str, str]:
    tag = str(task.get("tag", ""))
    if task.get("prefer_ai") or task.get("kind") in ("overlay", "char_portrait", "char_action"): return False, "", ""
    queries = STOCK_QUERY_MAP.get(tag) or task.get("stock_queries")
    if not queries: return False, "", ""
    no_people, is_wrath = (not task.get("allow_disbelievers_torment")), _is_wrath_task(task)
    if pexels_key := _get_pexels_key():
        for page in (1, 2, 3):
            for q in queries:
                try:
                    r = requests.get("https://api.pexels.com/videos/search", headers={"Authorization": pexels_key}, params={"query": q, "orientation": "portrait", "per_page": 15, "page": page}, timeout=15)
                    for v in (r.json().get("videos", []) if r.status_code == 200 else []):
                        sid, dur = f"pexels:{v.get('id')}", float(v.get("duration") or 0)
                        if sid in used_stock_ids or dur < 4 or dur > 45 or not _is_clean_stock_metadata(v.get("url", ""), tag, no_people): continue
                        fs = sorted([f for f in (v.get("video_files") or []) if max(int(f.get("width") or 0), int(f.get("height") or 0)) >= 720], key=lambda x: abs(int(x.get("height") or 0) - 1280))
                        if fs and (u := fs[0].get("link")) and u not in used_urls and _download_valid_stock_mp4(u, out_raw, task, no_people, is_wrath, used_md5s):
                            used_urls.add(u); used_stock_ids.add(sid); return True, "stock:pexels_hd", sid
                except Exception: continue
    if pixabay_key := _get_pixabay_key():
        for page in (1, 2, 3):
            for q in queries:
                try:
                    params = {"key": pixabay_key, "q": q, "video_type": "film", "order": "popular", "safesearch": "true", "per_page": 20, "page": page, "min_width": 720, "min_height": 720} | ({"category": "nature"} if tag not in NON_NATURE_STOCK_TAGS else {})
                    r = requests.get("https://pixabay.com/api/videos/", params=params, timeout=15)
                    for hit in (r.json().get("hits", [])[:15] if r.status_code == 200 else []):
                        sid, dur = f"pixabay:{hit.get('id')}", float(hit.get("duration") or 0)
                        if sid in used_stock_ids or dur < 4 or dur > 45 or not _is_clean_stock_metadata(hit.get("tags", ""), tag, no_people): continue
                        vs = hit.get("videos", {}); u = (vs.get("large") or {}).get("url") or (vs.get("medium") or {}).get("url")
                        if u and u not in used_urls and _download_valid_stock_mp4(u, out_raw, task, no_people, is_wrath, used_md5s):
                            used_urls.add(u); used_stock_ids.add(sid); return True, "stock:pixabay_hd", sid
                except Exception: continue
    return False, "", ""


def _clean_positive_prompt(task: dict, fix_hint: str = "") -> str:
    # بدون حقن ألوان أو فوانيس عشوائية! الوصف الفعلي للمشهد فقط
    raw = re.sub(r",?\s*\bno\s+[a-zA-Z0-9_\-\s]+(?=,|$)", "", str(task.get("prompt_en", "")), flags=re.I)
    raw = re.sub(r"\s+", " ", raw).strip(" ,.")
    kind, tag = task.get("kind", "world"), str(task.get("tag", ""))
    extra = f" CRITICAL FIX: {fix_hint}." if fix_hint else ""
    if task.get("allow_disbelievers_torment"):
        return f"Photorealistic IMAX 70mm cinema: {raw}. Vivid firelight and rim illumination showing every foreground and background detail clearly (never pitch-black), vertical 9:16, zero books, zero text.{extra}"
    if _is_wrath_task(task):
        return f"Photorealistic IMAX 70mm documentary cinematography: {raw}. Clear dramatic volumetric storm/fire lighting revealing every physical detail, uninhabited, vertical 9:16, zero humans, zero books, zero text.{extra}"
    if kind == "overlay":
        return f"Pure solid pitch-black void background with vibrant luminous particles: {raw}. Zero text."
    if kind in ("char_portrait", "char_action"):
        return f"Live-action natural cinema film: {raw}. 100% realistic skin and modest linen textures, vertical 9:16, zero books, zero text.{extra}"
    return f"Photorealistic IMAX 70mm nature documentary: {raw}. Clear natural sunlight/moonlight revealing crisp physical realism, vertical 9:16, strictly zero humans, zero books, zero notebooks, zero text.{extra}"


def _motion_prompt_for_i2v(task: dict) -> str:
    if custom := str(task.get("motion_prompt_en") or "").strip(): return custom
    tag = str(task.get("tag", "")).lower()
    if any(k in tag for k in ("hellfire", "zaqqum", "okhdood")): return "Roaring hellfire flames and glowing amber sparks surging upward through dark ash smoke with bright fiery illumination."
    if any(k in tag for k in ("yajuj", "pharaoh_army")): return "Endless terrifying dark swarm or roaring black storm ocean walls crashing violently under bright storm lightning."
    if any(k in tag for k in ("cosmic_explosion", "stars_planets", "solar_flare")): return "Cosmic supernova shockwave tearing across deep space, shattering glowing worlds."
    if "volcano" in tag: return "Violent supervolcano eruption blasting fountains of glowing molten magma into ash plumes struck by lightning."
    if any(k in tag for k in ("earthquake", "earth_split", "qarun", "mountains_crumbling", "ruins_collapse")): return "Mega-earthquake ripping earth surface open as towering mountains and stone cliffs shatter into dust clouds."
    if any(k in tag for k in ("tsunami", "saba_gardens_dam")): return "Monstrous 300-foot ocean tsunami wave crashing across stormy seas illuminated by lightning."
    if "ark_flood" in tag: return "Colossal bare wooden Ark rising over mountain-high storm waves illuminated by lightning, zero flags or banners."
    if any(k in tag for k in ("tornado", "hud_wind", "sandstorm")): return "Supercell tornado vortex and towering desert sandstorm tearing across plains."
    if any(k in tag for k in ("thunderstorm", "saiqah", "owner_two_gardens")): return "Churning storm clouds split repeatedly by blinding jagged lightning bolts amidst torrential rain."
    if any(k in tag for k in ("spring", "ayyub", "twelve_springs", "waterfall")): return "Clear natural water gushing and flowing continuously over sunlit desert rock and stone."
    return "Smooth fluid continuous natural IMAX cinema motion with realistic wind, water, and atmospheric depth."


def _negative_prompt(task: dict) -> str:
    base = "book, books, notebook, diary, journal, paper, pages, writing, handwriting, text, letters, numbers, watermark, subtitle, logo, Arabic letters, toy, miniature, diorama, cartoon, anime, camera shake, static frozen frame, pitch-black underexposed"
    tag = str(task.get("tag", ""))
    if "ark_flood" in tag: base += ", flag, flags, banner, pennant, modern ship"
    if task.get("kind") == "overlay": return "white background, gray background, landscape, static, text, books"
    if task.get("kind") in ("char_portrait", "char_action"): return base + ", beard, mustache, uncovered female hair, extra fingers"
    if task.get("allow_disbelievers_torment"): return base + ", smiling, happy, angel, prophet"
    if task.get("strict_islamic") or task.get("scope") == "islamic" or tag.startswith("world_miracle_"): return base + ", human, person, man, woman, child, face, hand, bodies, angel, winged figure, prophet, statue, idol, alcohol, musical instrument"
    return base + ", modern cars, ugly face"


def _verify_video_motion(mp4_path: Path, is_overlay: bool = False) -> tuple[bool, float]:
    try:
        import numpy as np
        from PIL import Image
        tmp_frames = WORK_DIR / f"chk_{mp4_path.stem}"; tmp_frames.mkdir(parents=True, exist_ok=True)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp4_path), "-vf", "fps=1,scale=96:160", "-frames:v", "5", str(tmp_frames / "f_%02d.png")], check=True, timeout=30)
        imgs = sorted(tmp_frames.glob("f_*.png"))
        if len(imgs) < 3: shutil.rmtree(tmp_frames, ignore_errors=True); return False, 0.0
        arrs = [np.asarray(Image.open(p).convert("L"), dtype=np.float32) for p in imgs]
        mad = sum(float(np.mean(np.abs(arrs[i + 1] - arrs[i]))) for i in range(len(arrs) - 1)) / max(1, len(arrs) - 1)
        shutil.rmtree(tmp_frames, ignore_errors=True); return (mad >= (0.30 if is_overlay else 1.1)), round(mad, 2)
    except Exception: return True, 99.0


def _get_audio_dur(path: Path) -> float:
    try: return float((subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path)], capture_output=True, text=True, timeout=15).stdout or "").strip() or 0)
    except Exception: return 0.0


def _measure_band_mean(media_path: Path, af_filter: str) -> float:
    try:
        r = subprocess.run(["ffmpeg", "-v", "info", "-i", str(media_path), "-t", "8", "-af", f"{af_filter},volumedetect", "-f", "null", "-"], capture_output=True, text=True, timeout=20)
        m = re.search(r"mean_volume:\s*([-\d.]+)\s*dB", r.stderr or "")
        return float(m.group(1)) if m else -99.0
    except Exception: return -99.0


def _passes_spectral_audit(media_path: Path, profile_cfg: dict) -> bool:
    if _measure_band_mean(media_path, "anull") <= -52.0: return False
    mode = profile_cfg.get("spectral_mode", "broad_clean")
    if mode == "deep_rumble" and (_measure_band_mean(media_path, "highpass=f=2200") - _measure_band_mean(media_path, "lowpass=f=480")) > -11.0: return False
    if mode == "fire_low" and (_measure_band_mean(media_path, "highpass=f=2600") - _measure_band_mean(media_path, "lowpass=f=550")) > -9.0: return False
    if mode == "ocean_surf" and (_measure_band_mean(media_path, "highpass=f=4200") - _measure_band_mean(media_path, "lowpass=f=600")) > -4.0: return False
    return True


def _encode_vertical_hd(src_mp4: Path, out_mp4: Path, is_overlay: bool = False, tag: str = "", force_wrath: bool = False) -> bool:
    color_fx = "format=yuv420p" if is_overlay else "unsharp=5:5:0.5:3:3:0.2,eq=contrast=1.08:brightness=0.02:gamma=1.10:saturation=1.15,format=yuv420p"
    try:
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src_mp4), "-vf", f"scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,fps=24,{color_fx},setsar=1", "-map", "0:v", "-t", "5.0", "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-maxrate", "2200k", "-bufsize", "4400k", "-movflags", "+faststart", "-fps_mode", "cfr", str(out_mp4)], check=True, timeout=120)
        return out_mp4.exists() and out_mp4.stat().st_size > 20000
    except Exception: return False


def _new_gradio_client(space_id: str, hf_token: str):
    from gradio_client import Client
    sig = inspect.signature(Client.__init__); kw = {"verbose": False} if "verbose" in sig.parameters else {}
    if "token" in sig.parameters: kw["token"] = hf_token or None
    elif "hf_token" in sig.parameters: kw["hf_token"] = hf_token or None
    return Client(space_id, **kw)


def _extract_media_from_gradio_result(res) -> str | None:
    if isinstance(res, str) and Path(res).exists(): return res
    if isinstance(res, dict):
        for k in ("video", "audio", "value", "path", "url"):
            v = res.get(k)
            if isinstance(v, str) and Path(v).exists(): return v
            if isinstance(v, dict) and v.get("path") and Path(v["path"]).exists(): return v["path"]
    if isinstance(res, (list, tuple)):
        for item in res:
            if found := _extract_media_from_gradio_result(item): return found
    return None


def _mux_synced_audio_onto_video(video_mp4: Path, audio_media: Path, final_mp4: Path, profile_cfg: dict, prof_name: str, scene_desc: str = "") -> bool:
    if not _passes_spectral_audit(audio_media, profile_cfg) or not _GEMINI.is_pure_natural_sfx(audio_media, prof_name, scene_desc):
        return False
    try:
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(video_mp4), "-stream_loop", "-1", "-i", str(audio_media), "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-af", f"{profile_cfg.get('post_af', 'anull')},loudnorm=I=-16:TP=-1.5:LRA=11,afade=t=in:st=0:d=0.25:curve=hsin,afade=t=out:st=4.40:d=0.60:curve=hsin", "-movflags", "+faststart", "-shortest", str(final_mp4)], check=True, timeout=90)
        return final_mp4.exists() and final_mp4.stat().st_size > 25000
    except Exception: return False


def _meta_matches_audio_profile(meta_blob: str, prof: dict) -> bool:
    low = (meta_blob or "").lower()
    if any(re.search(rf"\b{re.escape(bw)}\b", low) for bw in BAD_AUDIO_GLOBAL) or any(re.search(rf"\b{re.escape(fw)}\b", low) for fw in prof.get("forbidden", set())): return False
    req = prof.get("required", set())
    return not req or any(re.search(rf"\b{re.escape(rw)}\b", low) for rw in req)


def _attach_sfx_from_freesound(video_mp4: Path, prof_name: str, out_mp4: Path, scene_desc: str = "") -> bool:
    fs_key, prof = _get_freesound_key(), AUDIO_PROFILES[prof_name]
    if not fs_key or not prof.get("queries"): return False
    for lic in ('license:"Creative Commons 0" duration:[3 TO 180]', "duration:[3 TO 180]"):
        for q in prof["queries"]:
            try:
                r = requests.get("https://freesound.org/apiv2/search/text/", params={"query": q, "filter": lic, "fields": "id,name,previews,tags,description", "page_size": 25, "token": fs_key}, timeout=20)
                for s in (r.json().get("results") or [] if r.status_code == 200 else []):
                    if not _meta_matches_audio_profile(f"{s.get('name', '')} {s.get('description', '')} {' '.join(s.get('tags') or [])}", prof): continue
                    if not (preview := (s.get("previews") or {}).get("preview-hq-mp3", "")): continue
                    tmp_mp3 = WORK_DIR / f"fs_{s['id']}.mp3"
                    try:
                        dl = requests.get(preview, timeout=25, stream=True)
                        if dl.status_code == 200:
                            with open(tmp_mp3, "wb") as f:
                                for ch in dl.iter_content(32768): f.write(ch)
                            if tmp_mp3.exists() and tmp_mp3.stat().st_size >= 20000 and _get_audio_dur(tmp_mp3) >= 3.0 and _mux_synced_audio_onto_video(video_mp4, tmp_mp3, out_mp4, prof, prof_name, scene_desc): return True
                    finally: tmp_mp3.unlink(missing_ok=True)
            except Exception: continue
    return False


def _attach_sfx_from_wikimedia(video_mp4: Path, prof_name: str, out_mp4: Path, scene_desc: str = "") -> bool:
    prof, urls = AUDIO_PROFILES[prof_name], []
    for cat in prof.get("wiki_cats") or []:
        try:
            r = requests.get("https://commons.wikimedia.org/w/api.php", headers=UA_HEADER, params={"action": "query", "generator": "categorymembers", "gcmtitle": cat, "gcmtype": "file", "gcmlimit": "25", "prop": "imageinfo|categories", "iiprop": "url|mime|size", "cllimit": "30", "format": "json"}, timeout=20)
            for pg in ((r.json().get("query") or {}).get("pages", {}).values() if r.status_code == 200 else []):
                ii = (pg.get("imageinfo") or [{}])[0]; cats_t = " ".join(str(c.get("title") or "") for c in (pg.get("categories") or []))
                if _meta_matches_audio_profile(f"{pg.get('title', '')} {cats_t}", prof) and str(ii.get("mime") or "").startswith("audio/") and 25_000 <= int(ii.get("size") or 0) <= 12_000_000:
                    urls.append(ii["url"])
        except Exception: pass
    random.shuffle(urls)
    for idx, u in enumerate(urls[:5]):
        tmp_aud = WORK_DIR / f"wk_aud_{idx}"
        try:
            dl = requests.get(u, headers=UA_HEADER, timeout=25, stream=True)
            if dl.status_code == 200:
                with open(tmp_aud, "wb") as f:
                    for ch in dl.iter_content(32768): f.write(ch)
                if tmp_aud.exists() and tmp_aud.stat().st_size >= 25000 and _get_audio_dur(tmp_aud) >= 3.5 and _mux_synced_audio_onto_video(video_mp4, tmp_aud, out_mp4, prof, prof_name, scene_desc): return True
        except Exception: pass
        finally: tmp_aud.unlink(missing_ok=True)
    return False


def _make_keyframe_image(task: dict, hf_tokens: list[str], out_jpg: Path) -> bool:
    """يولد الصورة المفتاحية ويفحصها بـ Gemini Vision قبل التحريك (حتى 3 محاولات لتصحيح الوصف)."""
    from huggingface_hub import InferenceClient
    fix_hint = ""
    for attempt in range(3):
        prompt = _clean_positive_prompt(task, fix_hint)
        generated = False
        for tok in hf_tokens[:4]:
            try:
                img = InferenceClient(token=tok or None, timeout=28).text_to_image(
                    prompt=prompt, model="black-forest-labs/FLUX.1-schnell", width=768, height=1344, num_inference_steps=4
                )
                img.save(out_jpg, "JPEG", quality=94)
                if out_jpg.exists() and out_jpg.stat().st_size > 15000:
                    generated = True; break
            except Exception:
                pass
        if not generated:
            try:
                res = _new_gradio_client("black-forest-labs/FLUX.1-schnell", hf_tokens[0] if hf_tokens else "").predict(
                    prompt=prompt, seed=1000 + _stable_idx(task["tag"], 90000) + attempt * 73,
                    randomize_seed=False, width=768, height=1344, num_inference_steps=4, api_name="/infer"
                )
                img_p = res[0] if isinstance(res, (list, tuple)) else res
                if img_p and Path(str(img_p)).exists():
                    shutil.copy2(str(img_p), out_jpg); generated = True
            except Exception:
                pass
        if not generated:
            return False
        vis_ok, new_hint = _GEMINI.inspect_visual_media([out_jpg], task)
        if vis_ok:
            return True
        fix_hint = new_hint
        out_jpg.unlink(missing_ok=True)
    return False


def _animate_flux_image_to_cinema(kf_jpg: Path, out_raw: Path) -> bool:
    if not kf_jpg.exists(): return False
    try:
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-t", "5.0", "-i", str(kf_jpg), "-vf", "scale=1440:2560:flags=lanczos,zoompan=z='min(zoom+0.0015,1.18)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=120:s=720x1280:fps=24,format=yuv420p", "-t", "5.0", "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-an", str(out_raw)], check=True, timeout=90)
        return out_raw.exists() and out_raw.stat().st_size > 35000
    except Exception: return False


def _call_hf_space_dynamic(space_id: str, hf_token: str, prompt: str, neg_prompt: str, img_path: Path | None, out_raw: Path) -> tuple[bool, str, bool]:
    from gradio_client import handle_file
    try:
        client = _new_gradio_client(space_id, hf_token)
        endpoints = (client.view_api(return_format="dict")).get("named_endpoints") or {}
        chosen_ep, chosen_spec = None, None
        for ep_name, ep_spec in endpoints.items():
            if "prompt" in " ".join(str(p.get("parameter_name", "")).lower() for p in (ep_spec.get("parameters") or [])):
                chosen_ep, chosen_spec = ep_name, ep_spec
                if (img_path and any(k in ep_name.lower() for k in ("image_to_video", "i2v", "generate_video"))) or ((not img_path) and "text_to_video" in ep_name.lower()): break
        if not chosen_ep: return False, f"no prompt endpoint in {space_id}", False
        tw, th = (512, 896) if "ltx" in space_id.lower() else (480, 832); call_kw = {}
        for p in chosen_spec.get("parameters") or []:
            pname, plabel, py_type = str(p.get("parameter_name") or ""), str(p.get("label") or "").lower(), str(p.get("python_type") or "").lower(); low = pname.lower()
            if "image" in low or "img" in low or "image" in plabel:
                call_kw[pname] = handle_file(str(img_path)) if (img_path and img_path.exists() and "end" not in low and "last" not in low and ("dict" in py_type or "filepath" in py_type or "image" in plabel)) else (p.get("parameter_default") if p.get("parameter_has_default") else None)
            elif low == "mode": call_kw[pname] = "image-to-video" if (img_path and img_path.exists()) else "text-to-video"
            elif "negative" in low or "negative" in plabel: call_kw[pname] = neg_prompt
            elif "prompt" in low or "prompt" in plabel: call_kw[pname] = prompt
            elif "duration" in low or "second" in low: call_kw[pname] = 3
            elif "width" in low: call_kw[pname] = tw
            elif "height" in low: call_kw[pname] = th
            elif "aspect" in low: call_kw[pname] = "9:16"
            elif "step" in low: ds = p.get("parameter_default"); call_kw[pname] = max(4, min(6, int(ds))) if isinstance(ds, (int, float)) else 6
            elif "randomize" in low: call_kw[pname] = True
            elif p.get("parameter_has_default"): call_kw[pname] = p.get("parameter_default")
        vid_file = _extract_media_from_gradio_result(client.predict(**call_kw, api_name=chosen_ep))
        if vid_file and Path(vid_file).exists(): shutil.copy2(vid_file, out_raw); return True, f"hf:{space_id}", False
        return False, f"no video from {space_id}", False
    except Exception as e:
        err = _mask_secrets(str(e)); return False, f"{space_id}: {err[:200]}", _is_token_quota_error(err.lower())


def _hf_single_space_worker(space_id: str, tok: str, prompt: str, neg: str, kf_str: str, out_raw_str: str, q):
    try:
        ok, msg, is_tok = _call_hf_space_dynamic(space_id, tok, prompt, neg, Path(kf_str) if kf_str else None, Path(out_raw_str))
        q.put({"ok": ok, "src": msg, "err": msg, "tok_err": is_tok, "dead": _is_space_dead_error(msg.lower()) and not ok})
    except Exception as e:
        q.put({"ok": False, "err": _mask_secrets(str(e)[:180]), "tok_err": False, "dead": False})


def _generate_via_hf_zerogpu(task: dict, hf_tokens: list[str], exhausted_tokens: set[str], dead_spaces: set[str], out_raw: Path) -> tuple[bool, str]:
    kf_jpg = WORK_DIR / f"kf_{task['tag']}.jpg"; prompt, motion_p, neg = _clean_positive_prompt(task), _motion_prompt_for_i2v(task), _negative_prompt(task)
    has_kf = _make_keyframe_image(task, hf_tokens, kf_jpg); ctx, last_err = multiprocessing.get_context("spawn"), "ZeroGPU quota or QA rejected"
    if not has_kf:
        return False, "Keyframe rejected by Gemini Vision QA or generation failed"
    try:
        active_tokens = [t for t in hf_tokens if t not in exhausted_tokens]
        if active_tokens:
            space_jobs = [(sp, motion_p, str(kf_jpg)) for sp in HF_I2V_SPACES if sp not in dead_spaces]
            for sp, sp_prompt, kf_arg in space_jobs[:3]:
                for tok in list(active_tokens):
                    if tok in exhausted_tokens: continue
                    q = ctx.Queue(); proc = ctx.Process(target=_hf_single_space_worker, args=(sp, tok, sp_prompt, neg, kf_arg, str(out_raw), q))
                    proc.start(); proc.join(timeout=HF_SPACE_TIMEOUT_SEC)
                    if proc.is_alive():
                        proc.terminate(); proc.join(5)
                        if proc.is_alive(): proc.kill()
                        last_err = f"{sp} timeout ({HF_SPACE_TIMEOUT_SEC}s)"; break
                    try: res = q.get_nowait()
                    except Exception: continue
                    if res.get("dead"): dead_spaces.add(sp); break
                    if res.get("ok") and out_raw.exists() and out_raw.stat().st_size > 20000: return True, str(res.get("src") or f"hf:{sp}")
                    last_err = str(res.get("err") or last_err)
                    if res.get("tok_err"): exhausted_tokens.add(tok); continue
                    break
        if _animate_flux_image_to_cinema(kf_jpg, out_raw): return True, "flux_cinema_motion"
    finally: kf_jpg.unlink(missing_ok=True)
    return False, last_err


def _generate_via_deapi(task: dict, api_key: str, out_raw: Path) -> tuple[bool, str]:
    headers = {"Authorization": f"Bearer {api_key}", "Accept": "application/json", "Content-Type": "application/json"}
    payload = {"model": DEAPI_MODEL, "prompt": _clean_positive_prompt(task), "width": 768, "height": 1344, "frames": 121, "fps": 24, "seed": 1000 + _stable_idx(task["tag"], 900000)}
    req_id = ""
    for _ in range(3):
        r = requests.post(f"{DEAPI_BASE}/api/v2/videos/generations", headers=headers, json=payload, timeout=45)
        if r.status_code == 429: time.sleep(65); continue
        if r.status_code not in (200, 201, 202): return False, f"HTTP {r.status_code}"
        if req_id := ((r.json().get("data") or {}).get("request_id") or r.json().get("request_id") or ""): break
    if not req_id: return False, "no request_id"
    t0 = time.time()
    while (time.time() - t0) < 240:
        time.sleep(6); jr = requests.get(f"{DEAPI_BASE}/api/v2/jobs/{req_id}", headers=headers, timeout=30)
        if jr.status_code != 200: continue
        jdata = jr.json().get("data") or jr.json(); status = str(jdata.get("status", "")).lower()
        if status == "done":
            dl = requests.get(jdata.get("result_url") or jdata.get("url") or "", stream=True, timeout=120)
            if dl.status_code == 200:
                with open(out_raw, "wb") as f:
                    for ch in dl.iter_content(65536): f.write(ch)
                return True, "deapi"
            return False, "download failed"
        if status in ("error", "failed", "canceled"): return False, f"deAPI error: {jdata}"
    return False, "deAPI timeout"


def _build_pending_lists(mode: str) -> tuple[list[dict], list[dict], int]:
    items = [it for it in bank_manifest.build_manifest().get("items", []) if not str(it.get("tag", "")).startswith(("asma_", "nabawi_"))]
    seen = {it.get("tag") for it in items if it.get("tag")}
    if bank_extra_catalog is not None:
        for extra in bank_extra_catalog.get_extra_items():
            tg = str(extra.get("tag", ""))
            if tg and not tg.startswith(("asma_", "nabawi_")) and tg not in seen: items.append(extra); seen.add(tg)
    existing = set(telegram_bank.load_bank_state().get("clips", {}).keys())
    pending = [it for it in items if (_is_wrath_task(it) if REBUILD_WRATH else it.get("tag") not in existing)]
    gemini_tags = {it["tag"] for it in bank_manifest._load_gemini_catalog_items()}
    if mode == "gemini": pending = [it for it in pending if it.get("tag") in gemini_tags]
    elif mode == "stock": pending = [it for it in pending if (it.get("tag") in STOCK_QUERY_MAP or it.get("stock_queries"))] or pending
    elif mode == "wrath": pending = [it for it in pending if _is_wrath_task(it)] or pending
    elif mode == "miracles": pending = [it for it in pending if str(it.get("tag", "")).startswith("world_miracle_")] or pending
    elif mode == "overlay": pending = [it for it in pending if it.get("kind") == "overlay"] or pending
    else:
        po = ["islamic_volcano_eruption", "islamic_hellfire_warning", "islamic_okhdood_trench", "islamic_earthquake_earth_split", "islamic_mountains_crumbling", "islamic_thunderstorm_saiqah", "islamic_tsunami_boiling_seas", "islamic_super_tornado_hurricane", "islamic_sandstorm_sarsar", "islamic_blizzard_hailstorm", "islamic_cosmic_explosion", "islamic_stars_planets_collision", "islamic_solar_flare_collapse", "islamic_moon_splitting", "islamic_sea_parting", "islamic_saba_gardens_dam", "islamic_kingdom_ruins_collapse", "islamic_hellfire_black_darkness", "islamic_hellfire_sparks_smoke", "islamic_hellfire_zaqqum_boiling", "islamic_hellfire_chains_abyss", "islamic_hellfire_faces_tar", "islamic_hellfire_gates_zamharir", "islamic_ark_flood", "islamic_yajuj_majuj_swarm", "islamic_pharaoh_army_drowning", "islamic_qarun_swallowed_earth"]
        pending.sort(key=lambda x: (-1 if x["tag"] in gemini_tags else (po.index(x["tag"]) if x["tag"] in po else (30 if (x.get("scope") == "islamic" and x["tag"] in STOCK_QUERY_MAP) else (45 if x["tag"] in STOCK_QUERY_MAP else (60 if x.get("scope") == "islamic" else 80)))), x["tag"]))
    stock_pool = [it for it in pending if (it.get("tag") in STOCK_QUERY_MAP or it.get("stock_queries"))]
    return pending, stock_pool, len(items)


def main():
    try:
        deapi_key, hf_tokens = (os.getenv("DEAPI_API_KEY") or os.getenv("DEAPI_KEY") or "").strip(), _parse_hf_tokens()
        if not deapi_key and not hf_tokens and not (_get_pixabay_key() or _get_pexels_key()): raise RuntimeError("❌ لا توجد مفاتيح مصادر متاحة.")
        if RESET_BANK: telegram_bank.reset_bank_state()
        else:
            _purge_removed_sacred_tags()
            telegram_bank.sync_from_bot_updates(prune_deleted=True)
        pending_all, stock_pool, total_items = _build_pending_lists(BATCH_MODE)
        if not pending_all: _send_report("🎉 [المخزن] لا توجد شرائح معلقة!"); return
        has_ai = bool(deapi_key or hf_tokens); work_queue = list(pending_all) if (has_ai and BATCH_MODE != "stock") else list(stock_pool)
        if not work_queue: return
        _, used_md5s, used_stock_ids = telegram_bank.get_used_media_fingerprints()
        used_stock_urls, exhausted_tokens, dead_spaces, ok_tags, failed, attempted_tags, idx = set(), set(), set(), [], [], set(), 0
        while work_queue and len(ok_tags) < BATCH_SIZE and idx < BATCH_SIZE * 2:
            ai_ok = bool(deapi_key) or (len(exhausted_tokens) < len(hf_tokens))
            task = work_queue.pop(0); tag = task["tag"]
            if tag in attempted_tags: continue
            if (not ai_ok or BATCH_MODE == "stock") and tag not in STOCK_QUERY_MAP and not task.get("stock_queries"):
                if BATCH_MODE == "gemini": break
                if rep := next((it for it in stock_pool if it["tag"] not in attempted_tags), None): task, tag = rep, rep["tag"]
                else: continue
            attempted_tags.add(tag); idx += 1; is_ov = task.get("kind") == "overlay"
            raw_mp4, hd_mp4, hd_av = WORK_DIR / f"raw_{tag}.mp4", WORK_DIR / f"{tag}.mp4", WORK_DIR / f"{tag}_av.mp4"; t0 = time.time()
            ok, src_used, stock_id = _fetch_open_stock_clip(task, raw_mp4, used_stock_urls, used_stock_ids, used_md5s); err_msg = ""
            if not ok and BATCH_MODE != "stock":
                if deapi_key:
                    ok, res_msg = _generate_via_deapi(task, deapi_key, raw_mp4)
                    if ok: src_used = "deapi_ltx25"
                    else:
                        err_msg = res_msg
                        if any(k in res_msg.lower() for k in ("402", "insufficient", "balance", "daily limit", "quota")): deapi_key = ""
                if not ok and len(exhausted_tokens) < len(hf_tokens):
                    ok, res_msg = _generate_via_hf_zerogpu(task, hf_tokens, exhausted_tokens, dead_spaces, raw_mp4)
                    if ok: src_used = res_msg
                    else: err_msg = res_msg
            if not ok: failed.append(f"#{tag}"); _send_report(f"❌ [{idx}] فشل #{tag}: {(err_msg or 'غير متاح')[:180]}"); continue
            mot_ok, _ = _verify_video_motion(raw_mp4, is_overlay=is_ov)
            if not mot_ok or (not is_ov and _contains_burned_text(raw_mp4)):
                failed.append(f"#{tag}"); raw_mp4.unlink(missing_ok=True); continue
            # فحص الفيديو النهائي بـ Gemini Vision قبل اعتماده ورفعه (لغير المؤثرات الصامتة)
            if not is_ov and src_used != "flux_cinema_motion":
                vframes = _extract_check_frames(raw_mp4)
                vis_ok, vis_msg = _GEMINI.inspect_visual_media(vframes, task)
                if vframes:
                    shutil.rmtree(vframes[0].parent, ignore_errors=True)
                if not vis_ok:
                    failed.append(f"#{tag}"); raw_mp4.unlink(missing_ok=True); _send_report(f"🚫 [{idx}] رُفضت بصرياً #{tag}: {vis_msg[:120]}"); continue
            is_w = _is_wrath_task(task)
            if _encode_vertical_hd(raw_mp4, hd_mp4, is_overlay=is_ov, tag=tag, force_wrath=is_w):
                final_up, prof_name = hd_mp4, _audio_profile_for_task(task)
                badge = "✨ صامتة" if is_ov else ("🔇 صامت نقي" if not prof_name else "🔇 صامت نقي (لا صوت طبيعي مطابق)")
                s_desc = str(task.get("prompt_en", ""))[:180]
                if prof_name and ENABLE_SYNC_AUDIO:
                    if _attach_sfx_from_freesound(hd_mp4, prof_name, hd_av, s_desc): final_up, badge = hd_av, f"🔊 طبيعي مفحوص ({prof_name})"
                    elif _attach_sfx_from_wikimedia(hd_mp4, prof_name, hd_av, s_desc): final_up, badge = hd_av, f"🔊 طبيعي مفحوص ({prof_name})"
                if telegram_bank.upload_clip_to_bank(final_up, tag=tag, scope=task.get("scope", "shared"), kind=task.get("kind", "world"), duration=5.0, source=src_used or "api_bank", save_state=True, replace=REBUILD_WRATH, stock_id=stock_id, audio_profile=prof_name or "none"):
                    ok_tags.append(tag); _send_report(f"✅ [{len(ok_tags)}/{BATCH_SIZE}] #{tag} ({src_used} | {badge} | {int(time.time()-t0)}ث)")
                else: failed.append(f"#{tag}")
            raw_mp4.unlink(missing_ok=True); hd_mp4.unlink(missing_ok=True); hd_av.unlink(missing_ok=True)
        if ok_tags: _publish_pinned_index()
        bank_manifest.build_manifest()
        _send_report(f"🏁 انتهت الدفعة! ✅ نجح: {len(ok_tags)} | ❌ فشل: {len(failed)} | المتبقي: {max(0, len(pending_all) - len(ok_tags))}/{total_items}")
    finally: shutil.rmtree(WORK_DIR, ignore_errors=True)


if __name__ == "__main__":
    main()
```

---

#### 4) ملف `scripts/daily_quran_reel.py`
*(أضفنا جلب **تفسير الحافظ ابن كثير + تفسير العلامة السعدي + التفسير الميسر** الفعلي لكل سورة وآية وتمريره لـ Gemini، مع موسوعة العقيدة والتفسير، وفحص Gemini Vision على الصورة المفتاحية قبل التحريك ثم على الفيديو، وإزالة الـ Fallback المتناقض، وضبط الصوت الطبيعي لكل شريحة بذاتها ومنع الكتب والدفاتر والأصوات المصطنعة).*

```python
#!/usr/bin/env python3
"""
scripts/daily_quran_reel.py
===========================
محرك الريل القرآني اليومي المنضبط بالنهج السلفي:
1) يجلب التفسير الفعلي للآيات من (تفسير ابن كثير + تفسير السعدي + الميسر) ويرسله لـ Gemini.
2) يمنع التجسيد تماماً (إلا الكفار المعذبين في النار أو الطغاة في هلاكهم بأبشع صورة مع الستر).
3) يمنع الكتب والدفاتر والأوراق والكتابة العشوائية داخل الفيديو.
4) فحص مزدوج بالرؤية (Gemini Vision) للصورة المفتاحية قبل التحريك وللفيديو النهائي ولمقاطع البنك/الستوك.
5) صوت طبيعي حقيقي (Field Recording) 100% مطابق للمشهد البصري لكل شريحة، بلا موسيقى وبلا ذكاء اصطناعي.
"""
from __future__ import annotations

import argparse, base64, datetime, hashlib, io, json, math, os, random, re, shutil, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import requests

_REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_REPO_ROOT))
sys.path.insert(0, str(_REPO_ROOT / "scripts"))
os.environ.setdefault("HF_HARD_TIMEOUT_SEC", "105")

try:
    import telegram_bank
except Exception:
    telegram_bank = None
try:
    import bank_manifest
except Exception:
    bank_manifest = None
try:
    import api_bank_worker
except Exception:
    api_bank_worker = None
try:
    from config import PIXABAY_KEY as _CFG_PIXABAY_KEY, FREESOUND_API_KEY as _CFG_FREESOUND_KEY, HASHTAGS as _CFG_HASHTAGS
except Exception:
    _CFG_PIXABAY_KEY, _CFG_FREESOUND_KEY, _CFG_HASHTAGS = "", "", "#إسلاميات #قرآن #تلاوة #قرآن_كريم #ملاك_المعرفة"
try:
    from filters_loader import is_safe_tag as _repo_is_safe_tag
except Exception:
    _repo_is_safe_tag = None

UA_HEADER = {"User-Agent": "MalakAlMarifa/9.5 (https://github.com/qamarsyria/malak-factory)"}
DAILY_STATE_FILE = _REPO_ROOT / "state" / "quran_daily_state.json"
GEMINI_CATALOG_FILE = _REPO_ROOT / "state" / "gemini_bank_catalog.json"
CHANNEL_NAME_AR = os.getenv("CHANNEL_BRAND_AR", "ملاك المعرفة").strip()
HAWQALA_TEXT_AR = "لا حول ولا قوة إلا بالله"

RECITERS: dict[str, dict] = {
    "dussary": {"name_ar": "ياسر الدوسري", "voice_style": "للآيات المرعبة والعذاب وجهنم والقيامة والزلازل والصواعق", "folders": ["Yasser_Ad-Dussary_128kbps"], "quran_com_id": 97, "alquran_cloud": "ar.yaseraldossary"},
    "abdulbasit": {"name_ar": "عبد الباسط عبد الصمد", "voice_style": "للآيات المطمئنة والرحمة والجنة والخشوع والسكينة", "folders": ["Abdul_Basit_Murattal_192kbps", "Abdul_Basit_Murattal_64kbps", "Abdul_Basit_Mujawwad_128kbps"], "quran_com_id": 1, "alquran_cloud": "ar.abdulbasitmurattal"},
    "sudais": {"name_ar": "عبد الرحمن السديس", "voice_style": "للآيات المطمئنة والعظة وعظمة الخالق والرجاء", "folders": ["Abdurrahmaan_As-Sudais_192kbps", "Abdurrahmaan_As-Sudais_64kbps"], "quran_com_id": 3, "alquran_cloud": "ar.abdurrahmaansudais"},
    "qatami": {"name_ar": "ناصر القطامي", "voice_style": "لسير الأنبياء والقصص القرآنية والابتلاء والتأمل", "folders": ["Nasser_Alqatami_128kbps"], "quran_com_id": None, "alquran_cloud": None},
    "muaiqly": {"name_ar": "ماهر المعيقلي", "voice_style": "لسير الأنبياء والقصص والخشوع والطمأنينة", "folders": ["MaherAlMuaiqly128kbps", "Maher_Al_Muaiqly_64kbps"], "quran_com_id": None, "alquran_cloud": "ar.mahermuaiqly"},
}
RECITER_ROTATION_ORDER = ["dussary", "qatami", "abdulbasit", "sudais", "muaiqly"]
TORMENT_BANK_TAGS = {"islamic_hellfire_black_darkness", "islamic_hellfire_sparks_smoke", "islamic_hellfire_chains_abyss", "islamic_hellfire_faces_tar", "islamic_hellfire_zaqqum_boiling", "islamic_hellfire_gates_zamharir", "islamic_yajuj_majuj_swarm", "islamic_pharaoh_army_drowning", "islamic_qarun_swallowed_earth", "islamic_sirat_bridge_light"}

QURAN_PASSAGES = [
    {"id": r[0], "category": r[1], "surah": r[2], "start": r[3], "max_end": r[4]} for r in [
        ("thunder_13_12", "thunder", 13, 12, 18), ("hellfire_67_6", "hellfire", 67, 6, 14), ("haqqah_69_13", "earthquake", 69, 13, 37),
        ("takwir_81_1", "cosmos", 81, 1, 19), ("infitar_82_1", "cosmos", 82, 1, 19), ("inshiqaq_84_1", "cosmos", 84, 1, 19),
        ("naba_78_17", "hellfire", 78, 17, 30), ("ghashiyah_88_1", "hellfire", 88, 1, 16), ("dukhan_44_43", "hellfire", 44, 43, 56),
        ("saffat_37_62", "hellfire", 37, 62, 74), ("ibrahim_14_42", "hellfire", 14, 42, 52), ("hajj_22_1", "earthquake", 22, 1, 7),
        ("hajj_22_19", "hellfire", 22, 19, 25), ("haqqah_69_4", "wind", 69, 4, 14), ("buruj_85_1", "hellfire", 85, 1, 16),
        ("muddathir_74_26", "hellfire", 74, 26, 38), ("waqiah_56_41", "hellfire", 56, 41, 59), ("maarij_70_8", "cosmos", 70, 8, 21),
        ("mursalat_77_8", "cosmos", 77, 8, 24), ("mursalat_77_29", "hellfire", 77, 29, 40), ("naml_27_87", "earthquake", 27, 87, 93),
        ("fatir_35_36", "hellfire", 35, 36, 41), ("fussilat_41_13", "thunder", 41, 13, 22), ("yasin_36_49", "earthquake", 36, 49, 58),
        ("hud_11_40", "stories", 11, 40, 46), ("qamar_54_11", "rain", 54, 11, 22), ("araf_7_133", "flood", 7, 133, 138),
        ("qasas_28_78", "stories", 28, 78, 84), ("shuara_26_61", "stories", 26, 61, 69), ("anbiya_21_68", "stories", 21, 68, 75),
        ("anbiya_21_83", "stories", 21, 83, 90), ("kahf_18_94", "stories", 18, 94, 102), ("rahman_55_46", "paradise", 55, 46, 61),
        ("insan_76_11", "paradise", 76, 11, 22), ("waqiah_56_10", "paradise", 56, 10, 26), ("hashr_59_21", "paradise", 59, 21, 24),
        ("zumar_39_53", "paradise", 39, 53, 59), ("fajr_89_27", "paradise", 89, 27, 30),
    ]
]

QURAN_CONCEPT_LEXICON: list[tuple[tuple[str, ...], str]] = [
    (("انشق القمر", "قمر", "اقتربت الساعه"), "Sahih Bukhari & Muslim: The full moon split into two halves above Makkah at night so that Mount Hira summit was seen right between the two halves (one half on each side of the mountain peak), zero empty floating half-spheres without Mount Hira."),
    (("حطمه", "موصده", "عمد ممدده"), "Al-Hutamah crushing Hellfire: colossal red-hot molten-iron vault gates slamming shut between glowing iron pillars over roaring crushing inferno flames."),
    (("سعير", "لظي", "شواظ"), "As-Sa'ir / Laza blazing Hellfire: towering tongues of glowing crimson-amber fire leaping upward past dark obsidian cliffs with castle-sized glowing embers."),
    (("سقر",), "Saqar scorching chasm: superheated volcanic rock canyon radiating intense heat haze, glowing cracked basalt walls and fierce crimson firelight."),
    (("هاويه", "قعر"), "Al-Hawiyah bottomless pit: vertiginous deep abyss plunging straight down between jagged rocky walls lit from below by surging molten magma."),
    (("جهنم", "جحيم", "نار", "يحموم", "زقوم", "مهل", "قطران", "حميم", "سلاسل", "اغلال"), "Quran/Sunnah Hellfire: fire burned black with intense crimson-amber glow revealing details, thick billowing Yahmum smoke, thorny charred Zaqqum tree with hideous devil-head fruits, boiling black Muhl oil, and hideous condemned disbelievers bound in 70-cubit red-hot iron chains and boiling tar garments."),
    (("فردوس", "جنه", "جنات", "عدن", "نعيم", "ماوي", "دار السلام"), "Quran/Sunnah Paradise: monumental luminous palaces of alternating gleaming gold and silver marble bricks, crystal rivers flowing smoothly without carved trenches beneath emerald shade trees (strictly ZERO humans or angels)."),
    (("كوثر", "تسنيم", "سلسبيل", "عيون", "انهار"), "Al-Kawthar/Tasnim rivers of Paradise: wide luminous crystal river shimmering under golden morning rays, pure white-marble banks and lush emerald blossoms (strictly ZERO humans)."),
    (("سدره", "ظل ممدود", "رفرف"), "Sidrat al-Muntaha / eternal shade: colossal radiant emerald tree canopy bathed in natural white-gold rays descending over terraced paradise gardens (strictly ZERO humans or winged beings)."),
    (("عهن منفوش", "دكت", "نسفت", "سيرت", "زلزل"), "Mountains like carded wool (al-'ihn al-manfush): towering granite peaks shattering into weightless drifting clouds of pulverized dust and ash in dramatic storm light."),
    (("ورده كالدهان", "انشقت", "كورت", "انكدرت", "انتثرت"), "Sky split like crimson molten oil (wardatan ka-dihan): vast heavens tearing open in swirling rose-crimson cosmic waves as dying stars scatter across space."),
    (("اعجاز نخل", "خاويه"), "Shattered hollow palm trunks (a'jaz nakhl khawiyah): uprooted twisted hollow date-palm trunks strewn across storm-swept desert sand lit by storm lightning."),
    (("سفينه", "فلك", "موج كالجبال"), "Noah's Ark: colossal bare ancient dark-oak wooden ship (STRICTLY ZERO flags/banners/pennants) riding towering 150-foot storm waves lit by silver lightning."),
    (("سدين", "زبر الحديد", "قطرا"), "Dhul-Qarnayn's barrier: colossal wall of dark iron blocks sealed with glowing streams of poured molten copper between two steep dark mountain cliffs (zero righteous humans)."),
    (("اثنتا عشره عينا", "تفجرت", "تنبجس", "عين", "عيون", "ينبوع"), "Gushing natural water spring: crystal-clear pure spring water bursting directly out of barren desert rock into clear flowing desert streams (zero humans)."),
]

_G_CLEAR = "unsharp=5:5:0.5:3:3:0.2,eq=contrast=1.08:brightness=0.01:gamma=1.10:saturation=1.16,vignette=PI/6.0"
_G_LIFT = "unsharp=5:5:0.4:3:3:0.2,eq=contrast=1.04:brightness=0.05:gamma=1.18:saturation=1.10
1:45 PM
Model 1:45 PM

Thought
أبشر، سأعطيك كل ملف لوحده كاملاً من أول سطر إلى آخر سطر لتنسخه بدون أي تداخل أو انقطاع.
هذا هو الملف (1 من 5): scripts/bank_manifest.py
(مُنقّح بالضوابط الشرعية السلفية: منع التجسيد إلا عذاب الكفار البشع المنفر، تصحيح انشقاق القمر حسب الصحيحين، ومنع الكتب والدفاتر والتبرج).
Python
اكتب "التالي" لإرسال الملف (2 من 5): scripts/telegram_bank.py.
1:45 PM
·
54.1s
1:48 PM
Model 1:48 PM

Thought
ممتاز جداً يا أخي، وأنا معك قلباً وقالباً في هذا التشديد. كلامك في محله 100%: لا يكفي تصحيح مثال واحد، بل يجب تدقيق كل قصة وكل معجزة وكل حدث حسب القرآن الكريم وتفسير الحافظ ابن كثير والسعدي والبغوي وما صح في الصحيحين فقط، وتنقية المشروع من روايات القصاصين والإسرائيليات الباطلة!
سأعطيك الآن الملف (1 من 5) مُعاداً تدقيقه بالكامل في كل القصص والأحداث (مثلاً: تصحيح انشقاق البحر ليكون طريقاً يبساً لا رطباً كما نص القرآن، تصحيح نار إبراهيم لتكون برداً وسلاماً وليس أسطورة انقلبت ورداً أحمر، تصحيح كلب أهل الكهف باسطاً ذراعيه بالوصيد مع تزاور الشمس، تصحيح سفينة نوح ذات ألواح ودسر، تصحيح صخرة الاثنتي عشرة عيناً، المن والسلوى، حية موسى تلقف الحبال والعصي، سد ذي القرنين بزبر الحديد والقطر، قصر سليمان من قوارير، سدرة المنتهى، المسجد الأقصى بلا معالم محدثة، وأهوال جهنم وعذاب الكفار بأبشع صورة منفرة).
الملف (1 من 5): scripts/bank_manifest.py
Python
اكتب "التالي" لأرسل لك الملف (2 من 5): scripts/telegram_bank.py.
1:48 PM
·
1m32.9s
1:49 PM
Model 1:49 PM

Thought
بارك الله فيك. إليك الملف (2 من 5): scripts/telegram_bank.py كاملاً من البداية إلى النهاية:
Python
اكتب "تم" أو "التالي" لإرسال الملف (3 من 5): scripts/api_bank_worker.py.
1:49 PM
·
31.5s
1:50 PM
Model 1:50 PM

Thought
تفضل الملف (3 من 5): scripts/api_bank_worker.py كاملاً من البداية إلى النهاية:
Python
اكتب "تم" لأرسل لك الملف (4 من 5): scripts/daily_quran_reel.py (وهو أهم ملف: فيه محرك جلب تفسير ابن كثير والسعدي الفعلي + الفحص الحرفي لكل آية + الفحص البصري المزدوج + ضبط الصوت الطبيعي لكل شريحة).
1:51 PM
·
1m18.6s
1:52 PM
Model 1:52 PM

Thought
بارك الله فيك. إليك **الملف (4 من 5): `scripts/daily_quran_reel.py`** كاملاً من البداية إلى النهاية.

**أبرز ما أُضيف في هذا الملف:**
1. جلب **التفسير السلفي الفعلي للآيات وسياقها** من الإنترنت (**تفسير ابن كثير + تفسير السعدي + التفسير الميسر**) وتمريره لـ Gemini، مع الآيات السابقة لفهم الضمائر وسياق القصة حرفياً.
2. مرحلة استنباط حرفي إلزامي لـ Gemini (تحديد المعنى الفيزيائي الحقيقي من التفسير والسنة قبل كتابة برومبت الرسم)، مع موسوعة قرآنية موسّعة لكل القصص والأهوال.
3. منع التجسيد (إلا الكفار في العذاب وهلاك الطغاة بأبشع صورة)، ومنع الكتب والدفاتر والأوراق والكتابة العشوائية، وفحص Gemini Vision مقابل **معنى الآية والتفسير الفعلي** لكل شريحة (سواء مرسومة أو من البنك أو من المواقع).
4. ربط الصوت الطبيعي (`Field Recording` فقط، بلا موسيقى وبلا ذكاء اصطناعي) **بكل شريحة بصرية بذاتها** لا بتصنيف السورة العام، وإلغاء القفز العشوائي بين الثيمات المتناقضة.

```python
#!/usr/bin/env python3
"""scripts/daily_quran_reel.py — محرك الريل القرآني بالنهج السلفي: تفسير ابن كثير والسعدي + رسم مطابق 100% + فحص بصري وسمعي مزدوج."""
from __future__ import annotations

import argparse, base64, datetime, hashlib, html, io, json, math, os, random, re, shutil, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import requests

_REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_REPO_ROOT))
sys.path.insert(0, str(_REPO_ROOT / "scripts"))
os.environ.setdefault("HF_HARD_TIMEOUT_SEC", "105")

try:
    import telegram_bank
except Exception:
    telegram_bank = None
try:
    import bank_manifest
except Exception:
    bank_manifest = None
try:
    import api_bank_worker
except Exception:
    api_bank_worker = None
try:
    from config import PIXABAY_KEY as _CFG_PIXABAY_KEY, FREESOUND_API_KEY as _CFG_FREESOUND_KEY, HASHTAGS as _CFG_HASHTAGS
except Exception:
    _CFG_PIXABAY_KEY, _CFG_FREESOUND_KEY, _CFG_HASHTAGS = "", "", "#إسلاميات #قرآن #تلاوة #قرآن_كريم #ملاك_المعرفة"
try:
    from filters_loader import is_safe_tag as _repo_is_safe_tag
except Exception:
    _repo_is_safe_tag = None

UA_HEADER = {"User-Agent": "MalakAlMarifa/9.5 (https://github.com/qamarsyria/malak-factory)"}
DAILY_STATE_FILE = _REPO_ROOT / "state" / "quran_daily_state.json"
GEMINI_CATALOG_FILE = _REPO_ROOT / "state" / "gemini_bank_catalog.json"
CHANNEL_NAME_AR = os.getenv("CHANNEL_BRAND_AR", "ملاك المعرفة").strip()
HAWQALA_TEXT_AR = "لا حول ولا قوة إلا بالله"

_TAFSIR_SURAH_CACHE: dict[tuple[str, int], dict[int, str]] = {}

RECITERS: dict[str, dict] = {
    "dussary": {"name_ar": "ياسر الدوسري", "voice_style": "للآيات المرعبة والعذاب وجهنم والقيامة والزلازل والصواعق", "folders": ["Yasser_Ad-Dussary_128kbps"], "quran_com_id": 97, "alquran_cloud": "ar.yaseraldossary"},
    "abdulbasit": {"name_ar": "عبد الباسط عبد الصمد", "voice_style": "للآيات المطمئنة والرحمة والجنة والخشوع والسكينة", "folders": ["Abdul_Basit_Murattal_192kbps", "Abdul_Basit_Murattal_64kbps", "Abdul_Basit_Mujawwad_128kbps"], "quran_com_id": 1, "alquran_cloud": "ar.abdulbasitmurattal"},
    "sudais": {"name_ar": "عبد الرحمن السديس", "voice_style": "للآيات المطمئنة والعظة وعظمة الخالق والرجاء", "folders": ["Abdurrahmaan_As-Sudais_192kbps", "Abdurrahmaan_As-Sudais_64kbps"], "quran_com_id": 3, "alquran_cloud": "ar.abdurrahmaansudais"},
    "qatami": {"name_ar": "ناصر القطامي", "voice_style": "لسير الأنبياء والقصص القرآنية والابتلاء والتأمل", "folders": ["Nasser_Alqatami_128kbps"], "quran_com_id": None, "alquran_cloud": None},
    "muaiqly": {"name_ar": "ماهر المعيقلي", "voice_style": "لسير الأنبياء والقصص والخشوع والطمأنينة", "folders": ["MaherAlMuaiqly128kbps", "Maher_Al_Muaiqly_64kbps"], "quran_com_id": None, "alquran_cloud": "ar.mahermuaiqly"},
}
RECITER_ROTATION_ORDER = ["dussary", "qatami", "abdulbasit", "sudais", "muaiqly"]
TORMENT_BANK_TAGS = {"islamic_hellfire_black_darkness", "islamic_hellfire_sparks_smoke", "islamic_hellfire_chains_abyss", "islamic_hellfire_faces_tar", "islamic_hellfire_zaqqum_boiling", "islamic_hellfire_gates_zamharir", "islamic_yajuj_majuj_swarm", "islamic_pharaoh_army_drowning", "islamic_qarun_swallowed_earth", "islamic_sirat_bridge_light"}

QURAN_PASSAGES = [
    {"id": r[0], "category": r[1], "surah": r[2], "start": r[3], "max_end": r[4]} for r in [
        ("thunder_13_12", "thunder", 13, 12, 18), ("hellfire_67_6", "hellfire", 67, 6, 14), ("haqqah_69_13", "earthquake", 69, 13, 37),
        ("takwir_81_1", "cosmos", 81, 1, 19), ("infitar_82_1", "cosmos", 82, 1, 19), ("inshiqaq_84_1", "cosmos", 84, 1, 19),
        ("naba_78_17", "hellfire", 78, 17, 30), ("ghashiyah_88_1", "hellfire", 88, 1, 16), ("dukhan_44_43", "hellfire", 44, 43, 56),
        ("saffat_37_62", "hellfire", 37, 62, 74), ("ibrahim_14_42", "hellfire", 14, 42, 52), ("hajj_22_1", "earthquake", 22, 1, 7),
        ("hajj_22_19", "hellfire", 22, 19, 25), ("haqqah_69_4", "wind", 69, 4, 14), ("buruj_85_1", "hellfire", 85, 1, 16),
        ("muddathir_74_26", "hellfire", 74, 26, 38), ("waqiah_56_41", "hellfire", 56, 41, 59), ("maarij_70_8", "cosmos", 70, 8, 21),
        ("mursalat_77_8", "cosmos", 77, 8, 24), ("mursalat_77_29", "hellfire", 77, 29, 40), ("naml_27_87", "earthquake", 27, 87, 93),
        ("fatir_35_36", "hellfire", 35, 36, 41), ("fussilat_41_13", "thunder", 41, 13, 22), ("yasin_36_49", "earthquake", 36, 49, 58),
        ("hud_11_40", "stories", 11, 40, 46), ("qamar_54_11", "rain", 54, 11, 22), ("araf_7_133", "flood", 7, 133, 138),
        ("qasas_28_78", "stories", 28, 78, 84), ("shuara_26_61", "stories", 26, 61, 69), ("anbiya_21_68", "stories", 21, 68, 75),
        ("anbiya_21_83", "stories", 21, 83, 90), ("kahf_18_94", "stories", 18, 94, 102), ("rahman_55_46", "paradise", 55, 46, 61),
        ("insan_76_11", "paradise", 76, 11, 22), ("waqiah_56_10", "paradise", 56, 10, 26), ("hashr_59_21", "paradise", 59, 21, 24),
        ("zumar_39_53", "paradise", 39, 53, 59), ("fajr_89_27", "paradise", 89, 27, 30),
    ]
]

QURAN_CONCEPT_LEXICON: list[tuple[tuple[str, ...], str]] = [
    (("انشق القمر", "قمر", "اقتربت الساعه"), "Sahih Bukhari & Muslim: Moon split into two halves above Makkah so Mount Hira peak was visible right between the two halves."),
    (("حطمه", "موصده", "عمد ممدده"), "Al-Hutamah: iron vault gates locked behind glowing red-hot iron pillars over crushing inferno flames."),
    (("سعير", "لظي", "شواظ"), "As-Sa'ir / Laza: roaring dark-crimson and amber flames leaping upward past obsidian cliffs with castle-sized glowing embers."),
    (("سقر",), "Saqar: superheated volcanic chasm glowing with cracked molten basalt walls and scorching crimson heat."),
    (("هاويه", "قعر"), "Al-Hawiyah: bottomless vertical fiery pit plunging down between jagged rocks lit from below by surging magma."),
    (("جهنم", "جحيم", "نار", "يحموم", "زقوم", "مهل", "قطران", "حميم", "سلاسل", "اغلال"), "Quran/Sunnah Hellfire: fire burned black with intense fiery glow revealing hideous charred disbelievers in boiling black tar garments bound in 70-cubit red-hot iron chains, thorny Zaqqum tree with devil-head fruits, boiling Muhl oil, and Yahmum smoke."),
    (("فردوس", "جنه", "جنات", "عدن", "نعيم", "ماوي", "دار السلام"), "Sahih Sunnah Paradise: palaces of alternating gold and silver bricks, rivers flowing across emerald surface ground (not deep ditches) with pearl/ruby pebbles beneath shade trees — STRICTLY ZERO humans or angels."),
    (("كوثر", "تسنيم", "سلسبيل", "عيون", "انهار"), "Al-Kawthar/Tasnim: crystal-clear luminous rivers flowing gently over pure ground beneath sunlit shade — ZERO humans."),
    (("سدره", "ظل ممدود", "رفرف"), "Sidrat al-Muntaha: immense luminous sidr tree high above heavens shrouded in shimmering emerald-gold light — ZERO humans or winged beings."),
    (("عهن منفوش", "دكت", "نسفت", "سيرت", "زلزل"), "Al-'Ihn al-Manfush: towering granite mountains shattering into weightless drifting dust and carded-wool-like ash clouds."),
    (("ورده كالدهان", "انشقت", "كورت", "انكدرت", "انتثرت"), "Wardatan ka-Dihan / Takwir: sky tearing like crimson molten oil; sun dimming; stars darkening and scattering."),
    (("اعجاز نخل", "خاويه"), "A'jaz Nakhl Khawiyah: uprooted twisted hollow date-palm trunks strewn across storm-swept desert sand."),
    (("سفينه", "فلك", "موج كالجبال", "الواح ودسر"), "Noah's Ark: colossal ancient wooden ship visibly built of massive oak planks and iron nails (ZERO flags/banners) riding mountain-high storm waves."),
    (("سدين", "زبر الحديد", "قطرا", "ردم", "ياجوج ومأجوج"), "Dhul-Qarnayn & Yajuj/Majuj: monumental barrier of stacked dark iron blocks fused with poured molten copper sealing a pass between two steep mountains."),
    (("اثنتا عشره عينا", "تفجرت", "تنبجس", "عين", "عيون", "ينبوع", "مغتسل بارد"), "Desert spring miracle: crystal-clear natural spring water gushing directly out of barren desert rock/sand (ZERO humans)."),
    (("فانفلق", "طود", "يبسا", "البحر", "يم"), "Musa Sea Parting: completely DRY firm corridor (yabasan) between two vertical towering mountain-like ocean walls — or crashing over Pharaoh's armored army."),
    (("بردا وسلاما", "ابراهيم"), "Ibrahim Fire (Al-Anbiya 69, Ibn Kathir): fierce roaring fire pit suddenly cools down into safe cool white mist over harmless grey ashes (NO rose-garden myth, NO humans)."),
    (("كهف", "باسط ذراعيه", "الوصيد"), "Cave Sleepers (Al-Kahf 18): sunbeams slanting past rocky desert cave mouth; brown guard dog stretching forelegs flat at threshold (al-wasid); ZERO humans."),
    (("نخله", "سريا", "رطب"), "Maryam Palm (Maryam 23-25): solitary desert date palm dropping fresh ripe dates over a small crystal brook (sariy) flowing beneath its roots; ZERO humans."),
    (("حوت", "ظلمات", "ثعبان", "حيه", "سيل العرم", "خسف", "قارون"), "Prophetic miracles/punishments strictly literal to Ibn Kathir with ZERO prophets/believers depicted."),
]

_G_CLEAR = "unsharp=5:5:0.5:3:3:0.2,eq=contrast=1.08:brightness=0.01:gamma=1.10:saturation=1.16,vignette=PI/6.0"
_G_LIFT = "unsharp=5:5:0.4:3:3:0.2,eq=contrast=1.04:brightness=0.05:gamma=1.18:saturation=1.10"

AYAH_SCENE_PROFILES: dict[str, dict] = {
    "hellfire": {"triggers": "جهنم نار جحيم سعير سقر لظي حطمه زقوم حميم غساق سموم يحموم مهل قطران شواظ وقود شرر تصلي عذاب سلاسل اغلال مقامع شهيق تغيظ تلفح افئده موصده موقد خزنه نحاس تغلي كالحون هاويه".split(), "bank_tags": ["islamic_hellfire_black_darkness", "islamic_hellfire_chains_abyss", "islamic_hellfire_faces_tar", "islamic_hellfire_sparks_smoke", "islamic_hellfire_zaqqum_boiling", "islamic_hellfire_gates_zamharir", "islamic_hellfire_warning", "islamic_okhdood_trench"], "fallback_themes": ["volcano", "earthquake", "thunder"], "stock_queries": ["wildfire smoke", "fire embers dark", "lava eruption"], "required_tags": {"fire", "flame", "flames", "lava", "magma", "inferno", "wildfire", "burning", "ember", "embers", "eruption", "volcano", "smoke"}, "forbidden_tags": {"candle", "birthday", "wedding", "fireplace", "bbq", "kitchen", "stove", "match", "lighter", "abstract", "confetti", "firework", "sparkler", "neon", "lamp", "lantern", "campfire", "bonfire", "fuji", "snow", "winter", "ice", "tourist", "flower", "rose", "garden", "sunrise", "sunset"}, "allow_uncategorized_pixabay": True, "sfx_queries": ["wildfire field recording", "fire crackling natural", "forest fire roar"], "sfx_required": {"fire", "flame", "flames", "inferno", "wildfire", "blaze", "burning", "crackling"}, "sfx_forbidden": {"bird", "birds", "chirp", "water", "river", "stream", "rain", "ocean", "sea", "wave", "waterfall", "frog", "cricket", "campfire", "bonfire", "fireplace", "kitchen", "candle", "wind", "synth", "drone", "ai"}, "wiki_cats": ["Category:Sounds of burning"], "spectral_mode": "fire_low", "sfx_post_af": "lowpass=f=1800,bass=g=4:f=80", "grade": f"{_G_CLEAR},colorbalance=rs=0.05:gs=-0.02:bs=-0.04", "is_wrath": True, "default_sfx": "hellfire"},
    "volcano": {"triggers": "بركان حمم شواظ نحاس".split(), "bank_tags": ["islamic_volcano_eruption", "world_volcano_canyon"], "fallback_themes": ["hellfire", "earthquake"], "stock_queries": ["lava eruption", "molten lava", "volcano eruption"], "required_tags": {"lava", "volcano", "volcanic", "magma", "eruption"}, "forbidden_tags": {"fuji", "snow", "winter", "tourist", "flower"}, "allow_uncategorized_pixabay": True, "sfx_queries": ["volcano eruption real", "lava eruption field recording"], "sfx_required": {"volcano", "volcanic", "lava", "magma", "eruption"}, "sfx_forbidden": {"bird", "birds", "water", "ocean", "rain", "wind", "synth", "drone", "ai"}, "wiki_cats": [], "spectral_mode": "deep_rumble", "sfx_post_af": "lowpass=f=700,bass=g=6:f=65", "grade": _G_CLEAR, "is_wrath": True, "default_sfx": "volcano"},
    "thunder": {"triggers": "رعد برق صاعق صواعق صيح".split(), "bank_tags": ["islamic_thunderstorm_saiqah", "world_rainy_mist"], "fallback_themes": ["rain", "wind"], "stock_queries": ["lightning storm", "thunderstorm clouds", "lightning night"], "required_tags": {"lightning", "thunder", "thunderstorm", "bolt", "storm", "clouds"}, "forbidden_tags": {"city", "skyline", "building", "traffic", "highway", "airplane", "neon", "abstract", "particle"}, "allow_uncategorized_pixabay": False, "sfx_queries": ["thunderclap field recording", "thunderstorm natural", "real thunder"], "sfx_required": {"thunder", "thunderclap", "thunderstorm", "lightning"}, "sfx_forbidden": {"bird", "birds", "chirp", "tweet", "gentle", "nature", "forest", "chime", "city", "traffic", "cricket", "frog", "synth", "ai"}, "wiki_cats": ["Category:Audio files of thunder"], "spectral_mode": "deep_rumble", "sfx_post_af": "lowpass=f=1400,bass=g=4:f=80", "grade": f"{_G_CLEAR},colorbalance=rs=-0.03:gs=0.00:bs=0.05", "is_wrath": True, "default_sfx": "thunder"},
    "rain": {"triggers": "مطر منهمر ودق غمام سيل امطرنا غيث".split(), "bank_tags": ["world_rainy_mist", "islamic_thunderstorm_saiqah"], "fallback_themes": ["thunder", "flood"], "stock_queries": ["heavy rain", "rainstorm forest", "dark rain clouds", "pouring rain"], "required_tags": {"rain", "rainstorm", "rainy", "downpour", "raindrops", "storm", "clouds"}, "forbidden_tags": {"umbrella", "window", "car", "traffic", "city", "street", "coffee", "indoor", "glass"}, "allow_uncategorized_pixabay": False, "sfx_queries": ["heavy rain field recording", "rainstorm outdoor", "pouring rain real"], "sfx_required": {"rain", "rainfall", "rainstorm", "downpour", "pouring"}, "sfx_forbidden": {"bird", "birds", "chirp", "forest", "morning", "umbrella", "car", "traffic", "indoor", "window", "gentle", "synth", "ai"}, "wiki_cats": ["Category:Sounds of rain"], "spectral_mode": "broad_clean", "sfx_post_af": "lowpass=f=3800", "grade": _G_CLEAR, "is_wrath": True, "default_sfx": "rain"},
    "wind": {"triggers": "ريح صرصر عاتيه عاصف حاصب حجاره سجيل عقيم رماد اعصار هبوب ثلج جراد نخل اعجاز خاويه".split(), "bank_tags": ["islamic_super_tornado_hurricane", "islamic_sandstorm_sarsar", "islamic_blizzard_hailstorm", "islamic_hud_wind", "islamic_yajuj_majuj_swarm"], "fallback_themes": ["thunder", "earthquake"], "stock_queries": ["tornado storm", "sandstorm desert", "palm trees wind"], "required_tags": {"tornado", "hurricane", "cyclone", "sandstorm", "dust", "blizzard", "wind", "storm", "twister", "palm", "desert"}, "forbidden_tags": {"turbine", "windmill", "kite", "beach", "umbrella", "city", "traffic", "house", "roof"}, "allow_uncategorized_pixabay": True, "sfx_queries": ["howling wind field recording", "desert wind natural", "strong wind storm"], "sfx_required": {"wind", "gale", "howl", "howling", "hurricane", "tornado", "blizzard", "sandstorm"}, "sfx_forbidden": {"bird", "birds", "chirp", "water", "rain", "chime", "forest", "pine", "leaves", "synth", "drone", "ai"}, "wiki_cats": ["Category:Recordings of wind"], "spectral_mode": "deep_rumble", "sfx_post_af": "lowpass=f=1200", "grade": _G_CLEAR, "is_wrath": True, "default_sfx": "wind"},
    "earthquake": {"triggers": "زلزل زلزال دكت دكا رجه رجف بست نسفت سيرت عهن جبال خسف تشقق تصعد مدت قبور بعثرت اثقال قارعه طامه صاخه حاقه تنهار دمار".split(), "bank_tags": ["islamic_earthquake_earth_split", "islamic_mountains_crumbling", "islamic_qarun_swallowed_earth", "islamic_kingdom_ruins_collapse", "islamic_lut_upside_stones"], "fallback_themes": ["volcano", "thunder"], "stock_queries": ["avalanche mountain", "rockslide cliff", "cracked canyon", "desert rocks dust"], "required_tags": {"avalanche", "rockslide", "landslide", "earthquake", "cracked", "rocks", "mountain", "canyon", "collapse"}, "forbidden_tags": {"ski", "snowboard", "climber", "hiker", "road", "car", "excavator", "construction", "fuji", "tourist", "wave", "waves", "ocean", "sea", "beach", "surf", "coast", "sailboat"}, "allow_uncategorized_pixabay": True, "sfx_queries": ["rockslide field recording", "avalanche rocks real", "landslide rocks"], "sfx_required": {"earthquake", "avalanche", "rockslide", "landslide", "rocks", "rumble"}, "sfx_forbidden": {"bird", "birds", "chirp", "water", "rain", "ocean", "river", "stream", "waterfall", "forest", "nature", "splash", "steam", "synth", "drone", "ai", "boom"}, "wiki_cats": [], "spectral_mode": "deep_rumble", "sfx_post_af": "lowpass=f=550,bass=g=6:f=60", "grade": _G_CLEAR, "is_wrath": True, "default_sfx": "earthquake"},
    "flood": {"triggers": "بحار بحر سجرت فجرت طوفان موج غرق اغرقنا سفينه جري تبتلع يغيض اليم عرم فرعون".split(), "bank_tags": ["islamic_ark_flood", "islamic_tsunami_boiling_seas", "islamic_pharaoh_army_drowning", "islamic_sea_parting", "islamic_saba_gardens_dam", "world_ocean_night"], "fallback_themes": ["rain", "thunder"], "stock_queries": ["stormy ocean waves", "dark ocean waves", "raging river flood", "tsunami wave"], "required_tags": {"tsunami", "wave", "waves", "ocean", "sea", "flood", "storm", "water"}, "forbidden_tags": {"surfer", "surfing", "boat", "yacht", "cruise", "ship", "beach", "resort", "bikini", "swim", "pool", "calm", "sunny"}, "allow_uncategorized_pixabay": False, "sfx_queries": ["ocean waves field recording", "storm sea waves real"], "sfx_required": {"ocean", "wave", "waves", "sea", "surf", "tsunami", "flood"}, "sfx_forbidden": {"bird", "birds", "gull", "seagull", "chirp", "fire", "rain", "fountain", "stream", "brook", "sink", "toilet", "synth", "ai"}, "wiki_cats": [], "spectral_mode": "ocean_surf", "sfx_post_af": "lowpass=f=2400,bass=g=4:f=90", "grade": f"{_G_CLEAR},colorbalance=rs=-0.03:gs=0.00:bs=0.05", "is_wrath": True, "default_sfx": "flood"},
    "water_spring": {"triggers": "عين عيون ينبوع تفجرت انبجست مغتسل سري نبع زمزم نهر كوثر تسنيم سلسبيل".split(), "bank_tags": ["islamic_musa_twelve_springs", "islamic_ayyub_healing_spring", "islamic_desert_spring", "world_desert_oasis", "world_calm_river"], "fallback_themes": ["paradise", "rain"], "stock_queries": ["desert spring water", "flowing stream rocks", "mountain creek"], "required_tags": {"spring", "stream", "creek", "river", "water", "oasis"}, "forbidden_tags": {"city", "pool", "fountain", "sink", "bathtub", "beach", "bikini", "tourist"}, "allow_uncategorized_pixabay": False, "sfx_queries": ["brook stream field recording", "gentle river flowing water", "forest creek real"], "sfx_required": {"stream", "brook", "creek", "river", "spring", "water"}, "sfx_forbidden": {"bird", "birds", "chirp", "frog", "cricket", "fire", "volcano", "city", "traffic", "crowd", "ocean", "sea", "toilet", "sink", "tap", "synth", "ai"}, "wiki_cats": ["Category:Sounds of rivers and streams"], "spectral_mode": "broad_clean", "sfx_post_af": "lowpass=f=3200", "grade": "unsharp=5:5:0.5:3:3:0.2,eq=contrast=1.06:brightness=0.02:saturation=1.15", "is_wrath": False, "default_sfx": "water_spring"},
    "waterfall": {"triggers": "شلال تدفق".split(), "bank_tags": ["world_crystal_waterfall"], "fallback_themes": ["water_spring", "paradise"], "stock_queries": ["waterfall forest", "crystal waterfall"], "required_tags": {"waterfall", "cascade"}, "forbidden_tags": {"city", "park", "tourist", "road"}, "allow_uncategorized_pixabay": False, "sfx_queries": ["waterfall field recording", "real waterfall nature"], "sfx_required": {"waterfall", "cascade"}, "sfx_forbidden": {"bird", "birds", "chirp", "frog", "cricket", "fire", "city", "traffic", "synth", "ai"}, "wiki_cats": ["Category:Audio files of waterfalls"], "spectral_mode": "broad_clean", "sfx_post_af": "lowpass=f=3400", "grade": "unsharp=5:5:0.5:3:3:0.2,eq=contrast=1.06:brightness=0.02:saturation=1.15", "is_wrath": False, "default_sfx": "waterfall"},
    "birds": {"triggers": "طير ابابيل هدهد سلوى طيور".split(), "bank_tags": ["islamic_ababil_elephant", "story_hoopoe_flight", "islamic_ibrahim_birds_four_hills"], "fallback_themes": ["wind", "paradise"], "stock_queries": ["flock birds flying sky", "wild birds desert"], "required_tags": {"bird", "birds", "flock", "flying"}, "forbidden_tags": {"cage", "pet", "city", "building"}, "allow_uncategorized_pixabay": False, "sfx_queries": ["birds flock field recording", "wild songbirds outdoor"], "sfx_required": {"bird", "birds", "songbird", "songbirds", "flock"}, "sfx_forbidden": {"fire", "hell", "volcano", "earthquake", "thunder", "city", "traffic", "car", "crowd", "synth", "ai"}, "wiki_cats": [], "spectral_mode": "broad_clean", "sfx_post_af": "anull", "grade": _G_CLEAR, "is_wrath": False, "default_sfx": "birds"},
    "cosmos": {"triggers": "سماء سماوات شمس قمر نجوم كواكب كورت انكدرت انفطرت انتثرت انشقت كشطت طمست فرجت بروج صور نفخ افلاك ليل فلق ظلم فزع".split(), "bank_tags": ["islamic_moon_splitting", "islamic_cosmic_explosion", "islamic_stars_planets_collision", "islamic_solar_flare_collapse", "islamic_quran_night_qadr", "world_starry_aurora"], "fallback_themes": ["thunder", "earthquake"], "stock_queries": ["milky way night", "deep space stars", "night mountains moon", "aurora night sky"], "required_tags": {"space", "galaxy", "nebula", "supernova", "asteroid", "meteor", "sun", "planet", "cosmos", "stars", "aurora", "milky", "night", "sky", "moon"}, "forbidden_tags": {"astronaut", "rocket", "satellite", "iss", "spaceship", "ufo", "sci-fi", "hud", "interface", "diagram", "sdo", "nasa", "wavelength", "solar panel", "panel", "photovoltaic", "turbine", "windmill", "building", "city"}, "allow_uncategorized_pixabay": True, "sfx_queries": [], "sfx_required": set(), "sfx_forbidden": set(), "wiki_cats": [], "spectral_mode": "broad_clean", "sfx_post_af": "anull", "grade": _G_CLEAR, "is_wrath": True, "default_sfx": "none"},
    "stories": {"triggers": "نوح موسي فرعون ابراهيم ايوب يونس قارون ياجوج ماجوج سفينه الحوت السد صالح ثمود يوسف كهف مريم".split(), "bank_tags": ["islamic_ark_flood", "islamic_sea_parting", "islamic_pharaoh_army_drowning", "islamic_fire_to_roses", "islamic_ayyub_healing_spring", "islamic_yunus_whale_depths", "islamic_yajuj_majuj_swarm", "islamic_qarun_swallowed_earth", "islamic_dhul_qarnayn_iron_wall"], "fallback_themes": ["water_spring", "earthquake", "flood"], "stock_queries": ["desert mountains mist", "ancient canyon rocks", "stormy ocean waves"], "required_tags": {"desert", "ocean", "waves", "mountain", "valley", "storm", "river", "nature", "sky", "canyon", "rock", "sand"}, "forbidden_tags": {"city", "traffic", "car", "tourist", "resort", "bikini", "snake", "reptile", "insect", "garden", "flower"}, "allow_uncategorized_pixabay": False, "sfx_queries": [], "sfx_required": set(), "sfx_forbidden": set(), "wiki_cats": [], "spectral_mode": "broad_clean", "sfx_post_af": "anull", "grade": _G_CLEAR, "is_wrath": False, "default_sfx": "none"},
    "paradise": {"triggers": "جنه جنات انهار نعيم رضي فوز متقين ابرار مغفره رحمه فردوس سندس استبرق فواكه سلام مطمئنه خشع عدن سدره".split(), "bank_tags": ["islamic_paradise_gates", "islamic_angels_light", "world_enchanted_forest", "world_calm_river", "islamic_adam_clay_garden"], "fallback_themes": ["water_spring", "cosmos"], "stock_queries": ["sunbeams forest", "emerald river", "misty green forest"], "required_tags": {"waterfall", "forest", "river", "stream", "sunbeams", "trees", "nature", "green"}, "forbidden_tags": {"city", "park", "bench", "bridge", "tourist", "road"}, "allow_uncategorized_pixabay": False, "sfx_queries": ["brook stream field recording", "gentle river flowing water"], "sfx_required": {"stream", "brook", "creek", "river", "spring", "water"}, "sfx_forbidden": {"city", "traffic", "crowd", "car", "speech", "voice", "bird", "chirp", "synth", "ai"}, "wiki_cats": ["Category:Sounds of rivers and streams"], "spectral_mode": "broad_clean", "sfx_post_af": "lowpass=f=3200", "grade": "unsharp=5:5:0.5:3:3:0.2,eq=contrast=1.06:brightness=0.02:saturation=1.18", "is_wrath": False, "default_sfx": "water_spring"},
}

BAD_STOCK_WORDS = set("text title intro outro logo subscribe watermark news graphic chart infographic banner template promo typography letter word alphabet font subtitle caption sign billboard screen laptop phone animation cartoon 3d render briefing interview press military army soldier exercise idf war weapon satellite radar map forecast reporter street car city traffic dance wedding fashion office game hand bonfire campfire fireplace hearth candle candles wax wick match matches matchstick lighter sparkler firework fireworks cigarette cigar incense torch bbq grill kitchen stove macro closeup close-up birthday romantic cozy toy miniature model countdown timer number numbers digits clock sdo nasa panel photovoltaic book books notebook notepad diary journal paper pages library desk study pen pencil writing handwriting newspaper magazine".split())
BAD_AUDIO_GLOBAL = set("music song singing melody guitar piano synth synthesized synthetic artificial ai generated pad drone chord loop vocal speech talking voice choir violin flute orchestra instrumental spoken pronunciation wiktionary narrator narration announcer woman female male girl boy man child baby laugh scream crowd people en-us- en-uk- en-gb- de- fr- es- ll-q tts reading alarm siren kitchen sink toilet bathtub glass tram relax sleep meditation cozy asmr morning ambient soundscape cinematic score soundtrack ost bgm theme epic horror spooky meditative healing hz binaural tone chime bell bells gong harp cello string strings brass organ percussion rhythm bpm track album band concert symphony sonata prelude nocturne jazz rock pop electronic techno lofi chill jingle musical melodic harmonic trailer impact boom sub fx sfx foley simulated digital oscillator".split())
KNOWN_2CHAR_BADGES = {"4K", "8K", "2K", "HD", "SD", "TV", "CH", "FX", "AI", "3D", "2D", "VS", "NO", "ID"}
STROKE_NOISE_CHARS = set("Il1|i!.,-_'\";:ا١")
SURAH_FB = {7: "الأعراف", 11: "هود", 13: "الرعد", 14: "إبراهيم", 18: "الكهف", 21: "الأنبياء", 22: "الحج", 26: "الشعراء", 27: "النمل", 28: "القصص", 35: "فاطر", 36: "يس", 37: "الصافات", 39: "الزمر", 41: "فصلت", 44: "الدخان", 54: "القمر", 55: "الرحمن", 56: "الواقعة", 59: "الحشر", 67: "الملك", 69: "الحاقة", 70: "المعارج", 74: "المدثر", 76: "الإنسان", 77: "المرسلات", 78: "النبأ", 81: "التكوير", 82: "الانفطار", 84: "الانشقاق", 85: "البروج", 88: "الغاشية", 89: "الفجر"}


class _GeminiPoolClient:
    def __init__(self):
        raw = "\n".join([os.getenv("GEMINI_API_KEYS", ""), os.getenv("GEMINI_API_KEY", ""), os.getenv("GOOGLE_API_KEY", "")])
        self.keys = list(dict.fromkeys(k.strip() for k in re.split(r"[\s,;]+", raw) if len(k.strip()) > 20))
        self.idx, self.cooldowns, self.dead, self.dead_models = 0, {}, set(), set()
        self.models = ["gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.5-flash-lite", "gemini-2.5-flash-lite"]

    def available(self) -> bool:
        return len(self.keys) > len(self.dead)

    def _next_key(self) -> str | None:
        now = time.time()
        for _ in range(len(self.keys)):
            k = self.keys[self.idx]; self.idx = (self.idx + 1) % len(self.keys)
            if k not in self.dead and now >= self.cooldowns.get(k, 0.0):
                return k
        return None

    def call_json(self, parts: list[dict]) -> dict | list | None:
        if not self.available():
            return None
        for _ in range(max(len(self.keys), 2)):
            if not (key := self._next_key()):
                break
            for model in self.models:
                if model in self.dead_models:
                    continue
                try:
                    r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent", headers={"Content-Type": "application/json", "x-goog-api-key": key}, json={"contents": [{"role": "user", "parts": parts}], "generationConfig": {"responseMimeType": "application/json"}}, timeout=28)
                    if r.status_code in (401, 403):
                        self.dead.add(key); break
                    if r.status_code == 404:
                        self.dead_models.add(model); continue
                    if r.status_code == 429:
                        self.cooldowns[key] = time.time() + 30.0; break
                    if r.status_code != 200:
                        continue
                    txt = (((r.json().get("candidates") or [{}])[0].get("content") or {}).get("parts") or [{}])[0].get("text", "").strip()
                    if txt:
                        return json.loads(re.sub(r"^```json\s*|\s*```$", "", txt, flags=re.S).strip())
                except Exception:
                    continue
        return None


def _run(cmd: list[str], timeout: int = 60):
    return subprocess.run(cmd, check=True, capture_output=True, text=True, timeout=timeout)


def _dl_file(url: str, dest: Path, timeout: int = 30, min_bytes: int = 2500) -> bool:
    try:
        r = requests.get(url, headers=UA_HEADER, timeout=timeout, stream=True)
        if r.status_code != 200:
            return False
        with open(dest, "wb") as f:
            for ch in r.iter_content(65536):
                f.write(ch)
        return dest.exists() and dest.stat().st_size >= min_bytes
    except Exception:
        return False


def _norm_ar(text: str) -> str:
    t = re.sub(r"[\u064B-\u065F\u0670\u06D6-\u06ED]", "", text or "")
    return t.replace("ٱ", "ا").replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ة", "ه").replace("ى", "ي").replace("ؤ", "و").replace("ئ", "ي").lower().strip()


def _ar_digits(n: int) -> str:
    return str(n).translate(str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩"))


def _file_md5(path: Path) -> str:
    h = hashlib.md5()
    with open(path, "rb") as f:
        for c in iter(lambda: f.read(65536), b""):
            h.update(c)
    return h.hexdigest()


def _load_daily_state() -> dict:
    if DAILY_STATE_FILE.exists():
        try:
            d = json.loads(DAILY_STATE_FILE.read_text(encoding="utf-8"))
            if isinstance(d, dict):
                return {"reciter_idx": d.get("reciter_idx", 0), "used_passages": d.get("used_passages", []), "used_passages_hawqala": d.get("used_passages_hawqala", []), "used_fids": d.get("used_fids", []), "used_hashes": d.get("used_hashes", []), "history": d.get("history", [])}
        except Exception:
            pass
    return {"reciter_idx": 0, "used_passages": [], "used_passages_hawqala": [], "used_fids": [], "used_hashes": [], "history": []}


def _save_daily_state(state: dict):
    DAILY_STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    state["used_fids"] = list(dict.fromkeys(state.get("used_fids", [])))[-240:]
    state["used_hashes"] = list(dict.fromkeys(state.get("used_hashes", [])))[-300:]
    DAILY_STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def _get_dur(path: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path)], capture_output=True, text=True, timeout=12)
    return max(0.3, float((r.stdout or "").strip() or 5.0))


def _measure_band_db(path: Path, af: str) -> float:
    try:
        r = subprocess.run(["ffmpeg", "-v", "info", "-i", str(path), "-t", "8", "-af", f"{af},volumedetect", "-f", "null", "-"], capture_output=True, text=True, timeout=18)
        m = re.search(r"mean_volume:\s*([-\d.]+)\s*dB", r.stderr or "")
        return float(m.group(1)) if m else -99.0
    except Exception:
        return -99.0


def _passes_spectral_audit(path: Path, prof: dict) -> bool:
    if _measure_band_db(path, "anull") <= -52.0:
        return False
    m = prof.get("spectral_mode", "broad_clean")
    if m == "deep_rumble" and (_measure_band_db(path, "highpass=f=2200") - _measure_band_db(path, "lowpass=f=480")) > -11.0:
        return False
    if m == "fire_low" and (_measure_band_db(path, "highpass=f=2600") - _measure_band_db(path, "lowpass=f=550")) > -9.0:
        return False
    if m == "ocean_surf" and (_measure_band_db(path, "highpass=f=4200") - _measure_band_db(path, "lowpass=f=600")) > -4.0:
        return False
    return True


def _clean_html_text(txt: str) -> str:
    t = re.sub(r"<[^>]+>", " ", html.unescape(txt or ""))
    return re.sub(r"\s+", " ", t).strip()


def _fetch_tafsir_book_surah(slug: str, surah: int) -> dict[int, str]:
    key = (slug, surah)
    if key in _TAFSIR_SURAH_CACHE:
        return _TAFSIR_SURAH_CACHE[key]
    out: dict[int, str] = {}
    for base in ("https://cdn.jsdelivr.net/gh/spa5k/tafsir_api@main/tafsir", "https://raw.githubusercontent.com/spa5k/tafsir_api/main/tafsir"):
        try:
            r = requests.get(f"{base}/{slug}/{surah}.json", headers=UA_HEADER, timeout=15)
            if r.status_code == 200:
                ayahs = r.json().get("ayahs") or []
                for item in ayahs:
                    if isinstance(item, dict) and item.get("ayah") and item.get("text"):
                        out[int(item["ayah"])] = _clean_html_text(str(item["text"]))
                if out:
                    break
        except Exception:
            continue
    _TAFSIR_SURAH_CACHE[key] = out
    return out


def _fetch_salafi_tafsir(surah: int, ayah: int) -> str:
    """يجلب التفسير الفعلي الصحيح للآية من (ابن كثير + السعدي + البغوي/الميسر)."""
    parts = []
    ik = _fetch_tafsir_book_surah("ar-tafsir-ibn-kathir", surah).get(ayah, "")
    sd = _fetch_tafsir_book_surah("ar-tafseer-al-saddi", surah).get(ayah, "")
    bg = _fetch_tafsir_book_surah("ar-tafsir-al-baghawi", surah).get(ayah, "")
    if sd:
        parts.append(f"[تفسير السعدي]: {sd[:520]}")
    if ik:
        parts.append(f"[تفسير ابن كثير]: {ik[:620]}")
    if not parts and bg:
        parts.append(f"[تفسير البغوي]: {bg[:550]}")
    if not parts:
        try:
            r = requests.get(f"https://api.alquran.cloud/v1/ayah/{surah}:{ayah}/ar.muyassar", timeout=10)
            if r.status_code == 200 and (t := (r.json().get("data") or {}).get("text")):
                parts.append(f"[التفسير الميسر]: {_clean_html_text(t)[:420]}")
        except Exception:
            pass
    return " | ".join(parts)


def _is_theme_matched_metadata(blob: str, theme: str, extra_forb: set[str] | None = None, strict_req: bool = True) -> bool:
    low = (blob or "").lower()
    if _repo_is_safe_tag and blob:
        try:
            if not _repo_is_safe_tag(blob):
                return False
        except Exception:
            pass
    prof = AYAH_SCENE_PROFILES.get(theme) or AYAH_SCENE_PROFILES["stories"]
    for w in BAD_STOCK_WORDS | prof.get("forbidden_tags", set()) | (extra_forb or set()):
        if re.search(rf"\b{re.escape(w)}\b", low):
            return False
    req = prof.get("required_tags", set())
    if strict_req and req and not (set(re.findall(r"[a-z]+", low)) & req) and not any(rt in low for rt in req):
        return False
    return True


def _extract_4_frames_fast(video_path: Path, ss: float, grab_dur: float, out_dir: Path) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True); frames = []
    for i, frac in enumerate((0.12, 0.36, 0.62, 0.86)):
        fp = out_dir / f"f_{i:02d}.jpg"
        try:
            _run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{max(0.0, ss + grab_dur * frac):.2f}", "-i", str(video_path), "-frames:v", "1", "-vf", "scale=480:854:force_original_aspect_ratio=increase,crop=480:854", "-q:v", "3", str(fp)], 10)
            if fp.exists() and fp.stat().st_size > 1200:
                frames.append(fp)
        except Exception:
            continue
    return frames


def _frames_have_human_or_face(frames: list[Path]) -> bool:
    try:
        import cv2
        fc = cv2.CascadeClassifier(str(Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml"))
        pc = cv2.CascadeClassifier(str(Path(cv2.data.haarcascades) / "haarcascade_profileface.xml"))
        hog = cv2.HOGDescriptor(); hog.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())
        for p in frames:
            if (img := cv2.imread(str(p))) is None:
                continue
            g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            if len(fc.detectMultiScale(g, 1.15, 5, minSize=(36, 36))) > 0 or len(pc.detectMultiScale(g, 1.15, 5, minSize=(36, 36))) > 0:
                return True
            b, w = hog.detectMultiScale(img, winStride=(8, 8), padding=(8, 8), scale=1.05)
            if len(b) > 0 and any(float(x) > 0.72 for x in w):
                return True
    except Exception:
        pass
    return False


def _frames_have_burned_text(frames: list[Path]) -> bool:
    if not shutil.which("tesseract") or not frames:
        return False
    try:
        langs = subprocess.run(["tesseract", "--list-langs"], capture_output=True, text=True, timeout=8).stdout or ""
        ocr_lang, cross = ("eng+ara" if "ara" in langs else "eng"), {}
        for f_idx, img_p in enumerate(frames[:3]):
            res = subprocess.run(["tesseract", str(img_p), "stdout", "-l", ocr_lang, "--psm", "11", "tsv"], capture_output=True, text=True, timeout=12)
            aligned = []
            for line in (res.stdout or "").splitlines()[1:]:
                cols = line.split("\t")
                if len(cols) < 12:
                    continue
                try:
                    conf, y_px, w_px, h_px = float(cols[10]), int(cols[7]), int(cols[8]), int(cols[9])
                except Exception:
                    continue
                raw = cols[11].strip(); c = re.sub(r"[^A-Za-z0-9\u0600-\u06FF]", "", raw)
                if len(c) < 2 or h_px < 12 or w_px < 8 or all(ch in STROKE_NOISE_CHARS for ch in c):
                    continue
                if conf >= 86.0 and w_px >= 20 and (re.fullmatch(r"[A-Za-z\u0600-\u06FF]{3,}", c) or re.fullmatch(r"[0-9\u0660-\u0669]{3,}", c) or c.upper() in KNOWN_2CHAR_BADGES):
                    print(f"   🚫 رُفضت شريحة (OCR: {raw}).", flush=True); return True
                if conf >= 76.0 and w_px >= 16 and re.search(r"[A-Za-z\u0600-\u06FF]{2,}", c):
                    aligned.append({"raw": raw, "yc": y_px + h_px / 2.0, "h": h_px})
                if len(c) >= 3 and re.fullmatch(r"[a-z\u0600-\u06ff]{3,}", c.lower()) and conf >= 74.0:
                    cross.setdefault(c.lower(), set()).add(f_idx)
                    if len(cross[c.lower()]) >= 2:
                        print(f"   🚫 رُفضت شريحة (OCR متكرر: {raw}).", flush=True); return True
            for i, t1 in enumerate(aligned):
                if sum(1 for j, t2 in enumerate(aligned) if i != j and abs(t1["yc"] - t2["yc"]) <= max(t1["h"], t2["h"]) * 0.7) >= 1:
                    print(f"   🚫 رُفضت شريحة (OCR سطر: {t1['raw']}).", flush=True); return True
    except Exception:
        pass
    return False


def _frames_pass_motion_and_visibility(frames: list[Path], is_wrath: bool) -> bool:
    if len(frames) < 2:
        return False
    try:
        import numpy as np
        from PIL import Image
        arrs = [np.asarray(Image.open(p).convert("L").resize((96, 160)), dtype=np.float32) for p in frames]
        if (sum(float(np.mean(np.abs(arrs[i + 1] - arrs[i]))) for i in range(len(arrs) - 1)) / (len(arrs) - 1)) < 0.9:
            return False
        avg_b, avg_std = sum(float(np.mean(a)) for a in arrs) / len(arrs), sum(float(np.std(a)) for a in arrs) / len(arrs)
        if avg_b < 16.0 or avg_std < 9.0 or (is_wrath and avg_b > 190.0):
            return False
    except Exception:
        pass
    return True


def _gemini_vision_inspect_frames(frames: list[Path], literal_desc: str, allow_torment: bool, gemini: _GeminiPoolClient | None) -> bool:
    if not gemini or not gemini.available() or not frames:
        return True
    try:
        from PIL import Image
        if len(frames) == 1:
            with Image.open(frames[0]) as im:
                rgb = im.convert("RGB"); rgb.thumbnail((720, 1280), Image.Resampling.BILINEAR)
                buf = io.BytesIO(); rgb.save(buf, "JPEG", quality=84)
        else:
            grid = Image.new("RGB", (540, 960), (0, 0, 0))
            for i, p in enumerate(frames[:4]):
                with Image.open(p) as im:
                    grid.paste(im.convert("RGB").resize((270, 480), Image.Resampling.BILINEAR), ((i % 2) * 270, (i // 2) * 480))
            buf = io.BytesIO(); grid.save(buf, "JPEG", quality=80)

        h_rule = "Torment/wicked disbelievers ONLY: hideous agonized disbelievers/wicked armies allowed; REJECT any prophet, angel, winged being, or calm modern people." if allow_torment else "has_humans_or_faces MUST be true if ANY human, face, silhouette, hand, angel, winged figure, or statue appears."
        res = gemini.call_json([
            {"text": f"Strict Salafi Sharia & Literal Visual QA for Quran Ayah scene.\nRequired literal scene meaning: {literal_desc[:420]}\nSTRICT CHECKS:\n1. has_books_or_writing: true if ANY book, notebook, diary, paper, scroll, text, numbers, watermark, or logo appears.\n2. has_humans_or_faces: {h_rule}\n3. is_unfitting_or_dark: true if pitch-black solid darkness, deformed objects, solar panels, turbines, modern cities, cars, candles, or unrelated fairytale elements.\n4. matches_scene: true ONLY if the visual literally and logically depicts the exact required Quranic meaning (e.g., if spring from rock -> real water from rock; if split moon -> split moon over mountain).\nJSON: {{\"has_books_or_writing\": false, \"has_humans_or_faces\": false, \"is_unfitting_or_dark\": false, \"matches_scene\": true, \"reason\": \"short\"}}"},
            {"inlineData": {"mimeType": "image/jpeg", "data": base64.b64encode(buf.getvalue()).decode("ascii")}},
        ])
        if isinstance(res, dict) and (res.get("has_books_or_writing") or res.get("is_unfitting_or_dark") or res.get("has_humans_or_faces") or (res.get("matches_scene") is False)):
            print(f"   👁️🚫 رُفضت بصرياً: {res.get('reason', res)}", flush=True); return False
    except Exception:
        pass
    return True


def _batch_prescreen_thumbnails(candidates: list[dict], tafsir_brief: str, gemini: _GeminiPoolClient | None) -> list[dict]:
    if not candidates or not gemini or not gemini.available():
        return candidates
    batch = [c for c in candidates if c.get("thumb")][:9]
    if len(batch) < 2:
        return candidates
    def _dl_t(it: dict):
        try:
            r = requests.get(it["thumb"], headers=UA_HEADER, timeout=7)
            return (it, r.content) if (r.status_code == 200 and len(r.content) > 1500) else (it, None)
        except Exception:
            return it, None
    with ThreadPoolExecutor(max_workers=6) as ex:
        valid = [(it, raw) for it, raw in ex.map(_dl_t, batch) if raw]
    if len(valid) < 2:
        return candidates
    try:
        from PIL import Image, ImageDraw, ImageFont
        cols = 3 if len(valid) >= 3 else 2
        sheet = Image.new("RGB", (cols * 240, math.ceil(len(valid) / cols) * 240), (15, 15, 15)); draw = ImageDraw.Draw(sheet)
        try:
            font = ImageFont.load_default(size=26)
        except Exception:
            font = ImageFont.load_default()
        for idx, (_, raw_b) in enumerate(valid):
            with Image.open(io.BytesIO(raw_b)) as im:
                rgb = im.convert("RGB"); rgb.thumbnail((240, 240), Image.Resampling.BILINEAR)
                x0, y0 = (idx % cols) * 240, (idx // cols) * 240
                sheet.paste(rgb, (x0 + (240 - rgb.width) // 2, y0 + (240 - rgb.height) // 2))
                draw.rectangle([x0 + 5, y0 + 5, x0 + 38, y0 + 36], fill=(0, 0, 0)); draw.text((x0 + 13, y0 + 7), str(idx + 1), fill=(255, 220, 90), font=font)
        buf = io.BytesIO(); sheet.save(buf, "JPEG", quality=76)
        res = gemini.call_json([
            {"text": f"Pre-screen {len(valid)} numbered thumbnails for Quran Reel ({tafsir_brief}). Keep ONLY clearly-visible numbers with NO books/notebooks/text/watermarks, NO people/hands/angels/solar panels/cities/candles/beaches, accurately matching the required scene. JSON: {{\"approved\": [1, 3]}}"},
            {"inlineData": {"mimeType": "image/jpeg", "data": base64.b64encode(buf.getvalue()).decode("ascii")}},
        ])
        if isinstance(res, dict) and isinstance(res.get("approved"), list):
            kept = [valid[int(x) - 1][0] for x in res["approved"] if str(x).isdigit() and 1 <= int(x) <= len(valid)]
            print(f"   ⚡ [فرز الصور] قُبل {len(kept)} من {len(valid)} قبل التحميل.", flush=True)
            return kept + [c for c in candidates if not c.get("thumb")]
    except Exception:
        pass
    return candidates


def _gemini_audio_is_pure_sfx(audio_path: Path, sfx_profile: str, visual_brief: str, gemini: _GeminiPoolClient | None) -> bool:
    if not gemini or not gemini.available():
        return False
    tmp_mp3 = audio_path.with_suffix(".gchk.mp3")
    try:
        _run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(audio_path), "-t", "8", "-ac", "1", "-ar", "22050", "-c:a", "libmp3lame", "-b:a", "64k", str(tmp_mp3)], 20)
        if not tmp_mp3.exists() or tmp_mp3.stat().st_size < 3000:
            return False
        res = gemini.call_json([
            {"text": f"Listen carefully to this audio clip intended ONLY as real nature SFX '{sfx_profile}' for visual scene: {visual_brief[:140]}.\nSTRICT:\n- has_music: true if ANY music, instrument, melody, singing, chime, bell, drum.\n- has_speech: true if ANY human voice, speech, talking.\n- is_artificial_or_ai: true if synthesized, AI-generated, trailer boom, sci-fi synth pad, drone, or artificial studio sound instead of a real outdoor field recording.\n- has_birds: true if ANY birds.\n- has_water: true if ANY rain, ocean, river, waterfall, water.\n- has_fire: true if ANY fire/crackling.\n- matches_scene: true ONLY if authentic natural field recording strictly matching '{sfx_profile}' (water_spring=gentle spring/stream NOT loud waterfall/ocean; waterfall=waterfall; flood=ocean waves; hellfire=fire; volcano=volcano rumble; earthquake=rockslide; thunder=thunder; rain=rain; wind=wind).\nJSON: {{\"has_music\": true, \"has_speech\": false, \"is_artificial_or_ai\": true, \"has_birds\": false, \"has_water\": false, \"has_fire\": false, \"matches_scene\": false, \"heard\": \"short\"}}"},
            {"inlineData": {"mimeType": "audio/mp3", "data": base64.b64encode(tmp_mp3.read_bytes()).decode("ascii")}},
        ])
        if not isinstance(res, dict) or res.get("has_music") is not False or res.get("has_speech") is not False or res.get("is_artificial_or_ai") is not False or res.get("matches_scene") is not True:
            print(f"   🚫🎵 رُفض صوت ({sfx_profile}): {res.get('heard', res) if isinstance(res, dict) else 'invalid'}", flush=True); return False
        if sfx_profile != "birds" and res.get("has_birds") is not False:
            print(f"   🚫🐦 رُفض صوت لوجود طيور ({sfx_profile}): {res.get('heard', '')}", flush=True); return False
        if sfx_profile in ("hellfire", "volcano", "earthquake", "thunder", "wind") and res.get("has_water") is not False:
            print(f"   🚫💧 رُفض صوت ماء متداخل ({sfx_profile}): {res.get('heard', '')}", flush=True); return False
        if sfx_profile in ("flood", "rain", "water_spring", "waterfall") and res.get("has_fire") is not False:
            print(f"   🚫🔥 رُفض صوت نار متداخل ({sfx_profile}): {res.get('heard', '')}", flush=True); return False
        print(f"   ✅🔊 صوت طبيعي نقي مطابق ({sfx_profile}): {res.get('heard', '')}", flush=True); return True
    except Exception:
        return False
    finally:
        tmp_mp3.unlink(missing_ok=True)


def _fetch_surah_info(surah: int) -> tuple[str, int]:
    try:
        r = requests.get(f"https://api.alquran.cloud/v1/surah/{surah}", timeout=15)
        if r.status_code == 200 and r.json().get("code") == 200:
            d = r.json()["data"]; nm = SURAH_FB.get(surah) or str(d.get("name") or "").replace("سُورَةُ ", "").strip() or str(surah)
            return f"سُورَةُ {nm}", int(d.get("numberOfAyahs") or 286)
    except Exception:
        pass
    return f"سُورَةُ {SURAH_FB.get(surah, surah)}", 286


def _fetch_ayah_exact_quran_text(surah: int, ayah: int) -> str:
    for url in (f"https://api.alquran.cloud/v1/ayah/{surah}:{ayah}/quran-simple-enhanced", f"https://api.alquran.cloud/v1/ayah/{surah}:{ayah}/quran-simple"):
        try:
            r = requests.get(url, timeout=15)
            if r.status_code == 200 and r.json().get("code") == 200 and (txt := str(r.json()["data"]["text"]).strip()):
                return txt
        except Exception:
            pass
    r2 = requests.get(f"https://api.quran.com/api/v4/quran/verses/imlaei?verse_key={surah}:{ayah}", timeout=15)
    verses = (r2.json().get("verses") or []) if r2.status_code == 200 else []
    if verses and verses[0].get("text_imlaei"):
        return verses[0]["text_imlaei"].strip()
    raise RuntimeError(f"تعذر جلب النص القرآني للآية {surah}:{ayah}")


def _download_ayah_audio_for_reciter(surah: int, ayah: int, rec_cfg: dict, out_mp3: Path) -> bool:
    for folder in rec_cfg.get("folders", []):
        if _dl_file(f"https://everyayah.com/data/{folder}/{surah:03d}{ayah:03d}.mp3", out_mp3, 25):
            return True
    if q_id := rec_cfg.get("quran_com_id"):
        try:
            r = requests.get(f"https://api.quran.com/api/v4/recitations/{q_id}/by_ayah/{surah}:{ayah}", timeout=15)
            files = (r.json().get("audio_files") or []) if r.status_code == 200 else []
            if files and _dl_file(files[0]["url"] if files[0]["url"].startswith("http") else "https://verses.quran.com/" + files[0]["url"].lstrip("/"), out_mp3, 25):
                return True
        except Exception:
            pass
    if aq := rec_cfg.get("alquran_cloud"):
        try:
            r = requests.get(f"https://api.alquran.cloud/v1/ayah/{surah}:{ayah}/{aq}", timeout=15)
            if r.status_code == 200 and r.json().get("code") == 200 and (u := (r.json().get("data") or {}).get("audio")) and _dl_file(u, out_mp3, 25):
                return True
        except Exception:
            pass
    return False


def _render_pango(text: str, font_desc: str, wrap_w: int, max_w: int, out_png: Path, margin: int = 24) -> bool:
    from PIL import Image
    if not shutil.which("pango-view"):
        return False
    _run(["pango-view", "--no-display", "--background=transparent", "--foreground=#FFFFFF", f"--font={font_desc}", "--align=center", f"--width={wrap_w}", f"--margin={margin}", f"--text={text}", f"--output={out_png}"], 18)
    if not out_png.exists() or out_png.stat().st_size < 150:
        return False
    im = Image.open(out_png).convert("RGBA")
    if bbox := im.getbbox():
        im = im.crop(bbox)
    if im.width > max_w:
        im = im.resize((max_w, max(1, int(im.height * (max_w / float(im.width))))), Image.Resampling.LANCZOS)
    if im.height > 440:
        im = im.resize((max(1, int(im.width * (440.0 / float(im.height)))), 440), Image.Resampling.LANCZOS)
    im.save(out_png, "PNG"); return True


def _build_brand_logo_png(brand_mode: str, out_png: Path) -> bool:
    try:
        import numpy as np
        from PIL import Image, ImageDraw, ImageFilter
        mask_p = out_png.with_suffix(".mask.png")
        if not _render_pango(CHANNEL_NAME_AR if brand_mode == "malak" else HAWQALA_TEXT_AR, f"Amiri Bold {22 if brand_mode == 'malak' else 19}", 360, 260 if brand_mode == "malak" else 340, mask_p, 18):
            return False
        m = Image.open(mask_p).convert("RGBA"); tw, th = m.size; icon_sz, pad = 26, 10; w, h = tw + icon_sz + pad * 3, max(th, icon_sz) + pad * 2
        am = Image.new("L", (w, h), 0); am.paste(m.split()[3], (pad, (h - th) // 2))
        ia = Image.new("L", (w, h), 0); sd = ImageDraw.Draw(ia); cx, cy = w - pad - icon_sz // 2, h // 2
        if brand_mode == "malak":
            r = icon_sz * 0.34; rr = r * 1.414
            sd.polygon([(cx - r, cy - r), (cx + r, cy - r), (cx + r, cy + r), (cx - r, cy + r)], outline=255, width=2)
            sd.polygon([(cx, cy - rr), (cx + rr, cy), (cx, cy + rr), (cx - rr, cy)], outline=255, width=2); sd.ellipse((cx - 3, cy - 3, cx + 3, cy + 3), fill=255)
        else:
            rad = icon_sz // 2 - 1; sd.ellipse((cx - rad, cy - rad, cx + rad, cy + rad), fill=255); sd.ellipse((cx + 2, cy - rad - 1, cx + rad + 6, cy + rad + 1), fill=90)
        comb = Image.fromarray(np.maximum(np.asarray(am), np.asarray(ia)), mode="L")
        sh = Image.new("RGBA", (w, h), (0, 0, 0, 0)); sh.putalpha(comb.filter(ImageFilter.GaussianBlur(4)).point(lambda p: int(p * 0.88)))
        ga = np.zeros((h, w, 4), dtype=np.uint8); yg = np.linspace(0.0, 1.0, h)[:, None]
        ga[:, :, 0], ga[:, :, 1], ga[:, :, 2], ga[:, :, 3] = 255, (240 - 42 * yg).astype(np.uint8), (175 - 88 * yg).astype(np.uint8), (np.asarray(comb, dtype=np.float32) * 0.92).astype(np.uint8)
        badge = Image.new("RGBA", (w, h), (0, 0, 0, 0)); badge.paste(sh, (1, 2)); badge = Image.alpha_composite(badge, Image.fromarray(ga, "RGBA"))
        canvas = Image.new("RGBA", (720, 1280), (0, 0, 0, 0)); canvas.paste(badge, (24, 28), badge); canvas.save(out_png, "PNG"); mask_p.unlink(missing_ok=True)
        return out_png.exists()
    except Exception:
        return False


def _render_header_png(surah_name: str, reciter_name: str, out_png: Path) -> bool:
    from PIL import Image, ImageFilter
    mp = out_png.with_suffix(".mask.png")
    if not _render_pango(f"{surah_name} • القارئ {reciter_name}", "Amiri Bold 21", 580, 620, mp, 22):
        return False
    m = Image.open(mp).convert("RGBA"); canvas = Image.new("RGBA", (720, 1280), (0, 0, 0, 0)); tx, ty = (720 - m.width) // 2, 112
    gl = Image.new("RGBA", m.size, (0, 0, 0, 0)); gl.putalpha(m.split()[3].filter(ImageFilter.GaussianBlur(4)).point(lambda p: int(p * 0.85))); canvas.paste(gl, (tx, ty + 2), gl)
    r, g, b, a = m.split(); canvas.paste(Image.merge("RGBA", (r.point(lambda _: 255), g.point(lambda _: 225), b.point(lambda _: 135), a.point(lambda p: int(p * 0.94)))), (tx, ty), m)
    canvas.save(out_png, "PNG"); mp.unlink(missing_ok=True); return True


def _split_long_ayah_visuals(raw_text: str, ayah_num: int, st: float, en: float) -> list[dict]:
    ar = _ar_digits(ayah_num)
    if len(raw_text) <= 155:
        return [{"text": f"﴿ {raw_text} ﴾ ({ar})", "start": st, "end": en}]
    words = raw_text.split(); pc = max(1, math.ceil(len(words) / (2 if len(raw_text) <= 290 else 3)))
    chunks = [" ".join(words[i:i + pc]) for i in range(0, len(words), pc)]
    tc, td, out, cur = max(1, sum(len(c) for c in chunks)), max(0.5, en - st), [], st
    for i, ch in enumerate(chunks):
        cd = td * (len(ch) / tc) if i < len(chunks) - 1 else max(0.2, en - cur)
        out.append({"text": f"﴿ {ch}" if i == 0 else (f"{ch} ﴾ ({ar})" if i == len(chunks) - 1 else ch), "start": cur, "end": min(en, cur + cd)}); cur += cd
    return out


def _render_ayah_subtitle_png(text: str, out_png: Path) -> bool:
    from PIL import Image, ImageDraw, ImageFilter
    mp = out_png.with_suffix(".mask.png")
    if not _render_pango(text, f"Amiri Bold {29 if len(text) <= 75 else (26 if len(text) <= 130 else 23)}", 540, 600, mp, 28):
        return False
    m = Image.open(mp).convert("RGBA"); canvas = Image.new("RGBA", (720, 1280), (0, 0, 0, 0)); tx, ty = (720 - m.width) // 2, max(230, 1280 - m.height - 285)
    ImageDraw.Draw(canvas, "RGBA").rounded_rectangle((max(26, tx - 26), ty - 18, min(694, tx + m.width + 26), ty + m.height + 18), radius=22, fill=(0, 0, 0, 162), outline=(255, 215, 110, 105), width=2)
    gl = Image.new("RGBA", m.size, (0, 0, 0, 0)); gl.putalpha(m.split()[3].filter(ImageFilter.GaussianBlur(4)).point(lambda p: int(p * 0.85))); canvas.paste(gl, (tx, ty + 2), gl)
    canvas.paste(m, (tx, ty), m); canvas.save(out_png, "PNG"); mp.unlink(missing_ok=True); return True


def _classify_ayah_theme(txt: str, default_theme: str = "hellfire") -> str:
    norm = _norm_ar(txt)
    scores = {th: sc for th, cfg in AYAH_SCENE_PROFILES.items() if (sc := sum(3 if len(_norm_ar(t)) >= 4 else 1 for t in cfg["triggers"] if _norm_ar(t) in norm)) > 0}
    return max(scores.items(), key=lambda kv: kv[1])[0] if scores else (default_theme if default_theme in AYAH_SCENE_PROFILES else "hellfire")


def _extract_quranic_visual_hints(raw_text: str) -> str:
    norm = _norm_ar(raw_text)
    return " | ".join([desc for keys, desc in QURAN_CONCEPT_LEXICON if any(_norm_ar(k) in norm for k in keys)][:3])


def _choose_reciter_via_gemini(passage: dict, previews: list[str], gemini: _GeminiPoolClient | None, fallback: str) -> str:
    if not gemini or not gemini.available():
        cat = passage.get("category", "hellfire")
        return "dussary" if cat in ("hellfire", "earthquake", "thunder", "cosmos") else (random.choice(["abdulbasit", "sudais"]) if cat == "paradise" else random.choice(["qatami", "muaiqly"]))
    rec_desc = "\n".join(f"- {k}: {v['name_ar']} ({v['voice_style']})" for k, v in RECITERS.items())
    res = gemini.call_json([{"text": f"أنت خبير قرآن. اختر أنسب قارئ من القائمة الخمسة لطبقة صوت هذه الآيات (سورة {SURAH_FB.get(passage['surah'], passage['surah'])}):\n{rec_desc}\n\n" + "\n".join(previews[:4]) + '\nJSON: {"reciter": "dussary|abdulbasit|sudais|qatami|muaiqly", "reason": "مختصر"}'}])
    if isinstance(res, dict) and res.get("reciter") in RECITERS:
        print(f"   🤖 [Gemini القارئ] اختار {RECITERS[res['reciter']]['name_ar']} ({res.get('reason', '')})", flush=True); return res["reciter"]
    return fallback


def _is_sharia_safe_prompt(prompt_en: str, allow_torment: bool) -> bool:
    cleaned = re.sub(r"\b(no|zero|without|never)\s+[a-zA-Z0-9_\-\s]{2,28}", "", (prompt_en or "").lower())
    if any(b in cleaned for b in ("allah", "god face", "angel", "wings", "gabriel", "prophet", "messenger", "muhammad", "companion", "musa face", "ibrahim face", "isa face", "bikini", "nude", "book", "notebook", "diary")):
        return False
    return allow_torment or not any(hw in cleaned for hw in ("naked", "sexy", "girlfriend", "boyfriend"))


def _register_gemini_catalog_item(item: dict):
    data = {"version": 1, "items": []}
    if GEMINI_CATALOG_FILE.exists():
        try:
            d = json.loads(GEMINI_CATALOG_FILE.read_text(encoding="utf-8"))
            if isinstance(d, dict) and isinstance(d.get("items"), list):
                data = d
        except Exception:
            pass
    if all(it.get("tag") != item["tag"] for it in data["items"]):
        data["items"].append(item); GEMINI_CATALOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        GEMINI_CATALOG_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        if bank_manifest is not None:
            try:
                bank_manifest.build_manifest()
            except Exception:
                pass


def _meta_audio_ok(blob: str, prof: dict) -> bool:
    low = (blob or "").lower()
    if any(re.search(rf"\b{re.escape(bw)}\b", low) for bw in BAD_AUDIO_GLOBAL) or any(re.search(rf"\b{re.escape(fw)}\b", low) for fw in prof.get("sfx_forbidden", set())):
        return False
    req = prof.get("sfx_required", set())
    return not req or any(re.search(rf"\b{re.escape(rw)}\b", low) for rw in req)


def _fetch_sfx_sample(sfx_profile: str, visual_brief: str, work_dir: Path, cache: dict[str, Path | None], gemini: _GeminiPoolClient | None) -> Path | None:
    if not sfx_profile or sfx_profile == "none" or sfx_profile not in AYAH_SCENE_PROFILES:
        return None
    if sfx_profile in cache:
        return cache[sfx_profile]
    prof = AYAH_SCENE_PROFILES[sfx_profile]; paf = prof.get("sfx_post_af", "anull")
    if (fs := (os.getenv("FREESOUND_API_KEY") or _CFG_FREESOUND_KEY or "").strip()) and prof.get("sfx_queries"):
        for q in prof["sfx_queries"]:
            try:
                r = requests.get("https://freesound.org/apiv2/search/text/", params={"query": q, "filter": "duration:[4 TO 180]", "fields": "id,name,previews,tags,description", "page_size": 25, "token": fs}, timeout=15)
                for s in (r.json().get("results") or [] if r.status_code == 200 else []):
                    if _meta_audio_ok(f"{s.get('name', '')} {s.get('description', '')} {' '.join(s.get('tags') or [])}", prof) and (pv := (s.get("previews") or {}).get("preview-hq-mp3", "")):
                        rm, cw = work_dir / f"fs_{sfx_profile}_{s['id']}.mp3", work_dir / f"sfx_{sfx_profile}.wav"
                        if _dl_file(pv, rm, 20, 25000) and _get_dur(rm) >= 3.5 and _passes_spectral_audit(rm, prof) and _gemini_audio_is_pure_sfx(rm, sfx_profile, visual_brief, gemini):
                            _run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(rm), "-af", f"{paf},aresample=44100,aformat=channel_layouts=stereo,loudnorm=I=-16:TP=-1.5:LRA=11", str(cw)], 30)
                            rm.unlink(missing_ok=True)
                            if cw.exists() and cw.stat().st_size > 20000:
                                cache[sfx_profile] = cw; return cw
                        rm.unlink(missing_ok=True)
            except Exception:
                continue
    cands = []
    for cat in prof.get("wiki_cats", []):
        try:
            r = requests.get("https://commons.wikimedia.org/w/api.php", headers=UA_HEADER, params={"action": "query", "generator": "categorymembers", "gcmtitle": cat, "gcmtype": "file", "gcmlimit": "20", "prop": "imageinfo|categories", "iiprop": "url|mime|size", "cllimit": "30", "format": "json"}, timeout=15)
            for pg in ((r.json().get("query") or {}).get("pages", {}).values() if r.status_code == 200 else []):
                ii = (pg.get("imageinfo") or [{}])[0]; cats_t = " ".join(str(c.get("title") or "") for c in (pg.get("categories") or []))
                if _meta_audio_ok(f"{pg.get('title', '')} {cats_t}", prof) and str(ii.get("mime") or "").startswith("audio/") and 25_000 <= int(ii.get("size") or 0) <= 12_000_000:
                    cands.append(ii["url"])
        except Exception:
            pass
    random.shuffle(cands)
    for idx, url in enumerate(cands[:5]):
        ra, cw = work_dir / f"wk_{sfx_profile}_{idx}", work_dir / f"sfx_{sfx_profile}.wav"
        try:
            if _dl_file(url, ra, 25, 25000) and _get_dur(ra) >= 4.0 and _passes_spectral_audit(ra, prof) and _gemini_audio_is_pure_sfx(ra, sfx_profile, visual_brief, gemini):
                _run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(ra), "-af", f"{paf},aresample=44100,aformat=channel_layouts=stereo,loudnorm=I=-16:TP=-1.5:LRA=11", str(cw)], 35)
                ra.unlink(missing_ok=True)
                if cw.exists() and cw.stat().st_size > 20000:
                    cache[sfx_profile] = cw; return cw
        except Exception:
            pass
        ra.unlink(missing_ok=True)
    cache[sfx_profile] = None; return None


def _store_clip_in_bank(clip_p: Path, tag: str, scope: str, sfx_profile: str, visual_brief: str, source: str, stock_id: str, used_fids: set[str], bank_state: dict, work_dir: Path, sfx_cache: dict, gemini: _GeminiPoolClient | None, custom_item: dict | None = None):
    if telegram_bank is None or not clip_p.exists() or clip_p.stat().st_size < 15000:
        return
    upload_p, tmp_av, sfx_ok = clip_p, work_dir / f"av_{tag}_{random.randint(100,999)}.mp4", False
    try:
        if custom_item:
            _register_gemini_catalog_item(custom_item)
        if sfx_profile and sfx_profile != "none":
            if smp := _fetch_sfx_sample(sfx_profile, visual_brief, work_dir, sfx_cache, gemini):
                cdur = _get_dur(clip_p)
                _run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(clip_p), "-stream_loop", "-1", "-i", str(smp), "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-af", f"afade=t=in:st=0:d=0.25:curve=hsin,afade=t=out:st={max(0.0, cdur - 0.55):.3f}:d=0.55:curve=hsin", "-t", f"{cdur:.3f}", "-movflags", "+faststart", str(tmp_av)], 45)
                if tmp_av.exists() and tmp_av.stat().st_size > 20000:
                    upload_p, sfx_ok = tmp_av, True
        before = {e.get("file_id") for e in (bank_state.get("clips", {}).get(tag) or []) if isinstance(e, dict)}
        if telegram_bank.upload_clip_to_bank(upload_p, tag=tag, scope=scope, kind="world", duration=round(_get_dur(upload_p), 1), source=source, save_state=True, replace=False, stock_id=stock_id, audio_profile=sfx_profile or "none"):
            bank_state["clips"] = telegram_bank.load_bank_state().get("clips", {})
            for e in (bank_state["clips"].get(tag) or []):
                if isinstance(e, dict) and e.get("file_id") and e["file_id"] not in before:
                    used_fids.add(e["file_id"])
            print(f"   ☁️💾 خُزّنت بالبنك #{tag} ({source} | {'🔊 طبيعي مفحوص' if sfx_ok else '🔇 صامت نقي'})", flush=True)
    except Exception as e:
        print(f"   ⚠️ تعذر التخزين (#{tag}): {e}", flush=True)
    finally:
        tmp_av.unlink(missing_ok=True)


def _encode_visible_hd(src_mp4: Path, out_mp4: Path) -> bool:
    try:
        _run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src_mp4), "-vf", "scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,fps=24,unsharp=5:5:0.5:3:3:0.2,eq=contrast=1.08:brightness=0.02:gamma=1.10:saturation=1.15,setsar=1,format=yuv420p", "-map", "0:v", "-t", "5.0", "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-maxrate", "2200k", "-bufsize", "4400k", "-movflags", "+faststart", "-fps_mode", "cfr", str(out_mp4)], 90)
        return out_mp4.exists() and out_mp4.stat().st_size > 20000
    except Exception:
        return False


def _try_ai_draw_for_ayah(plan: dict, work_dir: Path, ai_ctx: dict, used_fids: set[str], used_hashes: set[str], bank_state: dict, sfx_cache: dict, gemini: _GeminiPoolClient | None) -> tuple[Path, str] | None:
    ds = plan.get("draw_scene")
    if not isinstance(ds, dict) or api_bank_worker is None or not ai_ctx.get("enabled"):
        return None
    if ai_ctx["drawn"] >= ai_ctx["max_draws"] or (time.time() - ai_ctx["t0"]) > 1200 or (not ai_ctx["deapi_key"] and len(ai_ctx["exhausted_tokens"]) >= len(ai_ctx["hf_tokens"])):
        return None
    raw_tag = re.sub(r"[^a-z0-9_]", "_", str(ds.get("tag") or "").lower()).strip("_")
    if len(raw_tag) < 6 or raw_tag.startswith(("asma_", "nabawi_")):
        raw_tag = f"islamic_q_s{plan['surah']}_a{plan['ayah']}"
    if not raw_tag.startswith(("islamic_", "world_")):
        raw_tag = f"islamic_q_{raw_tag}"
    prompt_en, allow_t = str(ds.get("prompt_en") or "").strip(), bool(ds.get("allow_disbelievers_torment", False))
    if len(prompt_en) < 20 or not _is_sharia_safe_prompt(prompt_en, allow_t):
        return None
    hint = plan.get("lexicon_hint", "")
    lit_prompt = f"{prompt_en}. {f'Verified Tafsir/Sunnah physical details: {hint}. ' if hint else ''}Dramatic clear volumetric lighting revealing foreground and background cleanly (never pitch-black solid darkness), zero books, zero text."
    scope = "shared" if str(ds.get("scope")) == "shared" else "islamic"
    is_wrath = bool(ds.get("is_wrath", AYAH_SCENE_PROFILES[plan["theme"]].get("is_wrath", False)))
    ap = plan["audio_profile"]
    task = {"tag": raw_tag, "scope": scope, "kind": "world", "strict_islamic": (scope == "islamic"), "allow_disbelievers_torment": allow_t, "is_wrath": is_wrath, "prefer_ai": True, "audio_profile": ap, "keywords_ar": str(ds.get("keywords_ar") or plan["theme"]).strip(), "prompt_en": lit_prompt, "motion_prompt_en": str(ds.get("motion_prompt_en") or "").strip(), "requested_for": f"surah_{plan['surah']}_ayah_{plan['ayah']}"}
    raw_mp4, hd_mp4 = work_dir / f"ai_raw_{raw_tag}.mp4", work_dir / f"ai_hd_{raw_tag}.mp4"
    ok, src_used = False, ""
    print(f"   🎨 [الأولوية 1: الرسم المطابق للتفسير] آية {plan['ayah']} ({plan.get('literal_meaning_ar', '')[:36]}) -> #{raw_tag}", flush=True)
    if ai_ctx["deapi_key"]:
        ok, res_msg = api_bank_worker._generate_via_deapi(task, ai_ctx["deapi_key"], raw_mp4)
        if ok:
            src_used = "deapi_ltx25"
        elif any(k in res_msg.lower() for k in ("402", "insufficient", "balance", "daily limit", "quota")):
            ai_ctx["deapi_key"] = ""
    if not ok and len(ai_ctx["exhausted_tokens"]) < len(ai_ctx["hf_tokens"]):
        ok, res_msg = api_bank_worker._generate_via_hf_zerogpu(task, ai_ctx["hf_tokens"], ai_ctx["exhausted_tokens"], ai_ctx["dead_spaces"], raw_mp4)
        if ok:
            src_used = res_msg
    if not ok or not raw_mp4.exists():
        _register_gemini_catalog_item(task); return None
    mot_ok, _ = api_bank_worker._verify_video_motion(raw_mp4, is_overlay=False)
    if not mot_ok or not _encode_visible_hd(raw_mp4, hd_mp4):
        raw_mp4.unlink(missing_ok=True); hd_mp4.unlink(missing_ok=True); return None
    raw_mp4.unlink(missing_ok=True)
    fdir = work_dir / f"ai_chk_{raw_tag}"; frames = _extract_4_frames_fast(hd_mp4, 0.2, min(4.0, _get_dur(hd_mp4) - 0.3), fdir)
    lit_check = f"{plan['tafsir_brief']} | Required elements: {prompt_en[:280]}"
    bad = _frames_have_burned_text(frames) or (not allow_t and _frames_have_human_or_face(frames)) or not _gemini_vision_inspect_frames(frames, lit_check, allow_t, gemini)
    shutil.rmtree(fdir, ignore_errors=True)
    if bad:
        hd_mp4.unlink(missing_ok=True); return None
    ai_ctx["drawn"] += 1; used_hashes.add(_file_md5(hd_mp4))
    _store_clip_in_bank(hd_mp4, raw_tag, scope, ap, plan["tafsir_brief"], src_used or "ai_draw", "", used_fids, bank_state, work_dir, sfx_cache, gemini, custom_item=task)
    return hd_mp4, f"ai:{raw_tag}"


def _compute_subscene_durations(raw_text: str, total_dur: float, subscenes: list[dict]) -> list[float]:
    n = len(subscenes)
    if n <= 1:
        return [total_dur]
    norm_full = _norm_ar(raw_text); full_len = max(1, len(norm_full)); fracs = [0.0]
    for i in range(1, n):
        anc = _norm_ar(str(subscenes[i].get("anchor_phrase") or ""))
        pos = norm_full.find(anc) if anc else -1
        if pos < 0 and len(anc.split()) >= 2:
            pos = norm_full.find(" ".join(anc.split()[:2]))
        f = (pos / full_len) if pos > 0 else (i / n)
        fracs.append(max(fracs[-1] + 0.22, min(1.0 - 0.22 * (n - i), f)))
    fracs.append(1.0)
    return [max(2.4, total_dur * (fracs[i + 1] - fracs[i])) for i in range(n)]


def _plan_scenes_via_gemini(surah: int, surah_name: str, ayah_segments: list[dict], bank_state: dict, gemini: _GeminiPoolClient | None) -> list[list[dict]]:
    avail_tags = set((bank_state.get("clips") or {}).keys())
    manifest_items = telegram_bank._load_manifest_items() if telegram_bank else []
    known_tags = avail_tags | {str(it.get("tag") or "") for it in manifest_items}
    catalog_lines = [f"- {it['tag']}: {it.get('keywords_ar', '')}" for it in manifest_items if str(it.get("tag") or "") in avail_tags and it.get("kind") not in ("overlay", "char_portrait", "char_action")]

    # جلب الآيات السابقة لفهم السياق والضمائر
    start_ay = ayah_segments[0]["ayah"]
    prev_ctx = []
    for pa in range(max(1, start_ay - 2), start_ay):
        try:
            prev_ctx.append(f"آية {pa}: {_fetch_ayah_exact_quran_text(surah, pa)} | {_fetch_salafi_tafsir(surah, pa)[:260]}")
        except Exception:
            pass

    if gemini and gemini.available():
        ayah_lines = []
        for s in ayah_segments:
            h = _extract_quranic_visual_hints(s["raw_text"])
            tf = _fetch_salafi_tafsir(surah, s["ayah"])
            ayah_lines.append(
                f"### آية {s['ayah']} ({s['dur']:.1f}ث): {s['raw_text']}\n"
                f"   التفسير السلفي: {tf or 'اعتمد ظاهر القرآن وتفسير السلف'}"
                + (f"\n   ضابط السنة والتفسير: {h}" if h else "")
            )
        valid_ap = "hellfire|volcano|earthquake|thunder|rain|wind|flood|water_spring|waterfall|birds|none"
        valid_th = "hellfire|volcano|thunder|rain|wind|earthquake|flood|water_spring|waterfall|birds|cosmos|stories|paradise"
        prompt = (
            f"أنت عالم تفسير سلفي (على منهج ابن كثير والسعدي والبغوي) ومخرج سينمائي للقرآن الكريم ومهندس برومبتات IMAX.\n"
            f"الضوابط الشرعية القطعية:\n"
            f"1) الممنوع نهائياً: لا تجسيد للذات الإلهية، لا ملائكة (لا أجنحة ولا هيئات نورانية)، لا أنبياء ولا صحابة ولا مؤمنين ولا أهل جنة ولا أيدي/وجوه بشرية، ولا كتب أو دفاتر أو أوراق أو كتابات، ولا إسرائيليات أو أساطير (مثلاً: نار إبراهيم أصبحت برداً وسلاماً لا وروداً حمراء! وانشقاق القمر فوق جبل حراء بحيث يُرى الجبل بين الفلقتين! وطريق البحر يبس جاف!).\n"
            f"2) الاستثناء الوحيد للتجسيد: في آيات الكفار والمعذبين في النار أو هلاك فرعون وقارون ويأجوج ومأجوج، يُسمح (وإنما في حقهم فقط) بتصوير الكفار المعذبين بأبشع صورة منفرة مع ستر العورة، وتعيين allow_disbelievers_torment=true.\n"
            f"3) الفهم الحرفي 100%: استنبط الحدث المادي الحرفي من التفسير المرفق لكل آية أولاً في literal_meaning_ar (فمثلاً: إن ذُكر نبع -> نبع ماء يتفجر من صخر؛ إن ذُكر عهن منفوش -> جبال تتفتت كالصوف؛ إن ذُكرت سدرة -> شجرة سدر عظيمة فوق السماء بلا ملائكة). اكتب prompt_en إنجليزياً واضحاً منضبطاً بإضاءة كاشفة للتفاصيل (لا ظلام أسود أعمى!).\n"
            f"4) الصوت الطبيعي الحقيقي: حدد audio_profile بدقة للمشهد البصري نفسه من ({valid_ap}). اختر 'none' إذا كان المشهد صامتاً بطبيعته (سماء/قمر/نجوم/أفول/بئر ساكنة/صحراء ساكنة). لا تضع ماء لنار أو شلال لنبع صغير!\n"
            f"5) للآيات >= 8.5ث التي بها تحوّل بصري قسّمها إلى 2 subscenes مع anchor_phrase (أول 3 كلمات عربية).\n\n"
            f"سياق ما قبل المقطع:\n" + ("\n".join(prev_ctx) or "(بداية المقطع)") + "\n\n"
            f"لكل آية في {surah_name} أرجع JSON List:\n"
            f'[{{"ayah": {start_ay}, "subscenes": [{{"anchor_phrase": "أول 3 كلمات", "literal_meaning_ar": "المعنى المادي الحرفي من التفسير", "theme": "{valid_th}", "audio_profile": "{valid_ap}", "bank_tags": [], "stock_tag": "islamic_...", "tafsir_brief": "English literal description of exact visual elements", "stock_queries": ["2 words", "2 words"], "forbidden_words": [], "draw_scene": {{"tag": "islamic_q_s{surah}_a{start_ay}", "scope": "islamic|shared", "keywords_ar": "كلمات", "prompt_en": "Photorealistic literal IMAX 9:16 scene...", "motion_prompt_en": "...", "allow_disbelievers_torment": false, "is_wrath": true}}}}]}}]\n\n'
            f"وسوم المخزن المتاحة ({len(known_tags)}):\n" + ("\n".join(catalog_lines[:120]) or "(فارغ)")
            + "\n\nالآيات والتفاسير:\n" + "\n".join(ayah_lines)
        )
        res = gemini.call_json([{"text": prompt}])
        if isinstance(res, list) and len(res) >= len(ayah_segments):
            by_ay = {int(x.get("ayah", 0)): x for x in res if isinstance(x, dict)}
            all_plans = []
            for seg in ayah_segments:
                it = by_ay.get(seg["ayah"], {})
                raw_subs = ([sb for sb in (it.get("subscenes") or []) if isinstance(sb, dict)] or [it])[:2 if seg["dur"] >= 8.5 else 1]
                durs = _compute_subscene_durations(seg["raw_text"], seg["dur"], raw_subs)
                hint = _extract_quranic_visual_hints(seg["raw_text"])
                sub_plans = []
                for sb, sd in zip(raw_subs, durs):
                    th = sb.get("theme") if sb.get("theme") in AYAH_SCENE_PROFILES else seg["theme"]
                    ap = str(sb.get("audio_profile") or "").strip().lower()
                    if ap not in AYAH_SCENE_PROFILES and ap != "none":
                        ap = AYAH_SCENE_PROFILES[th].get("default_sfx", "none")
                    st_tag = re.sub(r"[^a-z0-9_]", "_", str(sb.get("stock_tag") or "").lower()).strip("_")
                    if len(st_tag) < 5:
                        st_tag = AYAH_SCENE_PROFILES[th]["bank_tags"][0]
                    sub_plans.append({
                        "surah": surah, "ayah": seg["ayah"], "theme": th, "audio_profile": ap, "dur": sd,
                        "lexicon_hint": hint, "literal_meaning_ar": str(sb.get("literal_meaning_ar") or "")[:140],
                        "anchor_phrase": str(sb.get("anchor_phrase") or "")[:60],
                        "bank_tags": [t for t in (sb.get("bank_tags") or []) if t in avail_tags],
                        "stock_tag": st_tag,
                        "tafsir_brief": str(sb.get("tafsir_brief") or f"Literal well-lit {th} scene")[:260],
                        "stock_queries": [str(q).strip() for q in (sb.get("stock_queries") or []) if str(q).strip()] or AYAH_SCENE_PROFILES[th]["stock_queries"],
                        "forbidden_words": {str(w).strip().lower() for w in (sb.get("forbidden_words") or []) if str(w).strip()},
                        "draw_scene": sb.get("draw_scene"), "gemini_planned_bank": True,
                    })
                all_plans.append(sub_plans)
            print("   🤖 [Gemini التفسير والمخرج] تم استنباط المشاهد حرفياً من تفسير ابن كثير والسعدي.", flush=True)
            return all_plans

    return [[{
        "surah": surah, "ayah": s["ayah"], "theme": s["theme"],
        "audio_profile": AYAH_SCENE_PROFILES[s["theme"]].get("default_sfx", "none"),
        "dur": s["dur"], "lexicon_hint": _extract_quranic_visual_hints(s["raw_text"]),
        "literal_meaning_ar": "", "anchor_phrase": "",
        "bank_tags": [t for t in AYAH_SCENE_PROFILES[s["theme"]]["bank_tags"] if t in avail_tags],
        "stock_tag": AYAH_SCENE_PROFILES[s["theme"]]["bank_tags"][0],
        "tafsir_brief": f"Dramatic well-lit {s['theme']} scene",
        "stock_queries": AYAH_SCENE_PROFILES[s["theme"]]["stock_queries"],
        "forbidden_words": set(), "draw_scene": None, "gemini_planned_bank": False,
    }] for s in ayah_segments]


def _download_clean_stock_clip(url: str, out_mp4: Path, theme: str, tafsir_brief: str, gemini: _GeminiPoolClient | None, target_dur: float = 7.0, used_hashes: set[str] | None = None, bank_md5s: set[str] | None = None) -> bool:
    tmp_dl, fdir = out_mp4.with_suffix(".rawdl"), out_mp4.parent / f"insp_{out_mp4.stem}"
    is_wrath = bool(AYAH_SCENE_PROFILES.get(theme, {}).get("is_wrath", True))
    try:
        if not _dl_file(url, tmp_dl, 40, 70000):
            return False
        raw_hash = _file_md5(tmp_dl)
        if (used_hashes and raw_hash in used_hashes) or (bank_md5s and raw_hash in bank_md5s):
            return False
        info = json.loads(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height:format=duration", "-of", "json", str(tmp_dl)], capture_output=True, text=True, timeout=12).stdout or "{}")
        dur, st0 = float((info.get("format") or {}).get("duration") or 0), (info.get("streams") or [{}])[0]
        if dur < 3.8 or max(int(st0.get("width") or 0), int(st0.get("height") or 0)) < 720:
            return False
        ss = 0.8 if dur >= (target_dur + 1.4) else (0.3 if dur >= (target_dur + 0.5) else 0.0)
        gd = min(target_dur, max(3.8, dur - ss - (0.3 if dur - ss > 4.5 else 0.0)))
        frames = _extract_4_frames_fast(tmp_dl, ss, gd, fdir)
        if len(frames) < 2 or not _frames_pass_motion_and_visibility(frames, is_wrath) or _frames_have_human_or_face(frames) or _frames_have_burned_text(frames) or not _gemini_vision_inspect_frames(frames, tafsir_brief, False, gemini):
            return False
        _run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{ss:.2f}", "-i", str(tmp_dl), "-t", f"{gd:.2f}", "-vf", "scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,fps=24,format=yuv420p,setsar=1", "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-an", str(out_mp4)], 55)
        if out_mp4.exists() and out_mp4.stat().st_size >= 30000:
            if used_hashes is not None:
                used_hashes.add(raw_hash)
            if bank_md5s is not None:
                bank_md5s.add(raw_hash)
            return True
    except Exception:
        pass
    finally:
        tmp_dl.unlink(missing_ok=True); shutil.rmtree(fdir, ignore_errors=True)
    out_mp4.unlink(missing_ok=True); return False


def _fetch_unique_clips_for_ayah(plan: dict, needed: int, work_dir: Path, used_urls: set[str], used_stock_ids: set[str], used_bank_fids: set[str], used_hashes: set[str], bank_md5s: set[str], bank_state: dict, sfx_cache: dict, gemini: _GeminiPoolClient | None, ai_ctx: dict, use_bank: bool = True, allow_ai: bool = True, target_clip_dur: float = 7.0) -> list[tuple[Path, str]]:
    theme, prof, tafsir_brief, extra_forb = plan["theme"], AYAH_SCENE_PROFILES[plan["theme"]], plan["tafsir_brief"], plan["forbidden_words"]
    found, bank_clips, t_start, dl_tries = [], bank_state.get("clips", {}), time.time(), 0

    if allow_ai and len(found) < needed:
        if drawn := _try_ai_draw_for_ayah(plan, work_dir, ai_ctx, used_bank_fids, used_hashes, bank_state, sfx_cache, gemini):
            found.append(drawn)

    if use_bank and telegram_bank and bank_clips and len(found) < needed:
        # لا نستخدم أي وسم عشوائياً؛ فقط الوسوم التي اختارها Gemini أو المطابقة بصرياً للتفسير
        cand_tags = list(dict.fromkeys(plan.get("bank_tags") or []))
        if not cand_tags and not plan.get("gemini_planned_bank"):
            cand_tags = list(prof["bank_tags"])
        for tg in cand_tags:
            if len(found) >= needed or tg not in bank_clips:
                continue
            entries = bank_clips[tg] if isinstance(bank_clips[tg], list) else [bank_clips[tg]]
            fresh = [e["file_id"] for e in entries if e.get("file_id") and e["file_id"] not in used_bank_fids]
            if not fresh:
                continue
            random.shuffle(fresh); used_bank_fids.add(fresh[0])
            out_p = work_dir / f"bk_{theme}_{len(found)}_{random.randint(1000,9999)}.mp4"
            if telegram_bank.download_file_id(fresh[0], out_p) and out_p.exists() and out_p.stat().st_size > 15000:
                if (h := _file_md5(out_p)) in used_hashes:
                    out_p.unlink(missing_ok=True); continue
                allow_h = (tg in TORMENT_BANK_TAGS) or ("hellfire" in tg) or ("yajuj" in tg)
                idir = work_dir / f"bki_{out_p.stem}"; frames = _extract_4_frames_fast(out_p, 0.2, min(4.0, _get_dur(out_p) - 0.3), idir)
                bad = _frames_have_burned_text(frames) or (not allow_h and _frames_have_human_or_face(frames)) or not _gemini_vision_inspect_frames(frames, tafsir_brief, allow_h, gemini)
                shutil.rmtree(idir, ignore_errors=True)
                if bad:
                    out_p.unlink(missing_ok=True); continue
                used_hashes.add(h); found.append((out_p, f"bank:{tg}"))
                print(f"   🎞️ [آية {plan['ayah']} | {theme}] من المخزن (مفحوصة للتفسير): #{tg}", flush=True)

    queries = list(dict.fromkeys((plan.get("stock_queries") or []) + prof["stock_queries"]))[:4]
    store_tag = plan.get("stock_tag") or prof["bank_tags"][0]; store_scope = "shared" if store_tag.startswith("world_") else "islamic"
    ap = plan.get("audio_profile") or prof.get("default_sfx", "none")

    if (px_k := (os.getenv("PEXELS_API_KEY") or os.getenv("PEXELS_KEY") or "").strip()) and len(found) < needed:
        for orient in ("portrait", None):
            for page in (1, 2):
                for q in queries:
                    if len(found) >= needed or dl_tries >= 10 or (time.time() - t_start) > 85:
                        break
                    try:
                        r = requests.get("https://api.pexels.com/videos/search", headers={"Authorization": px_k}, params={"query": q, "per_page": 15, "page": page} | ({"orientation": orient} if orient else {}), timeout=15)
                        if r.status_code != 200:
                            continue
                        cands = []
                        for v in r.json().get("videos", []):
                            vk = f"pexels:{v.get('id')}"
                            if vk in used_stock_ids or float(v.get("duration") or 0) < 4.0 or not _is_theme_matched_metadata(v.get("url", ""), theme, extra_forb, False):
                                continue
                            fs = sorted([f for f in (v.get("video_files") or []) if max(int(f.get("width") or 0), int(f.get("height") or 0)) >= 720], key=lambda x: (0 if int(x.get("height") or 0) >= int(x.get("width") or 0) else 1, abs(int(x.get("height") or 0) - 1280)))
                            if fs and (u := fs[0].get("link")) and u not in used_urls:
                                pics = v.get("video_pictures") or []
                                cands.append({"vk": vk, "url": u, "thumb": (pics[len(pics) // 2].get("picture") if pics else None) or v.get("image") or "", "id": v.get("id", 0)})
                        for c in _batch_prescreen_thumbnails(cands, tafsir_brief, gemini):
                            if len(found) >= needed or dl_tries >= 10:
                                break
                            dl_tries += 1; out_p = work_dir / f"pxl_{theme}_{len(found)}_{c['id']}_{random.randint(10,99)}.mp4"
                            if _download_clean_stock_clip(c["url"], out_p, theme, tafsir_brief, gemini, target_clip_dur, used_hashes, bank_md5s):
                                used_urls.add(c["url"]); used_stock_ids.add(c["vk"]); found.append((out_p, c["vk"]))
                                print(f"   🎥 [آية {plan['ayah']} | {theme}] شريحة Pexels (p{page})", flush=True)
                                _store_clip_in_bank(out_p, store_tag, store_scope, ap, tafsir_brief, "stock:pexels_hd", c["vk"], used_bank_fids, bank_state, work_dir, sfx_cache, gemini)
                    except Exception:
                        continue

    if (pb_k := (os.getenv("PIXABAY_API_KEY") or os.getenv("PIXABAY_KEY") or _CFG_PIXABAY_KEY or "").strip()) and len(found) < needed:
        for page in (1, 2):
            for cat in (["nature", None] if prof.get("allow_uncategorized_pixabay") else ["nature"]):
                for q in queries:
                    if len(found) >= needed or dl_tries >= 12 or (time.time() - t_start) > 95:
                        break
                    try:
                        r = requests.get("https://pixabay.com/api/videos/", params={"key": pb_k, "q": q, "video_type": "film", "order": "popular", "safesearch": "true", "per_page": 20, "page": page, "min_width": 720, "min_height": 720} | ({"category": cat} if cat else {}), timeout=15)
                        if r.status_code != 200:
                            continue
                        hits = sorted(r.json().get("hits", []), key=lambda h: (1 if int(h.get("videos", {}).get("medium", {}).get("height", 0)) > int(h.get("videos", {}).get("medium", {}).get("width", 0)) else 0, int(h.get("likes") or 0) + int(h.get("views") or 0) // 100), reverse=True)
                        cands = []
                        for hit in hits:
                            hk, dur = f"pixabay:{hit.get('id')}", float(hit.get("duration") or 0)
                            if hk in used_stock_ids or dur < 4.0 or dur > 45 or not _is_theme_matched_metadata(str(hit.get("tags") or ""), theme, extra_forb, True):
                                continue
                            vs = hit.get("videos", {}); med, lrg = vs.get("medium") or {}, vs.get("large") or {}
                            cv = med if max(int(med.get("width") or 0), int(med.get("height") or 0)) >= 720 and med.get("url") else lrg
                            if (u := cv.get("url")) and u not in used_urls:
                                cands.append({"vk": hk, "url": u, "thumb": cv.get("thumbnail") or (vs.get("tiny") or {}).get("thumbnail") or "", "id": hit["id"]})
                        for c in _batch_prescreen_thumbnails(cands, tafsir_brief, gemini):
                            if len(found) >= needed or dl_tries >= 12:
                                break
                            dl_tries += 1; out_p = work_dir / f"px_{theme}_{len(found)}_{c['id']}_{random.randint(10,99)}.mp4"
                            if _download_clean_stock_clip(c["url"], out_p, theme, tafsir_brief, gemini, target_clip_dur, used_hashes, bank_md5s):
                                used_urls.add(c["url"]); used_stock_ids.add(c["vk"]); found.append((out_p, c["vk"]))
                                print(f"   🎥 [آية {plan['ayah']} | {theme}] شريحة Pixabay (p{page})", flush=True)
                                _store_clip_in_bank(out_p, store_tag, store_scope, ap, tafsir_brief, "stock:pixabay_hd", c["vk"], used_bank_fids, bank_state, work_dir, sfx_cache, gemini)
                    except Exception:
                        continue
    return found


def _build_timeline_sfx(timeline: list[dict], total_dur: float, work_dir: Path, cache: dict, gemini: _GeminiPoolClient | None, tag: str) -> Path | None:
    wavs, any_real, cur = [], False, 0.0
    for i, ts in enumerate(timeline):
        dur = max(0.3, (total_dur - cur) if i == len(timeline) - 1 else ts["dur"]); cur += dur
        sfx_p = ts.get("audio_profile") or "none"
        smp = _fetch_sfx_sample(sfx_p, ts.get("brief", ""), work_dir, cache, gemini) if sfx_p != "none" else None
        out = work_dir / f"{tag}_sfx_{i}.wav"
        if smp and smp.exists():
            any_real = True; _run(["ffmpeg", "-y", "-loglevel", "error", "-stream_loop", "-1", "-i", str(smp), "-t", f"{dur:.3f}", "-af", f"afade=t=in:st=0:d=0.30:curve=hsin,afade=t=out:st={max(0.0, dur - 0.35):.3f}:d=0.35:curve=hsin", str(out)], 30)
        else:
            _run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"anullsrc=r=44100:cl=stereo:d={dur:.3f}", str(out)], 20)
        wavs.append(out)
    if not any_real:
        return None
    full = work_dir / f"{tag}_full_sfx.wav"
    _run(["ffmpeg", "-y", "-loglevel", "error", *[a for p in wavs for a in ("-i", str(p))], "-filter_complex", "".join(f"[{i}:a]" for i in range(len(wavs))) + f"concat=n={len(wavs)}:v=0:a=1[a]", "-map", "[a]", "-t", f"{total_dur:.3f}", str(full)], 60)
    return full if (full.exists() and _measure_band_db(full, "anull") > -58.0) else None


def _pick_passage(args, state: dict, slot_key: str, excl_ids: set[str] | None = None) -> dict:
    if args.surah and args.start_ayah:
        return {"id": f"custom_{args.surah}_{args.start_ayah}", "category": args.preset if args.preset in AYAH_SCENE_PROFILES else "hellfire", "surah": int(args.surah), "start": int(args.start_ayah), "max_end": int(args.start_ayah) + 25}
    excl = (excl_ids or set()) | {h.get("passage_id") for h in (state.get("history") or [])[-8:] if h.get("passage_id")}
    pool = ([p for p in QURAN_PASSAGES if p["category"] == args.preset] if (args.preset and args.preset not in ("auto", "random")) else QURAN_PASSAGES) or QURAN_PASSAGES
    fresh = [p for p in pool if p["id"] not in set(state.get(slot_key, [])) and p["id"] not in excl]
    if not fresh:
        pids = {p["id"] for p in pool}; state[slot_key] = [pid for pid in state[slot_key] if pid not in pids]
        fresh = [p for p in pool if p["id"] not in (excl_ids or set())] or pool
    ch = random.choice(fresh)
    if ch["id"] not in state[slot_key]:
        state[slot_key].append(ch["id"])
    return ch


def _prepare_ayahs(surah: int, start_ay: int, max_end: int, rec_k: str, target_dur: float, work_dir: Path, def_th: str, strict_rec: bool, tag: str) -> tuple[list[dict], str]:
    _, total_ay = _fetch_surah_info(surah)
    rcfg, urec, segs, cur_t, min_acc, max_cap = RECITERS[rec_k], rec_k, [], 0.0, max(36.0, target_dur * 0.65), max(target_dur + 20.0, 82.0)
    for ay in range(start_ay, min(total_ay, max(max_end, start_ay + 25)) + 1):
        mp3, wc, ws = work_dir / f"{tag}_{surah}_{ay}.mp3", work_dir / f"{tag}_{surah}_{ay}.wav", work_dir / f"{tag}_{surah}_{ay}_s.wav"
        ok = _download_ayah_audio_for_reciter(surah, ay, rcfg, mp3)
        if not ok and not segs and not strict_rec:
            for fb in RECITER_ROTATION_ORDER:
                if fb != urec and _download_ayah_audio_for_reciter(surah, ay, RECITERS[fb], mp3):
                    urec, rcfg, ok = fb, RECITERS[fb], True; break
        if not ok:
            if segs:
                break
            raise RuntimeError(f"تعذر تحميل تلاوة {urec} للآية {surah}:{ay}")
        _run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp3), "-af", "silenceremove=start_periods=1:start_silence=0.06:start_threshold=-56dB,areverse,silenceremove=start_periods=1:start_silence=0.45:start_threshold=-58dB,areverse,aresample=44100", str(wc)], 60)
        dur = _get_dur(wc)
        if segs and cur_t >= min_acc and ((cur_t + dur) > max_cap or abs(target_dur - cur_t) <= abs(target_dur - (cur_t + dur))):
            wc.unlink(missing_ok=True); mp3.unlink(missing_ok=True); break
        _run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(wc), "-af", f"afade=t=in:st=0:d=0.03:curve=hsin,afade=t=out:st={max(0.0, dur - 0.12):.3f}:d=0.12:curve=hsin", str(ws)], 30)
        wc.unlink(missing_ok=True); ws.rename(wc); dur = _get_dur(wc)
        txt = _fetch_ayah_exact_quran_text(surah, ay)
        segs.append({"ayah": ay, "raw_text": txt, "start": cur_t, "end": cur_t + dur, "dur": dur, "wav": wc, "theme": _classify_ayah_theme(txt, def_th)})
        cur_t += dur; print(f"   📖 [{tag}] الآية {surah}:{ay} ({dur:.1f}ث)", flush=True)
        if cur_t >= target_dur - 4.0 and ay >= max_end:
            break
    return segs, urec


def _send_telegram(video_path: Path, caption: str):
    tok, cid = (os.getenv("TELEGRAM_BOT_TOKEN") or "").strip(), (os.getenv("TELEGRAM_CHAT_ID") or os.getenv("TELEGRAM_REPORT_CHAT_ID") or "").strip()
    if not tok or not cid:
        return
    with open(video_path, "rb") as vf:
        r = requests.post(f"https://api.telegram.org/bot{tok}/sendVideo", data={"chat_id": cid, "caption": caption[:1024], "supports_streaming": "true"}, files={"video": vf}, timeout=150)
    print(f"{'✅ تم إرسال' if (r.status_code == 200 and r.json().get('ok')) else '⚠️ تعذر إرسال'} {video_path.name}", flush=True)


def _assemble_variant(bmode: str, blbl: str, passage: dict, rec_k: str, auto_pick: bool, strict_rec: bool, args, work_dir: Path, out_mp4: Path, bank_state: dict, sfx_cache: dict, gemini: _GeminiPoolClient | None, ai_ctx: dict, u_urls: set, u_ids: set, u_fids: set, u_hashes: set, bank_md5s: set, state: dict, slot_k: str, excl_ids: set) -> dict:
    chosen, segs, final_rec = passage, [], rec_k
    for att in range(3):
        surah = chosen["surah"]; s_name, _ = _fetch_surah_info(surah); active_rec = rec_k
        if auto_pick:
            prevs = []
            for a_i in range(chosen["start"], min(chosen["start"] + 3, chosen["max_end"] + 1)):
                try:
                    prevs.append(_fetch_ayah_exact_quran_text(surah, a_i))
                except Exception:
                    break
            active_rec = _choose_reciter_via_gemini(chosen, prevs, gemini, rec_k)
        print(f"\n🕌 [{blbl}] {s_name} (من الآية {chosen['start']}) | القارئ: {RECITERS[active_rec]['name_ar']}", flush=True)
        segs, final_rec = _prepare_ayahs(surah, chosen["start"], chosen["max_end"], active_rec, args.target_dur, work_dir, chosen["category"], strict_rec, bmode)
        if args.surah or segs[-1]["end"] >= 36.0 or att == 2:
            break
        chosen = _pick_passage(args, state, slot_k, excl_ids | {chosen["id"]}); _save_daily_state(state)

    surah = chosen["surah"]; s_name, _ = _fetch_surah_info(surah); end_ay, tail_pad = segs[-1]["ayah"], 1.1
    total_dur = segs[-1]["end"] + tail_pad
    all_sub_plans = _plan_scenes_via_gemini(surah, s_name, segs, bank_state, gemini)
    for sg, sps in zip(segs, all_sub_plans):
        sg["theme"] = sps[0]["theme"]

    rec_wav = work_dir / f"{bmode}_rec.wav"
    _run(["ffmpeg", "-y", "-loglevel", "error", *[a for s in segs for a in ("-i", str(s["wav"]))], "-filter_complex", "".join(f"[{i}:a]" for i in range(len(segs))) + f"concat=n={len(segs)}:v=0:a=1,apad=pad_dur={tail_pad:.1f}[a]", "-map", "[a]", "-t", f"{total_dur:.3f}", str(rec_wav)], 60)

    timeline = []
    for s_idx, (sg, sub_list) in enumerate(zip(segs, all_sub_plans)):
        for sub_idx, pl in enumerate(sub_list):
            is_very_last = (s_idx == len(segs) - 1) and (sub_idx == len(sub_list) - 1)
            th, sdur = pl["theme"], pl["dur"] + (tail_pad if is_very_last else 0.0)
            nc = max(1, min(2, math.ceil(sdur / 7.2)))
            gt = min(7.4, max(4.8, (sdur / nc) + 0.5))
            clips = _fetch_unique_clips_for_ayah(pl, nc, work_dir, u_urls, u_ids, u_fids, u_hashes, bank_md5s, bank_state, sfx_cache, gemini, ai_ctx, not args.skip_bank, True, gt)
            fb_used = th
            if len(clips) < nc:
                # فقط الثيمات القريبة دلالياً بدون أي قفز عشوائي لثيمات مناقضة للمعنى!
                for fb in AYAH_SCENE_PROFILES[th].get("fallback_themes", []):
                    if fb != th:
                        got = _fetch_unique_clips_for_ayah({"ayah": pl["ayah"], "theme": fb, "audio_profile": pl["audio_profile"], "bank_tags": [], "stock_tag": AYAH_SCENE_PROFILES[fb]["bank_tags"][0], "gemini_planned_bank": True, "tafsir_brief": pl["tafsir_brief"], "stock_queries": AYAH_SCENE_PROFILES[fb]["stock_queries"], "forbidden_words": pl["forbidden_words"]}, nc - len(clips), work_dir, u_urls, u_ids, u_fids, u_hashes, bank_md5s, bank_state, sfx_cache, gemini, ai_ctx, not args.skip_bank, False, gt)
                        if got:
                            clips.extend(got); fb_used = fb
                        if len(clips) >= nc:
                            break
            if not clips:
                raise RuntimeError(f"تعذر توفير شرائح مطابقة للآية {surah}:{sg['ayah']} وفق الضوابط.")
            for cp, cs in clips:
                eff_th = fb_used if (not str(cs).startswith("ai:") and fb_used != th and len(clips) > 1) else th
                timeline.append({"path": cp, "dur": sdur / len(clips), "theme": eff_th, "audio_profile": pl.get("audio_profile") or AYAH_SCENE_PROFILES[eff_th].get("default_sfx", "none"), "brief": pl["tafsir_brief"], "src": cs})

    sfx_wav = _build_timeline_sfx(timeline, total_dur, work_dir, sfx_cache, gemini, bmode) if args.sfx_vol > 0 else None
    hdr_png, logo_png = work_dir / f"{bmode}_hdr.png", work_dir / f"{bmode}_logo.png"
    has_hdr = _render_header_png(f"{s_name} ({_ar_digits(chosen['start'])}-{_ar_digits(end_ay)})", RECITERS[final_rec]["name_ar"], hdr_png)
    has_logo = _build_brand_logo_png(bmode, logo_png)
    cards = [c for sg in segs for c in _split_long_ayah_visuals(sg["raw_text"], sg["ayah"], sg["start"], sg["end"])]

    inputs, next_i, sfx_i = ["-i", str(rec_wav)], 1, -1
    if sfx_wav and sfx_wav.exists():
        inputs.extend(["-i", str(sfx_wav)]); sfx_i = next_i; next_i += 1
    xf_d = min(0.35, min(t["dur"] for t in timeline) * 0.25) if len(timeline) > 1 else 0.0
    fc, vlbls = [], []
    for ti, ts in enumerate(timeline):
        ini, nd, cd = next_i, ts["dur"] + (0.0 if ti == len(timeline) - 1 else xf_d), _get_dur(ts["path"]); next_i += 1
        sf, iopt = ("", ["-t", f"{nd + 0.15:.3f}"]) if cd >= nd + 0.05 else ((f"setpts={(nd + 0.08) / max(0.5, cd):.4f}*PTS,", []) if nd <= cd * 1.65 else ("", ["-stream_loop", "-1", "-t", f"{nd + 0.15:.3f}"]))
        inputs.extend([*iopt, "-i", str(ts["path"])])
        grade = _G_LIFT if str(ts["src"]).startswith(("ai:", "bank:")) else AYAH_SCENE_PROFILES[ts["theme"]]["grade"]
        fc.append(f"[{ini}:v]{sf}trim=0:{nd:.3f},setpts=PTS-STARTPTS,scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,{grade},fps=24,settb=AVTB,setsar=1,format=yuv420p[v{ti}];")
        vlbls.append(f"v{ti}")
    cur_v = vlbls[0]
    if len(vlbls) > 1:
        off = timeline[0]["dur"]
        for k in range(1, len(vlbls)):
            ol = "rawv" if k == len(vlbls) - 1 else f"xf{k}"
            fc.append(f"[{cur_v}][{vlbls[k]}]xfade=transition=fade:duration={xf_d:.3f}:offset={off:.3f}[{ol}];"); cur_v, off = ol, off + timeline[k]["dur"]
    for ok_f, op, ol in ((has_hdr, hdr_png, "vhdr"), (has_logo, logo_png, "vlog")):
        if ok_f:
            inputs.extend(["-loop", "1", "-t", f"{total_dur:.3f}", "-i", str(op)]); fc.append(f"[{cur_v}][{next_i}:v]overlay=0:0:shortest=1[{ol}];"); cur_v = ol; next_i += 1
    for ci, cd in enumerate(cards):
        sp = work_dir / f"{bmode}_sub_{ci}.png"
        if _render_ayah_subtitle_png(cd["text"], sp):
            inputs.extend(["-loop", "1", "-t", f"{total_dur:.3f}", "-i", str(sp)]); fc.append(f"[{cur_v}][{next_i}:v]overlay=0:0:enable='between(t,{cd['start']:.3f},{cd['end']:.3f})':shortest=1[vs{ci}];"); cur_v = f"vs{ci}"; next_i += 1

    sv = max(0.0, min(0.45, args.sfx_vol))
    fade_a_st = max(0.0, total_dur - 1.25)
    fade_v_st = max(0.0, total_dur - 0.55)
    if sfx_i >= 0 and sv > 0:
        fc.append(f"[0:a]loudnorm=I=-14:TP=-1.5:LRA=11,volume=1.0[recit];[{sfx_i}:a]atrim=0:{total_dur:.3f},asetpts=PTS-STARTPTS,volume={sv:.2f}[sfx];[recit][sfx]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95,afade=t=out:st={fade_a_st:.3f}:d=1.20:curve=hsin[aout];")
    else:
        fc.append(f"[0:a]loudnorm=I=-14:TP=-1.5:LRA=11,alimiter=limit=0.95,afade=t=out:st={fade_a_st:.3f}:d=1.20:curve=hsin[aout];")
    fc.append(f"[{cur_v}]fade=t=out:st={fade_v_st:.3f}:d=0.55,format=yuv420p[vout]")

    print(f"🎬 [{blbl}] جاري المونتاج ({len(timeline)} مشهد متطابق مع التفسير والتلاوة)...", flush=True)
    _run(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", "".join(fc), "-map", "[vout]", "-map", "[aout]", "-t", f"{total_dur:.3f}", "-c:v", "libx264", "-preset", "medium", "-crf", "25", "-maxrate", "950k", "-bufsize", "1900k", "-movflags", "+faststart", "-fps_mode", "cfr", "-c:a", "aac", "-b:a", "96k", "-ar", "44100", str(out_mp4)], 360)
    mb = out_mp4.stat().st_size / (1024 * 1024)
    cap = f"📖 {s_name} (الآيات {chosen['start']}–{end_ay})\n🎙️ بصوت القارئ: {RECITERS[final_rec]['name_ar']}\n🏷️ الشعار: {blbl}\n⏱ المدة: {total_dur:.1f}ث | 🎞️ {len(timeline)} مشهد متطابق للتفسير | 📦 {mb:.1f} MB\n{'🔊 مؤثرات طبيعية نقية 10%' if sfx_wav else '🔇 تلاوة صافية خشوعاً'} | 🔥 {' • '.join(dict.fromkeys(s['theme'] for s in segs))}\n\n{_CFG_HASHTAGS}"
    print(f"✅ تم إنتاج [{blbl}] ({total_dur:.1f}ث | {mb:.1f} MB): {out_mp4}", flush=True)
    _send_telegram(out_mp4, cap)
    return {"date": datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M"), "variant": bmode, "passage_id": chosen["id"], "surah": surah, "ayahs": f"{chosen['start']}-{end_ay}", "reciter": final_rec, "clips_count": len(timeline), "duration": round(total_dur, 1)}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--preset", default="auto"); p.add_argument("--reciter", default="auto"); p.add_argument("--surah", type=int, default=0); p.add_argument("--start-ayah", type=int, default=0)
    p.add_argument("--target-dur", type=float, default=60.0); p.add_argument("--sfx-vol", type=float, default=0.10); p.add_argument("--skip-bank", action="store_true")
    p.add_argument("--out-prefix", default="daily_quran_reel"); p.add_argument("--out", default=""); args = p.parse_args()

    state, gemini = _load_daily_state(), _GeminiPoolClient()
    deapi_k = (os.getenv("DEAPI_API_KEY") or os.getenv("DEAPI_KEY") or "").strip()
    hf_toks = api_bank_worker._parse_hf_tokens() if api_bank_worker else []
    ai_ctx = {"enabled": bool(api_bank_worker and (deapi_k or hf_toks)), "deapi_key": deapi_k, "hf_tokens": hf_toks, "exhausted_tokens": set(), "dead_spaces": set(), "drawn": 0, "max_draws": 12, "t0": time.time()}
    print(f"🤖 مفاتيح Gemini: {len(gemini.keys)} | 🎨 الرسم: {'مفعل' if ai_ctx['enabled'] else 'معطل'} (deAPI={bool(deapi_k)}, HF×{len(hf_toks)}) | 🔊 نسبة المؤثرات: {int(args.sfx_vol*100)}%", flush=True)

    auto_rec = not (args.reciter and args.reciter != "auto" and args.reciter in RECITERS)
    if not auto_rec:
        malak_rec = args.reciter
    else:
        ri = int(state.get("reciter_idx", 0)) % len(RECITER_ROTATION_ORDER); malak_rec = RECITER_ROTATION_ORDER[ri]; state["reciter_idx"] = (ri + 1) % len(RECITER_ROTATION_ORDER)
    pm = _pick_passage(args, state, "used_passages")
    ph = _pick_passage(args, state, "used_passages_hawqala", {pm["id"]})
    _save_daily_state(state)

    bank_state, bank_md5s, bank_stock_ids = {"clips": {}}, set(), set()
    if not args.skip_bank and telegram_bank is not None:
        try:
            telegram_bank.sync_from_bot_updates(prune_deleted=True); bank_state = telegram_bank.load_bank_state()
            _, bank_md5s, bank_stock_ids = telegram_bank.get_used_media_fingerprints()
            print(f"📦 بنك تلجرام: {len(bank_state.get('clips', {}))} وسم | {len(bank_md5s)} بصمة مخزنة.", flush=True)
        except Exception as e:
            print(f"⚠️ تعذر مزامنة البنك: {e}", flush=True)

    prefix, out_dir, work_dir = (Path(args.out).stem if args.out else args.out_prefix), (Path(args.out).parent if args.out else Path(".")), Path(tempfile.mkdtemp(prefix="quran_daily_"))
    out_dir.mkdir(parents=True, exist_ok=True)
    try:
        uu, ui = set(), set(bank_stock_ids)
        uf, uh, sc = set(state.get("used_fids", [])), set(state.get("used_hashes", [])), {}
        h1 = _assemble_variant("malak", CHANNEL_NAME_AR, pm, malak_rec, auto_rec, False, args, work_dir, out_dir / f"{prefix}_malak.mp4", bank_state, sc, gemini, ai_ctx, uu, ui, uf, uh, bank_md5s, state, "used_passages", set())
        h2 = _assemble_variant("hawqala", f"{HAWQALA_TEXT_AR} 🌖", ph, "muaiqly", False, True, args, work_dir, out_dir / f"{prefix}_hawqala.mp4", bank_state, sc, gemini, ai_ctx, uu, ui, uf, uh, bank_md5s, state, "used_passages_hawqala", {h1["passage_id"]})
        st = _load_daily_state()
        st["history"] = (st["history"] + [h1, h2])[-80:]
        st["used_fids"] = (st.get("used_fids", []) + sorted(uf))[-240:]
        st["used_hashes"] = (st.get("used_hashes", []) + sorted(uh))[-300:]
        _save_daily_state(st)
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)
        if api_bank_worker is not None:
            shutil.rmtree(api_bank_worker.WORK_DIR, ignore_errors=True)


if __name__ == "__main__":
    main()
```

---
اكتب **"تم"** لإرسال **الملف (5 من 5): ملفي الـ GitHub Actions Workflows + نصيحة مهمة عند التشغيل الأول لتصفير الشرائح القديمة السيئة**.
1:55 PM
بارك الله فيك. إليك الملف (5 من 5) مقسماً إلى ملفي الـ Workflow بوضوح تام:
أولاً: ملف Workflow مصنع الشرائح المباشر (مثلاً .github/workflows/api_bank_factory.yml)
Yaml
ثانياً: ملف Workflow الريل القرآني اليومي (مثلاً .github/workflows/daily_quran_reel.yml)
Yaml
ثالثاً: خطوات مهمة بعد استبدال الملفات
تنظيف القديم: إذا كان في قناة تلجرام شرائح قديمة رسمها سيئ أو صوتها غير متطابق، احذفها من القناة (والكود الآن يحذف سجلها تلقائياً عند المزامنة)، أو شغّل مصنع الشرائح أول مرة مع تفعيل rebuild_wrath: true أو reset_bank: true إذا أردت البدء نظيفاً تماماً.
تجربة فورية للتحقق من المطابقة الحرفية: شغّل ريل قرآني يومي يدوياً واختر مثلاً:
surah: 54, start_ayah: 1 (سورة القمر: انشقاق القمر + الطوفان).
أو surah: 69, start_ayah: 25 (الحاقة: السلاسل والغسلين).
أو surah: 2, start_ayah: 60 (البقرة: تفجّر الاثنتي عشرة عيناً من الحجر).
وسترى في سجل التشغيل كيف يقرأ السكربت تفسير ابن كثير والسعدي أولاً، ثم يستنبط المشهد الحرفي، ثم يفحص الصورة والفيديو والصوت قبل الاعتماد.
وفقك الله وبارك في عملك وجعله خالصاً لوجهه الكريم.
1:55 PM
·
20.7s
ارجع ارسلي هاد الملف لانو قطع
scripts/daily_quran_reel.py
2:00 PM
Model 2:00 PM

Thought
أبشر يا أخي، إليك ملف **`scripts/daily_quran_reel.py`** كاملاً ومضغوطاً برمجياً دون حذف أي ميزة أو شرط (تفسير ابن كثير والسعدي والبغوي، الفحص البصري المزدوج، الفحص السمعي الطبيعي، وضوابط النهج السلفي) حتى يصلك كاملاً من السطر الأول إلى السطر الأخير بدون أي انقطاع:

```python
#!/usr/bin/env python3
"""scripts/daily_quran_reel.py — محرك الريل القرآني بالنهج السلفي: تفسير ابن كثير والسعدي + رسم مطابق 100% + فحص بصري وسمعي مزدوج."""
from __future__ import annotations

import argparse, base64, datetime, hashlib, html, io, json, math, os, random, re, shutil, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import requests

_REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_REPO_ROOT))
sys.path.insert(0, str(_REPO_ROOT / "scripts"))
os.environ.setdefault("HF_HARD_TIMEOUT_SEC", "105")

try:
    import telegram_bank
except Exception:
    telegram_bank = None
try:
    import bank_manifest
except Exception:
    bank_manifest = None
try:
    import api_bank_worker
except Exception:
    api_bank_worker = None
try:
    from config import PIXABAY_KEY as _CFG_PIXABAY_KEY, FREESOUND_API_KEY as _CFG_FREESOUND_KEY, HASHTAGS as _CFG_HASHTAGS
except Exception:
    _CFG_PIXABAY_KEY, _CFG_FREESOUND_KEY, _CFG_HASHTAGS = "", "", "#إسلاميات #قرآن #تلاوة #قرآن_كريم #ملاك_المعرفة"
try:
    from filters_loader import is_safe_tag as _repo_is_safe_tag
except Exception:
    _repo_is_safe_tag = None

UA_HEADER = {"User-Agent": "MalakAlMarifa/9.5 (https://github.com/qamarsyria/malak-factory)"}
DAILY_STATE_FILE = _REPO_ROOT / "state" / "quran_daily_state.json"
GEMINI_CATALOG_FILE = _REPO_ROOT / "state" / "gemini_bank_catalog.json"
CHANNEL_NAME_AR = os.getenv("CHANNEL_BRAND_AR", "ملاك المعرفة").strip()
HAWQALA_TEXT_AR = "لا حول ولا قوة إلا بالله"
_TAFSIR_SURAH_CACHE: dict[tuple[str, int], dict[int, str]] = {}

RECITERS: dict[str, dict] = {
    "dussary": {"name_ar": "ياسر الدوسري", "voice_style": "للآيات المرعبة والعذاب وجهنم والقيامة والزلازل والصواعق", "folders": ["Yasser_Ad-Dussary_128kbps"], "quran_com_id": 97, "alquran_cloud": "ar.yaseraldossary"},
    "abdulbasit": {"name_ar": "عبد الباسط عبد الصمد", "voice_style": "للآيات المطمئنة والرحمة والجنة والخشوع والسكينة", "folders": ["Abdul_Basit_Murattal_192kbps", "Abdul_Basit_Murattal_64kbps", "Abdul_Basit_Mujawwad_128kbps"], "quran_com_id": 1, "alquran_cloud": "ar.abdulbasitmurattal"},
    "sudais": {"name_ar": "عبد الرحمن السديس", "voice_style": "للآيات المطمئنة والعظة وعظمة الخالق والرجاء", "folders": ["Abdurrahmaan_As-Sudais_192kbps", "Abdurrahmaan_As-Sudais_64kbps"], "quran_com_id": 3, "alquran_cloud": "ar.abdurrahmaansudais"},
    "qatami": {"name_ar": "ناصر القطامي", "voice_style": "لسير الأنبياء والقصص القرآنية والابتلاء والتأمل", "folders": ["Nasser_Alqatami_128kbps"], "quran_com_id": None, "alquran_cloud": None},
    "muaiqly": {"name_ar": "ماهر المعيقلي", "voice_style": "لسير الأنبياء والقصص والخشوع والطمأنينة", "folders": ["MaherAlMuaiqly128kbps", "Maher_Al_Muaiqly_64kbps"], "quran_com_id": None, "alquran_cloud": "ar.mahermuaiqly"},
}
RECITER_ROTATION_ORDER = ["dussary", "qatami", "abdulbasit", "sudais", "muaiqly"]
TORMENT_BANK_TAGS = {"islamic_hellfire_black_darkness", "islamic_hellfire_sparks_smoke", "islamic_hellfire_chains_abyss", "islamic_hellfire_faces_tar", "islamic_hellfire_zaqqum_boiling", "islamic_hellfire_gates_zamharir", "islamic_yajuj_majuj_swarm", "islamic_pharaoh_army_drowning", "islamic_qarun_swallowed_earth", "islamic_sirat_bridge_light"}

QURAN_PASSAGES = [
    {"id": r[0], "category": r[1], "surah": r[2], "start": r[3], "max_end": r[4]} for r in [
        ("thunder_13_12", "thunder", 13, 12, 18), ("hellfire_67_6", "hellfire", 67, 6, 14), ("haqqah_69_13", "earthquake", 69, 13, 37),
        ("takwir_81_1", "cosmos", 81, 1, 19), ("infitar_82_1", "cosmos", 82, 1, 19), ("inshiqaq_84_1", "cosmos", 84, 1, 19),
        ("naba_78_17", "hellfire", 78, 17, 30), ("ghashiyah_88_1", "hellfire", 88, 1, 16), ("dukhan_44_43", "hellfire", 44, 43, 56),
        ("saffat_37_62", "hellfire", 37, 62, 74), ("ibrahim_14_42", "hellfire", 14, 42, 52), ("hajj_22_1", "earthquake", 22, 1, 7),
        ("hajj_22_19", "hellfire", 22, 19, 25), ("haqqah_69_4", "wind", 69, 4, 14), ("buruj_85_1", "hellfire", 85, 1, 16),
        ("muddathir_74_26", "hellfire", 74, 26, 38), ("waqiah_56_41", "hellfire", 56, 41, 59), ("maarij_70_8", "cosmos", 70, 8, 21),
        ("mursalat_77_8", "cosmos", 77, 8, 24), ("mursalat_77_29", "hellfire", 77, 29, 40), ("naml_27_87", "earthquake", 27, 87, 93),
        ("fatir_35_36", "hellfire", 35, 36, 41), ("fussilat_41_13", "thunder", 41, 13, 22), ("yasin_36_49", "earthquake", 36, 49, 58),
        ("hud_11_40", "stories", 11, 40, 46), ("qamar_54_11", "rain", 54, 11, 22), ("araf_7_133", "flood", 7, 133, 138),
        ("qasas_28_78", "stories", 28, 78, 84), ("shuara_26_61", "stories", 26, 61, 69), ("anbiya_21_68", "stories", 21, 68, 75),
        ("anbiya_21_83", "stories", 21, 83, 90), ("kahf_18_94", "stories", 18, 94, 102), ("rahman_55_46", "paradise", 55, 46, 61),
        ("insan_76_11", "paradise", 76, 11, 22), ("waqiah_56_10", "paradise", 56, 10, 26), ("hashr_59_21", "paradise", 59, 21, 24),
        ("zumar_39_53", "paradise", 39, 53, 59), ("fajr_89_27", "paradise", 89, 27, 30),
    ]
]

QURAN_CONCEPT_LEXICON: list[tuple[tuple[str, ...], str]] = [
    (("انشق القمر", "قمر", "اقتربت الساعه"), "Bukhari/Muslim: Moon split into two halves above Makkah so Mount Hira summit was seen right between the two halves."),
    (("حطمه", "موصده", "عمد ممدده"), "Al-Hutamah: iron vault gates locked behind glowing red-hot iron pillars over crushing inferno flames."),
    (("سعير", "لظي", "شواظ"), "As-Sa'ir/Laza: roaring dark-crimson and amber flames leaping past obsidian cliffs with castle-sized sparks."),
    (("سقر", "هاويه", "قعر"), "Saqar/Hawiyah: bottomless superheated volcanic chasm with cracked molten basalt walls and fierce firelight."),
    (("جهنم", "جحيم", "نار", "يحموم", "زقوم", "مهل", "قطران", "حميم", "سلاسل", "اغلال"), "Hellfire: burned black yet illuminated by crimson firelight, hideous charred disbelievers in boiling tar garments bound in 70-cubit glowing iron chains, thorny Zaqqum tree with devil-head fruits, boiling Muhl oil, Yahmum smoke."),
    (("فردوس", "جنه", "جنات", "عدن", "نعيم", "ماوي", "كوثر", "تسنيم", "سدره"), "Sahih Paradise: palaces of alternating gold/silver bricks, crystal rivers flowing on emerald surface (no deep ditches) lined with pearls/rubies beneath shade trees; Sidrat al-Muntaha tree — STRICTLY ZERO humans or angels."),
    (("عهن منفوش", "دكت", "نسفت", "سيرت", "زلزل"), "Mountains crumbling into powder/carded wool clouds; earth splitting open."),
    (("ورده كالدهان", "انشقت", "كورت", "انكدرت", "انتثرت"), "Sky splitting like crimson molten oil; sun dimming; stars darkening/scattering."),
    (("اعجاز نخل", "خاويه"), "Uprooted hollow date-palm trunks strewn across storm-swept sand."),
    (("سفينه", "فلك", "موج كالجبال", "الواح ودسر"), "Noah's Ark: huge bare ancient wooden ship of oak planks and nails (ZERO flags/banners) on mountain-high storm waves."),
    (("سدين", "زبر الحديد", "قطرا", "ردم", "ياجوج ومأجوج"), "Dhul-Qarnayn iron-block barrier fused with molten copper between two mountains; Yajuj/Majuj swarming from every slope."),
    (("اثنتا عشره عينا", "تفجرت", "تنبجس", "عين", "عيون", "ينبوع", "مغتسل بارد"), "Pure natural water spring gushing directly out of barren desert rock/sand (ZERO humans)."),
    (("فانفلق", "طود", "يبسا", "البحر", "يم"), "Musa Sea Parting: completely DRY firm corridor (yabasan) between two vertical towering ocean walls — or drowning Pharaoh's armored army."),
    (("بردا وسلاما", "ابراهيم"), "Ibrahim Fire (Ibn Kathir): roaring fire pit cooling into calm harmless cool white mist over grey ashes (NO rose-garden myth, NO humans)."),
    (("كهف", "باسط ذراعيه", "الوصيد"), "Cave Sleepers: sunbeams slanting past rocky desert cave mouth; brown guard dog stretching forelegs flat at threshold; ZERO humans."),
    (("نخله", "سريا", "رطب"), "Maryam Palm: solitary desert date palm dropping fresh ripe dates over a small crystal brook (sariy) beneath its roots; ZERO humans."),
]

_G_CLEAR = "unsharp=5:5:0.5:3:3:0.2,eq=contrast=1.08:brightness=0.01:gamma=1.10:saturation=1.16,vignette=PI/6.0"
_G_LIFT = "unsharp=5:5:0.4:3:3:0.2,eq=contrast=1.04:brightness=0.05:gamma=1.18:saturation=1.10"

AYAH_SCENE_PROFILES: dict[str, dict] = {
    "hellfire": {"triggers": "جهنم نار جحيم سعير سقر لظي حطمه زقوم حميم غساق سموم يحموم مهل قطران شواظ وقود شرر تصلي عذاب سلاسل اغلال مقامع شهيق تغيظ تلفح افئده موصده موقد خزنه نحاس تغلي كالحون هاويه".split(), "bank_tags": ["islamic_hellfire_black_darkness", "islamic_hellfire_chains_abyss", "islamic_hellfire_faces_tar", "islamic_hellfire_sparks_smoke", "islamic_hellfire_zaqqum_boiling", "islamic_hellfire_gates_zamharir", "islamic_hellfire_warning", "islamic_okhdood_trench"], "fallback_themes": ["volcano", "earthquake", "thunder"], "stock_queries": ["wildfire smoke", "fire embers dark", "lava eruption"], "required_tags": {"fire", "flame", "flames", "lava", "magma", "inferno", "wildfire", "burning", "ember", "embers", "eruption", "volcano", "smoke"}, "forbidden_tags": {"candle", "birthday", "wedding", "fireplace", "bbq", "kitchen", "stove", "match", "lighter", "abstract", "confetti", "firework", "sparkler", "neon", "lamp", "lantern", "campfire", "bonfire", "fuji", "snow", "winter", "ice", "tourist", "flower", "rose", "garden", "sunrise", "sunset"}, "allow_uncategorized_pixabay": True, "sfx_queries": ["wildfire field recording", "fire crackling natural", "forest fire roar"], "sfx_required": {"fire", "flame", "flames", "inferno", "wildfire", "blaze", "burning", "crackling"}, "sfx_forbidden": {"bird", "birds", "chirp", "water", "river", "stream", "rain", "ocean", "sea", "wave", "waterfall", "frog", "cricket", "campfire", "bonfire", "fireplace", "kitchen", "candle", "wind", "synth", "drone", "ai"}, "wiki_cats": ["Category:Sounds of burning"], "spectral_mode": "fire_low", "sfx_post_af": "lowpass=f=1800,bass=g=4:f=80", "grade": f"{_G_CLEAR},colorbalance=rs=0.05:gs=-0.02:bs=-0.04", "is_wrath": True, "default_sfx": "hellfire"},
    "volcano": {"triggers": "بركان حمم شواظ نحاس".split(), "bank_tags": ["islamic_volcano_eruption", "world_volcano_canyon"], "fallback_themes": ["hellfire", "earthquake"], "stock_queries": ["lava eruption", "molten lava", "volcano eruption"], "required_tags": {"lava", "volcano", "volcanic", "magma", "eruption"}, "forbidden_tags": {"fuji", "snow", "winter", "tourist", "flower"}, "allow_uncategorized_pixabay": True, "sfx_queries": ["volcano eruption real", "lava eruption field recording"], "sfx_required": {"volcano", "volcanic", "lava", "magma", "eruption"}, "sfx_forbidden": {"bird", "birds", "water", "ocean", "rain", "wind", "synth", "drone", "ai"}, "wiki_cats": [], "spectral_mode": "deep_rumble", "sfx_post_af": "lowpass=f=700,bass=g=6:f=65", "grade": _G_CLEAR, "is_wrath": True, "default_sfx": "volcano"},
    "thunder": {"triggers": "رعد برق صاعق صواعق صيح".split(), "bank_tags": ["islamic_thunderstorm_saiqah", "world_rainy_mist"], "fallback_themes": ["rain", "wind"], "stock_queries": ["lightning storm", "thunderstorm clouds", "lightning night"], "required_tags": {"lightning", "thunder", "thunderstorm", "bolt", "storm", "clouds"}, "forbidden_tags": {"city", "skyline", "building", "traffic", "highway", "airplane", "neon", "abstract", "particle"}, "allow_uncategorized_pixabay": False, "sfx_queries": ["thunderclap field recording", "thunderstorm natural", "real thunder"], "sfx_required": {"thunder", "thunderclap", "thunderstorm", "lightning"}, "sfx_forbidden": {"bird", "birds", "chirp", "tweet", "gentle", "nature", "forest", "chime", "city", "traffic", "cricket", "frog", "synth", "ai"}, "wiki_cats": ["Category:Audio files of thunder"], "spectral_mode": "deep_rumble", "sfx_post_af": "lowpass=f=1400,bass=g=4:f=80", "grade": f"{_G_CLEAR},colorbalance=rs=-0.03:gs=0.00:bs=0.05", "is_wrath": True, "default_sfx": "thunder"},
    "rain": {"triggers": "مطر منهمر ودق غمام سيل امطرنا غيث".split(), "bank_tags": ["world_rainy_mist", "islamic_thunderstorm_saiqah"], "fallback_themes": ["thunder", "flood"], "stock_queries": ["heavy rain", "rainstorm forest", "dark rain clouds", "pouring rain"], "required_tags": {"rain", "rainstorm", "rainy", "downpour", "raindrops", "storm", "clouds"}, "forbidden_tags": {"umbrella", "window", "car", "traffic", "city", "street", "coffee", "indoor", "glass"}, "allow_uncategorized_pixabay": False, "sfx_queries": ["heavy rain field recording", "rainstorm outdoor", "pouring rain real"], "sfx_required": {"rain", "rainfall", "rainstorm", "downpour", "pouring"}, "sfx_forbidden": {"bird", "birds", "chirp", "forest", "morning", "umbrella", "car", "traffic", "indoor", "window", "gentle", "synth", "ai"}, "wiki_cats": ["Category:Sounds of rain"], "spectral_mode": "broad_clean", "sfx_post_af": "lowpass=f=3800", "grade": _G_CLEAR, "is_wrath": True, "default_sfx": "rain"},
    "wind": {"triggers": "ريح صرصر عاتيه عاصف حاصب حجاره سجيل عقيم رماد اعصار هبوب ثلج جراد نخل اعجاز خاويه".split(), "bank_tags": ["islamic_super_tornado_hurricane", "islamic_sandstorm_sarsar", "islamic_blizzard_hailstorm", "islamic_hud_wind", "islamic_yajuj_majuj_swarm"], "fallback_themes": ["thunder", "earthquake"], "stock_queries": ["tornado storm", "sandstorm desert", "palm trees wind"], "required_tags": {"tornado", "hurricane", "cyclone", "sandstorm", "dust", "blizzard", "wind", "storm", "twister", "palm", "desert"}, "forbidden_tags": {"turbine", "windmill", "kite", "beach", "umbrella", "city", "traffic", "house", "roof"}, "allow_uncategorized_pixabay": True, "sfx_queries": ["howling wind field recording", "desert wind natural", "strong wind storm"], "sfx_required": {"wind", "gale", "howl", "howling", "hurricane", "tornado", "blizzard", "sandstorm"}, "sfx_forbidden": {"bird", "birds", "chirp", "water", "rain", "chime", "forest", "pine", "leaves", "synth", "drone", "ai"}, "wiki_cats": ["Category:Recordings of wind"], "spectral_mode": "deep_rumble", "sfx_post_af": "lowpass=f=1200", "grade": _G_CLEAR, "is_wrath": True, "default_sfx": "wind"},
    "earthquake": {"triggers": "زلزل زلزال دكت دكا رجه رجف بست نسفت سيرت عهن جبال خسف تشقق تصعد مدت قبور بعثرت اثقال قارعه طامه صاخه حاقه تنهار دمار".split(), "bank_tags": ["islamic_earthquake_earth_split", "islamic_mountains_crumbling", "islamic_qarun_swallowed_earth", "islamic_kingdom_ruins_collapse", "islamic_lut_upside_stones"], "fallback_themes": ["volcano", "thunder"], "stock_queries": ["avalanche mountain", "rockslide cliff", "cracked canyon", "desert rocks dust"], "required_tags": {"avalanche", "rockslide", "landslide", "earthquake", "cracked", "rocks", "mountain", "canyon", "collapse"}, "forbidden_tags": {"ski", "snowboard", "climber", "hiker", "road", "car", "excavator", "construction", "fuji", "tourist", "wave", "waves", "ocean", "sea", "beach", "surf", "coast", "sailboat"}, "allow_uncategorized_pixabay": True, "sfx_queries": ["rockslide field recording", "avalanche rocks real", "landslide rocks"], "sfx_required": {"earthquake", "avalanche", "rockslide", "landslide", "rocks", "rumble"}, "sfx_forbidden": {"bird", "birds", "chirp", "water", "rain", "ocean", "river", "stream", "waterfall", "forest", "nature", "splash", "steam", "synth", "drone", "ai", "boom"}, "wiki_cats": [], "spectral_mode": "deep_rumble", "sfx_post_af": "lowpass=f=550,bass=g=6:f=60", "grade": _G_CLEAR, "is_wrath": True, "default_sfx": "earthquake"},
    "flood": {"triggers": "بحار بحر سجرت فجرت طوفان موج غرق اغرقنا سفينه جري تبتلع يغيض اليم عرم فرعون".split(), "bank_tags": ["islamic_ark_flood", "islamic_tsunami_boiling_seas", "islamic_pharaoh_army_drowning", "islamic_sea_parting", "islamic_saba_gardens_dam", "world_ocean_night"], "fallback_themes": ["rain", "thunder"], "stock_queries": ["stormy ocean waves", "dark ocean waves", "raging river flood", "tsunami wave"], "required_tags": {"tsunami", "wave", "waves", "ocean", "sea", "flood", "storm", "water"}, "forbidden_tags": {"surfer", "surfing", "boat", "yacht", "cruise", "ship", "beach", "resort", "bikini", "swim", "pool", "calm", "sunny"}, "allow_uncategorized_pixabay": False, "sfx_queries": ["ocean waves field recording", "storm sea waves real"], "sfx_required": {"ocean", "wave", "waves", "sea", "surf", "tsunami", "flood"}, "sfx_forbidden": {"bird", "birds", "gull", "seagull", "chirp", "fire", "rain", "fountain", "stream", "brook", "sink", "toilet", "synth", "ai"}, "wiki_cats": [], "spectral_mode": "ocean_surf", "sfx_post_af": "lowpass=f=2400,bass=g=4:f=90", "grade": f"{_G_CLEAR},colorbalance=rs=-0.03:gs=0.00:bs=0.05", "is_wrath": True, "default_sfx": "flood"},
    "water_spring": {"triggers": "عين عيون ينبوع تفجرت انبجست مغتسل سري نبع زمزم نهر كوثر تسنيم سلسبيل".split(), "bank_tags": ["islamic_musa_twelve_springs", "islamic_ayyub_healing_spring", "islamic_desert_spring", "world_desert_oasis", "world_calm_river"], "fallback_themes": ["paradise", "rain"], "stock_queries": ["desert spring water", "flowing stream rocks", "mountain creek"], "required_tags": {"spring", "stream", "creek", "river", "water", "oasis"}, "forbidden_tags": {"city", "pool", "fountain", "sink", "bathtub", "beach", "bikini", "tourist"}, "allow_uncategorized_pixabay": False, "sfx_queries": ["brook stream field recording", "gentle river flowing water", "forest creek real"], "sfx_required": {"stream", "brook", "creek", "river", "spring", "water"}, "sfx_forbidden": {"bird", "birds", "chirp", "frog", "cricket", "fire", "volcano", "city", "traffic", "crowd", "ocean", "sea", "toilet", "sink", "tap", "synth", "ai"}, "wiki_cats": ["Category:Sounds of rivers and streams"], "spectral_mode": "broad_clean", "sfx_post_af": "lowpass=f=3200", "grade": "unsharp=5:5:0.5:3:3:0.2,eq=contrast=1.06:brightness=0.02:saturation=1.15", "is_wrath": False, "default_sfx": "water_spring"},
    "waterfall": {"triggers": "شلال تدفق".split(), "bank_tags": ["world_crystal_waterfall"], "fallback_themes": ["water_spring", "paradise"], "stock_queries": ["waterfall forest", "crystal waterfall"], "required_tags": {"waterfall", "cascade"}, "forbidden_tags": {"city", "park", "tourist", "road"}, "allow_uncategorized_pixabay": False, "sfx_queries": ["waterfall field recording", "real waterfall nature"], "sfx_required": {"waterfall", "cascade"}, "sfx_forbidden": {"bird", "birds", "chirp", "frog", "cricket", "fire", "city", "traffic", "synth", "ai"}, "wiki_cats": ["Category:Audio files of waterfalls"], "spectral_mode": "broad_clean", "sfx_post_af": "lowpass=f=3400", "grade": "unsharp=5:5:0.5:3:3:0.2,eq=contrast=1.06:brightness=0.02:saturation=1.15", "is_wrath": False, "default_sfx": "waterfall"},
    "birds": {"triggers": "طير ابابيل هدهد سلوى طيور".split(), "bank_tags": ["islamic_ababil_elephant", "story_hoopoe_flight", "islamic_ibrahim_birds_four_hills"], "fallback_themes": ["wind", "paradise"], "stock_queries": ["flock birds flying sky", "wild birds desert"], "required_tags": {"bird", "birds", "flock", "flying"}, "forbidden_tags": {"cage", "pet", "city", "building"}, "allow_uncategorized_pixabay": False, "sfx_queries": ["birds flock field recording", "wild songbirds outdoor"], "sfx_required": {"bird", "birds", "songbird", "songbirds", "flock"}, "sfx_forbidden": {"fire", "hell", "volcano", "earthquake", "thunder", "city", "traffic", "car", "crowd", "synth", "ai"}, "wiki_cats": [], "spectral_mode": "broad_clean", "sfx_post_af": "anull", "grade": _G_CLEAR, "is_wrath": False, "default_sfx": "birds"},
    "cosmos": {"triggers": "سماء سماوات شمس قمر نجوم كواكب كورت انكدرت انفطرت انتثرت انشقت كشطت طمست فرجت بروج صور نفخ افلاك ليل فلق ظلم فزع".split(), "bank_tags": ["islamic_moon_splitting", "islamic_cosmic_explosion", "islamic_stars_planets_collision", "islamic_solar_flare_collapse", "islamic_quran_night_qadr", "world_starry_aurora"], "fallback_themes": ["thunder", "earthquake"], "stock_queries": ["milky way night", "deep space stars", "night mountains moon", "aurora night sky"], "required_tags": {"space", "galaxy", "nebula", "supernova", "asteroid", "meteor", "sun", "planet", "cosmos", "stars", "aurora", "milky", "night", "sky", "moon"}, "forbidden_tags": {"astronaut", "rocket", "satellite", "iss", "spaceship", "ufo", "sci-fi", "hud", "interface", "diagram", "sdo", "nasa", "wavelength", "solar panel", "panel", "photovoltaic", "turbine", "windmill", "building", "city"}, "allow_uncategorized_pixabay": True, "sfx_queries": [], "sfx_required": set(), "sfx_forbidden": set(), "wiki_cats": [], "spectral_mode": "broad_clean", "sfx_post_af": "anull", "grade": _G_CLEAR, "is_wrath": True, "default_sfx": "none"},
    "stories": {"triggers": "نوح موسي فرعون ابراهيم ايوب يونس قارون ياجوج ماجوج سفينه الحوت السد صالح ثمود يوسف كهف مريم".split(), "bank_tags": ["islamic_ark_flood", "islamic_sea_parting", "islamic_pharaoh_army_drowning", "islamic_fire_to_roses", "islamic_ayyub_healing_spring", "islamic_yunus_whale_depths", "islamic_yajuj_majuj_swarm", "islamic_qarun_swallowed_earth", "islamic_dhul_qarnayn_iron_wall"], "fallback_themes": ["water_spring", "earthquake", "flood"], "stock_queries": ["desert mountains mist", "ancient canyon rocks", "stormy ocean waves"], "required_tags": {"desert", "ocean", "waves", "mountain", "valley", "storm", "river", "nature", "sky", "canyon", "rock", "sand"}, "forbidden_tags": {"city", "traffic", "car", "tourist", "resort", "bikini", "snake", "reptile", "insect", "garden", "flower"}, "allow_uncategorized_pixabay": False, "sfx_queries": [], "sfx_required": set(), "sfx_forbidden": set(), "wiki_cats": [], "spectral_mode": "broad_clean", "sfx_post_af": "anull", "grade": _G_CLEAR, "is_wrath": False, "default_sfx": "none"},
    "paradise": {"triggers": "جنه جنات انهار نعيم رضي فوز متقين ابرار مغفره رحمه فردوس سندس استبرق فواكه سلام مطمئنه خشع عدن سدره".split(), "bank_tags": ["islamic_paradise_gates", "islamic_angels_light", "world_enchanted_forest", "world_calm_river", "islamic_adam_clay_garden"], "fallback_themes": ["water_spring", "cosmos"], "stock_queries": ["sunbeams forest", "emerald river", "misty green forest"], "required_tags": {"waterfall", "forest", "river", "stream", "sunbeams", "trees", "nature", "green"}, "forbidden_tags": {"city", "park", "bench", "bridge", "tourist", "road"}, "allow_uncategorized_pixabay": False, "sfx_queries": ["brook stream field recording", "gentle river flowing water"], "sfx_required": {"stream", "brook", "creek", "river", "spring", "water"}, "sfx_forbidden": {"city", "traffic", "crowd", "car", "speech", "voice", "bird", "chirp", "synth", "ai"}, "wiki_cats": ["Category:Sounds of rivers and streams"], "spectral_mode": "broad_clean", "sfx_post_af": "lowpass=f=3200", "grade": "unsharp=5:5:0.5:3:3:0.2,eq=contrast=1.06:brightness=0.02:saturation=1.18", "is_wrath": False, "default_sfx": "water_spring"},
}

BAD_STOCK_WORDS = set("text title intro outro logo subscribe watermark news graphic chart infographic banner template promo typography letter word alphabet font subtitle caption sign billboard screen laptop phone animation cartoon 3d render briefing interview press military army soldier exercise idf war weapon satellite radar map forecast reporter street car city traffic dance wedding fashion office game hand bonfire campfire fireplace hearth candle candles wax wick match matches matchstick lighter sparkler firework fireworks cigarette cigar incense torch bbq grill kitchen stove macro closeup close-up birthday romantic cozy toy miniature model countdown timer number numbers digits clock sdo nasa panel photovoltaic book books notebook notepad diary journal paper pages library desk study pen pencil writing handwriting newspaper magazine".split())
BAD_AUDIO_GLOBAL = set("music song singing melody guitar piano synth synthesized synthetic artificial ai generated pad drone chord loop vocal speech talking voice choir violin flute orchestra instrumental spoken pronunciation wiktionary narrator narration announcer woman female male girl boy man child baby laugh scream crowd people en-us- en-uk- en-gb- de- fr- es- ll-q tts reading alarm siren kitchen sink toilet bathtub glass tram relax sleep meditation cozy asmr morning ambient soundscape cinematic score soundtrack ost bgm theme epic horror spooky meditative healing hz binaural tone chime bell bells gong harp cello string strings brass organ percussion rhythm bpm track album band concert symphony sonata prelude nocturne jazz rock pop electronic techno lofi chill jingle musical melodic harmonic trailer impact boom sub fx sfx foley simulated digital oscillator".split())
KNOWN_2CHAR_BADGES = {"4K", "8K", "2K", "HD", "SD", "TV", "CH", "FX", "AI", "3D", "2D", "VS", "NO", "ID"}
STROKE_NOISE_CHARS = set("Il1|i!.,-_'\";:ا١")
SURAH_FB = {7: "الأعراف", 11: "هود", 13: "الرعد", 14: "إبراهيم", 18: "الكهف", 21: "الأنبياء", 22: "الحج", 26: "الشعراء", 27: "النمل", 28: "القصص", 35: "فاطر", 36: "يس", 37: "الصافات", 39: "الزمر", 41: "فصلت", 44: "الدخان", 54: "القمر", 55: "الرحمن", 56: "الواقعة", 59: "الحشر", 67: "الملك", 69: "الحاقة", 70: "المعارج", 74: "المدثر", 76: "الإنسان", 77: "المرسلات", 78: "النبأ", 81: "التكوير", 82: "الانفطار", 84: "الانشقاق", 85: "البروج", 88: "الغاشية", 89: "الفجر"}


class _GeminiPoolClient:
    def __init__(self):
        raw = "\n".join([os.getenv("GEMINI_API_KEYS", ""), os.getenv("GEMINI_API_KEY", ""), os.getenv("GOOGLE_API_KEY", "")])
        self.keys = list(dict.fromkeys(k.strip() for k in re.split(r"[\s,;]+", raw) if len(k.strip()) > 20))
        self.idx, self.cooldowns, self.dead, self.dead_models = 0, {}, set(), set()
        self.models = ["gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.5-flash-lite", "gemini-2.5-flash-lite"]

    def available(self) -> bool:
        return len(self.keys) > len(self.dead)

    def _next_key(self) -> str | None:
        now = time.time()
        for _ in range(len(self.keys)):
            k = self.keys[self.idx]; self.idx = (self.idx + 1) % len(self.keys)
            if k not in self.dead and now >= self.cooldowns.get(k, 0.0):
                return k
        return None

    def call_json(self, parts: list[dict]) -> dict | list | None:
        if not self.available():
            return None
        for _ in range(max(len(self.keys), 2)):
            if not (key := self._next_key()):
                break
            for model in self.models:
                if model in self.dead_models:
                    continue
                try:
                    r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent", headers={"Content-Type": "application/json", "x-goog-api-key": key}, json={"contents": [{"role": "user", "parts": parts}], "generationConfig": {"responseMimeType": "application/json"}}, timeout=28)
                    if r.status_code in (401, 403):
                        self.dead.add(key); break
                    if r.status_code == 404:
                        self.dead_models.add(model); continue
                    if r.status_code == 429:
                        self.cooldowns[key] = time.time() + 30.0; break
                    if r.status_code != 200:
                        continue
                    txt = (((r.json().get("candidates") or [{}])[0].get("content") or {}).get("parts") or [{}])[0].get("text", "").strip()
                    if txt:
                        return json.loads(re.sub(r"^```json\s*|\s*```$", "", txt, flags=re.S).strip())
                except Exception:
                    continue
        return None


def _run(cmd: list[str], timeout: int = 60):
    return subprocess.run(cmd, check=True, capture_output=True, text=True, timeout=timeout)


def _dl_file(url: str, dest: Path, timeout: int = 30, min_bytes: int = 2500) -> bool:
    try:
        r = requests.get(url, headers=UA_HEADER, timeout=timeout, stream=True)
        if r.status_code != 200:
            return False
        with open(dest, "wb") as f:
            for ch in r.iter_content(65536):
                f.write(ch)
        return dest.exists() and dest.stat().st_size >= min_bytes
    except Exception:
        return False


def _norm_ar(text: str) -> str:
    t = re.sub(r"[\u064B-\u065F\u0670\u06D6-\u06ED]", "", text or "")
    return t.replace("ٱ", "ا").replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ة", "ه").replace("ى", "ي").replace("ؤ", "و").replace("ئ", "ي").lower().strip()


def _ar_digits(n: int) -> str:
    return str(n).translate(str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩"))


def _file_md5(path: Path) -> str:
    h = hashlib.md5()
    with open(path, "rb") as f:
        for c in iter(lambda: f.read(65536), b""):
            h.update(c)
    return h.hexdigest()


def _load_daily_state() -> dict:
    if DAILY_STATE_FILE.exists():
        try:
            d = json.loads(DAILY_STATE_FILE.read_text(encoding="utf-8"))
            if isinstance(d, dict):
                return {"reciter_idx": d.get("reciter_idx", 0), "used_passages": d.get("used_passages", []), "used_passages_hawqala": d.get("used_passages_hawqala", []), "used_fids": d.get("used_fids", []), "used_hashes": d.get("used_hashes", []), "history": d.get("history", [])}
        except Exception:
            pass
    return {"reciter_idx": 0, "used_passages": [], "used_passages_hawqala": [], "used_fids": [], "used_hashes": [], "history": []}


def _save_daily_state(state: dict):
    DAILY_STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    state["used_fids"] = list(dict.fromkeys(state.get("used_fids", [])))[-240:]
    state["used_hashes"] = list(dict.fromkeys(state.get("used_hashes", [])))[-300:]
    DAILY_STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def _get_dur(path: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path)], capture_output=True, text=True, timeout=12)
    return max(0.3, float((r.stdout or "").strip() or 5.0))


def _measure_band_db(path: Path, af: str) -> float:
    try:
        r = subprocess.run(["ffmpeg", "-v", "info", "-i", str(path), "-t", "8", "-af", f"{af},volumedetect", "-f", "null", "-"], capture_output=True, text=True, timeout=18)
        m = re.search(r"mean_volume:\s*([-\d.]+)\s*dB", r.stderr or "")
        return float(m.group(1)) if m else -99.0
    except Exception:
        return -99.0


def _passes_spectral_audit(path: Path, prof: dict) -> bool:
    if _measure_band_db(path, "anull") <= -52.0:
        return False
    m = prof.get("spectral_mode", "broad_clean")
    if m == "deep_rumble" and (_measure_band_db(path, "highpass=f=2200") - _measure_band_db(path, "lowpass=f=480")) > -11.0:
        return False
    if m == "fire_low" and (_measure_band_db(path, "highpass=f=2600") - _measure_band_db(path, "lowpass=f=550")) > -9.0:
        return False
    if m == "ocean_surf" and (_measure_band_db(path, "highpass=f=4200") - _measure_band_db(path, "lowpass=f=600")) > -4.0:
        return False
    return True


def _clean_html_text(txt: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html.unescape(txt or ""))).strip()


def _fetch_tafsir_book_surah(slug: str, surah: int) -> dict[int, str]:
    key = (slug, surah)
    if key in _TAFSIR_SURAH_CACHE:
        return _TAFSIR_SURAH_CACHE[key]
    out: dict[int, str] = {}
    for base in ("https://cdn.jsdelivr.net/gh/spa5k/tafsir_api@main/tafsir", "https://raw.githubusercontent.com/spa5k/tafsir_api/main/tafsir"):
        try:
            r = requests.get(f"{base}/{slug}/{surah}.json", headers=UA_HEADER, timeout=15)
            if r.status_code == 200:
                for item in (r.json().get("ayahs") or []):
                    if isinstance(item, dict) and item.get("ayah") and item.get("text"):
                        out[int(item["ayah"])] = _clean_html_text(str(item["text"]))
                if out:
                    break
        except Exception:
            continue
    _TAFSIR_SURAH_CACHE[key] = out
    return out


def _fetch_salafi_tafsir(surah: int, ayah: int) -> str:
    parts = []
    if sd := _fetch_tafsir_book_surah("ar-tafseer-al-saddi", surah).get(ayah, ""):
        parts.append(f"[السعدي]: {sd[:520]}")
    if ik := _fetch_tafsir_book_surah("ar-tafsir-ibn-kathir", surah).get(ayah, ""):
        parts.append(f"[ابن كثير]: {ik[:620]}")
    if not parts and (bg := _fetch_tafsir_book_surah("ar-tafsir-al-baghawi", surah).get(ayah, "")):
        parts.append(f"[البغوي]: {bg[:550]}")
    if not parts:
        try:
            r = requests.get(f"https://api.alquran.cloud/v1/ayah/{surah}:{ayah}/ar.muyassar", timeout=10)
            if r.status_code == 200 and (t := (r.json().get("data") or {}).get("text")):
                parts.append(f"[الميسر]: {_clean_html_text(t)[:420]}")
        except Exception:
            pass
    return " | ".join(parts)


def _is_theme_matched_metadata(blob: str, theme: str, extra_forb: set[str] | None = None, strict_req: bool = True) -> bool:
    low = (blob or "").lower()
    if _repo_is_safe_tag and blob:
        try:
            if not _repo_is_safe_tag(blob):
                return False
        except Exception:
            pass
    prof = AYAH_SCENE_PROFILES.get(theme) or AYAH_SCENE_PROFILES["stories"]
    for w in BAD_STOCK_WORDS | prof.get("forbidden_tags", set()) | (extra_forb or set()):
        if re.search(rf"\b{re.escape(w)}\b", low):
            return False
    req = prof.get("required_tags", set())
    return not (strict_req and req and not (set(re.findall(r"[a-z]+", low)) & req) and not any(rt in low for rt in req))


def _extract_4_frames_fast(video_path: Path, ss: float, grab_dur: float, out_dir: Path) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True); frames = []
    for i, frac in enumerate((0.12, 0.36, 0.62, 0.86)):
        fp = out_dir / f"f_{i:02d}.jpg"
        try:
            _run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{max(0.0, ss + grab_dur * frac):.2f}", "-i", str(video_path), "-frames:v", "1", "-vf", "scale=480:854:force_original_aspect_ratio=increase,crop=480:854", "-q:v", "3", str(fp)], 10)
            if fp.exists() and fp.stat().st_size > 1200:
                frames.append(fp)
        except Exception:
            continue
    return frames


def _frames_have_human_or_face(frames: list[Path]) -> bool:
    try:
        import cv2
        fc = cv2.CascadeClassifier(str(Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml"))
        pc = cv2.CascadeClassifier(str(Path(cv2.data.haarcascades) / "haarcascade_profileface.xml"))
        hog = cv2.HOGDescriptor(); hog.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())
        for p in frames:
            if (img := cv2.imread(str(p))) is None:
                continue
            g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            if len(fc.detectMultiScale(g, 1.15, 5, minSize=(36, 36))) > 0 or len(pc.detectMultiScale(g, 1.15, 5, minSize=(36, 36))) > 0:
                return True
            b, w = hog.detectMultiScale(img, winStride=(8, 8), padding=(8, 8), scale=1.05)
            if len(b) > 0 and any(float(x) > 0.72 for x in w):
                return True
    except Exception:
        pass
    return False


def _frames_have_burned_text(frames: list[Path]) -> bool:
    if not shutil.which("tesseract") or not frames:
        return False
    try:
        langs = subprocess.run(["tesseract", "--list-langs"], capture_output=True, text=True, timeout=8).stdout or ""
        ocr_lang, cross = ("eng+ara" if "ara" in langs else "eng"), {}
        for f_idx, img_p in enumerate(frames[:3]):
            res = subprocess.run(["tesseract", str(img_p), "stdout", "-l", ocr_lang, "--psm", "11", "tsv"], capture_output=True, text=True, timeout=12)
            aligned = []
            for line in (res.stdout or "").splitlines()[1:]:
                cols = line.split("\t")
                if len(cols) < 12:
                    continue
                try:
                    conf, y_px, w_px, h_px = float(cols[10]), int(cols[7]), int(cols[8]), int(cols[9])
                except Exception:
                    continue
                raw = cols[11].strip(); c = re.sub(r"[^A-Za-z0-9\u0600-\u06FF]", "", raw)
                if len(c) < 2 or h_px < 12 or w_px < 8 or all(ch in STROKE_NOISE_CHARS for ch in c):
                    continue
                if conf >= 86.0 and w_px >= 20 and (re.fullmatch(r"[A-Za-z\u0600-\u06FF]{3,}", c) or re.fullmatch(r"[0-9\u0660-\u0669]{3,}", c) or c.upper() in KNOWN_2CHAR_BADGES):
                    print(f"   🚫 رُفضت شريحة (OCR: {raw}).", flush=True); return True
                if conf >= 76.0 and w_px >= 16 and re.search(r"[A-Za-z\u0600-\u06FF]{2,}", c):
                    aligned.append({"raw": raw, "yc": y_px + h_px / 2.0, "h": h_px})
                if len(c) >= 3 and re.fullmatch(r"[a-z\u0600-\u06ff]{3,}", c.lower()) and conf >= 74.0:
                    cross.setdefault(c.lower(), set()).add(f_idx)
                    if len(cross[c.lower()]) >= 2:
                        print(f"   🚫 رُفضت شريحة (OCR متكرر: {raw}).", flush=True); return True
            for i, t1 in enumerate(aligned):
                if sum(1 for j, t2 in enumerate(aligned) if i != j and abs(t1["yc"] - t2["yc"]) <= max(t1["h"], t2["h"]) * 0.7) >= 1:
                    print(f"   🚫 رُفضت شريحة (OCR سطر: {t1['raw']}).", flush=True); return True
    except Exception:
        pass
    return False


def _frames_pass_motion_and_visibility(frames: list[Path], is_wrath: bool) -> bool:
    if len(frames) < 2:
        return False
    try:
        import numpy as np
        from PIL import Image
        arrs = [np.asarray(Image.open(p).convert("L").resize((96, 160)), dtype=np.float32) for p in frames]
        if (sum(float(np.mean(np.abs(arrs[i + 1] - arrs[i]))) for i in range(len(arrs) - 1)) / (len(arrs) - 1)) < 0.9:
            return False
        avg_b, avg_std = sum(float(np.mean(a)) for a in arrs) / len(arrs), sum(float(np.std(a)) for a in arrs) / len(arrs)
        if avg_b < 16.0 or avg_std < 9.0 or (is_wrath and avg_b > 190.0):
            return False
    except Exception:
        pass
    return True


def _gemini_vision_inspect_frames(frames: list[Path], literal_desc: str, allow_torment: bool, gemini: _GeminiPoolClient | None) -> bool:
    if not gemini or not gemini.available() or not frames:
        return True
    try:
        from PIL import Image
        if len(frames) == 1:
            with Image.open(frames[0]) as im:
                rgb = im.convert("RGB"); rgb.thumbnail((720, 1280), Image.Resampling.BILINEAR)
                buf = io.BytesIO(); rgb.save(buf, "JPEG", quality=84)
        else:
            grid = Image.new("RGB", (540, 960), (0, 0, 0))
            for i, p in enumerate(frames[:4]):
                with Image.open(p) as im:
                    grid.paste(im.convert("RGB").resize((270, 480), Image.Resampling.BILINEAR), ((i % 2) * 270, (i // 2) * 480))
            buf = io.BytesIO(); grid.save(buf, "JPEG", quality=80)

        h_rule = "Torment/wicked enemies ONLY: hideous agonized disbelievers/wicked armies allowed; REJECT any prophet, angel, winged being, or calm modern people." if allow_torment else "has_humans_or_faces MUST be true if ANY human, face, silhouette, hand, angel, winged figure, or statue appears."
        res = gemini.call_json([
            {"text": f"Strict Salafi Sharia & Literal Visual QA for Quran scene.\nRequired literal scene: {literal_desc[:400]}\nCHECKS:\n1. has_books_or_writing: true if ANY book, notebook, paper, scroll, text, numbers, watermark, logo.\n2. has_humans_or_faces: {h_rule}\n3. is_unfitting_or_dark: true if pitch-black solid darkness, deformed objects, solar panels, turbines, modern cities, cars, candles.\n4. matches_scene: true ONLY if it literally depicts the required Quranic elements.\nJSON: {{\"has_books_or_writing\": false, \"has_humans_or_faces\": false, \"is_unfitting_or_dark\": false, \"matches_scene\": true, \"reason\": \"short\"}}"},
            {"inlineData": {"mimeType": "image/jpeg", "data": base64.b64encode(buf.getvalue()).decode("ascii")}},
        ])
        if isinstance(res, dict) and (res.get("has_books_or_writing") or res.get("is_unfitting_or_dark") or res.get("has_humans_or_faces") or (res.get("matches_scene") is False)):
            print(f"   👁️🚫 رُفضت بصرياً: {res.get('reason', res)}", flush=True); return False
    except Exception:
        pass
    return True


def _batch_prescreen_thumbnails(candidates: list[dict], tafsir_brief: str, gemini: _GeminiPoolClient | None) -> list[dict]:
    if not candidates or not gemini or not gemini.available():
        return candidates
    batch = [c for c in candidates if c.get("thumb")][:9]
    if len(batch) < 2:
        return candidates
    def _dl_t(it: dict):
        try:
            r = requests.get(it["thumb"], headers=UA_HEADER, timeout=7)
            return (it, r.content) if (r.status_code == 200 and len(r.content) > 1500) else (it, None)
        except Exception:
            return it, None
    with ThreadPoolExecutor(max_workers=6) as ex:
        valid = [(it, raw) for it, raw in ex.map(_dl_t, batch) if raw]
    if len(valid) < 2:
        return candidates
    try:
        from PIL import Image, ImageDraw, ImageFont
        cols = 3 if len(valid) >= 3 else 2
        sheet = Image.new("RGB", (cols * 240, math.ceil(len(valid) / cols) * 240), (15, 15, 15)); draw = ImageDraw.Draw(sheet)
        try:
            font = ImageFont.load_default(size=26)
        except Exception:
            font = ImageFont.load_default()
        for idx, (_, raw_b) in enumerate(valid):
            with Image.open(io.BytesIO(raw_b)) as im:
                rgb = im.convert("RGB"); rgb.thumbnail((240, 240), Image.Resampling.BILINEAR)
                x0, y0 = (idx % cols) * 240, (idx // cols) * 240
                sheet.paste(rgb, (x0 + (240 - rgb.width) // 2, y0 + (240 - rgb.height) // 2))
                draw.rectangle([x0 + 5, y0 + 5, x0 + 38, y0 + 36], fill=(0, 0, 0)); draw.text((x0 + 13, y0 + 7), str(idx + 1), fill=(255, 220, 90), font=font)
        buf = io.BytesIO(); sheet.save(buf, "JPEG", quality=76)
        res = gemini.call_json([
            {"text": f"Pre-screen {len(valid)} numbered thumbnails for ({tafsir_brief}). Keep ONLY clearly-visible numbers with NO books/notebooks/text/watermarks, NO people/hands/angels/solar panels/cities/candles/beaches, matching the literal scene. JSON: {{\"approved\": [1, 3]}}"},
            {"inlineData": {"mimeType": "image/jpeg", "data": base64.b64encode(buf.getvalue()).decode("ascii")}},
        ])
        if isinstance(res, dict) and isinstance(res.get("approved"), list):
            kept = [valid[int(x) - 1][0] for x in res["approved"] if str(x).isdigit() and 1 <= int(x) <= len(valid)]
            print(f"   ⚡ [فرز الصور] قُبل {len(kept)} من {len(valid)} قبل التحميل.", flush=True)
            return kept + [c for c in candidates if not c.get("thumb")]
    except Exception:
        pass
    return candidates


def _gemini_audio_is_pure_sfx(audio_path: Path, sfx_profile: str, visual_brief: str, gemini: _GeminiPoolClient | None) -> bool:
    if not gemini or not gemini.available():
        return False
    tmp_mp3 = audio_path.with_suffix(".gchk.mp3")
    try:
        _run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(audio_path), "-t", "8", "-ac", "1", "-ar", "22050", "-c:a", "libmp3lame", "-b:a", "64k", str(tmp_mp3)], 20)
        if not tmp_mp3.exists() or tmp_mp3.stat().st_size < 3000:
            return False
        res = gemini.call_json([
            {"text": f"Listen to this audio clip intended ONLY as authentic nature SFX '{sfx_profile}' for visual: {visual_brief[:140]}.\nSTRICT:\n- has_music: true if ANY music, instrument, melody, singing, chime, bell, drum.\n- has_speech: true if ANY voice/speech.\n- is_artificial_or_ai: true if synthesized, AI-generated, trailer boom, sci-fi synth pad, drone, or studio artificial sound instead of real outdoor field recording.\n- has_birds, has_water, has_fire: true if heard.\n- matches_scene: true ONLY if real field recording strictly matching '{sfx_profile}' (water_spring=gentle spring/stream NOT loud waterfall/ocean).\nJSON: {{\"has_music\": true, \"has_speech\": false, \"is_artificial_or_ai\": true, \"has_birds\": false, \"has_water\": false, \"has_fire\": false, \"matches_scene\": false, \"heard\": \"short\"}}"},
            {"inlineData": {"mimeType": "audio/mp3", "data": base64.b64encode(tmp_mp3.read_bytes()).decode("ascii")}},
        ])
        if not isinstance(res, dict) or res.get("has_music") is not False or res.get("has_speech") is not False or res.get("is_artificial_or_ai") is not False or res.get("matches_scene") is not True:
            print(f"   🚫🎵 رُفض صوت ({sfx_profile}): {res.get('heard', res) if isinstance(res, dict) else 'invalid'}", flush=True); return False
        if (sfx_profile != "birds" and res.get("has_birds") is not False) or (sfx_profile in ("hellfire", "volcano", "earthquake", "thunder", "wind") and res.get("has_water") is not False) or (sfx_profile in ("flood", "rain", "water_spring", "waterfall") and res.get("has_fire") is not False):
            print(f"   🚫🔊 رُفض صوت متداخل ({sfx_profile}): {res.get('heard', '')}", flush=True); return False
        print(f"   ✅🔊 صوت طبيعي نقي مطابق ({sfx_profile}): {res.get('heard', '')}", flush=True); return True
    except Exception:
        return False
    finally:
        tmp_mp3.unlink(missing_ok=True)


def _fetch_surah_info(surah: int) -> tuple[str, int]:
    try:
        r = requests.get(f"https://api.alquran.cloud/v1/surah/{surah}", timeout=15)
        if r.status_code == 200 and r.json().get("code") == 200:
            d = r.json()["data"]; nm = SURAH_FB.get(surah) or str(d.get("name") or "").replace("سُورَةُ ", "").strip() or str(surah)
            return f"سُورَةُ {nm}", int(d.get("numberOfAyahs") or 286)
    except Exception:
        pass
    return f"سُورَةُ {SURAH_FB.get(surah, surah)}", 286


def _fetch_ayah_exact_quran_text(surah: int, ayah: int) -> str:
    for url in (f"https://api.alquran.cloud/v1/ayah/{surah}:{ayah}/quran-simple-enhanced", f"https://api.alquran.cloud/v1/ayah/{surah}:{ayah}/quran-simple"):
        try:
            r = requests.get(url, timeout=15)
            if r.status_code == 200 and r.json().get("code") == 200 and (txt := str(r.json()["data"]["text"]).strip()):
                return txt
        except Exception:
            pass
    r2 = requests.get(f"https://api.quran.com/api/v4/quran/verses/imlaei?verse_key={surah}:{ayah}", timeout=15)
    verses = (r2.json().get("verses") or []) if r2.status_code == 200 else []
    if verses and verses[0].get("text_imlaei"):
        return verses[0]["text_imlaei"].strip()
    raise RuntimeError(f"تعذر جلب النص القرآني للآية {surah}:{ayah}")


def _download_ayah_audio_for_reciter(surah: int, ayah: int, rec_cfg: dict, out_mp3: Path) -> bool:
    for folder in rec_cfg.get("folders", []):
        if _dl_file(f"https://everyayah.com/data/{folder}/{surah:03d}{ayah:03d}.mp3", out_mp3, 25):
            return True
    if q_id := rec_cfg.get("quran_com_id"):
        try:
            r = requests.get(f"https://api.quran.com/api/v4/recitations/{q_id}/by_ayah/{surah}:{ayah}", timeout=15)
            files = (r.json().get("audio_files") or []) if r.status_code == 200 else []
            if files and _dl_file(files[0]["url"] if files[0]["url"].startswith("http") else "https://verses.quran.com/" + files[0]["url"].lstrip("/"), out_mp3, 25):
                return True
        except Exception:
            pass
    if aq := rec_cfg.get("alquran_cloud"):
        try:
            r = requests.get(f"https://api.alquran.cloud/v1/ayah/{surah}:{ayah}/{aq}", timeout=15)
            if r.status_code == 200 and r.json().get("code") == 200 and (u := (r.json().get("data") or {}).get("audio")) and _dl_file(u, out_mp3, 25):
                return True
        except Exception:
            pass
    return False


def _render_pango(text: str, font_desc: str, wrap_w: int, max_w: int, out_png: Path, margin: int = 24) -> bool:
    from PIL import Image
    if not shutil.which("pango-view"):
        return False
    _run(["pango-view", "--no-display", "--background=transparent", "--foreground=#FFFFFF", f"--font={font_desc}", "--align=center", f"--width={wrap_w}", f"--margin={margin}", f"--text={text}", f"--output={out_png}"], 18)
    if not out_png.exists() or out_png.stat().st_size < 150:
        return False
    im = Image.open(out_png).convert("RGBA")
    if bbox := im.getbbox():
        im = im.crop(bbox)
    if im.width > max_w:
        im = im.resize((max_w, max(1, int(im.height * (max_w / float(im.width))))), Image.Resampling.LANCZOS)
    if im.height > 440:
        im = im.resize((max(1, int(im.width * (440.0 / float(im.height)))), 440), Image.Resampling.LANCZOS)
    im.save(out_png, "PNG"); return True


def _build_brand_logo_png(brand_mode: str, out_png: Path) -> bool:
    try:
        import numpy as np
        from PIL import Image, ImageDraw, ImageFilter
        mask_p = out_png.with_suffix(".mask.png")
        if not _render_pango(CHANNEL_NAME_AR if brand_mode == "malak" else HAWQALA_TEXT_AR, f"Amiri Bold {22 if brand_mode == 'malak' else 19}", 360, 260 if brand_mode == "malak" else 340, mask_p, 18):
            return False
        m = Image.open(mask_p).convert("RGBA"); tw, th = m.size; icon_sz, pad = 26, 10; w, h = tw + icon_sz + pad * 3, max(th, icon_sz) + pad * 2
        am = Image.new("L", (w, h), 0); am.paste(m.split()[3], (pad, (h - th) // 2))
        ia = Image.new("L", (w, h), 0); sd = ImageDraw.Draw(ia); cx, cy = w - pad - icon_sz // 2, h // 2
        if brand_mode == "malak":
            r = icon_sz * 0.34; rr = r * 1.414
            sd.polygon([(cx - r, cy - r), (cx + r, cy - r), (cx + r, cy + r), (cx - r, cy + r)], outline=255, width=2)
            sd.polygon([(cx, cy - rr), (cx + rr, cy), (cx, cy + rr), (cx - rr, cy)], outline=255, width=2); sd.ellipse((cx - 3, cy - 3, cx + 3, cy + 3), fill=255)
        else:
            rad = icon_sz // 2 - 1; sd.ellipse((cx - rad, cy - rad, cx + rad, cy + rad), fill=255); sd.ellipse((cx + 2, cy - rad - 1, cx + rad + 6, cy + rad + 1), fill=90)
        comb = Image.fromarray(np.maximum(np.asarray(am), np.asarray(ia)), mode="L")
        sh = Image.new("RGBA", (w, h), (0, 0, 0, 0)); sh.putalpha(comb.filter(ImageFilter.GaussianBlur(4)).point(lambda p: int(p * 0.88)))
        ga = np.zeros((h, w, 4), dtype=np.uint8); yg = np.linspace(0.0, 1.0, h)[:, None]
        ga[:, :, 0], ga[:, :, 1], ga[:, :, 2], ga[:, :, 3] = 255, (240 - 42 * yg).astype(np.uint8), (175 - 88 * yg).astype(np.uint8), (np.asarray(comb, dtype=np.float32) * 0.92).astype(np.uint8)
        badge = Image.new("RGBA", (w, h), (0, 0, 0, 0)); badge.paste(sh, (1, 2)); badge = Image.alpha_composite(badge, Image.fromarray(ga, "RGBA"))
        canvas = Image.new("RGBA", (720, 1280), (0, 0, 0, 0)); canvas.paste(badge, (24, 28), badge); canvas.save(out_png, "PNG"); mask_p.unlink(missing_ok=True)
        return out_png.exists()
    except Exception:
        return False


def _render_header_png(surah_name: str, reciter_name: str, out_png: Path) -> bool:
    from PIL import Image, ImageFilter
    mp = out_png.with_suffix(".mask.png")
    if not _render_pango(f"{surah_name} • القارئ {reciter_name}", "Amiri Bold 21", 580, 620, mp, 22):
        return False
    m = Image.open(mp).convert("RGBA"); canvas = Image.new("RGBA", (720, 1280), (0, 0, 0, 0)); tx, ty = (720 - m.width) // 2, 112
    gl = Image.new("RGBA", m.size, (0, 0, 0, 0)); gl.putalpha(m.split()[3].filter(ImageFilter.GaussianBlur(4)).point(lambda p: int(p * 0.85))); canvas.paste(gl, (tx, ty + 2), gl)
    r, g, b, a = m.split(); canvas.paste(Image.merge("RGBA", (r.point(lambda _: 255), g.point(lambda _: 225), b.point(lambda _: 135), a.point(lambda p: int(p * 0.94)))), (tx, ty), m)
    canvas.save(out_png, "PNG"); mp.unlink(missing_ok=True); return True


def _split_long_ayah_visuals(raw_text: str, ayah_num: int, st: float, en: float) -> list[dict]:
    ar = _ar_digits(ayah_num)
    if len(raw_text) <= 155:
        return [{"text": f"﴿ {raw_text} ﴾ ({ar})", "start": st, "end": en}]
    words = raw_text.split(); pc = max(1, math.ceil(len(words) / (2 if len(raw_text) <= 290 else 3)))
    chunks = [" ".join(words[i:i + pc]) for i in range(0, len(words), pc)]
    tc, td, out, cur = max(1, sum(len(c) for c in chunks)), max(0.5, en - st), [], st
    for i, ch in enumerate(chunks):
        cd = td * (len(ch) / tc) if i < len(chunks) - 1 else max(0.2, en - cur)
        out.append({"text": f"﴿ {ch}" if i == 0 else (f"{ch} ﴾ ({ar})" if i == len(chunks) - 1 else ch), "start": cur, "end": min(en, cur + cd)}); cur += cd
    return out


def _render_ayah_subtitle_png(text: str, out_png: Path) -> bool:
    from PIL import Image, ImageDraw, ImageFilter
    mp = out_png.with_suffix(".mask.png")
    if not _render_pango(text, f"Amiri Bold {29 if len(text) <= 75 else (26 if len(text) <= 130 else 23)}", 540, 600, mp, 28):
        return False
    m = Image.open(mp).convert("RGBA"); canvas = Image.new("RGBA", (720, 1280), (0, 0, 0, 0)); tx, ty = (720 - m.width) // 2, max(230, 1280 - m.height - 285)
    ImageDraw.Draw(canvas, "RGBA").rounded_rectangle((max(26, tx - 26), ty - 18, min(694, tx + m.width + 26), ty + m.height + 18), radius=22, fill=(0, 0, 0, 162), outline=(255, 215, 110, 105), width=2)
    gl = Image.new("RGBA", m.size, (0, 0, 0, 0)); gl.putalpha(m.split()[3].filter(ImageFilter.GaussianBlur(4)).point(lambda p: int(p * 0.85))); canvas.paste(gl, (tx, ty + 2), gl)
    canvas.paste(m, (tx, ty), m); canvas.save(out_png, "PNG"); mp.unlink(missing_ok=True); return True


def _classify_ayah_theme(txt: str, default_theme: str = "hellfire") -> str:
    norm = _norm_ar(txt)
    scores = {th: sc for th, cfg in AYAH_SCENE_PROFILES.items() if (sc := sum(3 if len(_norm_ar(t)) >= 4 else 1 for t in cfg["triggers"] if _norm_ar(t) in norm)) > 0}
    return max(scores.items(), key=lambda kv: kv[1])[0] if scores else (default_theme if default_theme in AYAH_SCENE_PROFILES else "hellfire")


def _extract_quranic_visual_hints(raw_text: str) -> str:
    norm = _norm_ar(raw_text)
    return " | ".join([desc for keys, desc in QURAN_CONCEPT_LEXICON if any(_norm_ar(k) in norm for k in keys)][:3])


def _choose_reciter_via_gemini(passage: dict, previews: list[str], gemini: _GeminiPoolClient | None, fallback: str) -> str:
    if not gemini or not gemini.available():
        cat = passage.get("category", "hellfire")
        return "dussary" if cat in ("hellfire", "earthquake", "thunder", "cosmos") else (random.choice(["abdulbasit", "sudais"]) if cat == "paradise" else random.choice(["qatami", "muaiqly"]))
    rec_desc = "\n".join(f"- {k}: {v['name_ar']} ({v['voice_style']})" for k, v in RECITERS.items())
    res = gemini.call_json([{"text": f"أنت خبير قرآن. اختر أنسب قارئ لطبقة صوت هذه الآيات (سورة {SURAH_FB.get(passage['surah'], passage['surah'])}):\n{rec_desc}\n\n" + "\n".join(previews[:4]) + '\nJSON: {"reciter": "dussary|abdulbasit|sudais|qatami|muaiqly", "reason": "مختصر"}'}])
    if isinstance(res, dict) and res.get("reciter") in RECITERS:
        print(f"   🤖 [Gemini القارئ] اختار {RECITERS[res['reciter']]['name_ar']} ({res.get('reason', '')})", flush=True); return res["reciter"]
    return fallback


def _is_sharia_safe_prompt(prompt_en: str, allow_torment: bool) -> bool:
    cleaned = re.sub(r"\b(no|zero|without|never)\s+[a-zA-Z0-9_\-\s]{2,28}", "", (prompt_en or "").lower())
    if any(b in cleaned for b in ("allah", "god face", "angel", "wings", "gabriel", "prophet", "messenger", "muhammad", "companion", "musa face", "ibrahim face", "isa face", "bikini", "nude", "book", "notebook", "diary")):
        return False
    return allow_torment or not any(hw in cleaned for hw in ("naked", "sexy", "girlfriend", "boyfriend"))


def _register_gemini_catalog_item(item: dict):
    data = {"version": 1, "items": []}
    if GEMINI_CATALOG_FILE.exists():
        try:
            d = json.loads(GEMINI_CATALOG_FILE.read_text(encoding="utf-8"))
            if isinstance(d, dict) and isinstance(d.get("items"), list):
                data = d
        except Exception:
            pass
    if all(it.get("tag") != item["tag"] for it in data["items"]):
        data["items"].append(item); GEMINI_CATALOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        GEMINI_CATALOG_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        if bank_manifest is not None:
            try:
                bank_manifest.build_manifest()
            except Exception:
                pass


def _meta_audio_ok(blob: str, prof: dict) -> bool:
    low = (blob or "").lower()
    if any(re.search(rf"\b{re.escape(bw)}\b", low) for bw in BAD_AUDIO_GLOBAL) or any(re.search(rf"\b{re.escape(fw)}\b", low) for fw in prof.get("sfx_forbidden", set())):
        return False
    req = prof.get("sfx_required", set())
    return not req or any(re.search(rf"\b{re.escape(rw)}\b", low) for rw in req)


def _fetch_sfx_sample(sfx_profile: str, visual_brief: str, work_dir: Path, cache: dict[str, Path | None], gemini: _GeminiPoolClient | None) -> Path | None:
    if not sfx_profile or sfx_profile == "none" or sfx_profile not in AYAH_SCENE_PROFILES:
        return None
    if sfx_profile in cache:
        return cache[sfx_profile]
    prof = AYAH_SCENE_PROFILES[sfx_profile]; paf = prof.get("sfx_post_af", "anull")
    if (fs := (os.getenv("FREESOUND_API_KEY") or _CFG_FREESOUND_KEY or "").strip()) and prof.get("sfx_queries"):
        for q in prof["sfx_queries"]:
            try:
                r = requests.get("https://freesound.org/apiv2/search/text/", params={"query": q, "filter": "duration:[4 TO 180]", "fields": "id,name,previews,tags,description", "page_size": 25, "token": fs}, timeout=15)
                for s in (r.json().get("results") or [] if r.status_code == 200 else []):
                    if _meta_audio_ok(f"{s.get('name', '')} {s.get('description', '')} {' '.join(s.get('tags') or [])}", prof) and (pv := (s.get("previews") or {}).get("preview-hq-mp3", "")):
                        rm, cw = work_dir / f"fs_{sfx_profile}_{s['id']}.mp3", work_dir / f"sfx_{sfx_profile}.wav"
                        if _dl_file(pv, rm, 20, 25000) and _get_dur(rm) >= 3.5 and _passes_spectral_audit(rm, prof) and _gemini_audio_is_pure_sfx(rm, sfx_profile, visual_brief, gemini):
                            _run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(rm), "-af", f"{paf},aresample=44100,aformat=channel_layouts=stereo,loudnorm=I=-16:TP=-1.5:LRA=11", str(cw)], 30)
                            rm.unlink(missing_ok=True)
                            if cw.exists() and cw.stat().st_size > 20000:
                                cache[sfx_profile] = cw; return cw
                        rm.unlink(missing_ok=True)
            except Exception:
                continue
    cands = []
    for cat in prof.get("wiki_cats", []):
        try:
            r = requests.get("https://commons.wikimedia.org/w/api.php", headers=UA_HEADER, params={"action": "query", "generator": "categorymembers", "gcmtitle": cat, "gcmtype": "file", "gcmlimit": "20", "prop": "imageinfo|categories", "iiprop": "url|mime|size", "cllimit": "30", "format": "json"}, timeout=15)
            for pg in ((r.json().get("query") or {}).get("pages", {}).values() if r.status_code == 200 else []):
                ii = (pg.get("imageinfo") or [{}])[0]; cats_t = " ".join(str(c.get("title") or "") for c in (pg.get("categories") or []))
                if _meta_audio_ok(f"{pg.get('title', '')} {cats_t}", prof) and str(ii.get("mime") or "").startswith("audio/") and 25_000 <= int(ii.get("size") or 0) <= 12_000_000:
                    cands.append(ii["url"])
        except Exception:
            pass
    random.shuffle(cands)
    for idx, url in enumerate(cands[:5]):
        ra, cw = work_dir / f"wk_{sfx_profile}_{idx}", work_dir / f"sfx_{sfx_profile}.wav"
        try:
            if _dl_file(url, ra, 25, 25000) and _get_dur(ra) >= 4.0 and _passes_spectral_audit(ra, prof) and _gemini_audio_is_pure_sfx(ra, sfx_profile, visual_brief, gemini):
                _run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(ra), "-af", f"{paf},aresample=44100,aformat=channel_layouts=stereo,loudnorm=I=-16:TP=-1.5:LRA=11", str(cw)], 35)
                ra.unlink(missing_ok=True)
                if cw.exists() and cw.stat().st_size > 20000:
                    cache[sfx_profile] = cw; return cw
        except Exception:
            pass
        ra.unlink(missing_ok=True)
    cache[sfx_profile] = None; return None


def _store_clip_in_bank(clip_p: Path, tag: str, scope: str, sfx_profile: str, visual_brief: str, source: str, stock_id: str, used_fids: set[str], bank_state: dict, work_dir: Path, sfx_cache: dict, gemini: _GeminiPoolClient | None, custom_item: dict | None = None):
    if telegram_bank is None or not clip_p.exists() or clip_p.stat().st_size < 15000:
        return
    upload_p, tmp_av, sfx_ok = clip_p, work_dir / f"av_{tag}_{random.randint(100,999)}.mp4", False
    try:
        if custom_item:
            _register_gemini_catalog_item(custom_item)
        if sfx_profile and sfx_profile != "none":
            if smp := _fetch_sfx_sample(sfx_profile, visual_brief, work_dir, sfx_cache, gemini):
                cdur = _get_dur(clip_p)
                _run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(clip_p), "-stream_loop", "-1", "-i", str(smp), "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-af", f"afade=t=in:st=0:d=0.25:curve=hsin,afade=t=out:st={max(0.0, cdur - 0.55):.3f}:d=0.55:curve=hsin", "-t", f"{cdur:.3f}", "-movflags", "+faststart", str(tmp_av)], 45)
                if tmp_av.exists() and tmp_av.stat().st_size > 20000:
                    upload_p, sfx_ok = tmp_av, True
        before = {e.get("file_id") for e in (bank_state.get("clips", {}).get(tag) or []) if isinstance(e, dict)}
        if telegram_bank.upload_clip_to_bank(upload_p, tag=tag, scope=scope, kind="world", duration=round(_get_dur(upload_p), 1), source=source, save_state=True, replace=False, stock_id=stock_id, audio_profile=sfx_profile or "none"):
            bank_state["clips"] = telegram_bank.load_bank_state().get("clips", {})
            for e in (bank_state["clips"].get(tag) or []):
                if isinstance(e, dict) and e.get("file_id") and e["file_id"] not in before:
                    used_fids.add(e["file_id"])
            print(f"   ☁️💾 خُزّنت بالبنك #{tag} ({source} | {'🔊 طبيعي مفحوص' if sfx_ok else '🔇 صامت نقي'})", flush=True)
    except Exception as e:
        print(f"   ⚠️ تعذر التخزين (#{tag}): {e}", flush=True)
    finally:
        tmp_av.unlink(missing_ok=True)


def _encode_visible_hd(src_mp4: Path, out_mp4: Path) -> bool:
    try:
        _run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src_mp4), "-vf", "scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,fps=24,unsharp=5:5:0.5:3:3:0.2,eq=contrast=1.08:brightness=0.02:gamma=1.10:saturation=1.15,setsar=1,format=yuv420p", "-map", "0:v", "-t", "5.0", "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-maxrate", "2200k", "-bufsize", "4400k", "-movflags", "+faststart", "-fps_mode", "cfr", str(out_mp4)], 90)
        return out_mp4.exists() and out_mp4.stat().st_size > 20000
    except Exception:
        return False


def _try_ai_draw_for_ayah(plan: dict, work_dir: Path, ai_ctx: dict, used_fids: set[str], used_hashes: set[str], bank_state: dict, sfx_cache: dict, gemini: _GeminiPoolClient | None) -> tuple[Path, str] | None:
    ds = plan.get("draw_scene")
    if not isinstance(ds, dict) or api_bank_worker is None or not ai_ctx.get("enabled"):
        return None
    if ai_ctx["drawn"] >= ai_ctx["max_draws"] or (time.time() - ai_ctx["t0"]) > 1200 or (not ai_ctx["deapi_key"] and len(ai_ctx["exhausted_tokens"]) >= len(ai_ctx["hf_tokens"])):
        return None
    raw_tag = re.sub(r"[^a-z0-9_]", "_", str(ds.get("tag") or "").lower()).strip("_")
    if len(raw_tag) < 6 or raw_tag.startswith(("asma_", "nabawi_")):
        raw_tag = f"islamic_q_s{plan['surah']}_a{plan['ayah']}"
    if not raw_tag.startswith(("islamic_", "world_")):
        raw_tag = f"islamic_q_{raw_tag}"
    prompt_en, allow_t = str(ds.get("prompt_en") or "").strip(), bool(ds.get("allow_disbelievers_torment", False))
    if len(prompt_en) < 20 or not _is_sharia_safe_prompt(prompt_en, allow_t):
        return None
    hint = plan.get("lexicon_hint", "")
    lit_prompt = f"{prompt_en}. {f'Verified Tafsir/Sunnah physical details: {hint}. ' if hint else ''}Dramatic clear volumetric lighting revealing foreground and background cleanly (never pitch-black darkness), zero books, zero text."
    scope = "shared" if str(ds.get("scope")) == "shared" else "islamic"
    is_wrath = bool(ds.get("is_wrath", AYAH_SCENE_PROFILES[plan["theme"]].get("is_wrath", False)))
    ap = plan["audio_profile"]
    task = {"tag": raw_tag, "scope": scope, "kind": "world", "strict_islamic": (scope == "islamic"), "allow_disbelievers_torment": allow_t, "is_wrath": is_wrath, "prefer_ai": True, "audio_profile": ap, "keywords_ar": str(ds.get("keywords_ar") or plan["theme"]).strip(), "prompt_en": lit_prompt, "motion_prompt_en": str(ds.get("motion_prompt_en") or "").strip(), "requested_for": f"surah_{plan['surah']}_ayah_{plan['ayah']}"}
    raw_mp4, hd_mp4 = work_dir / f"ai_raw_{raw_tag}.mp4", work_dir / f"ai_hd_{raw_tag}.mp4"
    ok, src_used = False, ""
    print(f"   🎨 [الأولوية 1: الرسم المطابق للتفسير] آية {plan['ayah']} ({plan.get('literal_meaning_ar', '')[:36]}) -> #{raw_tag}", flush=True)
    if ai_ctx["deapi_key"]:
        ok, res_msg = api_bank_worker._generate_via_deapi(task, ai_ctx["deapi_key"], raw_mp4)
        if ok:
            src_used = "deapi_ltx25"
        elif any(k in res_msg.lower() for k in ("402", "insufficient", "balance", "daily limit", "quota")):
            ai_ctx["deapi_key"] = ""
    if not ok and len(ai_ctx["exhausted_tokens"]) < len(ai_ctx["hf_tokens"]):
        ok, res_msg = api_bank_worker._generate_via_hf_zerogpu(task, ai_ctx["hf_tokens"], ai_ctx["exhausted_tokens"], ai_ctx["dead_spaces"], raw_mp4)
        if ok:
            src_used = res_msg
    if not ok or not raw_mp4.exists():
        _register_gemini_catalog_item(task); return None
    mot_ok, _ = api_bank_worker._verify_video_motion(raw_mp4, is_overlay=False)
    if not mot_ok or not _encode_visible_hd(raw_mp4, hd_mp4):
        raw_mp4.unlink(missing_ok=True); hd_mp4.unlink(missing_ok=True); return None
    raw_mp4.unlink(missing_ok=True)
    fdir = work_dir / f"ai_chk_{raw_tag}"; frames = _extract_4_frames_fast(hd_mp4, 0.2, min(4.0, _get_dur(hd_mp4) - 0.3), fdir)
    lit_check = f"{plan['tafsir_brief']} | Required elements: {prompt_en[:280]}"
    bad = _frames_have_burned_text(frames) or (not allow_t and _frames_have_human_or_face(frames)) or not _gemini_vision_inspect_frames(frames, lit_check, allow_t, gemini)
    shutil.rmtree(fdir, ignore_errors=True)
    if bad:
        hd_mp4.unlink(missing_ok=True); return None
    ai_ctx["drawn"] += 1; used_hashes.add(_file_md5(hd_mp4))
    _store_clip_in_bank(hd_mp4, raw_tag, scope, ap, plan["tafsir_brief"], src_used or "ai_draw", "", used_fids, bank_state, work_dir, sfx_cache, gemini, custom_item=task)
    return hd_mp4, f"ai:{raw_tag}"


def _compute_subscene_durations(raw_text: str, total_dur: float, subscenes: list[dict]) -> list[float]:
    n = len(subscenes)
    if n <= 1:
        return [total_dur]
    norm_full = _norm_ar(raw_text); full_len = max(1, len(norm_full)); fracs = [0.0]
    for i in range(1, n):
        anc = _norm_ar(str(subscenes[i].get("anchor_phrase") or ""))
        pos = norm_full.find(anc) if anc else -1
        if pos < 0 and len(anc.split()) >= 2:
            pos = norm_full.find(" ".join(anc.split()[:2]))
        f = (pos / full_len) if pos > 0 else (i / n)
        fracs.append(max(fracs[-1] + 0.22, min(1.0 - 0.22 * (n - i), f)))
    fracs.append(1.0)
    return [max(2.4, total_dur * (fracs[i + 1] - fracs[i])) for i in range(n)]


def _plan_scenes_via_gemini(surah: int, surah_name: str, ayah_segments: list[dict], bank_state: dict, gemini: _GeminiPoolClient | None) -> list[list[dict]]:
    avail_tags = set((bank_state.get("clips") or {}).keys())
    manifest_items = telegram_bank._load_manifest_items() if telegram_bank else []
    known_tags = avail_tags | {str(it.get("tag") or "") for it in manifest_items}
    catalog_lines = [f"- {it['tag']}: {it.get('keywords_ar', '')}" for it in manifest_items if str(it.get("tag") or "") in avail_tags and it.get("kind") not in ("overlay", "char_portrait", "char_action")]

    start_ay = ayah_segments[0]["ayah"]
    prev_ctx = []
    for pa in range(max(1, start_ay - 2), start_ay):
        try:
            prev_ctx.append(f"آية {pa}: {_fetch_ayah_exact_quran_text(surah, pa)} | {_fetch_salafi_tafsir(surah, pa)[:260]}")
        except Exception:
            pass

    if gemini and gemini.available():
        ayah_lines = []
        for s in ayah_segments:
            h = _extract_quranic_visual_hints(s["raw_text"])
            tf = _fetch_salafi_tafsir(surah, s["ayah"])
            ayah_lines.append(f"### آية {s['ayah']} ({s['dur']:.1f}ث): {s['raw_text']}\n   التفسير السلفي: {tf or 'اعتمد ظاهر القرآن وتفسير السلف'}" + (f"\n   ضابط السنة والتفسير: {h}" if h else ""))
        valid_ap = "hellfire|volcano|earthquake|thunder|rain|wind|flood|water_spring|waterfall|birds|none"
        valid_th = "hellfire|volcano|thunder|rain|wind|earthquake|flood|water_spring|waterfall|birds|cosmos|stories|paradise"
        prompt = (
            f"أنت عالم تفسير سلفي (على منهج ابن كثير والسعدي والبغوي) ومخرج سينمائي للقرآن ومهندس برومبتات IMAX.\n"
            f"الضوابط الشرعية القطعية:\n"
            f"1) الممنوع نهائياً: لا تجسيد للذات الإلهية، لا ملائكة (لا أجنحة ولا هيئات)، لا أنبياء ولا صحابة ولا مؤمنين ولا أهل جنة ولا أيدي/وجوه بشرية، ولا كتب أو دفاتر أو أوراق أو كتابات، ولا إسرائيليات أو أساطير (مثلاً: نار إبراهيم برداً وسلاماً لا وروداً حمراء! وانشقاق القمر فوق جبل حراء بحيث يُرى الجبل بين الفلقتين! وطريق البحر يبس جاف!).\n"
            f"2) الاستثناء الوحيد للتجسيد: الكفار المعذبون في النار وهلاك فرعون وقارون ويأجوج ومأجوج بأبشع صورة منفرة مع ستر العورة، وتعيين allow_disbelievers_torment=true.\n"
            f"3) الفهم الحرفي 100%: استنبط الحدث المادي الحرفي من التفسير المرفق لكل آية في literal_meaning_ar قبل كتابة prompt_en واضح بإضاءة كاشفة للتفاصيل (لا ظلام أسود أعمى!).\n"
            f"4) الصوت الطبيعي الحقيقي: حدد audio_profile بدقة للمشهد البصري من ({valid_ap})، واختر 'none' إذا كان المشهد صامتاً (سماء/قمر/نجوم/صحراء ساكنة). لا ماء لنار ولا شلال لنبع صغير!\n"
            f"5) للآيات >= 8.5ث التي بها تحوّل بصري قسّمها إلى 2 subscenes مع anchor_phrase (أول 3 كلمات عربية).\n\n"
            f"سياق ما قبل المقطع:\n" + ("\n".join(prev_ctx) or "(بداية المقطع)") + "\n\n"
            f"لكل آية في {surah_name} أرجع JSON List:\n"
            f'[{{"ayah": {start_ay}, "subscenes": [{{"anchor_phrase": "أول 3 كلمات", "literal_meaning_ar": "المعنى المادي الحرفي", "theme": "{valid_th}", "audio_profile": "{valid_ap}", "bank_tags": [], "stock_tag": "islamic_...", "tafsir_brief": "English literal visual elements", "stock_queries": ["2 words", "2 words"], "forbidden_words": [], "draw_scene": {{"tag": "islamic_q_s{surah}_a{start_ay}", "scope": "islamic|shared", "keywords_ar": "كلمات", "prompt_en": "Photorealistic literal IMAX 9:16 scene...", "motion_prompt_en": "...", "allow_disbelievers_torment": false, "is_wrath": true}}}}]}}]\n\n'
            f"وسوم المخزن ({len(known_tags)}):\n" + ("\n".join(catalog_lines[:120]) or "(فارغ)") + "\n\nالآيات والتفاسير:\n" + "\n".join(ayah_lines)
        )
        res = gemini.call_json([{"text": prompt}])
        if isinstance(res, list) and len(res) >= len(ayah_segments):
            by_ay = {int(x.get("ayah", 0)): x for x in res if isinstance(x, dict)}
            all_plans = []
            for seg in ayah_segments:
                it = by_ay.get(seg["ayah"], {})
                raw_subs = ([sb for sb in (it.get("subscenes") or []) if isinstance(sb, dict)] or [it])[:2 if seg["dur"] >= 8.5 else 1]
                durs = _compute_subscene_durations(seg["raw_text"], seg["dur"], raw_subs)
                hint = _extract_quranic_visual_hints(seg["raw_text"])
                sub_plans = []
                for sb, sd in zip(raw_subs, durs):
                    th = sb.get("theme") if sb.get("theme") in AYAH_SCENE_PROFILES else seg["theme"]
                    ap = str(sb.get("audio_profile") or "").strip().lower()
                    if ap not in AYAH_SCENE_PROFILES and ap != "none":
                        ap = AYAH_SCENE_PROFILES[th].get("default_sfx", "none")
                    st_tag = re.sub(r"[^a-z0-9_]", "_", str(sb.get("stock_tag") or "").lower()).strip("_")
                    if len(st_tag) < 5:
                        st_tag = AYAH_SCENE_PROFILES[th]["bank_tags"][0]
                    sub_plans.append({"surah": surah, "ayah": seg["ayah"], "theme": th, "audio_profile": ap, "dur": sd, "lexicon_hint": hint, "literal_meaning_ar": str(sb.get("literal_meaning_ar") or "")[:140], "anchor_phrase": str(sb.get("anchor_phrase") or "")[:60], "bank_tags": [t for t in (sb.get("bank_tags") or []) if t in avail_tags], "stock_tag": st_tag, "tafsir_brief": str(sb.get("tafsir_brief") or f"Literal well-lit {th} scene")[:260], "stock_queries": [str(q).strip() for q in (sb.get("stock_queries") or []) if str(q).strip()] or AYAH_SCENE_PROFILES[th]["stock_queries"], "forbidden_words": {str(w).strip().lower() for w in (sb.get("forbidden_words") or []) if str(w).strip()}, "draw_scene": sb.get("draw_scene"), "gemini_planned_bank": True})
                all_plans.append(sub_plans)
            print("   🤖 [Gemini التفسير والمخرج] تم استنباط المشاهد حرفياً من تفسير ابن كثير والسعدي.", flush=True)
            return all_plans

    return [[{"surah": surah, "ayah": s["ayah"], "theme": s["theme"], "audio_profile": AYAH_SCENE_PROFILES[s["theme"]].get("default_sfx", "none"), "dur": s["dur"], "lexicon_hint": _extract_quranic_visual_hints(s["raw_text"]), "literal_meaning_ar": "", "anchor_phrase": "", "bank_tags": [t for t in AYAH_SCENE_PROFILES[s["theme"]]["bank_tags"] if t in avail_tags], "stock_tag": AYAH_SCENE_PROFILES[s["theme"]]["bank_tags"][0], "tafsir_brief": f"Dramatic well-lit {s['theme']} scene", "stock_queries": AYAH_SCENE_PROFILES[s["theme"]]["stock_queries"], "forbidden_words": set(), "draw_scene": None, "gemini_planned_bank": False}] for s in ayah_segments]


def _download_clean_stock_clip(url: str, out_mp4: Path, theme: str, tafsir_brief: str, gemini: _GeminiPoolClient | None, target_dur: float = 7.0, used_hashes: set[str] | None = None, bank_md5s: set[str] | None = None) -> bool:
    tmp_dl, fdir = out_mp4.with_suffix(".rawdl"), out_mp4.parent / f"insp_{out_mp4.stem}"
    is_wrath = bool(AYAH_SCENE_PROFILES.get(theme, {}).get("is_wrath", True))
    try:
        if not _dl_file(url, tmp_dl, 40, 70000):
            return False
        raw_hash = _file_md5(tmp_dl)
        if (used_hashes and raw_hash in used_hashes) or (bank_md5s and raw_hash in bank_md5s):
            return False
        info = json.loads(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height:format=duration", "-of", "json", str(tmp_dl)], capture_output=True, text=True, timeout=12).stdout or "{}")
        dur, st0 = float((info.get("format") or {}).get("duration") or 0), (info.get("streams") or [{}])[0]
        if dur < 3.8 or max(int(st0.get("width") or 0), int(st0.get("height") or 0)) < 720:
            return False
        ss = 0.8 if dur >= (target_dur + 1.4) else (0.3 if dur >= (target_dur + 0.5) else 0.0)
        gd = min(target_dur, max(3.8, dur - ss - (0.3 if dur - ss > 4.5 else 0.0)))
        frames = _extract_4_frames_fast(tmp_dl, ss, gd, fdir)
        if len(frames) < 2 or not _frames_pass_motion_and_visibility(frames, is_wrath) or _frames_have_human_or_face(frames) or _frames_have_burned_text(frames) or not _gemini_vision_inspect_frames(frames, tafsir_brief, False, gemini):
            return False
        _run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{ss:.2f}", "-i", str(tmp_dl), "-t", f"{gd:.2f}", "-vf", "scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,fps=24,format=yuv420p,setsar=1", "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-an", str(out_mp4)], 55)
        if out_mp4.exists() and out_mp4.stat().st_size >= 30000:
            if used_hashes is not None:
                used_hashes.add(raw_hash)
            if bank_md5s is not None:
                bank_md5s.add(raw_hash)
            return True
    except Exception:
        pass
    finally:
        tmp_dl.unlink(missing_ok=True); shutil.rmtree(fdir, ignore_errors=True)
    out_mp4.unlink(missing_ok=True); return False


def _fetch_unique_clips_for_ayah(plan: dict, needed: int, work_dir: Path, used_urls: set[str], used_stock_ids: set[str], used_bank_fids: set[str], used_hashes: set[str], bank_md5s: set[str], bank_state: dict, sfx_cache: dict, gemini: _GeminiPoolClient | None, ai_ctx: dict, use_bank: bool = True, allow_ai: bool = True, target_clip_dur: float = 7.0) -> list[tuple[Path, str]]:
    theme, prof, tafsir_brief, extra_forb = plan["theme"], AYAH_SCENE_PROFILES[plan["theme"]], plan["tafsir_brief"], plan["forbidden_words"]
    found, bank_clips, t_start, dl_tries = [], bank_state.get("clips", {}), time.time(), 0

    if allow_ai and len(found) < needed:
        if drawn := _try_ai_draw_for_ayah(plan, work_dir, ai_ctx, used_bank_fids, used_hashes, bank_state, sfx_cache, gemini):
            found.append(drawn)

    if use_bank and telegram_bank and bank_clips and len(found) < needed:
        cand_tags = list(dict.fromkeys(plan.get("bank_tags") or []))
        if not cand_tags and not plan.get("gemini_planned_bank"):
            cand_tags = list(prof["bank_tags"])
        for tg in cand_tags:
            if len(found) >= needed or tg not in bank_clips:
                continue
            entries = bank_clips[tg] if isinstance(bank_clips[tg], list) else [bank_clips[tg]]
            fresh = [e["file_id"] for e in entries if e.get("file_id") and e["file_id"] not in used_bank_fids]
            if not fresh:
                continue
            random.shuffle(fresh); used_bank_fids.add(fresh[0])
            out_p = work_dir / f"bk_{theme}_{len(found)}_{random.randint(1000,9999)}.mp4"
            if telegram_bank.download_file_id(fresh[0], out_p) and out_p.exists() and out_p.stat().st_size > 15000:
                if (h := _file_md5(out_p)) in used_hashes:
                    out_p.unlink(missing_ok=True); continue
                allow_h = (tg in TORMENT_BANK_TAGS) or ("hellfire" in tg) or ("yajuj" in tg)
                idir = work_dir / f"bki_{out_p.stem}"; frames = _extract_4_frames_fast(out_p, 0.2, min(4.0, _get_dur(out_p) - 0.3), idir)
                bad = _frames_have_burned_text(frames) or (not allow_h and _frames_have_human_or_face(frames)) or not _gemini_vision_inspect_frames(frames, tafsir_brief, allow_h, gemini)
                shutil.rmtree(idir, ignore_errors=True)
                if bad:
                    out_p.unlink(missing_ok=True); continue
                used_hashes.add(h); found.append((out_p, f"bank:{tg}"))
                print(f"   🎞️ [آية {plan['ayah']} | {theme}] من المخزن (مفحوصة للتفسير): #{tg}", flush=True)

    queries = list(dict.fromkeys((plan.get("stock_queries") or []) + prof["stock_queries"]))[:4]
    store_tag = plan.get("stock_tag") or prof["bank_tags"][0]; store_scope = "shared" if store_tag.startswith("world_") else "islamic"
    ap = plan.get("audio_profile") or prof.get("default_sfx", "none")

    if (px_k := (os.getenv("PEXELS_API_KEY") or os.getenv("PEXELS_KEY") or "").strip()) and len(found) < needed:
        for orient in ("portrait", None):
            for page in (1, 2):
                for q in queries:
                    if len(found) >= needed or dl_tries >= 10 or (time.time() - t_start) > 85:
                        break
                    try:
                        r = requests.get("https://api.pexels.com/videos/search", headers={"Authorization": px_k}, params={"query": q, "per_page": 15, "page": page} | ({"orientation": orient} if orient else {}), timeout=15)
                        if r.status_code != 200:
                            continue
                        cands = []
                        for v in r.json().get("videos", []):
                            vk = f"pexels:{v.get('id')}"
                            if vk in used_stock_ids or float(v.get("duration") or 0) < 4.0 or not _is_theme_matched_metadata(v.get("url", ""), theme, extra_forb, False):
                                continue
                            fs = sorted([f for f in (v.get("video_files") or []) if max(int(f.get("width") or 0), int(f.get("height") or 0)) >= 720], key=lambda x: (0 if int(x.get("height") or 0) >= int(x.get("width") or 0) else 1, abs(int(x.get("height") or 0) - 1280)))
                            if fs and (u := fs[0].get("link")) and u not in used_urls:
                                pics = v.get("video_pictures") or []
                                cands.append({"vk": vk, "url": u, "thumb": (pics[len(pics) // 2].get("picture") if pics else None) or v.get("image") or "", "id": v.get("id", 0)})
                        for c in _batch_prescreen_thumbnails(cands, tafsir_brief, gemini):
                            if len(found) >= needed or dl_tries >= 10:
                                break
                            dl_tries += 1; out_p = work_dir / f"pxl_{theme}_{len(found)}_{c['id']}_{random.randint(10,99)}.mp4"
                            if _download_clean_stock_clip(c["url"], out_p, theme, tafsir_brief, gemini, target_clip_dur, used_hashes, bank_md5s):
                                used_urls.add(c["url"]); used_stock_ids.add(c["vk"]); found.append((out_p, c["vk"]))
                                print(f"   🎥 [آية {plan['ayah']} | {theme}] شريحة Pexels (p{page})", flush=True)
                                _store_clip_in_bank(out_p, store_tag, store_scope, ap, tafsir_brief, "stock:pexels_hd", c["vk"], used_bank_fids, bank_state, work_dir, sfx_cache, gemini)
                    except Exception:
                        continue

    if (pb_k := (os.getenv("PIXABAY_API_KEY") or os.getenv("PIXABAY_KEY") or _CFG_PIXABAY_KEY or "").strip()) and len(found) < needed:
        for page in (1, 2):
            for cat in (["nature", None] if prof.get("allow_uncategorized_pixabay") else ["nature"]):
                for q in queries:
                    if len(found) >= needed or dl_tries >= 12 or (time.time() - t_start) > 95:
                        break
                    try:
                        r = requests.get("https://pixabay.com/api/videos/", params={"key": pb_k, "q": q, "video_type": "film", "order": "popular", "safesearch": "true", "per_page": 20, "page": page, "min_width": 720, "min_height": 720} | ({"category": cat} if cat else {}), timeout=15)
                        if r.status_code != 200:
                            continue
                        hits = sorted(r.json().get("hits", []), key=lambda h: (1 if int(h.get("videos", {}).get("medium", {}).get("height", 0)) > int(h.get("videos", {}).get("medium", {}).get("width", 0)) else 0, int(h.get("likes") or 0) + int(h.get("views") or 0) // 100), reverse=True)
                        cands = []
                        for hit in hits:
                            hk, dur = f"pixabay:{hit.get('id')}", float(hit.get("duration") or 0)
                            if hk in used_stock_ids or dur < 4.0 or dur > 45 or not _is_theme_matched_metadata(str(hit.get("tags") or ""), theme, extra_forb, True):
                                continue
                            vs = hit.get("videos", {}); med, lrg = vs.get("medium") or {}, vs.get("large") or {}
                            cv = med if max(int(med.get("width") or 0), int(med.get("height") or 0)) >= 720 and med.get("url") else lrg
                            if (u := cv.get("url")) and u not in used_urls:
                                cands.append({"vk": hk, "url": u, "thumb": cv.get("thumbnail") or (vs.get("tiny") or {}).get("thumbnail") or "", "id": hit["id"]})
                        for c in _batch_prescreen_thumbnails(cands, tafsir_brief, gemini):
                            if len(found) >= needed or dl_tries >= 12:
                                break
                            dl_tries += 1; out_p = work_dir / f"px_{theme}_{len(found)}_{c['id']}_{random.randint(10,99)}.mp4"
                            if _download_clean_stock_clip(c["url"], out_p, theme, tafsir_brief, gemini, target_clip_dur, used_hashes, bank_md5s):
                                used_urls.add(c["url"]); used_stock_ids.add(c["vk"]); found.append((out_p, c["vk"]))
                                print(f"   🎥 [آية {plan['ayah']} | {theme}] شريحة Pixabay (p{page})", flush=True)
                                _store_clip_in_bank(out_p, store_tag, store_scope, ap, tafsir_brief, "stock:pixabay_hd", c["vk"], used_bank_fids, bank_state, work_dir, sfx_cache, gemini)
                    except Exception:
                        continue
    return found


def _build_timeline_sfx(timeline: list[dict], total_dur: float, work_dir: Path, cache: dict, gemini: _GeminiPoolClient | None, tag: str) -> Path | None:
    wavs, any_real, cur = [], False, 0.0
    for i, ts in enumerate(timeline):
        dur = max(0.3, (total_dur - cur) if i == len(timeline) - 1 else ts["dur"]); cur += dur
        sfx_p = ts.get("audio_profile") or "none"
        smp = _fetch_sfx_sample(sfx_p, ts.get("brief", ""), work_dir, cache, gemini) if sfx_p != "none" else None
        out = work_dir / f"{tag}_sfx_{i}.wav"
        if smp and smp.exists():
            any_real = True; _run(["ffmpeg", "-y", "-loglevel", "error", "-stream_loop", "-1", "-i", str(smp), "-t", f"{dur:.3f}", "-af", f"afade=t=in:st=0:d=0.30:curve=hsin,afade=t=out:st={max(0.0, dur - 0.35):.3f}:d=0.35:curve=hsin", str(out)], 30)
        else:
            _run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"anullsrc=r=44100:cl=stereo:d={dur:.3f}", str(out)], 20)
        wavs.append(out)
    if not any_real:
        return None
    full = work_dir / f"{tag}_full_sfx.wav"
    _run(["ffmpeg", "-y", "-loglevel", "error", *[a for p in wavs for a in ("-i", str(p))], "-filter_complex", "".join(f"[{i}:a]" for i in range(len(wavs))) + f"concat=n={len(wavs)}:v=0:a=1[a]", "-map", "[a]", "-t", f"{total_dur:.3f}", str(full)], 60)
    return full if (full.exists() and _measure_band_db(full, "anull") > -58.0) else None


def _pick_passage(args, state: dict, slot_key: str, excl_ids: set[str] | None = None) -> dict:
    if args.surah and args.start_ayah:
        return {"id": f"custom_{args.surah}_{args.start_ayah}", "category": args.preset if args.preset in AYAH_SCENE_PROFILES else "hellfire", "surah": int(args.surah), "start": int(args.start_ayah), "max_end": int(args.start_ayah) + 25}
    excl = (excl_ids or set()) | {h.get("passage_id") for h in (state.get("history") or [])[-8:] if h.get("passage_id")}
    pool = ([p for p in QURAN_PASSAGES if p["category"] == args.preset] if (args.preset and args.preset not in ("auto", "random")) else QURAN_PASSAGES) or QURAN_PASSAGES
    fresh = [p for p in pool if p["id"] not in set(state.get(slot_key, [])) and p["id"] not in excl]
    if not fresh:
        pids = {p["id"] for p in pool}; state[slot_key] = [pid for pid in state[slot_key] if pid not in pids]
        fresh = [p for p in pool if p["id"] not in (excl_ids or set())] or pool
    ch = random.choice(fresh)
    if ch["id"] not in state[slot_key]:
        state[slot_key].append(ch["id"])
    return ch


def _prepare_ayahs(surah: int, start_ay: int, max_end: int, rec_k: str, target_dur: float, work_dir: Path, def_th: str, strict_rec: bool, tag: str) -> tuple[list[dict], str]:
    _, total_ay = _fetch_surah_info(surah)
    rcfg, urec, segs, cur_t, min_acc, max_cap = RECITERS[rec_k], rec_k, [], 0.0, max(36.0, target_dur * 0.65), max(target_dur + 20.0, 82.0)
    for ay in range(start_ay, min(total_ay, max(max_end, start_ay + 25)) + 1):
        mp3, wc, ws = work_dir / f"{tag}_{surah}_{ay}.mp3", work_dir / f"{tag}_{surah}_{ay}.wav", work_dir / f"{tag}_{surah}_{ay}_s.wav"
        ok = _download_ayah_audio_for_reciter(surah, ay, rcfg, mp3)
        if not ok and not segs and not strict_rec:
            for fb in RECITER_ROTATION_ORDER:
                if fb != urec and _download_ayah_audio_for_reciter(surah, ay, RECITERS[fb], mp3):
                    urec, rcfg, ok = fb, RECITERS[fb], True; break
        if not ok:
            if segs:
                break
            raise RuntimeError(f"تعذر تحميل تلاوة {urec} للآية {surah}:{ay}")
        _run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp3), "-af", "silenceremove=start_periods=1:start_silence=0.06:start_threshold=-56dB,areverse,silenceremove=start_periods=1:start_silence=0.45:start_threshold=-58dB,areverse,aresample=44100", str(wc)], 60)
        dur = _get_dur(wc)
        if segs and cur_t >= min_acc and ((cur_t + dur) > max_cap or abs(target_dur - cur_t) <= abs(target_dur - (cur_t + dur))):
            wc.unlink(missing_ok=True); mp3.unlink(missing_ok=True); break
        _run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(wc), "-af", f"afade=t=in:st=0:d=0.03:curve=hsin,afade=t=out:st={max(0.0, dur - 0.12):.3f}:d=0.12:curve=hsin", str(ws)], 30)
        wc.unlink(missing_ok=True); ws.rename(wc); dur = _get_dur(wc)
        txt = _fetch_ayah_exact_quran_text(surah, ay)
        segs.append({"ayah": ay, "raw_text": txt, "start": cur_t, "end": cur_t + dur, "dur": dur, "wav": wc, "theme": _classify_ayah_theme(txt, def_th)})
        cur_t += dur; print(f"   📖 [{tag}] الآية {surah}:{ay} ({dur:.1f}ث)", flush=True)
        if cur_t >= target_dur - 4.0 and ay >= max_end:
            break
    return segs, urec


def _send_telegram(video_path: Path, caption: str):
    tok, cid = (os.getenv("TELEGRAM_BOT_TOKEN") or "").strip(), (os.getenv("TELEGRAM_CHAT_ID") or os.getenv("TELEGRAM_REPORT_CHAT_ID") or "").strip()
    if not tok or not cid:
        return
    with open(video_path, "rb") as vf:
        r = requests.post(f"https://api.telegram.org/bot{tok}/sendVideo", data={"chat_id": cid, "caption": caption[:1024], "supports_streaming": "true"}, files={"video": vf}, timeout=150)
    print(f"{'✅ تم إرسال' if (r.status_code == 200 and r.json().get('ok')) else '⚠️ تعذر إرسال'} {video_path.name}", flush=True)


def _assemble_variant(bmode: str, blbl: str, passage: dict, rec_k: str, auto_pick: bool, strict_rec: bool, args, work_dir: Path, out_mp4: Path, bank_state: dict, sfx_cache: dict, gemini: _GeminiPoolClient | None, ai_ctx: dict, u_urls: set, u_ids: set, u_fids: set, u_hashes: set, bank_md5s: set, state: dict, slot_k: str, excl_ids: set) -> dict:
    chosen, segs, final_rec = passage, [], rec_k
    for att in range(3):
        surah = chosen["surah"]; s_name, _ = _fetch_surah_info(surah); active_rec = rec_k
        if auto_pick:
            prevs = []
            for a_i in range(chosen["start"], min(chosen["start"] + 3, chosen["max_end"] + 1)):
                try:
                    prevs.append(_fetch_ayah_exact_quran_text(surah, a_i))
                except Exception:
                    break
            active_rec = _choose_reciter_via_gemini(chosen, prevs, gemini, rec_k)
        print(f"\n🕌 [{blbl}] {s_name} (من الآية {chosen['start']}) | القارئ: {RECITERS[active_rec]['name_ar']}", flush=True)
        segs, final_rec = _prepare_ayahs(surah, chosen["start"], chosen["max_end"], active_rec, args.target_dur, work_dir, chosen["category"], strict_rec, bmode)
        if args.surah or segs[-1]["end"] >= 36.0 or att == 2:
            break
        chosen = _pick_passage(args, state, slot_k, excl_ids | {chosen["id"]}); _save_daily_state(state)

    surah = chosen["surah"]; s_name, _ = _fetch_surah_info(surah); end_ay, tail_pad = segs[-1]["ayah"], 1.1
    total_dur = segs[-1]["end"] + tail_pad
    all_sub_plans = _plan_scenes_via_gemini(surah, s_name, segs, bank_state, gemini)
    for sg, sps in zip(segs, all_sub_plans):
        sg["theme"] = sps[0]["theme"]

    rec_wav = work_dir / f"{bmode}_rec.wav"
    _run(["ffmpeg", "-y", "-loglevel", "error", *[a for s in segs for a in ("-i", str(s["wav"]))], "-filter_complex", "".join(f"[{i}:a]" for i in range(len(segs))) + f"concat=n={len(segs)}:v=0:a=1,apad=pad_dur={tail_pad:.1f}[a]", "-map", "[a]", "-t", f"{total_dur:.3f}", str(rec_wav)], 60)

    timeline = []
    for s_idx, (sg, sub_list) in enumerate(zip(segs, all_sub_plans)):
        for sub_idx, pl in enumerate(sub_list):
            is_very_last = (s_idx == len(segs) - 1) and (sub_idx == len(sub_list) - 1)
            th, sdur = pl["theme"], pl["dur"] + (tail_pad if is_very_last else 0.0)
            nc = max(1, min(2, math.ceil(sdur / 7.2)))
            gt = min(7.4, max(4.8, (sdur / nc) + 0.5))
            clips = _fetch_unique_clips_for_ayah(pl, nc, work_dir, u_urls, u_ids, u_fids, u_hashes, bank_md5s, bank_state, sfx_cache, gemini, ai_ctx, not args.skip_bank, True, gt)
            fb_used = th
            if len(clips) < nc:
                for fb in AYAH_SCENE_PROFILES[th].get("fallback_themes", []):
                    if fb != th:
                        got = _fetch_unique_clips_for_ayah({"ayah": pl["ayah"], "theme": fb, "audio_profile": pl["audio_profile"], "bank_tags": [], "stock_tag": AYAH_SCENE_PROFILES[fb]["bank_tags"][0], "gemini_planned_bank": True, "tafsir_brief": pl["tafsir_brief"], "stock_queries": AYAH_SCENE_PROFILES[fb]["stock_queries"], "forbidden_words": pl["forbidden_words"]}, nc - len(clips), work_dir, u_urls, u_ids, u_fids, u_hashes, bank_md5s, bank_state, sfx_cache, gemini, ai_ctx, not args.skip_bank, False, gt)
                        if got:
                            clips.extend(got); fb_used = fb
                        if len(clips) >= nc:
                            break
            if not clips:
                raise RuntimeError(f"تعذر توفير شرائح مطابقة للآية {surah}:{sg['ayah']} وفق الضوابط.")
            for cp, cs in clips:
                eff_th = fb_used if (not str(cs).startswith("ai:") and fb_used != th and len(clips) > 1) else th
                timeline.append({"path": cp, "dur": sdur / len(clips), "theme": eff_th, "audio_profile": pl.get("audio_profile") or AYAH_SCENE_PROFILES[eff_th].get("default_sfx", "none"), "brief": pl["tafsir_brief"], "src": cs})

    sfx_wav = _build_timeline_sfx(timeline, total_dur, work_dir, sfx_cache, gemini, bmode) if args.sfx_vol > 0 else None
    hdr_png, logo_png = work_dir / f"{bmode}_hdr.png", work_dir / f"{bmode}_logo.png"
    has_hdr = _render_header_png(f"{s_name} ({_ar_digits(chosen['start'])}-{_ar_digits(end_ay)})", RECITERS[final_rec]["name_ar"], hdr_png)
    has_logo = _build_brand_logo_png(bmode, logo_png)
    cards = [c for sg in segs for c in _split_long_ayah_visuals(sg["raw_text"], sg["ayah"], sg["start"], sg["end"])]

    inputs, next_i, sfx_i = ["-i", str(rec_wav)], 1, -1
    if sfx_wav and sfx_wav.exists():
        inputs.extend(["-i", str(sfx_wav)]); sfx_i = next_i; next_i += 1
    xf_d = min(0.35, min(t["dur"] for t in timeline) * 0.25) if len(timeline) > 1 else 0.0
    fc, vlbls = [], []
    for ti, ts in enumerate(timeline):
        ini, nd, cd = next_i, ts["dur"] + (0.0 if ti == len(timeline) - 1 else xf_d), _get_dur(ts["path"]); next_i += 1
        sf, iopt = ("", ["-t", f"{nd + 0.15:.3f}"]) if cd >= nd + 0.05 else ((f"setpts={(nd + 0.08) / max(0.5, cd):.4f}*PTS,", []) if nd <= cd * 1.65 else ("", ["-stream_loop", "-1", "-t", f"{nd + 0.15:.3f}"]))
        inputs.extend([*iopt, "-i", str(ts["path"])])
        grade = _G_LIFT if str(ts["src"]).startswith(("ai:", "bank:")) else AYAH_SCENE_PROFILES[ts["theme"]]["grade"]
        fc.append(f"[{ini}:v]{sf}trim=0:{nd:.3f},setpts=PTS-STARTPTS,scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,{grade},fps=24,settb=AVTB,setsar=1,format=yuv420p[v{ti}];")
        vlbls.append(f"v{ti}")
    cur_v = vlbls[0]
    if len(vlbls) > 1:
        off = timeline[0]["dur"]
        for k in range(1, len(vlbls)):
            ol = "rawv" if k == len(vlbls) - 1 else f"xf{k}"
            fc.append(f"[{cur_v}][{vlbls[k]}]xfade=transition=fade:duration={xf_d:.3f}:offset={off:.3f}[{ol}];"); cur_v, off = ol, off + timeline[k]["dur"]
    for ok_f, op, ol in ((has_hdr, hdr_png, "vhdr"), (has_logo, logo_png, "vlog")):
        if ok_f:
            inputs.extend(["-loop", "1", "-t", f"{total_dur:.3f}", "-i", str(op)]); fc.append(f"[{cur_v}][{next_i}:v]overlay=0:0:shortest=1[{ol}];"); cur_v = ol; next_i += 1
    for ci, cd in enumerate(cards):
        sp = work_dir / f"{bmode}_sub_{ci}.png"
        if _render_ayah_subtitle_png(cd["text"], sp):
            inputs.extend(["-loop", "1", "-t", f"{total_dur:.3f}", "-i", str(sp)]); fc.append(f"[{cur_v}][{next_i}:v]overlay=0:0:enable='between(t,{cd['start']:.3f},{cd['end']:.3f})':shortest=1[vs{ci}];"); cur_v = f"vs{ci}"; next_i += 1

    sv = max(0.0, min(0.45, args.sfx_vol))
    fade_a_st = max(0.0, total_dur - 1.25)
    fade_v_st = max(0.0, total_dur - 0.55)
    if sfx_i >= 0 and sv > 0:
        fc.append(f"[0:a]loudnorm=I=-14:TP=-1.5:LRA=11,volume=1.0[recit];[{sfx_i}:a]atrim=0:{total_dur:.3f},asetpts=PTS-STARTPTS,volume={sv:.2f}[sfx];[recit][sfx]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95,afade=t=out:st={fade_a_st:.3f}:d=1.20:curve=hsin[aout];")
    else:
        fc.append(f"[0:a]loudnorm=I=-14:TP=-1.5:LRA=11,alimiter=limit=0.95,afade=t=out:st={fade_a_st:.3f}:d=1.20:curve=hsin[aout];")
    fc.append(f"[{cur_v}]fade=t=out:st={fade_v_st:.3f}:d=0.55,format=yuv420p[vout]")

    print(f"🎬 [{blbl}] جاري المونتاج ({len(timeline)} مشهد متطابق مع التفسير والتلاوة)...", flush=True)
    _run(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", "".join(fc), "-map", "[vout]", "-map", "[aout]", "-t", f"{total_dur:.3f}", "-c:v", "libx264", "-preset", "medium", "-crf", "25", "-maxrate", "950k", "-bufsize", "1900k", "-movflags", "+faststart", "-fps_mode", "cfr", "-c:a", "aac", "-b:a", "96k", "-ar", "44100", str(out_mp4)], 360)
    mb = out_mp4.stat().st_size / (1024 * 1024)
    cap = f"📖 {s_name} (الآيات {chosen['start']}–{end_ay})\n🎙️ بصوت القارئ: {RECITERS[final_rec]['name_ar']}\n🏷️ الشعار: {blbl}\n⏱ المدة: {total_dur:.1f}ث | 🎞️ {len(timeline)} مشهد متطابق للتفسير | 📦 {mb:.1f} MB\n{'🔊 مؤثرات طبيعية نقية 10%' if sfx_wav else '🔇 تلاوة صافية خشوعاً'} | 🔥 {' • '.join(dict.fromkeys(s['theme'] for s in segs))}\n\n{_CFG_HASHTAGS}"
    print(f"✅ تم إنتاج [{blbl}] ({total_dur:.1f}ث | {mb:.1f} MB): {out_mp4}", flush=True)
    _send_telegram(out_mp4, cap)
    return {"date": datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M"), "variant": bmode, "passage_id": chosen["id"], "surah": surah, "ayahs": f"{chosen['start']}-{end_ay}", "reciter": final_rec, "clips_count": len(timeline), "duration": round(total_dur, 1)}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--preset", default="auto"); p.add_argument("--reciter", default="auto"); p.add_argument("--surah", type=int, default=0); p.add_argument("--start-ayah", type=int, default=0)
    p.add_argument("--target-dur", type=float, default=60.0); p.add_argument("--sfx-vol", type=float, default=0.10); p.add_argument("--skip-bank", action="store_true")
    p.add_argument("--out-prefix", default="daily_quran_reel"); p.add_argument("--out", default=""); args = p.parse_args()

    state, gemini = _load_daily_state(), _GeminiPoolClient()
    deapi_k = (os.getenv("DEAPI_API_KEY") or os.getenv("DEAPI_KEY") or "").strip()
    hf_toks = api_bank_worker._parse_hf_tokens() if api_bank_worker else []
    ai_ctx = {"enabled": bool(api_bank_worker and (deapi_k or hf_toks)), "deapi_key": deapi_k, "hf_tokens": hf_toks, "exhausted_tokens": set(), "dead_spaces": set(), "drawn": 0, "max_draws": 12, "t0": time.time()}
    print(f"🤖 مفاتيح Gemini: {len(gemini.keys)} | 🎨 الرسم: {'مفعل' if ai_ctx['enabled'] else 'معطل'} (deAPI={bool(deapi_k)}, HF×{len(hf_toks)}) | 🔊 نسبة المؤثرات: {int(args.sfx_vol*100)}%", flush=True)

    auto_rec = not (args.reciter and args.reciter != "auto" and args.reciter in RECITERS)
    if not auto_rec:
        malak_rec = args.reciter
    else:
        ri = int(state.get("reciter_idx", 0)) % len(RECITER_ROTATION_ORDER); malak_rec = RECITER_ROTATION_ORDER[ri]; state["reciter_idx"] = (ri + 1) % len(RECITER_ROTATION_ORDER)
    pm = _pick_passage(args, state, "used_passages")
    ph = _pick_passage(args, state, "used_passages_hawqala", {pm["id"]})
    _save_daily_state(state)

    bank_state, bank_md5s, bank_stock_ids = {"clips": {}}, set(), set()
    if not args.skip_bank and telegram_bank is not None:
        try:
            telegram_bank.sync_from_bot_updates(prune_deleted=True); bank_state = telegram_bank.load_bank_state()
            _, bank_md5s, bank_stock_ids = telegram_bank.get_used_media_fingerprints()
            print(f"📦 بنك تلجرام: {len(bank_state.get('clips', {}))} وسم | {len(bank_md5s)} بصمة مخزنة.", flush=True)
        except Exception as e:
            print(f"⚠️ تعذر مزامنة البنك: {e}", flush=True)

    prefix, out_dir, work_dir = (Path(args.out).stem if args.out else args.out_prefix), (Path(args.out).parent if args.out else Path(".")), Path(tempfile.mkdtemp(prefix="quran_daily_"))
    out_dir.mkdir(parents=True, exist_ok=True)
    try:
        uu, ui = set(), set(bank_stock_ids)
        uf, uh, sc = set(state.get("used_fids", [])), set(state.get("used_hashes", [])), {}
        h1 = _assemble_variant("malak", CHANNEL_NAME_AR, pm, malak_rec, auto_rec, False, args, work_dir, out_dir / f"{prefix}_malak.mp4", bank_state, sc, gemini, ai_ctx, uu, ui, uf, uh, bank_md5s, state, "used_passages", set())
        h2 = _assemble_variant("hawqala", f"{HAWQALA_TEXT_AR} 🌖", ph, "muaiqly", False, True, args, work_dir, out_dir / f"{prefix}_hawqala.mp4", bank_state, sc, gemini, ai_ctx, uu, ui, uf, uh, bank_md5s, state, "used_passages_hawqala", {h1["passage_id"]})
        st = _load_daily_state()
        st["history"] = (st["history"] + [h1, h2])[-80:]
        st["used_fids"] = (st.get("used_fids", []) + sorted(uf))[-240:]
        st["used_hashes"] = (st.get("used_hashes", []) + sorted(uh))[-300:]
        _save_daily_state(st)
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)
        if api_bank_worker is not None:
            shutil.rmtree(api_bank_worker.WORK_DIR, ignore_errors=True)


if __name__ == "__main__":
    main()
```
