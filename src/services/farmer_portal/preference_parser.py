from __future__ import annotations

from dataclasses import dataclass
from typing import Literal
import re

from . import ahp


CRITERIA_ORDER = ahp.CRITERIA_ORDER
PAYMENT_METHOD_ORDER = ahp.PAYMENT_METHOD_ORDER


@dataclass(frozen=True)
class CriteriaTemplate:
    template_id: str
    name: str
    judgments: dict[tuple[str, str], float]
    weights: tuple[float, float, float]
    is_perfect: bool
    consistency_ratio: float


@dataclass(frozen=True)
class PaymentTemplate:
    template_id: str
    name: str
    judgments: dict[tuple[str, str], float]
    weights: tuple[float, float, float]
    is_perfect: bool
    consistency_ratio: float


CRITERIA_TEMPLATES: tuple[CriteriaTemplate, ...] = (
    CriteriaTemplate(
        template_id="C1",
        name="Price Very High",
        judgments={
            ("offered_price", "distance"): 7.0,
            ("offered_price", "payment_conditions"): 7.0,
            ("distance", "payment_conditions"): 1.0,
        },
        weights=(0.778, 0.111, 0.111),
        is_perfect=True,
        consistency_ratio=0.0,
    ),
    CriteriaTemplate(
        template_id="C2",
        name="Price High",
        judgments={
            ("offered_price", "distance"): 5.0,
            ("offered_price", "payment_conditions"): 5.0,
            ("distance", "payment_conditions"): 1.0,
        },
        weights=(0.714, 0.143, 0.143),
        is_perfect=True,
        consistency_ratio=0.0,
    ),
    CriteriaTemplate(
        template_id="C3",
        name="Price Medium",
        judgments={
            ("offered_price", "distance"): 3.0,
            ("offered_price", "payment_conditions"): 3.0,
            ("distance", "payment_conditions"): 1.0,
        },
        weights=(0.600, 0.200, 0.200),
        is_perfect=True,
        consistency_ratio=0.0,
    ),
    CriteriaTemplate(
        template_id="C4",
        name="Price Slight Edge",
        judgments={
            ("offered_price", "distance"): 2.0,
            ("offered_price", "payment_conditions"): 2.0,
            ("distance", "payment_conditions"): 1.0,
        },
        weights=(0.500, 0.250, 0.250),
        is_perfect=True,
        consistency_ratio=0.0,
    ),
    CriteriaTemplate(
        template_id="C5",
        name="Distance Very High (tied with Payment)",
        judgments={
            ("offered_price", "distance"): 1/9,
            ("offered_price", "payment_conditions"): 1/9,
            ("distance", "payment_conditions"): 1.0,
        },
        weights=(0.053, 0.474, 0.474),
        is_perfect=True,
        consistency_ratio=0.0,
    ),
    CriteriaTemplate(
        template_id="C6",
        name="Distance High (tied with Payment)",
        judgments={
            ("offered_price", "distance"): 1/7,
            ("offered_price", "payment_conditions"): 1/7,
            ("distance", "payment_conditions"): 1.0,
        },
        weights=(0.066, 0.467, 0.467),
        is_perfect=True,
        consistency_ratio=0.0,
    ),
    CriteriaTemplate(
        template_id="C7",
        name="Distance Medium (tied with Payment)",
        judgments={
            ("offered_price", "distance"): 1/5,
            ("offered_price", "payment_conditions"): 1/5,
            ("distance", "payment_conditions"): 1.0,
        },
        weights=(0.091, 0.455, 0.455),
        is_perfect=True,
        consistency_ratio=0.0,
    ),
    CriteriaTemplate(
        template_id="C8",
        name="Distance Strong (tied with Payment)",
        judgments={
            ("offered_price", "distance"): 1/3,
            ("offered_price", "payment_conditions"): 1/3,
            ("distance", "payment_conditions"): 1.0,
        },
        weights=(0.143, 0.429, 0.429),
        is_perfect=True,
        consistency_ratio=0.0,
    ),
    CriteriaTemplate(
        template_id="C9",
        name="Distance Sole High",
        judgments={
            ("offered_price", "distance"): 1/9,
            ("offered_price", "payment_conditions"): 1/3,
            ("distance", "payment_conditions"): 3.0,
        },
        weights=(0.077, 0.692, 0.231),
        is_perfect=True,
        consistency_ratio=0.0,
    ),
    CriteriaTemplate(
        template_id="C10",
        name="Payment Very High",
        judgments={
            ("offered_price", "distance"): 1.0,
            ("offered_price", "payment_conditions"): 1/9,
            ("distance", "payment_conditions"): 1/9,
        },
        weights=(0.091, 0.091, 0.818),
        is_perfect=True,
        consistency_ratio=0.0,
    ),
    CriteriaTemplate(
        template_id="C11",
        name="Payment High",
        judgments={
            ("offered_price", "distance"): 1.0,
            ("offered_price", "payment_conditions"): 1/5,
            ("distance", "payment_conditions"): 1/5,
        },
        weights=(0.143, 0.143, 0.714),
        is_perfect=True,
        consistency_ratio=0.0,
    ),
    CriteriaTemplate(
        template_id="C12",
        name="Payment Medium",
        judgments={
            ("offered_price", "distance"): 1.0,
            ("offered_price", "payment_conditions"): 1/3,
            ("distance", "payment_conditions"): 1/3,
        },
        weights=(0.2, 0.2, 0.6),
        is_perfect=True,
        consistency_ratio=0.0,
    ),
    CriteriaTemplate(
        template_id="C13",
        name="Price & Distance High, Payment Low",
        judgments={
            ("offered_price", "distance"): 1.0,
            ("offered_price", "payment_conditions"): 5.0,
            ("distance", "payment_conditions"): 5.0,
        },
        weights=(0.455, 0.455, 0.091),
        is_perfect=True,
        consistency_ratio=0.0,
    ),
    CriteriaTemplate(
        template_id="C14",
        name="Price & Payment High, Distance Low",
        judgments={
            ("offered_price", "distance"): 5.0,
            ("offered_price", "payment_conditions"): 1.0,
            ("distance", "payment_conditions"): 1/5,
        },
        weights=(0.455, 0.091, 0.455),
        is_perfect=True,
        consistency_ratio=0.0,
    ),
    CriteriaTemplate(
        template_id="C15",
        name="Distance & Payment High (tied), Price Low",
        judgments={
            ("offered_price", "distance"): 1/5,
            ("offered_price", "payment_conditions"): 1/5,
            ("distance", "payment_conditions"): 1.0,
        },
        weights=(0.091, 0.455, 0.455),
        is_perfect=True,
        consistency_ratio=0.0,
    ),
    CriteriaTemplate(
        template_id="C16",
        name="Balanced",
        judgments={
            ("offered_price", "distance"): 1.0,
            ("offered_price", "payment_conditions"): 1.0,
            ("distance", "payment_conditions"): 1.0,
        },
        weights=(0.333, 0.333, 0.333),
        is_perfect=True,
        consistency_ratio=0.0,
    ),
    CriteriaTemplate(
        template_id="C17",
        name="Price High, Distance Medium, Payment Low",
        judgments={
            ("offered_price", "distance"): 5.0,
            ("offered_price", "payment_conditions"): 7.0,
            ("distance", "payment_conditions"): 3.0,
        },
        weights=(0.731, 0.188, 0.081),
        is_perfect=False,
        consistency_ratio=0.0559,
    ),
    CriteriaTemplate(
        template_id="C18",
        name="Price High, Distance Low, Payment Medium",
        judgments={
            ("offered_price", "distance"): 7.0,
            ("offered_price", "payment_conditions"): 5.0,
            ("distance", "payment_conditions"): 1/3,
        },
        weights=(0.731, 0.081, 0.188),
        is_perfect=False,
        consistency_ratio=0.0559,
    ),
    CriteriaTemplate(
        template_id="C19",
        name="Price Low, Distance High, Payment Medium",
        judgments={
            ("offered_price", "distance"): 1/5,
            ("offered_price", "payment_conditions"): 1/3,
            ("distance", "payment_conditions"): 3.0,
        },
        weights=(0.105, 0.637, 0.258),
        is_perfect=False,
        consistency_ratio=0.0332,
    ),
    CriteriaTemplate(
        template_id="C20",
        name="Price Medium, Distance High, Payment Low",
        judgments={
            ("offered_price", "distance"): 1/3,
            ("offered_price", "payment_conditions"): 3.0,
            ("distance", "payment_conditions"): 5.0,
        },
        weights=(0.258, 0.637, 0.105),
        is_perfect=False,
        consistency_ratio=0.0332,
    ),
    CriteriaTemplate(
        template_id="C21",
        name="Price Medium, Distance Low, Payment High",
        judgments={
            ("offered_price", "distance"): 3.0,
            ("offered_price", "payment_conditions"): 1/3,
            ("distance", "payment_conditions"): 1/5,
        },
        weights=(0.258, 0.105, 0.637),
        is_perfect=False,
        consistency_ratio=0.0332,
    ),
)


