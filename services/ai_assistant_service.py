import math
import re
from difflib import SequenceMatcher
from typing import Callable, Optional, Tuple
import json
from datetime import date, timedelta

import pandas as pd

from services.ai_provider_openai import generate_text
from services.dashboard_service import (
    get_dashboard_kpi,
    get_top_produse_vandute,
    get_stoc_critic,
    get_cost_estimativ_preparate,
    get_vanzari_pe_metode_plata,
    get_consum_ingrediente,
)
from services.forecast_service import (
    get_top_risc_stoc_forecast,
    get_forecast_consum_ingrediente,
)
from services.aprovizionare_service import (
    get_recomandari_aprovizionare,
    get_indicatori_aprovizionare,
)
from services.furnizori_service import get_all_furnizori
from services.articole_service import get_all_articole
from services.produse_service import get_all_produse
from services.utilizatori_service import get_all_utilizatori
from services.pierderi_stoc_service import get_all_pierderi_stoc
from services.miscari_stoc_service import get_all_miscari_stoc
from services.clienti_service import get_all_clienti
from services.facturi_intrare_service import (
    get_all_facturi_intrare,
    get_factura_intrare_by_id,
    get_detalii_factura_intrare,
)
from services.facturi_iesire_service import (
    get_all_facturi_iesire,
    get_factura_iesire_by_id,
    get_detalii_factura_iesire,
)
from services.categorii_service import get_all_categorii

from services.retetar_service import (
    get_retetar_complet,
    get_retetar_pentru_produs,
    get_produse_pentru_retetar,
)


# =========================================================
# CONFIG
# =========================================================

DEFAULT_DASHBOARD_DAYS = 7
DEFAULT_PROFIT_DAYS = 30
DEFAULT_TOP_PRODUCTS_DAYS = 30
DEFAULT_FORECAST_HISTORY_DAYS = 30
DEFAULT_FORECAST_PREDICTION_DAYS = 7
DEFAULT_SUPPLY_HISTORY_DAYS = 30
DEFAULT_SUPPLY_PREDICTION_DAYS = 7

FUZZY_THRESHOLD_STRONG = 0.84
FUZZY_THRESHOLD_MEDIUM = 0.72
FUZZY_THRESHOLD_LOOSE = 0.60

ROUTE_DESCRIPTIONS = {
    "dashboard_kpi": "întrebări despre vânzări, încasări, KPI, bonuri, valoare medie bon",
    "profit_marja": "întrebări despre profit, marjă, profitabilitate, costuri și prețuri",
    "top_produse": "întrebări despre cele mai vândute produse, top produse, best seller",
    "stoc_critic": "întrebări despre articole în stoc critic, lipsuri, deficit de stoc",
    "forecast_risc": "întrebări despre forecast consum, risc de epuizare, stoc estimat",
    "aprovizionare": "întrebări despre ce trebuie comandat, priorități de aprovizionare",
    "furnizori": "întrebări despre furnizori existenți",
    "articole_stoc": "întrebări despre articole de stoc, stoc actual, preț achiziție, TVA, UM",
    "produse": "întrebări despre produse finite, subpreparate, marfă, adaos comercial, TVA",
    "utilizatori": "întrebări despre utilizatori, roluri, editare, ștergere",
    "clienti": "întrebări despre clienți existenți, tip client, CUI, date client",
    "facturi_intrare": "întrebări despre facturi de intrare, furnizori, totaluri, anulări",
    "facturi_iesire": "întrebări despre facturi de ieșire, clienți, totaluri, bon asociat",
    "retetar": "întrebări despre rețetar, componente, subpreparate și articole din rețetă",
    "categorii": "întrebări despre categorii și cote TVA",
    "managerial": "întrebări despre recomandări manageriale, riscuri operaționale și decizii",
    "pierderi_stoc": "întrebări despre pierderi de stoc, motive, cantități",
    "miscari_stoc": "întrebări despre istoricul mișcărilor de stoc",
    "despre_aplicatie": "întrebări despre arhitectură, model de date și logică aplicației",
}

KEYWORD_RULES = {
    "dashboard_kpi": [
        "vanzari", "incasari", "kpi", "bonuri", "valoare medie bon",
        "cate bonuri", "venit", "performanta", "cum stam la vanzari",
        "saptamana asta", "luna asta","metode plata", "metode de plata", "plata", "card", "numerar", "voucher",
        "incasari pe metode", "metoda de plata cea mai folosita",
    ],
    "profit_marja": [
        "profit", "marja", "profitabilitate", "rentabilitate",
        "adaos", "costuri", "preturi", "marja bruta", "sub cost", "vandute sub cost",
        "produse sub cost", "vand sub cost",
    ],
    "top_produse": [
        "top produse", "cele mai vandute", "best seller", "bestseller",
        "top vanzari", "produse vandute", "produse populare",
        "cel mai vandut produs", "produsul cel mai vandut",
        "se vinde cel mai bine", "ce produs se vinde cel mai bine",
        "cel mai bine vandut", "categorie se vinde", "categorii se vand", "categorie de produse se vand",
        "ce categorie de produse se vand", "categorie vanduta",
    ],
    "stoc_critic": [
        "stoc critic", "stoc mic", "stoc minim", "stocul_minim", "lipsuri", "deficit",
        "ce lipseste", "produse lipsa", "articole critice",
    ],
    "forecast_risc": [
        "forecast", "prognoza", "predictie", "risc de stoc",
        "risc de epuizare", "epuizare", "stoc estimat", "consum estimat",
        "ce articol va ramane fara stoc", "care este stocul estimat", "consum estimat",
        "consumul estimat", "urmatoarea perioada",
    ],
    "aprovizionare": [
        "aprovizionare", "ce trebuie comandat", "ce trebuie sa comand",
        "ce ar trebui comandat", "ce comand urgent", "de comandat",
        "prioritati aprovizionare", "recomandari aprovizionare",
        "cat trebuie sa comand", "prioritate ridicata", "in perioada urmatoare",
        "articol trebuie aprovizionat urgent", "ce cantitate ar trebui sa comand", "cantitate ar trebui sa comand",
        "cat sa comand", "ce comand pentru fiecare", "nu trebuie comandate",
        "ce articole nu trebuie comandate",
        "nu comand", "stoc suficient",
    ],
    "furnizori": [
        "furnizori", "furnizor", "lista furnizori", "ce furnizori exista",
        "care sunt furnizorii",
    ],
    "articole_stoc": [
        "articole de stoc", "articole stoc", "stoc actual",
        "pret achizitie", "tva", "unitate de masura", "um",
        "cat stoc are", "ce stoc are", "ingrediente se consuma",
        "ingrediente consumate", "consuma cel mai mult",
        "ce ingrediente se consuma", "cat s-a consumat", "consum mediu zilnic",
        "consumul mediu zilnic",
        "consumat din", "s-a consumat din",
    ],
    "produse": [
        "produse", "produs", "preparate", "subpreparate",
        "marfa", "adaos comercial", "ce produse exista",
        "cat costa produsul", "ce pret are produsul", "tva produs",
        "pret lista", "pret teoretic",
    ],
    "utilizatori": [
        "utilizatori", "utilizator", "roluri", "admin", "username",
    ],
    "clienti": [
        "clienti", "client", "persoana juridica", "persoana fizica",
        "cui client", "email client", "telefon client", "lista clienti",
    ],
    "facturi_intrare": [
        "facturi intrare", "factura intrare", "nota de receptie",
        "factura de la furnizor", "facturi furnizor", "intrare",
    ],
    "facturi_iesire": [
        "facturi iesire", "factura iesire", "factura catre client",
        "factura pentru client", "bon asociat factura",
    ],
    "retetar": [
        "retetar", "reteta", "reteta produs", "componente produs",
        "din ce este facut", "ingrediente", "subpreparat in reteta",
    ],
    "categorii": [
        "categorii", "categorie", "cota tva categorie", "tva categorie",
        "ce categorii exista",
    ],
    "managerial": [
        "ce decizii ar trebui sa ia un manager", "ce decizii ar trebuii sa iau ca si manager",
        "ce decizii ar trebui sa ia managerul", "riscuri operationale",
        "ce riscuri operationale exista", "recomandari manageriale",
        "ce ar trebui sa faca managerul", "ce probleme avem operational", "ce ar trebui sa imbunatatim",
        "ce putem imbunatati", "imbunatatim",
        "optimizam", "ce imbunatatiri", "ce recomandari ai",
    ],
    "pierderi_stoc": [
        "pierderi", "pierderi stoc", "pierdere stoc", "produse pierdute",
        "cantitati pierdute", "motive pierderi", "ce s-a pierdut",
    ],
    "miscari_stoc": [
        "miscari stoc", "miscare stoc", "istoric miscari", "intrari iesiri",
        "operatiuni stoc", "tranzactii stoc", "ce s-a intamplat cu",
    ],
    "despre_aplicatie": [
        "aplicatia", "cum functioneaza", "arhitectura", "model date",
        "baza de date", "logica aplicatiei", "despre proiect",
    ],
}

STOPWORDS_ENTITY = {
    "care", "sunt", "este", "ce", "cat", "cate", "cum", "unde", "cand", "de", "din",
    "in", "la", "pe", "pentru", "cu", "si", "sau", "avem", "exista", "arata", "spune",
    "despre", "ultimele", "ultima", "urmatoarele", "urgent", "top", "primele", "zile",
    "zi", "saptamana", "luna", "luni", "stoc", "produs", "produse", "furnizor", "furnizori",
    "utilizator", "utilizatori", "miscari", "miscare", "pierderi", "pierdere", "critic",
    "profit", "marja", "forecast", "aprovizionare", "vanzari", "bonuri", "kpi", "are",
    "avem", "lista", "date", "istoric", "rol", "pret", "cost", "tva", "adaos", "cantitate",
    "s", "a", "intamplat", "mai", "mare", "mica", "mic", "asta", "azi", "ieri",
    "trebuie", "comand", "comandat", "estimata", "estimat", "ridicata", "prioritate",
    "factura", "facturi", "intrare", "iesire", "clienti", "client", "categorie", "categorii",
    "retetar", "reteta",
}

DIRECT_QUESTION_PATTERNS = {
    "articol_stoc": [
        "cat stoc are", "ce stoc are", "stocul pentru", "stoc la",
        "pret achizitie", "ce pret de achizitie are", "ce tva are", "ce um are",
    ],
    "produs_detaliu": [
        "ce adaos are", "ce cost are", "ce pret are", "pretul pentru",
        "costul pentru", "adaosul pentru", "ce tva are", "tva produs", "cota tva",
        "pret lista", "pret teoretic",
    ],
    "furnizor_detaliu": [
        "exista furnizorul", "date furnizor", "telefon furnizor", "cui furnizor",
    ],
    "utilizator_detaliu": [
        "ce rol are", "exista utilizatorul", "rolul utilizatorului",
    ],
    "client_detaliu": [
        "exista clientul", "date client", "telefon client", "email client", "cui client",
    ],
    "factura_intrare_detaliu": [
        "factura intrare", "nota de receptie", "nr factura intrare", "factura de intrare",
    ],
    "factura_iesire_detaliu": [
        "factura iesire", "nr factura iesire", "bon asociat factura", "factura de iesire",
    ],
    "retetar_detaliu": [
        "reteta pentru", "retetar pentru", "ingrediente pentru", "din ce este facut",
        "componente pentru",
    ],
    "categorie_detaliu": [
        "ce tva are categoria", "cota tva categorie", "exista categoria",
    ],
    "pierdere_detaliu": [
        "pierderi la", "pierdere la", "exista pierderi la", "cat s-a pierdut",
        "ce s-a pierdut", "de cate ori apar pierderi", "pierderi pentru",
    ],
    "miscare_detaliu": [
        "miscari pentru", "miscari la", "miscare pentru", "istoric pentru",
        "ce s-a intamplat cu", "ce miscari au fost", "istoricul pentru",
    ],
}

ROUTE_PRIORITY = [
    "top_produse",
    "aprovizionare",
    "forecast_risc",
    "stoc_critic",
    "profit_marja",
    "dashboard_kpi",
    "facturi_intrare",
    "facturi_iesire",
    "miscari_stoc",
    "pierderi_stoc",
    "retetar",
    "articole_stoc",
    "produse",
    "clienti",
    "furnizori",
    "utilizatori",
    "categorii",
    "managerial",
    "despre_aplicatie",
]

VALID_ROUTES = set(ROUTE_DESCRIPTIONS.keys())


def _extract_json_object(text: str) -> dict:
    try:
        return json.loads(text)
    except Exception:
        pass

    try:
        start = text.find("{")
        end = text.rfind("}") + 1
        if start >= 0 and end > start:
            return json.loads(text[start:end])
    except Exception:
        pass

    return {}


