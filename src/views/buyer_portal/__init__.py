from __future__ import annotations

"""
buyer_portal
------------
Dedicated package for Buyer-side screens of umAnI (Buyer Login, Buyer
Dashboard, and upcoming Offers/Profile workflows), kept completely separate
from the farmer-side screens in the repository root.
"""

from pathlib import Path

ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"