PAYMENT_TEMPLATES: tuple[PaymentTemplate, ...] = (
    PaymentTemplate(
        template_id="P1",
        name="Cash Very High",
        judgments={
            ("cash_upon_weighing", "bank_transfer"): 7.0,
            ("cash_upon_weighing", "cash_on_delivery"): 7.0,
            ("bank_transfer", "cash_on_delivery"): 1.0,
        },
        weights=(0.778, 0.111, 0.111),
        is_perfect=True,
        consistency_ratio=0.0,
    ),
    PaymentTemplate(
        template_id="P2",
        name="Cash High",
        judgments={
            ("cash_upon_weighing", "bank_transfer"): 5.0,
            ("cash_upon_weighing", "cash_on_delivery"): 5.0,
            ("bank_transfer", "cash_on_delivery"): 1.0,
        },
        weights=(0.714, 0.143, 0.143),
        is_perfect=True,
        consistency_ratio=0.0,
    ),
    PaymentTemplate(
        template_id="P3",
        name="Cash Medium",
        judgments={
            ("cash_upon_weighing", "bank_transfer"): 3.0,
            ("cash_upon_weighing", "cash_on_delivery"): 3.0,
            ("bank_transfer", "cash_on_delivery"): 1.0,
        },
        weights=(0.600, 0.200, 0.200),
        is_perfect=True,
        consistency_ratio=0.0,
    ),
    PaymentTemplate(
        template_id="P4",
        name="Cash Slight Edge",
        judgments={
            ("cash_upon_weighing", "bank_transfer"): 2.0,
            ("cash_upon_weighing", "cash_on_delivery"): 2.0,
            ("bank_transfer", "cash_on_delivery"): 1.0,
        },
        weights=(0.500, 0.250, 0.250),
        is_perfect=True,
        consistency_ratio=0.0,
    ),
    PaymentTemplate(
        template_id="P5",
        name="Bank Very High (tied with COD)",
        judgments={
            ("cash_upon_weighing", "bank_transfer"): 1/9,
            ("cash_upon_weighing", "cash_on_delivery"): 1/9,
            ("bank_transfer", "cash_on_delivery"): 1.0,
        },
        weights=(0.053, 0.474, 0.474),
        is_perfect=True,
        consistency_ratio=0.0,
    ),
    PaymentTemplate(
        template_id="P6",
        name="Bank High (tied with COD)",
        judgments={
            ("cash_upon_weighing", "bank_transfer"): 1/7,
            ("cash_upon_weighing", "cash_on_delivery"): 1/7,
            ("bank_transfer", "cash_on_delivery"): 1.0,
        },
        weights=(0.066, 0.467, 0.467),
        is_perfect=True,
        consistency_ratio=0.0,
    ),
    PaymentTemplate(
        template_id="P7",
        name="Bank Medium (tied with COD)",
        judgments={
            ("cash_upon_weighing", "bank_transfer"): 1/5,
            ("cash_upon_weighing", "cash_on_delivery"): 1/5,
            ("bank_transfer", "cash_on_delivery"): 1.0,
        },
        weights=(0.091, 0.455, 0.455),
        is_perfect=True,
        consistency_ratio=0.0,
    ),
    PaymentTemplate(
        template_id="P8",
        name="Bank Strong (tied with COD)",
        judgments={
            ("cash_upon_weighing", "bank_transfer"): 1/3,
            ("cash_upon_weighing", "cash_on_delivery"): 1/3,
            ("bank_transfer", "cash_on_delivery"): 1.0,
        },
        weights=(0.143, 0.429, 0.429),
        is_perfect=True,
        consistency_ratio=0.0,
    ),
    PaymentTemplate(
        template_id="P9",
        name="Bank Sole High",
        judgments={
            ("cash_upon_weighing", "bank_transfer"): 1/9,
            ("cash_upon_weighing", "cash_on_delivery"): 1/3,
            ("bank_transfer", "cash_on_delivery"): 3.0,
        },
        weights=(0.077, 0.692, 0.231),
        is_perfect=True,
        consistency_ratio=0.0,
    ),
    PaymentTemplate(
        template_id="P10",
        name="COD Very High",
        judgments={
            ("cash_upon_weighing", "bank_transfer"): 1.0,
            ("cash_upon_weighing", "cash_on_delivery"): 1/9,
            ("bank_transfer", "cash_on_delivery"): 1/9,
        },
        weights=(0.091, 0.091, 0.818),
        is_perfect=True,
        consistency_ratio=0.0,
    ),
    PaymentTemplate(
        template_id="P11",
        name="COD High",
        judgments={
            ("cash_upon_weighing", "bank_transfer"): 1.0,
            ("cash_upon_weighing", "cash_on_delivery"): 1/5,
            ("bank_transfer", "cash_on_delivery"): 1/5,
        },
        weights=(0.143, 0.143, 0.714),
        is_perfect=True,
        consistency_ratio=0.0,
    ),
    PaymentTemplate(
        template_id="P12",
        name="COD Medium",
        judgments={
            ("cash_upon_weighing", "bank_transfer"): 1.0,
            ("cash_upon_weighing", "cash_on_delivery"): 1/3,
            ("bank_transfer", "cash_on_delivery"): 1/3,
        },
        weights=(0.2, 0.2, 0.6),
        is_perfect=True,
        consistency_ratio=0.0,
    ),
    PaymentTemplate(
        template_id="P13",
        name="Cash & Bank High, COD Low",
        judgments={
            ("cash_upon_weighing", "bank_transfer"): 1.0,
            ("cash_upon_weighing", "cash_on_delivery"): 5.0,
            ("bank_transfer", "cash_on_delivery"): 5.0,
        },
        weights=(0.455, 0.455, 0.091),
        is_perfect=True,
        consistency_ratio=0.0,
    ),
    PaymentTemplate(
        template_id="P14",
        name="Cash & COD High, Bank Low",
        judgments={
            ("cash_upon_weighing", "bank_transfer"): 5.0,
            ("cash_upon_weighing", "cash_on_delivery"): 1.0,
            ("bank_transfer", "cash_on_delivery"): 1/5,
        },
        weights=(0.455, 0.091, 0.455),
        is_perfect=True,
        consistency_ratio=0.0,
    ),
    PaymentTemplate(
        template_id="P15",
        name="Bank & COD High (tied), Cash Low",
        judgments={
            ("cash_upon_weighing", "bank_transfer"): 1/5,
            ("cash_upon_weighing", "cash_on_delivery"): 1/5,
            ("bank_transfer", "cash_on_delivery"): 1.0,
        },
        weights=(0.091, 0.455, 0.455),
        is_perfect=True,
        consistency_ratio=0.0,
    ),
    PaymentTemplate(
        template_id="P16",
        name="Balanced",
        judgments={
            ("cash_upon_weighing", "bank_transfer"): 1.0,
            ("cash_upon_weighing", "cash_on_delivery"): 1.0,
            ("bank_transfer", "cash_on_delivery"): 1.0,
        },
        weights=(0.333, 0.333, 0.333),
        is_perfect=True,
        consistency_ratio=0.0,
    ),
    PaymentTemplate(
        template_id="P17",
        name="Bank Preferred, Cash Acceptable",
        judgments={
            ("cash_upon_weighing", "bank_transfer"): 1/3,
            ("cash_upon_weighing", "cash_on_delivery"): 3.0,
            ("bank_transfer", "cash_on_delivery"): 5.0,
        },
        weights=(0.258, 0.637, 0.105),
        is_perfect=False,
        consistency_ratio=0.0332,
    ),
    PaymentTemplate(
        template_id="P18",
        name="Bank Preferred, Cash Avoid",
        judgments={
            ("cash_upon_weighing", "bank_transfer"): 1/5,
            ("cash_upon_weighing", "cash_on_delivery"): 1/3,
            ("bank_transfer", "cash_on_delivery"): 3.0,
        },
        weights=(0.105, 0.637, 0.258),
        is_perfect=False,
        consistency_ratio=0.0332,
    ),
    PaymentTemplate(
        template_id="P19",
        name="COD Preferred, Cash Acceptable",
        judgments={
            ("cash_upon_weighing", "bank_transfer"): 3.0,
            ("cash_upon_weighing", "cash_on_delivery"): 1/3,
            ("bank_transfer", "cash_on_delivery"): 1/5,
        },
        weights=(0.258, 0.105, 0.637),
        is_perfect=False,
        consistency_ratio=0.0332,
    ),
)