def clasifica_intrebare_json_cu_openai(intrebare: str) -> dict:
    routes_text = "\n".join([f"- {k}: {v}" for k, v in ROUTE_DESCRIPTIONS.items()])

    prompt = f"""
Ești un clasificator pentru o aplicație de gestiune restaurant.

Trebuie să întorci DOAR JSON valid, fără explicații.

Rute disponibile:
{routes_text}

Schema JSON obligatorie:
{{
  "route": "una_din_rutele_disponibile_sau_necunoscuta",
  "period_days": null,
  "prediction_days": null,
  "entity": null,
  "metric": null,
  "confidence": 0.0
}}

Reguli:
- route trebuie să fie exact una dintre rutele disponibile sau "necunoscuta"
- period_days este număr de zile pentru trecut, dacă se poate deduce
- prediction_days este număr de zile pentru forecast/aprovizionare, dacă se poate deduce
- entity este produs/articol/client/furnizor dacă apare clar
- metric poate fi: vanzari, profit, stoc, consum, tva, aprovizionare, pret, cost, marja
- confidence între 0 și 1
- nu inventa informații
- nu genera SQL

Întrebare:
{intrebare}
""".strip()

    try:
        raw = generate_text(prompt).strip()
        data = _extract_json_object(raw)

        route = _safe_str(data.get("route"), "necunoscuta")
        route = _normalize_text(route)

        if route not in VALID_ROUTES:
            route = "necunoscuta"

        return {
            "route": route,
            "period_days": data.get("period_days"),
            "prediction_days": data.get("prediction_days"),
            "entity": data.get("entity"),
            "metric": data.get("metric"),
            "confidence": _safe_float(data.get("confidence"), 0.0),
        }
    except Exception:
        return {
            "route": "necunoscuta",
            "period_days": None,
            "prediction_days": None,
            "entity": None,
            "metric": None,
            "confidence": 0.0,
        }


# =========================================================
# HELPERS GENERALI
# =========================================================

def _safe_float(value, default=0.0) -> float:
    try:
        if value is None:
            return default
        if isinstance(value, float) and math.isnan(value):
            return default
        if pd.isna(value):
            return default
        return float(value)
    except Exception:
        return default


def _safe_int(value, default=0) -> int:
    try:
        if value is None or pd.isna(value):
            return default
        return int(value)
    except Exception:
        return default


def _safe_str(value, default="-") -> str:
    if value is None:
        return default
    try:
        if pd.isna(value):
            return default
    except Exception:
        pass

    text = str(value).strip()
    return text if text else default


def _format_number(value, decimals=2) -> str:
    number = _safe_float(value, 0.0)
    return f"{number:.{decimals}f}"


def _format_percent_from_fraction(value) -> str:
    number = _safe_float(value, 0.0) * 100
    return f"{number:.2f}%"


def _normalize_text(text: str) -> str:
    replacements = {
        "ă": "a",
        "â": "a",
        "î": "i",
        "ș": "s",
        "ş": "s",
        "ț": "t",
        "ţ": "t",
    }
    text = (text or "").lower().strip()
    for src, dst in replacements.items():
        text = text.replace(src, dst)
    return text


def _truncate_text(text: str, max_chars: int = 12000) -> str:
    text = text.strip()
    if len(text) <= max_chars:
        return text
    return text[:max_chars] + "\n\n[Context trunchiat pentru stabilitate.]"


def _is_empty_df(df) -> bool:
    return df is None or not isinstance(df, pd.DataFrame) or df.empty


def _first_existing(row, *keys, default="-"):
    for key in keys:
        if key in row:
            value = row.get(key)
            text = _safe_str(value, default="")
            if text:
                return text
    return default


def _contains_any(text: str, patterns: list[str]) -> bool:
    q = _normalize_text(text)
    return any(_normalize_text(pattern) in q for pattern in patterns)


def _to_datetime_safe(series: pd.Series) -> pd.Series:
    return pd.to_datetime(series, errors="coerce")


def _get_pret_teoretic_din_row(row) -> Optional[float]:
    if "Pret_teoretic" in row and pd.notna(row.get("Pret_teoretic")):
        return _safe_float(row.get("Pret_teoretic"))
    if "Pret_vanzare_calculat" in row and pd.notna(row.get("Pret_vanzare_calculat")):
        return _safe_float(row.get("Pret_vanzare_calculat"))
    return None


def _get_pret_lista_din_row(row) -> Optional[float]:
    if "Pret_lista_activ" in row and pd.notna(row.get("Pret_lista_activ")):
        return _safe_float(row.get("Pret_lista_activ"))
    return None


def _get_pret_pentru_comparatie(row) -> Optional[float]:
    pret_lista = _get_pret_lista_din_row(row)
    if pret_lista is not None:
        return pret_lista
    return _get_pret_teoretic_din_row(row)


def _format_client_name(row) -> str:
    tip_client = _first_existing(row, "Tip_client", default="")
    if tip_client == "PersoanaFizica":
        nume = _first_existing(row, "Nume", default="")
        prenume = _first_existing(row, "Prenume", default="")
        nume_complet = f"{nume} {prenume}".strip()
        return nume_complet if nume_complet else "Client PF"
    return _first_existing(row, "Denumire", default="Client PJ")


# =========================================================
# INTERPRETARE PERIOADE
# =========================================================

def _extract_days_for_past(question: str, default: int) -> int:
    q = _normalize_text(question)

    if "azi" in q:
        return 1
    if "ieri" in q:
        return 2
    if "saptamana asta" in q or "saptamana aceasta" in q:
        return 7
    if "luna asta" in q or "luna aceasta" in q:
        return 30
    if "ultima saptamana" in q or "ultimele 7 zile" in q:
        return 7
    if "ultimele 14 zile" in q or "ultimele doua saptamani" in q:
        return 14
    if "ultima luna" in q or "ultimele 30 de zile" in q or "ultimele 30 zile" in q:
        return 30
    if "ultimele 60 de zile" in q or "ultimele 60 zile" in q:
        return 60
    if "ultimele 90 de zile" in q or "ultimele 90 zile" in q:
        return 90

    match = re.search(r"ultimele\s+(\d+)\s+zile", q)
    if match:
        return max(1, min(int(match.group(1)), 365))

    match = re.search(r"in\s+ultimele\s+(\d+)\s+zile", q)
    if match:
        return max(1, min(int(match.group(1)), 365))

    return default


def _extract_prediction_days(question: str, default: int) -> int:
    q = _normalize_text(question)

    if "urmatoarea saptamana" in q or "urmatoarele 7 zile" in q:
        return 7
    if "urmatoarele 14 zile" in q:
        return 14
    if "urmatoarele 30 de zile" in q or "urmatoarele 30 zile" in q:
        return 30

    match = re.search(r"urmatoarele\s+(\d+)\s+zile", q)
    if match:
        return max(1, min(int(match.group(1)), 90))

    match = re.search(r"peste\s+(\d+)\s+zile", q)
    if match:
        return max(1, min(int(match.group(1)), 90))

    return default


# =========================================================
# MATCHING PE ENTITĂȚI
# =========================================================

def _tokenize_question(question: str) -> list[str]:
    q = _normalize_text(question)
    tokens = re.findall(r"[a-zA-Z0-9_]+", q)
    return [t for t in tokens if t and t not in STOPWORDS_ENTITY and len(t) >= 2]


def _similarity(a: str, b: str) -> float:
    return SequenceMatcher(None, _normalize_text(a), _normalize_text(b)).ratio()


def _entity_score(question_tokens: list[str], candidate_text: str) -> float:
    candidate_norm = _normalize_text(candidate_text)
    if not candidate_norm:
        return 0.0

    joined_question = " ".join(question_tokens).strip()
    score = 0.0

    for token in question_tokens:
        if token in candidate_norm:
            score += 1.0

    if joined_question:
        score += 2.0 * _similarity(joined_question, candidate_norm)

    return score


def _find_best_match_in_df(
    df: pd.DataFrame,
    question: str,
    search_columns: list[str],
    min_similarity: float = FUZZY_THRESHOLD_MEDIUM,
):
    if _is_empty_df(df):
        return None, 0.0

    question_tokens = _tokenize_question(question)
    joined_question = " ".join(question_tokens).strip()

    if not joined_question:
        return None, 0.0

    best_row = None
    best_similarity = 0.0
    best_score = -1.0

    for _, row in df.iterrows():
        parts = []
        for col in search_columns:
            if col in df.columns:
                parts.append(_safe_str(row.get(col), ""))

        candidate = " ".join([p for p in parts if p]).strip()
        if not candidate:
            continue

        sim = _similarity(joined_question, candidate)
        score = _entity_score(question_tokens, candidate)

        if sim > best_similarity or (abs(sim - best_similarity) < 1e-9 and score > best_score):
            best_similarity = sim
            best_score = score
            best_row = row

    if best_row is not None and best_similarity >= min_similarity:
        return best_row, best_similarity

    return None, best_similarity


def _filter_rows_by_article_match(
    df: pd.DataFrame,
    question: str,
    article_columns: list[str],
    min_similarity: float = FUZZY_THRESHOLD_MEDIUM,
) -> pd.DataFrame:
    if _is_empty_df(df):
        return pd.DataFrame()

    question_tokens = _tokenize_question(question)
    joined_question = " ".join(question_tokens).strip()
    if not joined_question:
        return pd.DataFrame()

    matched_rows = []
    for _, row in df.iterrows():
        candidate_parts = []
        for col in article_columns:
            if col in df.columns:
                candidate_parts.append(_safe_str(row.get(col), ""))

        candidate = " ".join([x for x in candidate_parts if x]).strip()
        if not candidate:
            continue

        sim = _similarity(joined_question, candidate)
        if sim >= min_similarity:
            matched_rows.append(row)

    if not matched_rows:
        return pd.DataFrame()

    return pd.DataFrame(matched_rows).reset_index(drop=True)


# =========================================================
# DETECTARE ÎNTREBĂRI COMPARATIVE
# =========================================================

def _extract_two_entities(question: str) -> Optional[Tuple[str, str]]:
    q = _normalize_text(question)

    separators = [" sau ", " vs ", " versus ", " si "]
    for sep in separators:
        if sep in q:
            parts = [p.strip() for p in q.split(sep) if p.strip()]
            if len(parts) >= 2:
                return parts[0], parts[1]
    return None


def _comparison_question_type(question: str) -> Optional[str]:
    q = _normalize_text(question)

    if "stoc" in q and ("mai mic" in q or "mai mare" in q):
        return "stoc"
    if "adaos" in q and ("mai mare" in q or "mai mic" in q):
        return "adaos"
    if "cost" in q and ("mai mare" in q or "mai mic" in q):
        return "cost"
    if "pret" in q and ("mai mare" in q or "mai mic" in q):
        return "pret"

    return None


def _answer_simple_comparison(question: str) -> Optional[str]:
    comp_type = _comparison_question_type(question)
    entities = _extract_two_entities(question)

    if not comp_type or not entities:
        return None

    left_q, right_q = entities

    if comp_type == "stoc":
        df = get_all_articole()
        if _is_empty_df(df):
            return "Nu există articole de stoc în sistem."

        row1, _ = _find_best_match_in_df(df, left_q, ["Denumire"], FUZZY_THRESHOLD_MEDIUM)
        row2, _ = _find_best_match_in_df(df, right_q, ["Denumire"], FUZZY_THRESHOLD_MEDIUM)
        if row1 is None or row2 is None:
            return None

        v1 = _safe_float(row1.get("Stoc_actual"))
        v2 = _safe_float(row2.get("Stoc_actual"))
        n1 = _first_existing(row1, "Denumire")
        n2 = _first_existing(row2, "Denumire")
        um1 = _first_existing(row1, "Unitate_de_masura", default="")
        um2 = _first_existing(row2, "Unitate_de_masura", default="")

        if v1 == v2:
            return (
                f"Conform datelor disponibile în aplicație, articolele „{n1}” și „{n2}” "
                f"au același stoc actual: {_format_number(v1)}."
            )

        if v1 < v2:
            return (
                f"Conform datelor disponibile în aplicație, articolul „{n1}” are stocul mai mic: "
                f"{_format_number(v1)} {um1}, față de „{n2}” care are {_format_number(v2)} {um2}."
            )
        return (
            f"Conform datelor disponibile în aplicație, articolul „{n2}” are stocul mai mic: "
            f"{_format_number(v2)} {um2}, față de „{n1}” care are {_format_number(v1)} {um1}."
        )

    df = get_all_produse()
    if _is_empty_df(df):
        return "Nu există produse în sistem."

    row1, _ = _find_best_match_in_df(df, left_q, ["Denumire_preparat"], FUZZY_THRESHOLD_MEDIUM)
    row2, _ = _find_best_match_in_df(df, right_q, ["Denumire_preparat"], FUZZY_THRESHOLD_MEDIUM)
    if row1 is None or row2 is None:
        return None

    n1 = _first_existing(row1, "Denumire_preparat")
    n2 = _first_existing(row2, "Denumire_preparat")

    column_map = {
        "adaos": "Adaos_comercial",
        "cost": "Cost_produs",
        "pret": None,
    }
    label_map = {
        "adaos": "adaos comercial",
        "cost": "cost estimat",
        "pret": "preț",
    }

    label = label_map[comp_type]

    if comp_type == "pret":
        v1 = _get_pret_pentru_comparatie(row1)
        v2 = _get_pret_pentru_comparatie(row2)
        if v1 is None or v2 is None:
            return None
        v1_disp = v1
        v2_disp = v2
        suffix = " lei"
    else:
        col = column_map[comp_type]
        v1 = _safe_float(row1.get(col))
        v2 = _safe_float(row2.get(col))

        if comp_type == "adaos":
            v1_disp = v1 * 100
            v2_disp = v2 * 100
            suffix = "%"
        else:
            v1_disp = v1
            v2_disp = v2
            suffix = " lei"

    if v1_disp == v2_disp:
        return (
            f"Conform datelor disponibile în aplicație, produsele „{n1}” și „{n2}” "
            f"au același {label}: {_format_number(v1_disp)}{suffix}."
        )

    if "mai mare" in _normalize_text(question):
        if v1_disp > v2_disp:
            return (
                f"Conform datelor disponibile în aplicație, produsul „{n1}” are {label} mai mare: "
                f"{_format_number(v1_disp)}{suffix}, față de „{n2}” care are {_format_number(v2_disp)}{suffix}."
            )
        return (
            f"Conform datelor disponibile în aplicație, produsul „{n2}” are {label} mai mare: "
            f"{_format_number(v2_disp)}{suffix}, față de „{n1}” care are {_format_number(v1_disp)}{suffix}."
        )

    if "mai mic" in _normalize_text(question):
        if v1_disp < v2_disp:
            return (
                f"Conform datelor disponibile în aplicație, produsul „{n1}” are {label} mai mic: "
                f"{_format_number(v1_disp)}{suffix}, față de „{n2}” care are {_format_number(v2_disp)}{suffix}."
            )
        return (
            f"Conform datelor disponibile în aplicație, produsul „{n2}” are {label} mai mic: "
            f"{_format_number(v2_disp)}{suffix}, față de „{n1}” care are {_format_number(v1_disp)}{suffix}."
        )

    return None


