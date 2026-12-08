#!/usr/bin/env python3
"""
scripts/test_quran_wrath_reel.py
================================
واجهة متوافقة مع جميع الاستدعاءات القديمة والجديدة:
تمرّر التنفيذ مباشرةً إلى المحرك اليومي المطوّر scripts/daily_quran_reel.py
مع الحفاظ على دعم جميع المعاملات (--preset, --reciter, --sfx-vol, --out ...).
"""

from __future__ import annotations

import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_REPO_ROOT))
sys.path.insert(0, str(_REPO_ROOT / "scripts"))

import daily_quran_reel

if __name__ == "__main__":
    daily_quran_reel.main()