CRITERIA_TEMPLATE_MAP = {t.template_id: t for t in CRITERIA_TEMPLATES}
PAYMENT_TEMPLATE_MAP = {t.template_id: t for t in PAYMENT_TEMPLATES}

DEFAULT_CRITERIA_TEMPLATE = CRITERIA_TEMPLATE_MAP["C16"]
DEFAULT_PAYMENT_TEMPLATE = PAYMENT_TEMPLATE_MAP["P16"]


CRITERIA_KEYWORDS = {
    "offered_price": {
        "explicit": [
            "highest price", "best price", "better price", "good price",
            "price most important", "price is most important", "prioritize price",
            "price priority", "maximize price", "price first", "price above all",
            "want highest price", "prefer high price", "prefer highest price",
            "price matters most", "price matters most to me",
        ],
        "mention": [
            "price", "rate", "per kilo", "per kg", "pricing", "cost",
            "how much", "amount", "value",
        ],
    },
    "distance": {
        "explicit": [
            "nearest buyer", "closest buyer", "nearest", "closest",
            "distance most important", "distance is most important",
            "prioritize distance", "distance priority", "minimize distance",
            "distance first", "distance above all", "want nearest",
            "prefer nearby", "prefer closest", "nearby buyer",
            "nearby buyers only", "local buyer", "local buyers",
            "close to me", "close by", "near me", "nearby only",
        ],
        "mention": [
            "distance", "far", "location", "area", "region", "province",
            "barangay", "city", "municipality", "how far",
        ],
    },
    "payment_conditions": {
        "explicit": [
            "payment terms most important", "payment conditions most important",
            "payment most important", "secure payment most important",
            "payment priority", "prioritize payment", "payment first",
            "payment above all", "terms most important", "secure terms",
            "payment terms matter most", "secure payment matters most",
        ],
        "mention": [
            "payment", "terms", "pay", "secure", "immediate", "on delivery",
            "upon weighing", "cash", "bank", "transfer", "method", "condition",
            "how paid", "payment method",
        ],
    },
}