# =========================================================
# CLASIFICARE
# =========================================================

def _match_route_by_keywords(question: str) -> Optional[str]:
    q = _normalize_text(question)
    scores = {}

    for route, keywords in KEYWORD_RULES.items():
        score = 0

        for keyword in keywords:
            keyword_norm = _normalize_text(keyword)

            if keyword_norm in q:
                if " " in keyword_norm:
                    score += 3
                else:
                    score += 1

        if score > 0:
            scores[route] = score

    if not scores:
        return None

    max_score = max(scores.values())
    candidate_routes = [
        route for route, score in scores.items()
        if score == max_score
    ]

    for route in ROUTE_PRIORITY:
        if route in candidate_routes:
            return route

    return candidate_routes[0]


def clasifica_intrebare_cu_openai(intrebare: str) -> str:
    route_keyword = _match_route_by_keywords(intrebare)

    clasificare_ai = clasifica_intrebare_json_cu_openai(intrebare)
    route_ai = clasificare_ai.get("route", "necunoscuta")
    confidence = _safe_float(clasificare_ai.get("confidence"), 0.0)

    if route_ai in VALID_ROUTES and confidence >= 0.70:
        return route_ai

    if route_keyword:
        return route_keyword

    if route_ai in VALID_ROUTES and confidence >= 0.45:
        return route_ai

    q = _normalize_text(intrebare)
    if any(x in q for x in ["cum functioneaza", "ce face aplicatia", "arhitectura", "modelul bazei de date"]):
        return "despre_aplicatie"

    return "necunoscuta"


# =========================================================
# AGREGARE PIERDERI / MIȘCĂRI
# =========================================================

def _summarize_pierderi_for_question(intrebare: str) -> Optional[str]:
    df = get_all_pierderi_stoc()
    if _is_empty_df(df):
        return "Nu există pierderi de stoc înregistrate."

    matched_df = _filter_rows_by_article_match(
        df,
        intrebare,
        ["Articol", "Denumire"],
        min_similarity=FUZZY_THRESHOLD_MEDIUM,
    )

    if matched_df.empty:
        return None

    articol = _first_existing(matched_df.iloc[0], "Articol", "Denumire")
    um = _first_existing(matched_df.iloc[0], "UM", "Unitate_de_masura", default="")
    total_cantitate = matched_df["Cantitate"].apply(_safe_float).sum()
    nr_inregistrari = len(matched_df)

    ultima_data_text = "-"
    if "Data_inregistrare" in matched_df.columns:
        dt_series = _to_datetime_safe(matched_df["Data_inregistrare"])
        if not dt_series.isna().all():
            ultima_data_text = str(dt_series.max())

    motiv_text = "necunoscut"
    if "Motiv" in matched_df.columns:
        top_motive = (
            matched_df["Motiv"]
            .fillna("necunoscut")
            .astype(str)
            .value_counts()
            .head(3)
        )
        motiv_text = ", ".join([f"{idx} ({val})" for idx, val in top_motive.items()])

    return (
        f"Conform datelor disponibile în aplicație, pentru articolul „{articol}” există "
        f"{nr_inregistrari} înregistrări de pierdere de stoc, cu o cantitate totală de "
        f"{_format_number(total_cantitate)} {um}. "
        f"Ultima înregistrare este la data {ultima_data_text}. "
        f"Cele mai frecvente motive sunt: {motiv_text}."
    )


def _summarize_miscari_for_question(intrebare: str) -> Optional[str]:
    df = get_all_miscari_stoc()
    if _is_empty_df(df):
        return "Nu există mișcări de stoc înregistrate."

    matched_df = _filter_rows_by_article_match(
        df,
        intrebare,
        ["Articol", "Denumire"],
        min_similarity=FUZZY_THRESHOLD_MEDIUM,
    )

    if matched_df.empty:
        return None

    articol = _first_existing(matched_df.iloc[0], "Articol", "Denumire")
    um = _first_existing(matched_df.iloc[0], "UM", "Unitate_de_masura", default="")
    nr_inregistrari = len(matched_df)

    ultima_data_text = "-"
    if "Data_miscare" in matched_df.columns:
        dt_series = _to_datetime_safe(matched_df["Data_miscare"])
        if not dt_series.isna().all():
            ultima_data_text = str(dt_series.max())

    tipuri_text = "necunoscut"
    totaluri_text = "necunoscut"

    if "Tip_miscare" in matched_df.columns:
        tip_count = (
            matched_df["Tip_miscare"]
            .fillna("necunoscut")
            .astype(str)
            .value_counts()
            .head(5)
        )
        tipuri_text = ", ".join([f"{idx} ({val})" for idx, val in tip_count.items()])

        if "Cantitate" in matched_df.columns:
            temp_df = matched_df.copy()
            temp_df["_cantitate_num"] = temp_df["Cantitate"].apply(_safe_float)
            grouped = (
                temp_df.groupby("Tip_miscare", dropna=False)["_cantitate_num"]
                .sum()
                .sort_values(ascending=False)
            )
            totaluri_text = ", ".join(
                [f"{idx}: {_format_number(val)} {um}" for idx, val in grouped.items()]
            )

    return (
        f"Conform datelor disponibile în aplicație, pentru articolul „{articol}” există "
        f"{nr_inregistrari} mișcări de stoc. Ultima mișcare este la data {ultima_data_text}. "
        f"Tipurile de mișcare întâlnite sunt: {tipuri_text}. "
        f"Totalurile cumulate pe tip sunt: {totaluri_text}."
    )


# =========================================================
# RĂSPUNS DIRECT FACTUAL / COMPARATIV
# =========================================================

def _direct_answer_articol_stoc(intrebare: str) -> Optional[str]:
    if not _contains_any(intrebare, DIRECT_QUESTION_PATTERNS["articol_stoc"]):
        return None

    df = get_all_articole()
    if _is_empty_df(df):
        return "Nu există articole de stoc în sistem."

    row, _ = _find_best_match_in_df(
        df,
        intrebare,
        ["Denumire"],
        min_similarity=FUZZY_THRESHOLD_LOOSE,
    )
    if row is None:
        row, _ = _find_best_match_in_df(
            df,
            intrebare,
            ["Denumire", "Denumire_categorie", "Tip_articol"],
            min_similarity=FUZZY_THRESHOLD_MEDIUM,
        )

    if row is None:
        return None

    denumire = _first_existing(row, "Denumire")
    um = _first_existing(row, "Unitate_de_masura")
    q = _normalize_text(intrebare)

    if "pret" in q and "achizitie" in q:
        return (
            f"Conform datelor disponibile în aplicație, articolul „{denumire}” are "
            f"prețul de achiziție {_format_number(row.get('Pret_achizitie'))} lei."
        )

    if "tva" in q:
        return (
            f"Conform datelor disponibile în aplicație, articolul „{denumire}” are "
            f"cota TVA {_format_percent_from_fraction(row.get('Cota_TVA'))}."
        )

    if "um" in q or "unitate de masura" in q:
        return (
            f"Conform datelor disponibile în aplicație, articolul „{denumire}” are "
            f"unitatea de măsură „{um}”."
        )

    return (
        f"Conform datelor disponibile în aplicație, articolul „{denumire}” are "
        f"stocul actual {_format_number(row.get('Stoc_actual'))} {um}, "
        f"stocul minim {_format_number(row.get('Stoc_minim'))} {um}, "
        f"prețul de achiziție {_format_number(row.get('Pret_achizitie'))} lei "
        f"și cota TVA {_format_percent_from_fraction(row.get('Cota_TVA'))}."
    )


def _direct_answer_produs(intrebare: str) -> Optional[str]:
    if not _contains_any(intrebare, DIRECT_QUESTION_PATTERNS["produs_detaliu"]):
        return None

    df = get_all_produse()
    if _is_empty_df(df):
        return "Nu există produse în sistem."

    row, _ = _find_best_match_in_df(
        df,
        intrebare,
        ["Denumire_preparat", "Categorie", "Tip_produs"],
        min_similarity=FUZZY_THRESHOLD_MEDIUM,
    )
    if row is None:
        return None

    denumire = _first_existing(row, "Denumire_preparat")
    q = _normalize_text(intrebare)

    pret_teoretic = _get_pret_teoretic_din_row(row)
    pret_lista = _get_pret_lista_din_row(row)
    tip_produs = _first_existing(row, "Tip_produs")

    if "adaos" in q:
        return (
            f"Conform datelor disponibile în aplicație, produsul „{denumire}” are "
            f"adaosul comercial {_format_percent_from_fraction(row.get('Adaos_comercial'))}."
        )

    if "cost" in q:
        return (
            f"Conform datelor disponibile în aplicație, produsul „{denumire}” are "
            f"costul estimat {_format_number(row.get('Cost_produs'))} lei."
        )

    if "tva" in q:
        return (
            f"Conform datelor disponibile în aplicație, produsul „{denumire}” are "
            f"cota TVA {_format_percent_from_fraction(row.get('Cota_TVA'))}."
        )

    if "pret lista" in q:
        if tip_produs == "Subpreparat":
            return (
                f"Conform datelor disponibile în aplicație, produsul „{denumire}” este subpreparat "
                f"și nu are preț de listă, deoarece nu se vinde direct."
            )
        if pret_lista is None:
            return (
                f"Conform datelor disponibile în aplicație, pentru produsul „{denumire}” "
                f"nu există un preț de listă activ."
            )
        return (
            f"Conform datelor disponibile în aplicație, produsul „{denumire}” are "
            f"prețul de listă activ de {_format_number(pret_lista)} lei, cu TVA inclus."
        )

    if "pret teoretic" in q:
        if pret_teoretic is None:
            return (
                f"Conform datelor disponibile în aplicație, pentru produsul „{denumire}” "
                f"nu există un preț teoretic disponibil."
            )
        return (
            f"Conform datelor disponibile în aplicație, produsul „{denumire}” are "
            f"prețul teoretic de {_format_number(pret_teoretic)} lei, cu TVA inclus."
        )

    if "pret" in q:
        if tip_produs == "Subpreparat":
            if pret_teoretic is None:
                return (
                    f"Conform datelor disponibile în aplicație, pentru subpreparatul „{denumire}” "
                    f"nu există un preț teoretic disponibil."
                )
            return (
                f"Conform datelor disponibile în aplicație, subpreparatul „{denumire}” nu are preț de listă, "
                f"dar are un preț teoretic de {_format_number(pret_teoretic)} lei."
            )

        if pret_lista is not None:
            return (
                f"Conform datelor disponibile în aplicație, produsul „{denumire}” are "
                f"prețul de listă activ de {_format_number(pret_lista)} lei, cu TVA inclus. "
                f"Prețul teoretic curent este {_format_number(pret_teoretic) if pret_teoretic is not None else '-'} lei."
            )

        if pret_teoretic is not None:
            return (
                f"Conform datelor disponibile în aplicație, pentru produsul „{denumire}” "
                f"nu există preț de listă activ, iar prețul teoretic curent este "
                f"{_format_number(pret_teoretic)} lei, cu TVA inclus."
            )

        return (
            f"Conform datelor disponibile în aplicație, pentru produsul „{denumire}” "
            f"nu există un preț disponibil."
        )

    return (
        f"Conform datelor disponibile în aplicație, produsul „{denumire}” are "
        f"adaosul comercial {_format_percent_from_fraction(row.get('Adaos_comercial'))}, "
        f"cota TVA {_format_percent_from_fraction(row.get('Cota_TVA'))}, "
        f"costul estimat {_format_number(row.get('Cost_produs'))} lei, "
        f"prețul teoretic {_format_number(pret_teoretic) if pret_teoretic is not None else '-'} lei "
        f"și prețul de listă activ "
        f"{_format_number(pret_lista) if pret_lista is not None else '-'} lei."
    )


