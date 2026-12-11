"""The five plain tools this server exposes.

Each tool does one small, deterministic thing. The skills in ``skills/`` are
what turn these primitives into workflows.
"""

from __future__ import annotations

import ast
import math
import operator
import re
import unicodedata
from datetime import datetime, timezone
from typing import Annotated, TypedDict
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import Field

# --------------------------------------------------------------------------- #
# Result shapes (TypedDicts give each tool an outputSchema and structured output)
# --------------------------------------------------------------------------- #


class TextStats(TypedDict):
    words: int
    characters: int
    characters_no_spaces: int
    sentences: int
    paragraphs: int
    reading_time_minutes: int


class Conversion(TypedDict):
    value: float
    unit: str
    dimension: str


class Calculation(TypedDict):
    expression: str
    result: int | float


class ZoneTime(TypedDict):
    timezone: str
    local_time: str
    weekday: str
    utc_offset: str
    working_hours: bool


class WorldTime(TypedDict):
    utc: str
    zones: list[ZoneTime]


# --------------------------------------------------------------------------- #
# 1. text_stats
# --------------------------------------------------------------------------- #

_WORD = re.compile(r"\b[\w'-]+\b", re.UNICODE)
_SENTENCE_END = re.compile(r"[.!?]+(?:\s|$)")


def text_stats(
    text: Annotated[str, Field(description="The text to measure.")],
    words_per_minute: Annotated[int, Field(ge=50, le=1000, description="Reading speed.")] = 230,
) -> TextStats:
    """Count words, characters, sentences and paragraphs, and estimate reading time."""
    words = _WORD.findall(text)
    sentences = max(1, len(_SENTENCE_END.findall(text))) if text.strip() else 0
    paragraphs = len([p for p in re.split(r"\n\s*\n", text) if p.strip()])
    return {
        "words": len(words),
        "characters": len(text),
        "characters_no_spaces": len(re.sub(r"\s", "", text)),
        "sentences": sentences,
        "paragraphs": paragraphs,
        "reading_time_minutes": math.ceil(len(words) / words_per_minute) if words else 0,
    }


# --------------------------------------------------------------------------- #
# 2. slugify
# --------------------------------------------------------------------------- #


def slugify(
    text: Annotated[str, Field(description="A title or phrase to turn into a URL slug.")],
    max_length: Annotated[int, Field(ge=8, le=200, description="Maximum slug length.")] = 60,
) -> str:
    """Turn text into a lowercase, hyphenated, ASCII URL slug."""
    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_text.lower()).strip("-")
    if len(slug) > max_length:
        slug = slug[:max_length].rsplit("-", 1)[0] or slug[:max_length]
    return slug


# --------------------------------------------------------------------------- #
# 3. convert_units
# --------------------------------------------------------------------------- #

# Factors to the base unit of each dimension (metre, gram, millilitre).
_LINEAR: dict[str, tuple[str, float]] = {
    "mm": ("length", 0.001), "cm": ("length", 0.01), "m": ("length", 1.0), "km": ("length", 1000.0),
    "in": ("length", 0.0254), "ft": ("length", 0.3048), "yd": ("length", 0.9144), "mi": ("length", 1609.344),
    "mg": ("mass", 0.001), "g": ("mass", 1.0), "kg": ("mass", 1000.0),
    "oz": ("mass", 28.349523125), "lb": ("mass", 453.59237),
    "ml": ("volume", 1.0), "l": ("volume", 1000.0), "tsp": ("volume", 4.92892159375),
    "tbsp": ("volume", 14.78676478125), "cup": ("volume", 236.5882365), "fl_oz": ("volume", 29.5735295625),
}
_TEMPERATURE = {"c", "f", "k"}


def _to_celsius(value: float, unit: str) -> float:
    return {"c": value, "f": (value - 32) * 5 / 9, "k": value - 273.15}[unit]


def _from_celsius(value: float, unit: str) -> float:
    return {"c": value, "f": value * 9 / 5 + 32, "k": value + 273.15}[unit]