TAGALOG_CRITERIA_KEYWORDS = {
    "offered_price": {
        "explicit": [
            "pinakamataas na presyo", "mahal na presyo", "magandang presyo",
            "presyo ang pinakamahalaga", "prayoridad ang presyo",
        ],
        "mention": ["presyo", "rate", "bawat kilo", "halaga"],
    },
    "distance": {
        "explicit": [
            "pinakamalapit", "malapit na buyer", "distansya ang pinakamahalaga",
            "prayoridad ang distansya", "malapit lang", "malapit sa akin",
            "malapit na buyers", "lokal na buyer", "sa lugar ko lang",
        ],
        "mention": ["malapit", "distansya", "lokasyon", "lugar", "barangay", "lungsod"],
    },
    "payment_conditions": {
        "explicit": [
            "bayad ang pinakamahalaga", "payment terms ang pinakamahalaga",
            "segurong bayad", "prayoridad ang pagbabayad",
        ],
        "mention": ["bayad", "pagbabayad", "cash", "seguro", "tiyak", "para sa bayad"],
    },
}

PAYMENT_METHOD_KEYWORDS = {
    "cash_upon_weighing": {
        "explicit": [
            "cash upon weighing", "cash on weighing", "prefer cash upon weighing",
            "want cash upon weighing", "cash upon weighing preferred",
            "cash upon weighing is best", "cash sa timbang", "bayad sa timbang",
            "tunay na pera sa timbang", "bayad kapag tinimbang",
        ],
        "mention": [
            "cash", "weighing", "timbang", "cash payment", "physical cash",
        ],
        "acceptance": [
            "accept cash", "cash is okay", "cash is fine", "okay with cash",
            "cash accepted", "we accept cash",
        ],
    },
    "bank_transfer": {
        "explicit": [
            "bank transfer", "prefer bank transfer", "want bank transfer",
            "bank transfer preferred", "bank transfer is best",
            "online transfer", "digital payment", "transfer to bank",
            "bank deposit", "direct deposit",
        ],
        "mention": [
            "bank", "transfer", "online", "gcash", "maya", "digital",
            "bank account", "account transfer",
        ],
        "acceptance": [
            "accept bank", "bank is okay", "bank is fine", "okay with bank",
            "bank transfer accepted", "we accept bank transfer",
        ],
    },
    "cash_on_delivery": {
        "explicit": [
            "cash on delivery", "cod", "prefer cash on delivery",
            "want cash on delivery", "cod preferred", "cod is best",
            "cash on delivery preferred", "cash sa delivery",
            "bayad sa delivery", "bayad pagdating", "bayad upon delivery",
        ],
        "mention": [
            "delivery", "cod", "on delivery", "upon delivery",
            "cash on delivery", "payment on delivery",
        ],
        "acceptance": [
            "accept cod", "cod is okay", "cod is fine", "okay with cod",
            "cash on delivery accepted", "we accept cod",
        ],
    },
}