def _direct_answer_furnizor(intrebare: str) -> Optional[str]:
    if not _contains_any(intrebare, DIRECT_QUESTION_PATTERNS["furnizor_detaliu"]):
        return None

    df = get_all_furnizori()
    if _is_empty_df(df):
        return "Nu există furnizori în sistem."

    row, _ = _find_best_match_in_df(
        df,
        intrebare,
        ["Nume", "Cui"],
        min_similarity=FUZZY_THRESHOLD_MEDIUM,
    )
    if row is None:
        return None

    denumire = _first_existing(row, "Nume")
    return (
        f"Da, conform datelor disponibile în aplicație există furnizorul „{denumire}”. "
        f"CUI: {_first_existing(row, 'Cui')}, adresă: {_first_existing(row, 'Adresa')}, "
        f"telefon: {_first_existing(row, 'Telefon')}."
    )


def _direct_answer_utilizator(intrebare: str) -> Optional[str]:
    if not _contains_any(intrebare, DIRECT_QUESTION_PATTERNS["utilizator_detaliu"]):
        return None

    df = get_all_utilizatori()
    if _is_empty_df(df):
        return "Nu există utilizatori în sistem."

    row, _ = _find_best_match_in_df(
        df,
        intrebare,
        ["Username", "Nume_complet", "Rol", "Status"],
        min_similarity=FUZZY_THRESHOLD_MEDIUM,
    )
    if row is None:
        return None

    username = _first_existing(row, "Username")
    status = _first_existing(row, "Status", default="-")
    return (
        f"Conform datelor disponibile în aplicație, utilizatorul „{username}” are "
        f"rolul „{_first_existing(row, 'Rol')}”, numele complet „{_first_existing(row, 'Nume_complet')}” "
        f"și statusul „{status}”."
    )


def _direct_answer_client(intrebare: str) -> Optional[str]:
    if not _contains_any(intrebare, DIRECT_QUESTION_PATTERNS["client_detaliu"]):
        return None

    df = get_all_clienti()
    if _is_empty_df(df):
        return "Nu există clienți în sistem."

    row, _ = _find_best_match_in_df(
        df,
        intrebare,
        ["Nume", "Prenume", "Denumire", "CUI", "Telefon", "Email"],
        min_similarity=FUZZY_THRESHOLD_MEDIUM,
    )
    if row is None:
        return None

    client_name = _format_client_name(row)
    return (
        f"Conform datelor disponibile în aplicație, clientul „{client_name}” este de tip "
        f"„{_first_existing(row, 'Tip_client')}”, are CUI „{_first_existing(row, 'CUI')}”, "
        f"telefon „{_first_existing(row, 'Telefon')}” și email „{_first_existing(row, 'Email')}”."
    )


def _direct_answer_factura_intrare(intrebare: str) -> Optional[str]:
    if not _contains_any(intrebare, DIRECT_QUESTION_PATTERNS["factura_intrare_detaliu"]):
        return None

    df = get_all_facturi_intrare()
    if _is_empty_df(df):
        return "Nu există facturi de intrare în sistem."

    row, _ = _find_best_match_in_df(
        df,
        intrebare,
        ["Nr_factura", "Furnizor"],
        min_similarity=FUZZY_THRESHOLD_LOOSE,
    )
    if row is None:
        return None

    return (
        f"Conform datelor disponibile în aplicație, factura de intrare „{_first_existing(row, 'Nr_factura')}” "
        f"este de la furnizorul „{_first_existing(row, 'Furnizor')}”, are data "
        f"{_first_existing(row, 'Data_factura')} și totalul calculat de "
        f"{_format_number(row.get('Total_calculat'))} lei. "
        f"Anulată: {'Da' if bool(row.get('Este_anulata', False)) else 'Nu'}."
    )


def _direct_answer_factura_iesire(intrebare: str) -> Optional[str]:
    if not _contains_any(intrebare, DIRECT_QUESTION_PATTERNS["factura_iesire_detaliu"]):
        return None

    df = get_all_facturi_iesire()
    if _is_empty_df(df):
        return "Nu există facturi de ieșire în sistem."

    row, _ = _find_best_match_in_df(
        df,
        intrebare,
        ["Nr_factura", "Client"],
        min_similarity=FUZZY_THRESHOLD_LOOSE,
    )
    if row is None:
        return None

    return (
        f"Conform datelor disponibile în aplicație, factura de ieșire „{_first_existing(row, 'Nr_factura')}” "
        f"este pentru clientul „{_first_existing(row, 'Client')}”, are data "
        f"{_first_existing(row, 'Data_factura')}, bon asociat „{_first_existing(row, 'ID_BVE')}” "
        f"și totalul calculat de {_format_number(row.get('Total_calculat'))} lei. "
        f"Anulată: {'Da' if bool(row.get('Este_anulata', False)) else 'Nu'}."
    )


def _direct_answer_retetar(intrebare: str) -> Optional[str]:
    if not _contains_any(intrebare, DIRECT_QUESTION_PATTERNS["retetar_detaliu"]):
        return None

    produse = get_produse_pentru_retetar()
    if _is_empty_df(produse):
        return "Nu există produse disponibile pentru rețetar."

    produs_row, _ = _find_best_match_in_df(
        produse,
        intrebare,
        ["Denumire_preparat", "Tip_produs"],
        min_similarity=FUZZY_THRESHOLD_MEDIUM,
    )
    if produs_row is None:
        return None

    id_pft = int(produs_row["ID"])
    denumire = _first_existing(produs_row, "Denumire_preparat")
    retetar = get_retetar_pentru_produs(id_pft)

    if _is_empty_df(retetar):
        return f"Conform datelor disponibile în aplicație, produsul „{denumire}” nu are rețetar definit."

    componente = []
    for _, row in retetar.head(8).iterrows():
        componente.append(
            f"{_first_existing(row, 'Componenta')} ({_first_existing(row, 'Tip_Componenta')}) - "
            f"{_format_number(row.get('Cantitate'))} {_first_existing(row, 'UM', default='')}"
        )

    return (
        f"Conform datelor disponibile în aplicație, produsul „{denumire}” are "
        f"{len(retetar)} componente în rețetar. Exemple: " + "; ".join(componente) + "."
    )


def _direct_answer_categorie(intrebare: str) -> Optional[str]:
    if not _contains_any(intrebare, DIRECT_QUESTION_PATTERNS["categorie_detaliu"]):
        return None

    df = get_all_categorii()
    if _is_empty_df(df):
        return "Nu există categorii în sistem."

    row, _ = _find_best_match_in_df(
        df,
        intrebare,
        ["Denumire"],
        min_similarity=FUZZY_THRESHOLD_MEDIUM,
    )
    if row is None:
        return None

    return (
        f"Conform datelor disponibile în aplicație, categoria „{_first_existing(row, 'Denumire')}” "
        f"are cota TVA de {_format_percent_from_fraction(row.get('Cota_TVA'))}."
    )


def _direct_answer_pierdere(intrebare: str) -> Optional[str]:
    if not _contains_any(intrebare, DIRECT_QUESTION_PATTERNS["pierdere_detaliu"]):
        return None
    return _summarize_pierderi_for_question(intrebare)


def _direct_answer_miscare(intrebare: str) -> Optional[str]:
    if not _contains_any(intrebare, DIRECT_QUESTION_PATTERNS["miscare_detaliu"]):
        return None
    return _summarize_miscari_for_question(intrebare)

def _direct_answer_top_produse(intrebare: str) -> Optional[str]:
    q = _normalize_text(intrebare)

    if "categorie" in q or "categorii" in q:
        return None

    expresii_top = [
        "cele mai vandute",
        "cel mai vandut",
        "top produse",
        "top vanzari",
        "best seller",
        "bestseller",
        "produse vandute",
        "produse populare",
        "se vinde cel mai bine",
        "cel mai bine vandut",
        "care sunt produsele cele mai vandute",
    ]

    if not any(expr in q for expr in expresii_top):
        return None

    n_zile = _extract_days_for_past(intrebare, DEFAULT_TOP_PRODUCTS_DAYS)
    df = get_top_produse_vandute(limit=10, n_zile=n_zile)

    if _is_empty_df(df):
        return (
            f"Conform datelor disponibile în aplicație, nu există vânzări "
            f"înregistrate în ultimele {n_zile} zile."
        )

    lines = [
        f"Conform datelor disponibile în aplicație, cele mai vândute produse "
        f"în ultimele {n_zile} zile sunt:"
    ]

    for idx, (_, row) in enumerate(df.iterrows(), start=1):
        lines.append(
            f"{idx}. {_first_existing(row, 'Produs')} — "
            f"{_format_number(row.get('Cantitate_totala'))} buc., "
            f"valoare totală {_format_number(row.get('Valoare_totala'))} lei, "
            f"profit estimativ {_format_number(row.get('Profit_estimativ'))} lei."
        )

    top = df.iloc[0]
    lines.append(
        f"\nConcluzie: produsul cel mai vândut este "
        f"„{_first_existing(top, 'Produs')}”."
    )

    return "\n".join(lines)

def _direct_answer_metode_plata(intrebare: str) -> Optional[str]:
    q = _normalize_text(intrebare)

    if not (
            ("metoda" in q or "metode" in q or "plati" in q or "plata" in q)
            and ("plata" in q or "plati" in q or "card" in q or "numerar" in q or "cash" in q)
    ):
        return None

    n_zile = _extract_days_for_past(intrebare, DEFAULT_DASHBOARD_DAYS)
    df = get_vanzari_pe_metode_plata(n_zile=n_zile)

    if _is_empty_df(df):
        return f"Conform datelor disponibile în aplicație, nu există încasări pe metode de plată în ultimele {n_zile} zile."

    lines = [f"Conform datelor disponibile în aplicație, metodele de plată folosite în ultimele {n_zile} zile sunt:"]

    for idx, (_, row) in enumerate(df.iterrows(), start=1):
        lines.append(
            f"{idx}. {_first_existing(row, 'Metoda_plata')} — "
            f"{_safe_int(row.get('Numar_bonuri'))} bonuri, "
            f"total încasări {_format_number(row.get('Total_incasari'))} lei."
        )

    top = df.iloc[0]
    lines.append(f"\nConcluzie: metoda de plată cea mai folosită este „{_first_existing(top, 'Metoda_plata')}”.")
    return "\n".join(lines)


def _direct_answer_consum_ingrediente(intrebare: str) -> Optional[str]:
    q = _normalize_text(intrebare)

    if not any(x in q for x in ["ingrediente se consuma", "ingrediente consumate", "consuma cel mai mult"]):
        return None

    n_zile = _extract_days_for_past(intrebare, DEFAULT_DASHBOARD_DAYS)
    df = get_consum_ingrediente(n_zile=n_zile, limit=10)

    if _is_empty_df(df):
        return f"Conform datelor disponibile în aplicație, nu există consum de ingrediente calculat în ultimele {n_zile} zile."

    lines = [f"Conform datelor disponibile în aplicație, ingredientele consumate cel mai mult în ultimele {n_zile} zile sunt:"]

    for idx, (_, row) in enumerate(df.iterrows(), start=1):
        lines.append(
            f"{idx}. {_first_existing(row, 'Articol')} — "
            f"{_format_number(row.get('Consum_total'))} {_first_existing(row, 'UM', default='')}."
        )

    return "\n".join(lines)


def _direct_answer_categorii_vandute(intrebare: str) -> Optional[str]:
    q = _normalize_text(intrebare)

    if not (
        ("categorie" in q or "categorii" in q)
        and ("vand" in q or "vandute" in q or "vinde" in q)
    ):
        return None

    n_zile = _extract_days_for_past(intrebare, DEFAULT_TOP_PRODUCTS_DAYS)
    df = get_top_produse_vandute(limit=100, n_zile=n_zile)

    if _is_empty_df(df):
        return f"Conform datelor disponibile în aplicație, nu există vânzări în ultimele {n_zile} zile."

    grouped = (
        df.groupby("Categorie", as_index=False)
        .agg(
            Cantitate_totala=("Cantitate_totala", "sum"),
            Valoare_totala=("Valoare_totala", "sum"),
            Profit_estimativ=("Profit_estimativ", "sum"),
            TVA_total=("TVA_total", "sum"),
        )
        .sort_values(["Cantitate_totala", "Valoare_totala"], ascending=[False, False])
    )

    lines = [f"Conform datelor disponibile în aplicație, categoriile care se vând cel mai bine în ultimele {n_zile} zile sunt:"]

    for idx, (_, row) in enumerate(grouped.iterrows(), start=1):
        lines.append(
            f"{idx}. {_first_existing(row, 'Categorie')} — "
            f"{_format_number(row.get('Cantitate_totala'))} buc., "
            f"valoare {_format_number(row.get('Valoare_totala'))} lei, "
            f"profit estimativ {_format_number(row.get('Profit_estimativ'))} lei."
        )

    top = grouped.iloc[0]
    lines.append(f"\nConcluzie: cea mai vândută categorie este „{_first_existing(top, 'Categorie')}”.")
    return "\n".join(lines)