def convert_units(
    value: Annotated[float, Field(description="The amount to convert.")],
    from_unit: Annotated[str, Field(description="Source unit, e.g. 'cup', 'g', 'mi', 'f'.")],
    to_unit: Annotated[str, Field(description="Target unit in the same dimension.")],
) -> Conversion:
    """Convert between units of length, mass, volume (cooking units included) or temperature.

    Units: mm cm m km in ft yd mi | mg g kg oz lb | ml l tsp tbsp cup fl_oz | c f k
    """
    src, dst = from_unit.strip().lower(), to_unit.strip().lower()
    if src in _TEMPERATURE and dst in _TEMPERATURE:
        result = _from_celsius(_to_celsius(value, src), dst)
        dimension = "temperature"
    elif src in _LINEAR and dst in _LINEAR:
        (dim_a, factor_a), (dim_b, factor_b) = _LINEAR[src], _LINEAR[dst]
        if dim_a != dim_b:
            raise ValueError(f"Cannot convert {dim_a} ({src}) to {dim_b} ({dst}).")
        result = value * factor_a / factor_b
        dimension = dim_a
    else:
        known = sorted(_LINEAR) + sorted(_TEMPERATURE)
        raise ValueError(f"Unknown or mismatched units {src!r} -> {dst!r}. Known units: {', '.join(known)}")
    return {"value": round(result, 6), "unit": dst, "dimension": dimension}


# --------------------------------------------------------------------------- #
# 4. calculate
# --------------------------------------------------------------------------- #

_BIN_OPS = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod, ast.Pow: operator.pow,
}
_UNARY_OPS = {ast.UAdd: operator.pos, ast.USub: operator.neg}
_FUNCS = {"round": round, "abs": abs, "min": min, "max": max, "sqrt": math.sqrt, "ceil": math.ceil, "floor": math.floor}
_NAMES = {"pi": math.pi, "e": math.e}


def _eval(node: ast.AST) -> float:
    if isinstance(node, ast.Expression):
        return _eval(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _BIN_OPS:
        left, right = _eval(node.left), _eval(node.right)
        if isinstance(node.op, ast.Pow) and abs(right) > 100:
            raise ValueError("Exponent too large.")
        return _BIN_OPS[type(node.op)](left, right)
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPS:
        return _UNARY_OPS[type(node.op)](_eval(node.operand))
    if isinstance(node, ast.Name) and node.id in _NAMES:
        return _NAMES[node.id]
    if (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id in _FUNCS
        and not node.keywords
    ):
        return _FUNCS[node.func.id](*(_eval(arg) for arg in node.args))
    raise ValueError(f"Unsupported expression element: {ast.dump(node)[:60]}")


def calculate(
    expression: Annotated[
        str,
        Field(description="Arithmetic such as '2.5 * 3 / 4' or 'round(sqrt(2), 3)'.", max_length=500),
    ],
) -> Calculation:
    """Safely evaluate an arithmetic expression (+ - * / // % **, round, abs, min, max, sqrt, ceil, floor, pi, e)."""
    tree = ast.parse(expression, mode="eval")
    result = _eval(tree)
    if isinstance(result, float) and result.is_integer():
        result = int(result)
    return {"expression": expression, "result": result}


# --------------------------------------------------------------------------- #
# 5. world_time
# --------------------------------------------------------------------------- #


def world_time(
    timezones: Annotated[
        list[str],
        Field(min_length=1, max_length=10, description="IANA zones, e.g. ['Asia/Kolkata', 'America/New_York']."),
    ],
    at: Annotated[
        str | None,
        Field(description="ISO 8601 instant to convert, e.g. '2026-12-15T09:30:00+05:30'. Defaults to now."),
    ] = None,
) -> WorldTime:
    """Show the same instant in several time zones, with each zone's UTC offset and whether it is working hours."""
    if at:
        instant = datetime.fromisoformat(at)
        if instant.tzinfo is None:
            raise ValueError("'at' must include a UTC offset, e.g. +05:30 or Z.")
    else:
        instant = datetime.now(timezone.utc)
    rows = []
    for name in timezones:
        try:
            local = instant.astimezone(ZoneInfo(name))
        except ZoneInfoNotFoundError as exc:
            raise ValueError(f"Unknown time zone {name!r}.") from exc
        rows.append(
            {
                "timezone": name,
                "local_time": local.strftime("%Y-%m-%d %H:%M"),
                "weekday": local.strftime("%A"),
                "utc_offset": local.strftime("%z")[:3] + ":" + local.strftime("%z")[3:],
                "working_hours": local.weekday() < 5 and 9 <= local.hour < 18,
            }
        )
    return {"utc": instant.astimezone(timezone.utc).isoformat(), "zones": rows}


ALL_TOOLS = [text_stats, slugify, convert_units, calculate, world_time]