TAGALOG_PAYMENT_KEYWORDS = {
    "cash_upon_weighing": {
        "explicit": [
            "cash sa timbang", "bayad sa timbang", "tunay na pera sa timbang",
        ],
        "mention": ["cash", "pera", "timbang"],
        "acceptance": ["okay ang cash", "tanggap cash"],
    },
    "bank_transfer": {
        "explicit": ["bank transfer", "online bayad", "gcash", "maya"],
        "mention": ["bank", "transfer", "online", "gcash", "maya"],
        "acceptance": ["okay ang bank", "tanggap bank transfer"],
    },
    "cash_on_delivery": {
        "explicit": ["cod", "cash on delivery", "bayad sa delivery", "bayad pagdating"],
        "mention": ["delivery", "hatid", "cod"],
        "acceptance": ["okay ang cod", "tanggap cod"],
    },
}


CRITERIA_KEYWORD_MAP = {
    "en": CRITERIA_KEYWORDS,
    "tl": TAGALOG_CRITERIA_KEYWORDS,
}

PAYMENT_KEYWORD_MAP = {
    "en": PAYMENT_METHOD_KEYWORDS,
    "tl": TAGALOG_PAYMENT_KEYWORDS,
}


@dataclass(frozen=True)
class PreferenceClassification:
    criteria_preferences: dict[str, Literal["explicit", "mention", "acceptance", "none"]]
    payment_preferences: dict[str, Literal["explicit", "mention", "acceptance", "none"]]
    matched_keywords: list[str]
    language: str