def _direct_answer_consum_estimat(intrebare: str) -> Optional[str]:
    q = _normalize_text(intrebare)

    if not any(x in q for x in ["consum estimat", "consumul estimat", "urmatoarea perioada"]):
        return None

    zile_istoric = _extract_days_for_past(intrebare, DEFAULT_FORECAST_HISTORY_DAYS)
    zile_predictie = _extract_prediction_days(intrebare, DEFAULT_FORECAST_PREDICTION_DAYS)

    df = get_forecast_consum_ingrediente(
        zile_istoric=zile_istoric,
        zile_predictie=zile_predictie,
    )

    if _is_empty_df(df):
        return (
            f"Conform datelor disponibile în aplicație, nu există date suficiente pentru consum estimat "
            f"pe următoarele {zile_predictie} zile."
        )

    df = df.sort_values("Consum_estimat", ascending=False)

    lines = [
        f"Conform datelor disponibile în aplicație, consumul estimat pentru următoarele {zile_predictie} zile, "
        f"calculat pe baza ultimelor {zile_istoric} zile, este:"
    ]

    for idx, (_, row) in enumerate(df.head(10).iterrows(), start=1):
        lines.append(
            f"{idx}. {_first_existing(row, 'Denumire')} — "
            f"consum estimat {_format_number(row.get('Consum_estimat'))} "
            f"{_first_existing(row, 'Unitate_de_masura', 'UM', default='')}, "
            f"stoc estimat după predicție {_format_number(row.get('Stoc_estimat_dupa_predictie'))}."
        )

    return "\n".join(lines)


def _direct_answer_cantitati_aprovizionare(intrebare: str) -> Optional[str]:
    q = _normalize_text(intrebare)

    if not any(x in q for x in ["ce cantitate ar trebui sa comand", "cantitate ar trebui sa comand", "cat sa comand", "ce comand pentru fiecare"]):
        return None

    zile_istoric = _extract_days_for_past(intrebare, DEFAULT_SUPPLY_HISTORY_DAYS)
    zile_predictie = _extract_prediction_days(intrebare, DEFAULT_SUPPLY_PREDICTION_DAYS)

    df = get_recomandari_aprovizionare(
        zile_istoric=zile_istoric,
        zile_predictie=zile_predictie,
    )

    if _is_empty_df(df):
        return (
            f"Conform datelor disponibile în aplicație, nu există articole recomandate pentru aprovizionare "
            f"în următoarele {zile_predictie} zile."
        )

    lines = [
        f"Conform datelor disponibile în aplicație, cantitățile recomandate pentru aprovizionare "
        f"în următoarele {zile_predictie} zile sunt:"
    ]

    for idx, (_, row) in enumerate(df.iterrows(), start=1):
        lines.append(
            f"{idx}. {_first_existing(row, 'Denumire')} — "
            f"{_format_number(row.get('Cantitate_recomandata'))} "
            f"{_first_existing(row, 'Unitate_de_masura', 'UM', default='')}, "
            f"prioritate {_first_existing(row, 'Prioritate')}."
        )

    return "\n".join(lines)


def _direct_answer_produse_sub_cost(intrebare: str) -> Optional[str]:
    q = _normalize_text(intrebare)

    if not any(x in q for x in ["sub cost", "vandute sub cost", "produse sub cost", "vand sub cost"]):
        return None

    n_zile = _extract_days_for_past(intrebare, DEFAULT_PROFIT_DAYS)
    df = get_top_produse_vandute(limit=100, n_zile=n_zile)

    if _is_empty_df(df):
        return f"Conform datelor disponibile în aplicație, nu există vânzări în ultimele {n_zile} zile."

    if "Profit_estimativ" not in df.columns:
        return "Conform datelor disponibile în aplicație, nu pot verifica produsele vândute sub cost deoarece lipsește profitul estimativ."

    sub_cost = df[pd.to_numeric(df["Profit_estimativ"], errors="coerce") < 0]

    if sub_cost.empty:
        return f"Conform datelor disponibile în aplicație, nu există produse vândute sub cost în ultimele {n_zile} zile."

    lines = [f"Conform datelor disponibile în aplicație, produsele vândute sub cost în ultimele {n_zile} zile sunt:"]

    for idx, (_, row) in enumerate(sub_cost.iterrows(), start=1):
        lines.append(
            f"{idx}. {_first_existing(row, 'Produs')} — "
            f"cantitate {_format_number(row.get('Cantitate_totala'))}, "
            f"valoare {_format_number(row.get('Valoare_totala'))} lei, "
            f"pierdere estimată {_format_number(row.get('Profit_estimativ'))} lei."
        )

    return "\n".join(lines)

def _direct_answer_articole_nu_comandate(intrebare: str) -> Optional[str]:
    q = _normalize_text(intrebare)

    if not any(x in q for x in ["nu trebuie comandate", "stoc suficient", "nu comand"]):
        return None

    df = get_all_articole()
    if _is_empty_df(df):
        return "Nu există articole de stoc în sistem."

    df = df.copy()
    df["Stoc_actual_num"] = df["Stoc_actual"].apply(_safe_float)
    df["Stoc_minim_num"] = df["Stoc_minim"].apply(_safe_float)

    suficiente = df[df["Stoc_actual_num"] > df["Stoc_minim_num"]].copy()

    if suficiente.empty:
        return "Conform datelor disponibile în aplicație, nu există articole cu stoc peste minim."

    suficiente["Diferenta"] = suficiente["Stoc_actual_num"] - suficiente["Stoc_minim_num"]
    suficiente = suficiente.sort_values("Diferenta", ascending=False)

    lines = ["Conform datelor disponibile în aplicație, articolele care nu necesită comandă urgentă sunt:"]

    for idx, (_, row) in enumerate(suficiente.head(10).iterrows(), start=1):
        um = _first_existing(row, "Unitate_de_masura", default="")
        lines.append(
            f"{idx}. {_first_existing(row, 'Denumire')} — "
            f"stoc actual {_format_number(row.get('Stoc_actual'))} {um}, "
            f"stoc minim {_format_number(row.get('Stoc_minim'))} {um}."
        )

    return "\n".join(lines)


def _direct_answer_produse_nevandute(intrebare: str) -> Optional[str]:
    q = _normalize_text(intrebare)

    if not any(x in q for x in ["nu se vand deloc", "nu s-au vandut", "fara vanzari"]):
        return None

    n_zile = _extract_days_for_past(intrebare, DEFAULT_TOP_PRODUCTS_DAYS)

    produse = get_all_produse()
    vandute = get_top_produse_vandute(limit=1000, n_zile=n_zile)

    if _is_empty_df(produse):
        return "Nu există produse în sistem."

    produse_vandabile = produse[
        produse["Tip_produs"].astype(str).isin(["PreparatFinal", "Marfa"])
    ].copy()

    if _is_empty_df(produse_vandabile):
        return "Nu există produse vândabile în sistem."

    vandute_set = set()
    if not _is_empty_df(vandute) and "Produs" in vandute.columns:
        vandute_set = set(vandute["Produs"].astype(str).tolist())

    nevandute = produse_vandabile[
        ~produse_vandabile["Denumire_preparat"].astype(str).isin(vandute_set)
    ]

    if nevandute.empty:
        return f"Conform datelor disponibile în aplicație, toate produsele vândabile au avut vânzări în ultimele {n_zile} zile."

    lines = [f"Produsele fără vânzări în ultimele {n_zile} zile sunt:"]
    for idx, (_, row) in enumerate(nevandute.iterrows(), start=1):
        lines.append(f"{idx}. {_first_existing(row, 'Denumire_preparat')} — tip {_first_existing(row, 'Tip_produs')}.")

    return "\n".join(lines)

def _direct_answer_comparatie_vanzari(intrebare: str) -> Optional[str]:
    q = _normalize_text(intrebare)

    if not (
        ("vanzari" in q or "incasari" in q)
        and ("fata de" in q or "comparativ" in q or "saptamana trecuta" in q)
    ):
        return None

    today = date.today()

    current_start = today - timedelta(days=6)
    current_end = today

    previous_start = today - timedelta(days=13)
    previous_end = today - timedelta(days=7)

    kpi_curent = get_dashboard_kpi(
        n_zile=7,
        data_start=current_start,
        data_sfarsit=current_end
    )

    kpi_anterior = get_dashboard_kpi(
        n_zile=7,
        data_start=previous_start,
        data_sfarsit=previous_end
    )

    vanzari_curent = _safe_float(kpi_curent.get("vanzari_perioada"))
    vanzari_anterior = _safe_float(kpi_anterior.get("vanzari_perioada"))

    diferenta = vanzari_curent - vanzari_anterior

    if vanzari_anterior > 0:
        procent = (diferenta / vanzari_anterior) * 100
        procent_text = f"{_format_number(procent)}%"
    else:
        procent_text = "nu se poate calcula procentual, deoarece perioada anterioară are 0 lei"

    sens = "mai mari" if diferenta > 0 else "mai mici" if diferenta < 0 else "egale"

    return (
        "Conform datelor disponibile în aplicație, vânzările din ultimele 7 zile "
        f"au fost de {_format_number(vanzari_curent)} lei, iar în cele 7 zile anterioare "
        f"au fost de {_format_number(vanzari_anterior)} lei. "
        f"Diferența este de {_format_number(abs(diferenta))} lei, deci vânzările sunt {sens}. "
        f"Variația procentuală este: {procent_text}."
    )


def _direct_answer_consum_articol_specific(intrebare: str) -> Optional[str]:
    q = _normalize_text(intrebare)

    if not any(x in q for x in ["cat s-a consumat", "s-a consumat din", "consum mediu zilnic", "consumul mediu zilnic"]):
        return None

    n_zile = _extract_days_for_past(intrebare, DEFAULT_DASHBOARD_DAYS)
    df = get_consum_ingrediente(n_zile=n_zile, limit=1000)

    if _is_empty_df(df):
        return f"Conform datelor disponibile în aplicație, nu există consum de ingrediente în ultimele {n_zile} zile."

    row, _ = _find_best_match_in_df(
        df,
        intrebare,
        ["Articol"],
        min_similarity=FUZZY_THRESHOLD_LOOSE,
    )

    if row is None:
        return None

    articol = _first_existing(row, "Articol")
    um = _first_existing(row, "UM", default="")
    consum_total = _safe_float(row.get("Consum_total"))
    consum_mediu = consum_total / n_zile if n_zile > 0 else 0.0

    if "mediu" in q:
        return (
            f"Conform datelor disponibile în aplicație, consumul mediu zilnic pentru „{articol}” "
            f"în ultimele {n_zile} zile este de {_format_number(consum_mediu)} {um}/zi. "
            f"Consum total perioadă: {_format_number(consum_total)} {um}."
        )

    return (
        f"Conform datelor disponibile în aplicație, din „{articol}” s-au consumat "
        f"{_format_number(consum_total)} {um} în ultimele {n_zile} zile."
    )


def _direct_answer_produs_scump_vanzari_mici(intrebare: str) -> Optional[str]:
    q = _normalize_text(intrebare)

    if not (
        ("scump" in q or "pret mare" in q or "pret ridicat" in q)
        and ("vanzari mici" in q or "se vinde putin" in q or "vanzari reduse" in q)
    ):
        return None

    n_zile = _extract_days_for_past(intrebare, DEFAULT_TOP_PRODUCTS_DAYS)

    produse = get_all_produse()
    vanzari = get_top_produse_vandute(limit=1000, n_zile=n_zile)

    if _is_empty_df(produse):
        return "Nu există produse în sistem."

    produse = produse[
        produse["Tip_produs"].astype(str).isin(["PreparatFinal", "Marfa"])
    ].copy()

    if _is_empty_df(produse):
        return "Nu există produse vândabile în sistem."

    vanzari_map = {}

    if not _is_empty_df(vanzari) and "Produs" in vanzari.columns:
        for _, row in vanzari.iterrows():
            vanzari_map[_safe_str(row.get("Produs"), "")] = {
                "cantitate": _safe_float(row.get("Cantitate_totala")),
                "valoare": _safe_float(row.get("Valoare_totala")),
                "profit": _safe_float(row.get("Profit_estimativ")),
            }

    rows = []

    for _, row in produse.iterrows():
        denumire = _first_existing(row, "Denumire_preparat")
        pret = _get_pret_pentru_comparatie(row)

        if pret is None:
            continue

        info = vanzari_map.get(denumire, {"cantitate": 0.0, "valoare": 0.0, "profit": 0.0})

        rows.append({
            "Produs": denumire,
            "Pret": pret,
            "Cantitate": info["cantitate"],
            "Valoare": info["valoare"],
            "Profit": info["profit"],
        })

    if not rows:
        return "Nu există suficiente date pentru a identifica produse scumpe cu vânzări mici."

    df = pd.DataFrame(rows)

    pret_median = df["Pret"].median()
    cantitate_median = df["Cantitate"].median()

    suspecte = df[
        (df["Pret"] >= pret_median)
        & (df["Cantitate"] <= cantitate_median)
    ].copy()

    if suspecte.empty:
        return (
            f"Conform datelor disponibile în aplicație, nu apar produse clare cu preț ridicat "
            f"și vânzări mici în ultimele {n_zile} zile."
        )

    suspecte = suspecte.sort_values(["Pret", "Cantitate"], ascending=[False, True])

    lines = [
        f"Conform datelor disponibile în aplicație, produsele cu preț ridicat și vânzări mici "
        f"în ultimele {n_zile} zile sunt:"
    ]

    for idx, (_, row) in enumerate(suspecte.head(5).iterrows(), start=1):
        lines.append(
            f"{idx}. {row['Produs']} — preț {_format_number(row['Pret'])} lei, "
            f"cantitate vândută {_format_number(row['Cantitate'])}, "
            f"valoare vânzări {_format_number(row['Valoare'])} lei."
        )

    lines.append("\nConcluzie: aceste produse merită analizate pentru ajustare de preț, promovare sau repoziționare în meniu.")
    return "\n".join(lines)