@dataclass(frozen=True)
class ParsedPreference:
    criteria_template_id: str
    payment_template_id: str
    criteria_judgments: dict[tuple[str, str], float]
    payment_judgments: dict[tuple[str, str], float]
    criteria_confidence: float
    payment_confidence: float
    matched_keywords: list[str]
    language_detected: str
    needs_clarification: bool
    clarification_reason: str | None
    criteria_preference_type: Literal["explicit", "mentioned", "none"]
    payment_preference_type: Literal["explicit", "mentioned", "none"]


def _normalize_text(text: str) -> str:
    return text.lower().strip()


def _detect_language(text: str) -> str:
    normalized = _normalize_text(text)
    tagalog_markers = [
        "ako", "ko", "ang", "ng", "sa", "ay", "para", "gusto", "ayaw",
        "pero", "kasi", "kaya", "dapat", "pwede", "hindi", "oo", "opo",
        "salamat", "malapit", "presyo", "bayad", "pera", "buhay", "trabaho",
    ]
    for marker in tagalog_markers:
        if re.search(rf"\b{re.escape(marker)}\b", normalized):
            return "tl"
    return "en"


def _classify_preferences(text: str, language: str) -> PreferenceClassification:
    normalized = _normalize_text(text)
    criteria_kw = CRITERIA_KEYWORD_MAP.get(language, CRITERIA_KEYWORDS)
    payment_kw = PAYMENT_KEYWORD_MAP.get(language, PAYMENT_METHOD_KEYWORDS)

    criteria_result = {}
    payment_result = {}
    matched = []

    for criterion in CRITERIA_ORDER:
        kw_data = criteria_kw.get(criterion, {})
        explicit = _matches_any(normalized, kw_data.get("explicit", []))
        mention = _matches_any(normalized, kw_data.get("mention", []))
        if explicit:
            criteria_result[criterion] = "explicit"
            matched.extend(_matched_keywords(normalized, kw_data.get("explicit", [])))
        elif mention:
            criteria_result[criterion] = "mention"
            matched.extend(_matched_keywords(normalized, kw_data.get("mention", [])))
        else:
            criteria_result[criterion] = "none"

    for method in PAYMENT_METHOD_ORDER:
        kw_data = payment_kw.get(method, {})
        explicit = _matches_any(normalized, kw_data.get("explicit", []))
        mention = _matches_any(normalized, kw_data.get("mention", []))
        acceptance = _matches_any(normalized, kw_data.get("acceptance", []))
        if explicit:
            payment_result[method] = "explicit"
            matched.extend(_matched_keywords(normalized, kw_data.get("explicit", [])))
        elif mention:
            payment_result[method] = "mention"
            matched.extend(_matched_keywords(normalized, kw_data.get("mention", [])))
        elif acceptance:
            payment_result[method] = "acceptance"
            matched.extend(_matched_keywords(normalized, kw_data.get("acceptance", [])))
        else:
            payment_result[method] = "none"

    return PreferenceClassification(
        criteria_preferences=criteria_result,
        payment_preferences=payment_result,
        matched_keywords=list(dict.fromkeys(matched)),
        language=language,
    )


def _matches_any(text: str, keywords: list[str]) -> bool:
    return any(_keyword_matches(text, k) for k in keywords)


def _matched_keywords(text: str, keywords: list[str]) -> list[str]:
    return [k for k in keywords if _keyword_matches(text, k)]


def _keyword_matches(text: str, keyword: str) -> bool:
    kw_parts = keyword.lower().split()
    if len(kw_parts) == 1:
        return re.search(rf"\b{re.escape(keyword)}\b", text) is not None
    return all(re.search(rf"\b{re.escape(part)}\b", text) is not None for part in kw_parts)


def _select_criteria_template(classification: PreferenceClassification) -> tuple[str, float, bool, str | None]:
    prefs = classification.criteria_preferences
    explicit_count = sum(1 for v in prefs.values() if v == "explicit")
    mention_count = sum(1 for v in prefs.values() if v == "mention")

    if explicit_count == 0:
        if mention_count == 0:
            return ("C16", 0.3, True, "No recognizable price/distance/payment keywords found")
        if mention_count == 1:
            for c, v in prefs.items():
                if v == "mention":
                    if c == "offered_price":
                        return ("C4", 0.4, False, None)
                    if c == "distance":
                        return ("C8", 0.4, False, None)
                    if c == "payment_conditions":
                        return ("C12", 0.4, False, None)
        return ("C16", 0.3, True, None)

    if explicit_count == 1:
        for c, v in prefs.items():
            if v == "explicit":
                if c == "offered_price":
                    return ("C2", 0.8, False, None)
                if c == "distance":
                    return ("C9", 0.8, False, None)
                if c == "payment_conditions":
                    return ("C10", 0.8, False, None)

    if explicit_count == 2:
        explicit_set = {c for c, v in prefs.items() if v == "explicit"}
        if explicit_set == {"offered_price", "distance"}:
            return ("C13", 0.85, False, None)
        if explicit_set == {"offered_price", "payment_conditions"}:
            return ("C14", 0.85, False, None)
        if explicit_set == {"distance", "payment_conditions"}:
            return ("C15", 0.85, False, None)

    if explicit_count == 3:
        return ("C16", 0.6, True, "All three criteria marked as equally important")

    return ("C16", 0.3, True, "Ambiguous criteria preference")


def _select_payment_template(classification: PreferenceClassification) -> tuple[str, float, bool, str | None]:
    prefs = classification.payment_preferences
    explicit = {m for m, v in prefs.items() if v == "explicit"}
    mention = {m for m, v in prefs.items() if v == "mention"}
    acceptance = {m for m, v in prefs.items() if v == "acceptance"}

    if not explicit and not mention:
        return ("P16", 0.3, True, "No recognizable payment method preference")

    if len(explicit) == 1:
        method = next(iter(explicit))
        if method == "cash_upon_weighing":
            return ("P2", 0.8, False, None)
        if method == "bank_transfer":
            return ("P9", 0.8, False, None)
        if method == "cash_on_delivery":
            return ("P10", 0.8, False, None)

    if len(explicit) == 2:
        if explicit == {"cash_upon_weighing", "bank_transfer"}:
            return ("P13", 0.85, False, None)
        if explicit == {"cash_upon_weighing", "cash_on_delivery"}:
            return ("P14", 0.85, False, None)
        if explicit == {"bank_transfer", "cash_on_delivery"}:
            return ("P15", 0.85, False, None)

    if len(explicit) == 3:
        return ("P16", 0.6, True, "All three payment methods marked as equally preferred")

    if explicit == set() and mention:
        first_mention = next(iter(mention))
        if first_mention == "cash_upon_weighing":
            return ("P4", 0.4, False, None)
        if first_mention == "bank_transfer":
            return ("P8", 0.4, False, None)
        if first_mention == "cash_on_delivery":
            return ("P12", 0.4, False, None)

    if len(explicit) == 1 and len(acceptance) >= 1:
        method = next(iter(explicit))
        if method == "cash_upon_weighing":
            return ("P2", 0.7, False, None)
        if method == "bank_transfer":
            return ("P9", 0.7, False, None)
        if method == "cash_on_delivery":
            return ("P10", 0.7, False, None)

    return ("P16", 0.3, True, "Ambiguous payment method preference")