def incearca_raspuns_direct(intrebare: str) -> Optional[str]:
    try:
        raspuns_comp = _answer_simple_comparison(intrebare)
        if raspuns_comp:
            return raspuns_comp
    except Exception:
        pass

    direct_builders = [
        _direct_answer_comparatie_vanzari,
        _direct_answer_consum_articol_specific,
        _direct_answer_produs_scump_vanzari_mici,
        _direct_answer_articole_nu_comandate,
        _direct_answer_produse_nevandute,
        _direct_answer_categorii_vandute,
        _direct_answer_metode_plata,
        _direct_answer_consum_ingrediente,
        _direct_answer_consum_estimat,
        _direct_answer_cantitati_aprovizionare,
        _direct_answer_produse_sub_cost,
        _direct_answer_articol_stoc,
        _direct_answer_produs,
        _direct_answer_furnizor,
        _direct_answer_utilizator,
        _direct_answer_client,
        _direct_answer_factura_intrare,
        _direct_answer_factura_iesire,
        _direct_answer_retetar,
        _direct_answer_categorie,
        _direct_answer_pierdere,
        _direct_answer_miscare,
    ]

    for builder in direct_builders:
        try:
            raspuns = builder(intrebare)
            if raspuns:
                return raspuns
        except Exception:
            continue

    return None


# =========================================================
# CONTEXT KPI / PROFIT / TOP
# =========================================================

def construieste_context_dashboard(intrebare: str) -> str:
    n_zile = _extract_days_for_past(intrebare, DEFAULT_DASHBOARD_DAYS)
    kpi = get_dashboard_kpi(n_zile=n_zile)

    return "\n".join([
        f"Perioadă analizată: ultimele {n_zile} zile.",
        f"- Vânzări azi: {_format_number(kpi.get('vanzari_azi'))} lei",
        f"- Vânzări perioadă: {_format_number(kpi.get('vanzari_perioada'))} lei",
        f"- Profit perioadă: {_format_number(kpi.get('profit_perioada'))} lei",
        f"- Marjă procentuală: {_format_number(kpi.get('marja_proc'))}%",
        f"- Bonuri azi: {_safe_int(kpi.get('bonuri_azi'))}",
        f"- Bonuri perioadă: {_safe_int(kpi.get('bonuri_perioada'))}",
        f"- Valoare medie bon: {_format_number(kpi.get('valoare_medie_bon'))} lei",
        f"- Număr articole în stoc critic: {_safe_int(kpi.get('stoc_critic'))}",
        f"- Valoare estimată stoc: {_format_number(kpi.get('valoare_stoc'))} lei",
        f"- TVA estimat perioadă: {_format_number(kpi.get('tva_perioada'))} lei",
    ])


def construieste_context_profit(intrebare: str) -> str:
    n_zile = _extract_days_for_past(intrebare, DEFAULT_PROFIT_DAYS)
    limit = 5
    kpi = get_dashboard_kpi(n_zile=n_zile)
    df = get_cost_estimativ_preparate(limit=limit)
    produse_df = get_all_produse()

    lines = [
        f"Perioadă analizată pentru profit: ultimele {n_zile} zile.",
        f"- Profit estimativ perioadă: {_format_number(kpi.get('profit_perioada'))} lei",
        f"- Marjă procentuală perioadă: {_format_number(kpi.get('marja_proc'))}%",
        f"- TVA estimat perioadă: {_format_number(kpi.get('tva_perioada'))} lei",
    ]

    if not _is_empty_df(df):
        lines.append(f"Top {min(limit, len(df))} produse după marjă brută teoretică:")
        for _, row in df.head(limit).iterrows():
            pret_lista_text = "-"

            if not _is_empty_df(produse_df):
                produs_match = produse_df[
                    produse_df["Denumire_preparat"].astype(str) == _first_existing(row, "Produs")
                ]
                if not produs_match.empty:
                    pret_lista = produs_match.iloc[0].get("Pret_lista_activ")
                    if pret_lista is not None and not pd.isna(pret_lista):
                        pret_lista_text = f"{_format_number(pret_lista)} lei"

            lines.append(
                "  - "
                f"Produs: {_first_existing(row, 'Produs')} | "
                f"Cost: {_format_number(row.get('Cost_estimativ'))} lei | "
                f"Preț teoretic: {_format_number(row.get('Pret_teoretic'))} lei | "
                f"Preț listă: {pret_lista_text} | "
                f"TVA: {_format_number(row.get('TVA'))}% | "
                f"Marjă brută: {_format_number(row.get('Marja_bruta'))} lei | "
                f"Marjă %: {_format_number(row.get('Marja_proc'))}%"
            )
    else:
        lines.append("Nu există produse disponibile pentru analiza cost și marjă.")

    return "\n".join(lines)


def construieste_context_top_produse(intrebare: str) -> str:
    n_zile = _extract_days_for_past(intrebare, DEFAULT_TOP_PRODUCTS_DAYS)
    limit = 5
    df = get_top_produse_vandute(limit=limit, n_zile=n_zile)

    if _is_empty_df(df):
        return f"Nu există date de vânzare pentru top produse în ultimele {n_zile} zile."

    lines = [f"Top {min(limit, len(df))} produse vândute în ultimele {n_zile} zile:"]
    for _, row in df.head(limit).iterrows():
        lines.append(
            "- "
            f"Produs: {_first_existing(row, 'Produs')} | "
            f"Categorie: {_first_existing(row, 'Categorie')} | "
            f"Cantitate totală: {_format_number(row.get('Cantitate_totala'))} | "
            f"Valoare totală: {_format_number(row.get('Valoare_totala'))} lei | "
            f"Profit estimativ: {_format_number(row.get('Profit_estimativ'))} lei | "
            f"TVA total: {_format_number(row.get('TVA_total'))} lei"
        )

    if len(df) > 0:
        top1 = df.iloc[0]
        lines.append(
            f"Cel mai vândut produs este „{_first_existing(top1, 'Produs')}”, "
            f"cu o cantitate totală de {_format_number(top1.get('Cantitate_totala'))}."
        )

    return "\n".join(lines)


# =========================================================
# CONTEXT STOC / FORECAST / APROVIZIONARE
# =========================================================

def construieste_context_stoc_critic(intrebare: str) -> str:
    df = get_stoc_critic()

    if _is_empty_df(df):
        return "Nu există articole aflate în stoc critic."

    row, _ = _find_best_match_in_df(
        df,
        intrebare,
        ["Denumire", "Articol"],
        min_similarity=FUZZY_THRESHOLD_MEDIUM,
    )
    if row is not None:
        um = _first_existing(row, "Unitate_de_masura", "UM")
        return "\n".join([
            "Am găsit un articol relevant în lista de stoc critic:",
            f"- Articol: {_first_existing(row, 'Denumire', 'Articol')}",
            f"- Tip: {_first_existing(row, 'Tip_articol')}",
            f"- Stoc actual: {_format_number(row.get('Stoc_actual'))} {um}",
            f"- Stoc minim: {_format_number(row.get('Stoc_minim'))} {um}",
            f"- Deficit: {_format_number(row.get('Deficit'))} {um}",
        ])

    lines = [f"Articole în stoc critic: {len(df)} înregistrări."]
    for _, row in df.iterrows():
        um = _first_existing(row, "Unitate_de_masura", "UM")
        lines.append(
            "- "
            f"Articol: {_first_existing(row, 'Denumire', 'Articol')} | "
            f"Tip: {_first_existing(row, 'Tip_articol')} | "
            f"Stoc actual: {_format_number(row.get('Stoc_actual'))} {um} | "
            f"Stoc minim: {_format_number(row.get('Stoc_minim'))} {um} | "
            f"Deficit: {_format_number(row.get('Deficit'))} {um}"
        )
    return "\n".join(lines)


def construieste_context_forecast(intrebare: str) -> str:
    zile_istoric = _extract_days_for_past(intrebare, DEFAULT_FORECAST_HISTORY_DAYS)
    zile_predictie = _extract_prediction_days(intrebare, DEFAULT_FORECAST_PREDICTION_DAYS)

    df_full = get_forecast_consum_ingrediente(
        zile_istoric=zile_istoric,
        zile_predictie=zile_predictie,
    )

    if _is_empty_df(df_full):
        return (
            f"Nu există date suficiente pentru forecast pe următoarele {zile_predictie} zile, "
            f"pe baza istoricului din ultimele {zile_istoric} zile."
        )

    row, _ = _find_best_match_in_df(
        df_full,
        intrebare,
        ["Denumire"],
        min_similarity=FUZZY_THRESHOLD_LOOSE,
    )
    if row is not None:
        um = _first_existing(row, "Unitate_de_masura", "UM")
        return "\n".join([
            f"Forecast specific pentru următoarele {zile_predictie} zile, pe baza istoricului din ultimele {zile_istoric} zile:",
            f"- Articol: {_first_existing(row, 'Denumire')}",
            f"- Stoc actual: {_format_number(row.get('Stoc_actual'))} {um}",
            f"- Stoc minim: {_format_number(row.get('Stoc_minim'))} {um}",
            f"- Consum total istoric: {_format_number(row.get('Consum_total_istoric'))} {um}",
            f"- Consum mediu zilnic: {_format_number(row.get('Consum_mediu_zilnic'))} {um}",
            f"- Consum estimat: {_format_number(row.get('Consum_estimat'))} {um}",
            f"- Stoc estimat după predicție: {_format_number(row.get('Stoc_estimat_dupa_predictie'))} {um}",
            f"- Status: {_first_existing(row, 'Status_stoc')}",
        ])

    df_risc = get_top_risc_stoc_forecast(
        zile_istoric=zile_istoric,
        zile_predictie=zile_predictie,
        limit=10,
    )

    if _is_empty_df(df_risc):
        return (
            f"Nu există articole cu risc de stoc conform forecast-ului pe următoarele "
            f"{zile_predictie} zile, pe baza istoricului din ultimele {zile_istoric} zile."
        )

    lines = [
        f"Forecast risc stoc pentru următoarele {zile_predictie} zile, "
        f"pe baza istoricului din ultimele {zile_istoric} zile:"
    ]

    for _, row in df_risc.iterrows():
        um = _first_existing(row, "Unitate_de_masura", "UM")
        lines.append(
            "- "
            f"Articol: {_first_existing(row, 'Denumire')} | "
            f"Stoc actual: {_format_number(row.get('Stoc_actual'))} {um} | "
            f"Consum mediu zilnic: {_format_number(row.get('Consum_mediu_zilnic'))} {um} | "
            f"Consum estimat: {_format_number(row.get('Consum_estimat'))} {um} | "
            f"Stoc estimat după predicție: {_format_number(row.get('Stoc_estimat_dupa_predictie'))} {um} | "
            f"Status: {_first_existing(row, 'Status_stoc')}"
        )
    return "\n".join(lines)


def construieste_context_aprovizionare(intrebare: str) -> str:
    zile_istoric = _extract_days_for_past(intrebare, DEFAULT_SUPPLY_HISTORY_DAYS)
    zile_predictie = _extract_prediction_days(intrebare, DEFAULT_SUPPLY_PREDICTION_DAYS)

    df = get_recomandari_aprovizionare(
        zile_istoric=zile_istoric,
        zile_predictie=zile_predictie,
    )

    if _is_empty_df(df):
        return (
            f"Nu există recomandări de aprovizionare pentru următoarele {zile_predictie} zile, "
            f"pe baza istoricului din ultimele {zile_istoric} zile."
        )

    row, _ = _find_best_match_in_df(
        df,
        intrebare,
        ["Denumire"],
        min_similarity=FUZZY_THRESHOLD_LOOSE,
    )
    if row is not None:
        um = _first_existing(row, "Unitate_de_masura", "UM")
        return "\n".join([
            f"Recomandare specifică de aprovizionare pentru următoarele {zile_predictie} zile:",
            f"- Articol: {_first_existing(row, 'Denumire')}",
            f"- Cantitate recomandată: {_format_number(row.get('Cantitate_recomandata'))} {um}",
            f"- Stoc estimat după predicție: {_format_number(row.get('Stoc_estimat_dupa_predictie'))} {um}",
            f"- Stoc minim: {_format_number(row.get('Stoc_minim'))} {um}",
            f"- Prioritate: {_first_existing(row, 'Prioritate')}",
        ])

    indicatori = get_indicatori_aprovizionare(
        zile_istoric=zile_istoric,
        zile_predictie=zile_predictie,
    )

    lines = [
        f"Recomandări de aprovizionare pentru următoarele {zile_predictie} zile, "
        f"pe baza istoricului din ultimele {zile_istoric} zile:",
        f"- Articole de comandat: {_safe_int(indicatori.get('articole_de_comandat'))}",
        f"- Cantitate totală recomandată: {_format_number(indicatori.get('cantitate_totala_recomandata'))}",
        f"- Articole cu prioritate ridicată: {_safe_int(indicatori.get('articole_prioritate_ridicata'))}",
    ]

    for _, row in df.head(10).iterrows():
        um = _first_existing(row, "Unitate_de_masura", "UM")
        lines.append(
            "- "
            f"Articol: {_first_existing(row, 'Denumire')} | "
            f"Cantitate recomandată: {_format_number(row.get('Cantitate_recomandata'))} {um} | "
            f"Stoc estimat după predicție: {_format_number(row.get('Stoc_estimat_dupa_predictie'))} {um} | "
            f"Stoc minim: {_format_number(row.get('Stoc_minim'))} {um} | "
            f"Prioritate: {_first_existing(row, 'Prioritate')}"
        )
    return "\n".join(lines)