def _validate_judgments(judgments: dict[tuple[str, str], float], is_criteria: bool) -> tuple[bool, float]:
    try:
        if is_criteria:
            matrix = ahp.build_criteria_matrix(judgments)
            result = ahp.calculate_priority_vector(matrix, CRITERIA_ORDER)
        else:
            matrix = ahp.build_payment_method_matrix(judgments)
            result = ahp.calculate_priority_vector(matrix, PAYMENT_METHOD_ORDER)
        return result.passes_consistency, result.consistency_ratio
    except (ValueError, ahp.AHPComputationError):
        return False, 1.0


def parse_preference(text: str, language: str | None = None) -> ParsedPreference:
    if language is None:
        language = _detect_language(text)

    classification = _classify_preferences(text, language)

    criteria_template_id, criteria_conf, criteria_clarify, criteria_reason = _select_criteria_template(classification)
    payment_template_id, payment_conf, payment_clarify, payment_reason = _select_payment_template(classification)

    criteria_template = CRITERIA_TEMPLATE_MAP[criteria_template_id]
    payment_template = PAYMENT_TEMPLATE_MAP[payment_template_id]

    criteria_valid, criteria_cr = _validate_judgments(criteria_template.judgments, True)
    payment_valid, payment_cr = _validate_judgments(payment_template.judgments, False)

    needs_clarification = criteria_clarify or payment_clarify or not criteria_valid or not payment_valid
    clarification_reasons = []
    if criteria_clarify:
        clarification_reasons.append(f"Criteria: {criteria_reason}")
    if payment_clarify:
        clarification_reasons.append(f"Payment: {payment_reason}")
    if not criteria_valid:
        clarification_reasons.append(f"Criteria judgments failed validation (CR={criteria_cr:.4f})")
    if not payment_valid:
        clarification_reasons.append(f"Payment judgments failed validation (CR={payment_cr:.4f})")

    criteria_type = "none"
    if any(v == "explicit" for v in classification.criteria_preferences.values()):
        criteria_type = "explicit"
    elif any(v == "mention" for v in classification.criteria_preferences.values()):
        criteria_type = "mentioned"

    payment_type = "none"
    if any(v == "explicit" for v in classification.payment_preferences.values()):
        payment_type = "explicit"
    elif any(v == "mention" for v in classification.payment_preferences.values()):
        payment_type = "mentioned"

    return ParsedPreference(
        criteria_template_id=criteria_template_id,
        payment_template_id=payment_template_id,
        criteria_judgments=criteria_template.judgments,
        payment_judgments=payment_template.judgments,
        criteria_confidence=criteria_conf,
        payment_confidence=payment_conf,
        matched_keywords=classification.matched_keywords,
        language_detected=language,
        needs_clarification=needs_clarification,
        clarification_reason="; ".join(clarification_reasons) if clarification_reasons else None,
        criteria_preference_type=criteria_type,
        payment_preference_type=payment_type,
    )


def get_criteria_template(template_id: str) -> CriteriaTemplate | None:
    return CRITERIA_TEMPLATE_MAP.get(template_id)


def get_payment_template(template_id: str) -> PaymentTemplate | None:
    return PAYMENT_TEMPLATE_MAP.get(template_id)


def list_criteria_templates() -> tuple[CriteriaTemplate, ...]:
    return CRITERIA_TEMPLATES


def list_payment_templates() -> tuple[PaymentTemplate, ...]:
    return PAYMENT_TEMPLATES


def get_default_judgments() -> tuple[dict[tuple[str, str], float], dict[tuple[str, str], float]]:
    return DEFAULT_CRITERIA_TEMPLATE.judgments, DEFAULT_PAYMENT_TEMPLATE.judgments