# =========================================================
# CONTEXT MASTER DATA
# =========================================================

def construieste_context_furnizori(intrebare: str) -> str:
    furnizori = get_all_furnizori()

    if _is_empty_df(furnizori):
        return "Nu există furnizori în sistem."

    row, _ = _find_best_match_in_df(
        furnizori,
        intrebare,
        ["Nume", "Cui"],
        min_similarity=FUZZY_THRESHOLD_STRONG,
    )
    if row is not None:
        return "\n".join([
            "Am găsit un furnizor relevant:",
            f"- Furnizor: {_first_existing(row, 'Nume')}",
            f"- CUI: {_first_existing(row, 'Cui')}",
            f"- Adresă: {_first_existing(row, 'Adresa')}",
            f"- Telefon: {_first_existing(row, 'Telefon')}",
        ])

    lines = [
        f"Număr total furnizori: {len(furnizori)}.",
        "Lista completă a furnizorilor:"
    ]
    for _, row in furnizori.iterrows():
        lines.append(
            "- "
            f"Furnizor: {_first_existing(row, 'Nume')} | "
            f"CUI: {_first_existing(row, 'Cui')} | "
            f"Adresă: {_first_existing(row, 'Adresa')} | "
            f"Telefon: {_first_existing(row, 'Telefon')}"
        )
    return "\n".join(lines)


def construieste_context_articole_stoc(intrebare: str) -> str:
    articole = get_all_articole()

    if _is_empty_df(articole):
        return "Nu există articole de stoc în sistem."

    row, _ = _find_best_match_in_df(
        articole,
        intrebare,
        ["Denumire"],
        min_similarity=FUZZY_THRESHOLD_LOOSE,
    )
    if row is None:
        row, _ = _find_best_match_in_df(
            articole,
            intrebare,
            ["Denumire", "Denumire_categorie", "Tip_articol"],
            min_similarity=FUZZY_THRESHOLD_MEDIUM,
        )

    if row is not None:
        return "\n".join([
            "Am găsit un articol relevant:",
            f"- Articol: {_first_existing(row, 'Denumire')}",
            f"- Tip: {_first_existing(row, 'Tip_articol')}",
            f"- UM: {_first_existing(row, 'Unitate_de_masura')}",
            f"- Stoc actual: {_format_number(row.get('Stoc_actual'))}",
            f"- Stoc minim: {_format_number(row.get('Stoc_minim'))}",
            f"- Preț achiziție: {_format_number(row.get('Pret_achizitie'))} lei",
            f"- Categorie: {_first_existing(row, 'Denumire_categorie')}",
            f"- TVA: {_format_percent_from_fraction(row.get('Cota_TVA'))}",
        ])

    lines = [
        f"Număr total articole de stoc: {len(articole)}.",
        "Lista completă a articolelor de stoc:"
    ]
    for _, row in articole.iterrows():
        lines.append(
            "- "
            f"Articol: {_first_existing(row, 'Denumire')} | "
            f"Tip: {_first_existing(row, 'Tip_articol')} | "
            f"UM: {_first_existing(row, 'Unitate_de_masura')} | "
            f"Stoc actual: {_format_number(row.get('Stoc_actual'))} | "
            f"Stoc minim: {_format_number(row.get('Stoc_minim'))} | "
            f"Preț achiziție: {_format_number(row.get('Pret_achizitie'))} lei | "
            f"Categorie: {_first_existing(row, 'Denumire_categorie')} | "
            f"TVA: {_format_percent_from_fraction(row.get('Cota_TVA'))}"
        )
    return "\n".join(lines)


def construieste_context_produse(intrebare: str) -> str:
    produse = get_all_produse()

    if _is_empty_df(produse):
        return "Nu există produse în sistem."

    row, _ = _find_best_match_in_df(
        produse,
        intrebare,
        ["Denumire_preparat", "Categorie", "Tip_produs"],
        min_similarity=FUZZY_THRESHOLD_MEDIUM,
    )
    if row is not None:
        pret_teoretic = _get_pret_teoretic_din_row(row)
        pret_lista = _get_pret_lista_din_row(row)

        pret_teoretic_text = "-"
        if pret_teoretic is not None:
            pret_teoretic_text = f"{_format_number(pret_teoretic)} lei"

        pret_lista_text = "-"
        if pret_lista is not None:
            pret_lista_text = f"{_format_number(pret_lista)} lei"

        return "\n".join([
            "Am găsit un produs relevant:",
            f"- Produs: {_first_existing(row, 'Denumire_preparat')}",
            f"- Categorie: {_first_existing(row, 'Categorie')}",
            f"- Tip: {_first_existing(row, 'Tip_produs')}",
            f"- Adaos comercial: {_format_percent_from_fraction(row.get('Adaos_comercial'))}",
            f"- TVA: {_format_percent_from_fraction(row.get('Cota_TVA'))}",
            f"- Cost estimat: {_format_number(row.get('Cost_produs'))} lei",
            f"- Preț teoretic: {pret_teoretic_text}",
            f"- Preț de listă activ: {pret_lista_text}",
        ])

    lines = [
        f"Număr total produse: {len(produse)}.",
        "Lista completă a produselor:"
    ]
    for _, row in produse.iterrows():
        pret_teoretic = _get_pret_teoretic_din_row(row)
        pret_lista = _get_pret_lista_din_row(row)

        pret_teoretic_text = "-"
        if pret_teoretic is not None:
            pret_teoretic_text = f"{_format_number(pret_teoretic)} lei"

        pret_lista_text = "-"
        if pret_lista is not None:
            pret_lista_text = f"{_format_number(pret_lista)} lei"

        lines.append(
            "- "
            f"Produs: {_first_existing(row, 'Denumire_preparat')} | "
            f"Categorie: {_first_existing(row, 'Categorie')} | "
            f"Tip: {_first_existing(row, 'Tip_produs')} | "
            f"Adaos comercial: {_format_percent_from_fraction(row.get('Adaos_comercial'))} | "
            f"TVA: {_format_percent_from_fraction(row.get('Cota_TVA'))} | "
            f"Cost estimat: {_format_number(row.get('Cost_produs'))} lei | "
            f"Preț teoretic: {pret_teoretic_text} | "
            f"Preț de listă activ: {pret_lista_text}"
        )
    return "\n".join(lines)


def construieste_context_utilizatori(intrebare: str) -> str:
    utilizatori = get_all_utilizatori()

    if _is_empty_df(utilizatori):
        return "Nu există utilizatori în sistem."

    row, _ = _find_best_match_in_df(
        utilizatori,
        intrebare,
        ["Username", "Nume_complet", "Rol", "Status"],
        min_similarity=FUZZY_THRESHOLD_STRONG,
    )
    if row is not None:
        return "\n".join([
            "Am găsit un utilizator relevant:",
            f"- Username: {_first_existing(row, 'Username')}",
            f"- Nume complet: {_first_existing(row, 'Nume_complet')}",
            f"- Rol: {_first_existing(row, 'Rol')}",
            f"- Status: {_first_existing(row, 'Status')}",
        ])

    lines = [
        f"Număr total utilizatori: {len(utilizatori)}.",
        "Lista completă a utilizatorilor:"
    ]
    for _, row in utilizatori.iterrows():
        lines.append(
            "- "
            f"Username: {_first_existing(row, 'Username')} | "
            f"Nume complet: {_first_existing(row, 'Nume_complet')} | "
            f"Rol: {_first_existing(row, 'Rol')} | "
            f"Status: {_first_existing(row, 'Status')}"
        )
    return "\n".join(lines)


def construieste_context_clienti(intrebare: str) -> str:
    clienti = get_all_clienti()

    if _is_empty_df(clienti):
        return "Nu există clienți în sistem."

    row, _ = _find_best_match_in_df(
        clienti,
        intrebare,
        ["Nume", "Prenume", "Denumire", "CUI", "Telefon", "Email"],
        min_similarity=FUZZY_THRESHOLD_MEDIUM,
    )
    if row is not None:
        return "\n".join([
            "Am găsit un client relevant:",
            f"- Client: {_format_client_name(row)}",
            f"- Tip client: {_first_existing(row, 'Tip_client')}",
            f"- CUI: {_first_existing(row, 'CUI')}",
            f"- Adresă: {_first_existing(row, 'Adresa')}",
            f"- Telefon: {_first_existing(row, 'Telefon')}",
            f"- Email: {_first_existing(row, 'Email')}",
        ])

    lines = [
        f"Număr total clienți: {len(clienti)}.",
        "Lista completă a clienților:"
    ]
    for _, row in clienti.iterrows():
        lines.append(
            "- "
            f"Client: {_format_client_name(row)} | "
            f"Tip client: {_first_existing(row, 'Tip_client')} | "
            f"CUI: {_first_existing(row, 'CUI')} | "
            f"Telefon: {_first_existing(row, 'Telefon')} | "
            f"Email: {_first_existing(row, 'Email')}"
        )
    return "\n".join(lines)


def construieste_context_facturi_intrare(intrebare: str) -> str:
    facturi = get_all_facturi_intrare()

    if _is_empty_df(facturi):
        return "Nu există facturi de intrare în sistem."

    row, _ = _find_best_match_in_df(
        facturi,
        intrebare,
        ["Nr_factura", "Furnizor"],
        min_similarity=FUZZY_THRESHOLD_LOOSE,
    )
    if row is not None:
        detalii = get_detalii_factura_intrare(int(row["ID"]))
        return "\n".join([
            "Am găsit o factură de intrare relevantă:",
            f"- Nr factură: {_first_existing(row, 'Nr_factura')}",
            f"- Furnizor: {_first_existing(row, 'Furnizor')}",
            f"- Data factură: {_first_existing(row, 'Data_factura')}",
            f"- Data recepție: {_first_existing(row, 'Data_receptie')}",
            f"- Discount total: {_format_number(row.get('Discount_total'))} lei",
            f"- Total calculat: {_format_number(row.get('Total_calculat'))} lei",
            f"- Anulată: {'Da' if bool(row.get('Este_anulata', False)) else 'Nu'}",
            f"- Număr poziții: {len(detalii) if isinstance(detalii, pd.DataFrame) else 0}",
        ])

    lines = [
        f"Număr total facturi de intrare: {len(facturi)}.",
        "Ultimele facturi de intrare:"
    ]
    for _, row in facturi.head(10).iterrows():
        lines.append(
            "- "
            f"Nr factură: {_first_existing(row, 'Nr_factura')} | "
            f"Furnizor: {_first_existing(row, 'Furnizor')} | "
            f"Data factură: {_first_existing(row, 'Data_factura')} | "
            f"Total calculat: {_format_number(row.get('Total_calculat'))} lei | "
            f"Anulată: {'Da' if bool(row.get('Este_anulata', False)) else 'Nu'}"
        )
    return "\n".join(lines)


def construieste_context_facturi_iesire(intrebare: str) -> str:
    facturi = get_all_facturi_iesire()

    if _is_empty_df(facturi):
        return "Nu există facturi de ieșire în sistem."

    row, _ = _find_best_match_in_df(
        facturi,
        intrebare,
        ["Nr_factura", "Client"],
        min_similarity=FUZZY_THRESHOLD_LOOSE,
    )
    if row is not None:
        detalii = get_detalii_factura_iesire(int(row["ID"]))
        return "\n".join([
            "Am găsit o factură de ieșire relevantă:",
            f"- Nr factură: {_first_existing(row, 'Nr_factura')}",
            f"- Client: {_first_existing(row, 'Client')}",
            f"- Data factură: {_first_existing(row, 'Data_factura')}",
            f"- Data scadență: {_first_existing(row, 'Data_scadenta')}",
            f"- Bon asociat: {_first_existing(row, 'ID_BVE')}",
            f"- Total calculat: {_format_number(row.get('Total_calculat'))} lei",
            f"- Anulată: {'Da' if bool(row.get('Este_anulata', False)) else 'Nu'}",
            f"- Număr poziții: {len(detalii) if isinstance(detalii, pd.DataFrame) else 0}",
        ])

    lines = [
        f"Număr total facturi de ieșire: {len(facturi)}.",
        "Ultimele facturi de ieșire:"
    ]
    for _, row in facturi.head(10).iterrows():
        lines.append(
            "- "
            f"Nr factură: {_first_existing(row, 'Nr_factura')} | "
            f"Client: {_first_existing(row, 'Client')} | "
            f"Data factură: {_first_existing(row, 'Data_factura')} | "
            f"Total calculat: {_format_number(row.get('Total_calculat'))} lei | "
            f"Anulată: {'Da' if bool(row.get('Este_anulata', False)) else 'Nu'}"
        )
    return "\n".join(lines)


def construieste_context_retetar(intrebare: str) -> str:
    produse = get_produse_pentru_retetar()

    if _is_empty_df(produse):
        return "Nu există produse disponibile pentru rețetar."

    produs_row, _ = _find_best_match_in_df(
        produse,
        intrebare,
        ["Denumire_preparat", "Tip_produs"],
        min_similarity=FUZZY_THRESHOLD_MEDIUM,
    )
    if produs_row is not None:
        id_pft = int(produs_row["ID"])
        denumire = _first_existing(produs_row, "Denumire_preparat")
        retetar = get_retetar_pentru_produs(id_pft)

        if _is_empty_df(retetar):
            return f"Conform datelor disponibile în aplicație, produsul „{denumire}” nu are rețetar definit."

        lines = [
            f"Rețetar pentru produsul „{denumire}”:",
            f"- Număr componente: {len(retetar)}",
        ]

        for _, row in retetar.head(12).iterrows():
            lines.append(
                "- "
                f"Componentă: {_first_existing(row, 'Componenta')} | "
                f"Tip: {_first_existing(row, 'Tip_Componenta')} | "
                f"Cantitate: {_format_number(row.get('Cantitate'))} {_first_existing(row, 'UM', default='')} | "
                f"Tip prelucrare: {_first_existing(row, 'Tip_prelucrare')} | "
                f"Adaos procesare: {_format_number(row.get('Adaos_procesare'))}"
            )
        return "\n".join(lines)

    df = get_retetar_complet()
    if _is_empty_df(df):
        return "Nu există poziții de rețetar definite în sistem."

    lines = [
        f"Număr total poziții de rețetar: {len(df)}.",
        "Exemple de poziții de rețetar:"
    ]
    for _, row in df.head(10).iterrows():
        lines.append(
            "- "
            f"Produs: {_first_existing(row, 'Produs')} | "
            f"Componentă: {_first_existing(row, 'Componenta')} | "
            f"Tip componentă: {_first_existing(row, 'Tip_Componenta')} | "
            f"Cantitate: {_format_number(row.get('Cantitate'))} {_first_existing(row, 'UM', default='')}"
        )
    return "\n".join(lines)


def construieste_context_categorii(intrebare: str) -> str:
    categorii = get_all_categorii()

    if _is_empty_df(categorii):
        return "Nu există categorii în sistem."

    row, _ = _find_best_match_in_df(
        categorii,
        intrebare,
        ["Denumire"],
        min_similarity=FUZZY_THRESHOLD_MEDIUM,
    )
    if row is not None:
        return "\n".join([
            "Am găsit o categorie relevantă:",
            f"- Categorie: {_first_existing(row, 'Denumire')}",
            f"- Cota TVA: {_format_percent_from_fraction(row.get('Cota_TVA'))}",
        ])

    lines = [
        f"Număr total categorii: {len(categorii)}.",
        "Lista categoriilor:"
    ]
    for _, row in categorii.iterrows():
        lines.append(
            "- "
            f"Categorie: {_first_existing(row, 'Denumire')} | "
            f"Cota TVA: {_format_percent_from_fraction(row.get('Cota_TVA'))}"
        )
    return "\n".join(lines)


def construieste_context_managerial(intrebare: str) -> str:
    kpi = get_dashboard_kpi(n_zile=30)
    top = get_top_produse_vandute(limit=5, n_zile=30)
    stoc = get_stoc_critic()
    forecast_risc = get_top_risc_stoc_forecast(zile_istoric=30, zile_predictie=7, limit=5)
    aprovizionare = get_recomandari_aprovizionare(zile_istoric=30, zile_predictie=7)
    costuri = get_cost_estimativ_preparate(limit=10)

    lines = [
        "Context managerial sintetic pentru ultimele 30 de zile:",
        f"- Vânzări perioadă: {_format_number(kpi.get('vanzari_perioada'))} lei",
        f"- Profit perioadă: {_format_number(kpi.get('profit_perioada'))} lei",
        f"- Marjă perioadă: {_format_number(kpi.get('marja_proc'))}%",
        f"- Bonuri perioadă: {_safe_int(kpi.get('bonuri_perioada'))}",
        f"- Valoare medie bon: {_format_number(kpi.get('valoare_medie_bon'))} lei",
        f"- Articole în stoc critic: {0 if _is_empty_df(stoc) else len(stoc)}",
        f"- Articole cu risc în forecast 7 zile: {0 if _is_empty_df(forecast_risc) else len(forecast_risc)}",
        f"- Articole recomandate pentru aprovizionare: {0 if _is_empty_df(aprovizionare) else len(aprovizionare)}",
    ]

    if not _is_empty_df(top):
        top1 = top.iloc[0]
        lines.append(
            f"- Cel mai vândut produs: {_first_existing(top1, 'Produs')} "
            f"({_format_number(top1.get('Cantitate_totala'))} buc.)"
        )

    if not _is_empty_df(stoc):
        top_stoc = stoc.iloc[0]
        lines.append(
            f"- Cel mai critic articol de stoc: {_first_existing(top_stoc, 'Denumire', 'Articol')} "
            f"(deficit {_format_number(top_stoc.get('Deficit'))})"
        )

    if not _is_empty_df(forecast_risc):
        top_risc = forecast_risc.iloc[0]
        lines.append(
            f"- Primul risc forecast: {_first_existing(top_risc, 'Denumire')} "
            f"(stoc estimat {_format_number(top_risc.get('Stoc_estimat_dupa_predictie'))})"
        )

    if not _is_empty_df(aprovizionare):
        urgente = aprovizionare[
            aprovizionare["Prioritate"].astype(str).str.lower() == "ridicată"
        ]
        lines.append(f"- Articole cu prioritate ridicată la aprovizionare: {len(urgente)}")

    if not _is_empty_df(costuri):
        marja_mica = costuri[pd.to_numeric(costuri["Marja_proc"], errors="coerce") < 15]
        lines.append(f"- Produse cu marjă estimativă sub 15%: {len(marja_mica)}")

    return "\n".join(lines)


def construieste_context_pierderi_stoc(intrebare: str) -> str:
    summary = _summarize_pierderi_for_question(intrebare)
    if summary:
        return summary

    pierderi = get_all_pierderi_stoc()

    if _is_empty_df(pierderi):
        return "Nu există pierderi de stoc înregistrate."

    lines = [
        f"Număr total pierderi de stoc înregistrate: {len(pierderi)}.",
        "Lista completă a pierderilor de stoc:"
    ]
    for _, row in pierderi.iterrows():
        um = _first_existing(row, "UM", "Unitate_de_masura", default="")
        lines.append(
            "- "
            f"Articol: {_first_existing(row, 'Articol', 'Denumire')} | "
            f"Cantitate: {_format_number(row.get('Cantitate'))} {um} | "
            f"Motiv: {_first_existing(row, 'Motiv')} | "
            f"Data: {_first_existing(row, 'Data_inregistrare')} | "
            f"Utilizator: {_first_existing(row, 'Username', 'Utilizator', 'Nume_complet')}"
        )
    return "\n".join(lines)


def construieste_context_miscari_stoc(intrebare: str) -> str:
    summary = _summarize_miscari_for_question(intrebare)
    if summary:
        return summary

    miscari = get_all_miscari_stoc()

    if _is_empty_df(miscari):
        return "Nu există mișcări de stoc înregistrate."

    lines = [
        f"Număr total mișcări de stoc înregistrate: {len(miscari)}.",
        "Lista completă a mișcărilor de stoc:"
    ]
    for _, row in miscari.iterrows():
        um = _first_existing(row, "UM", "Unitate_de_masura", default="")
        lines.append(
            "- "
            f"Articol: {_first_existing(row, 'Articol', 'Denumire')} | "
            f"Tip mișcare: {_first_existing(row, 'Tip_miscare')} | "
            f"Cantitate: {_format_number(row.get('Cantitate'))} {um} | "
            f"Data: {_first_existing(row, 'Data_miscare')} | "
            f"Sursă: {_first_existing(row, 'Sursa_tip')} | "
            f"Observații: {_first_existing(row, 'Observatii')}"
        )
    return "\n".join(lines)


def construieste_context_despre_aplicatie() -> str:
    return """
Aplicația este realizată în Python, DuckDB și Streamlit.
Arhitectura este organizată pe layere: db, services și web.
Totalurile nu sunt stocate în baza de date, ci calculate dinamic.
TVA-ul este gestionat la nivel de categorii comune, utilizate atât pentru articolele de stoc, cât și pentru produsele finite.
Prețul de achiziție este definit la nivel de articol de stoc.
Produsele finite folosesc un cost calculat din rețetar sau din prețul de achiziție.
Pe baza costului, a adaosului comercial și a TVA-ului se calculează un preț teoretic orientativ.
Separat de acesta, produsele vândabile au un preț de listă administrat manual și versionat în istoricul de prețuri.
Bonurile, facturile și analiza istorică folosesc prețul valabil la momentul vânzării, fără a modifica retroactiv vânzările anterioare.
În dashboard, indicatorii comerciali reali folosesc istoricul de preț, iar analiza estimativă a produselor folosește prețul teoretic.
Subpreparatele sunt tratate recursiv.
Din cauza unor limitări DuckDB, o parte dintre regulile de integritate au fost mutate în logică de aplicație.
Aplicația include module pentru dashboard, forecast, aprovizionare, recepții, bonuri, stoc, utilizatori și alte operațiuni specifice restaurantului.
Asistentul AI folosește o abordare service-first: clasifică semantic întrebarea, apelează service-ul relevant, construiește context din date reale și formulează răspunsul în limbaj natural.
""".strip()


# =========================================================
# DISPATCHER
# =========================================================

CONTEXT_BUILDERS: dict[str, Callable[..., str]] = {
    "dashboard_kpi": construieste_context_dashboard,
    "profit_marja": construieste_context_profit,
    "top_produse": construieste_context_top_produse,
    "stoc_critic": construieste_context_stoc_critic,
    "forecast_risc": construieste_context_forecast,
    "aprovizionare": construieste_context_aprovizionare,
    "furnizori": construieste_context_furnizori,
    "articole_stoc": construieste_context_articole_stoc,
    "produse": construieste_context_produse,
    "utilizatori": construieste_context_utilizatori,
    "clienti": construieste_context_clienti,
    "facturi_intrare": construieste_context_facturi_intrare,
    "facturi_iesire": construieste_context_facturi_iesire,
    "retetar": construieste_context_retetar,
    "categorii": construieste_context_categorii,
    "managerial": construieste_context_managerial,
    "pierderi_stoc": construieste_context_pierderi_stoc,
    "miscari_stoc": construieste_context_miscari_stoc,
    "despre_aplicatie": lambda intrebare: construieste_context_despre_aplicatie(),
}


def construieste_context_din_ruta(route: str, intrebare: str) -> str:
    builder = CONTEXT_BUILDERS.get(route)
    if not builder:
        return "Nu există încă un context configurat pentru această categorie."

    context = builder(intrebare)
    return _truncate_text(context)


# =========================================================
# GENERARE RĂSPUNS FINAL
# =========================================================

def genereaza_raspuns_final(intrebare: str, route: str, context: str) -> str:
    prompt = f"""
Ești un asistent AI pentru analiza operațională a unui restaurant.

Ruta semantică identificată:
{route}

Reguli de răspuns:
- răspunzi doar în limba română
- stilul este clar, profesionist și natural
- folosești strict informațiile din context
- nu inventezi valori, produse, articole, furnizori sau concluzii
- dacă utilizatorul întreabă despre un element anume, răspunde direct despre acel element
- dacă utilizatorul cere „cel mai vândut produs” la singular, răspunde doar cu primul produs din clasament, nu afișa întregul top
- dacă există o perioadă în context, menționeaz-o explicit
- dacă datele sunt puține, spune asta clar
- dacă există un risc sau o oportunitate evidentă, formulează o recomandare scurtă și prudentă
- când răspunzi despre produse, distinge clar între preț teoretic și preț de listă activ
- pentru întrebările manageriale, sintetizează 2-4 recomandări scurte, bazate strict pe context
- pentru riscuri operaționale, evidențiază doar riscurile care reies din date
- închei cu o concluzie managerială scurtă
- nu spune că ai acces la baze de date interne; spune doar "conform datelor disponibile în aplicație"

Întrebarea utilizatorului:
{intrebare}

Context real extras din aplicație:
{context}
""".strip()

    try:
        raspuns = generate_text(prompt).strip()
        if raspuns:
            return raspuns
    except Exception:
        pass

    return (
        "Am extras contextul relevant din aplicație, dar nu am reușit să formulez răspunsul final. "
        "Te rog încearcă din nou cu o formulare puțin mai directă."
    )


# =========================================================
# FUNCȚIA PRINCIPALĂ
# =========================================================

def raspunde_ai(intrebare: str) -> str:
    intrebare = (intrebare or "").strip()

    if not intrebare:
        return "Te rog scrie o întrebare."

    try:
        raspuns_direct = incearca_raspuns_direct(intrebare)
        if raspuns_direct:
            return raspuns_direct
    except Exception:
        pass

    route = clasifica_intrebare_cu_openai(intrebare)

    if route == "necunoscuta":
        return (
            "Nu am identificat clar categoria întrebării. "
            "Mă poți întreba despre vânzări, profit, top produse, stoc critic, "
            "forecast, aprovizionare, furnizori, articole, produse, utilizatori, "
            "clienți, facturi de intrare, facturi de ieșire, rețetar, categorii, "
            "pierderi de stoc, mișcări de stoc sau despre aplicație."
        )

    try:
        context = construieste_context_din_ruta(route, intrebare)
        return genereaza_raspuns_final(intrebare, route, context)
    except Exception as e:
        print(f"Eroare AI: {e}")
        return "Nu am putut construi răspunsul. Te rog încearcă din nou."