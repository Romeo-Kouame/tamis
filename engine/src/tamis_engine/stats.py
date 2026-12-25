"""Tests statistiques, sans dépendance. Vérifiés contre des valeurs de tables."""

from collections.abc import Sequence
from dataclasses import dataclass
from math import exp, isfinite, lgamma, log, log1p, sqrt


def _beta(a: float, b: float, x: float) -> float:
    """Fonction bêta incomplète régularisée, par fraction continue (méthode de Lentz)."""
    if x <= 0 or x >= 1:
        return min(max(x, 0.0), 1.0)
    if x > (a + 1) / (a + b + 2):
        return 1 - _beta(b, a, 1 - x)
    tiny = 1e-300
    front = exp(lgamma(a + b) - lgamma(a) - lgamma(b) + a * log(x) + b * log1p(-x)) / a
    f, c, d = 1.0, 1.0, 0.0
    for i in range(1000):
        m = i // 2
        if i == 0:
            step = 1.0
        elif i % 2 == 0:
            step = m * (b - m) * x / ((a + 2 * m - 1) * (a + 2 * m))
        else:
            step = -(a + m) * (a + b + m) * x / ((a + 2 * m) * (a + 2 * m + 1))
        d = 1 / (1 + step * d or tiny)
        c = 1 + step / c or tiny
        f *= c * d
        if abs(1 - c * d) < 1e-12:
            break
    return front * (f - 1)


def t_p_value(t: float, df: float) -> float:
    """Probabilité d'un écart au moins aussi grand par hasard, dans les deux sens."""
    return _beta(df / 2, 0.5, df / (df + t * t))


def t_quantile(df: float, level: float = 0.95) -> float:
    low, high = 0.0, 1000.0
    for _ in range(80):
        middle = (low + high) / 2
        low, high = (middle, high) if t_p_value(middle, df) > 1 - level else (low, middle)
    return (low + high) / 2


@dataclass(frozen=True)
class Group:
    n: int
    mean: float
    var: float  # variance d'échantillon


def merge(groups: Sequence[Group]) -> Group:
    """Le groupe formé par la réunion, sans relire les données."""
    n = sum(g.n for g in groups)
    mean = sum(g.n * g.mean for g in groups) / n
    squares = sum((g.n - 1) * g.var + g.n * (g.mean - mean) ** 2 for g in groups)
    return Group(n, mean, squares / (n - 1) if n > 1 else 0.0)


@dataclass(frozen=True)
class Difference:
    value: float
    low: float  # intervalle de confiance à 95 %
    high: float
    p: float
    effect: float  # d de Cohen


def welch(a: Group, b: Group) -> Difference | None:
    sa, sb = a.var / a.n, b.var / b.n
    error = sqrt(sa + sb)
    pooled = sqrt(((a.n - 1) * a.var + (b.n - 1) * b.var) / (a.n + b.n - 2))
    if not error or not isfinite(error) or not isfinite(pooled):
        return None
    df = (sa + sb) ** 2 / (sa**2 / (a.n - 1) + sb**2 / (b.n - 1))
    gap = a.mean - b.mean
    margin = t_quantile(df) * error
    return Difference(gap, gap - margin, gap + margin, t_p_value(gap / error, df), gap / pooled)


def correlation_p_value(r: float, n: int) -> float:
    if abs(r) >= 1:
        return 0.0
    return t_p_value(r * sqrt((n - 2) / (1 - r * r)), n - 2)


@dataclass(frozen=True)
class Line:
    slope: float
    start: float
    p: float
    r: float
    residuals: tuple[float, ...]

    def at(self, i: int) -> float:
        return self.start + self.slope * i


def line(points: Sequence[tuple[int, float]]) -> Line | None:
    """Droite de tendance. L'erreur est élargie si chaque période ressemble à la précédente."""
    n = len(points)
    mx, my = sum(x for x, _ in points) / n, sum(y for _, y in points) / n
    sxx = sum((x - mx) ** 2 for x, _ in points)
    syy = sum((y - my) ** 2 for _, y in points)
    if n < 4 or not sxx or not syy or not isfinite(syy):
        return None
    slope = sum((x - mx) * (y - my) for x, y in points) / sxx
    start = my - slope * mx
    residuals = tuple(y - start - slope * x for x, y in points)
    rss = sum(e * e for e in residuals)
    r = slope * sqrt(sxx / syy)
    if rss <= 1e-18 * syy:
        return Line(slope, start, 0.0, r, residuals)
    repeated = sum(a * b for a, b in zip(residuals, residuals[1:], strict=False)) / rss
    repeated = min(max(repeated, 0.0), 0.9)
    error = sqrt(rss / (n - 2) / sxx * (1 + repeated) / (1 - repeated))
    return Line(slope, start, t_p_value(slope / error, n - 2), r, residuals)


def surprises(points: Sequence[tuple[int, float]], fitted: Line) -> list[float]:
    """Pour chaque point : probabilité d'un tel écart à la droite tracée sans lui (Bonferroni)."""
    n = len(points)
    mx = sum(x for x, _ in points) / n
    sxx = sum((x - mx) ** 2 for x, _ in points)
    rss = sum(e * e for e in fitted.residuals)
    result = []
    for (x, _), e in zip(points, fitted.residuals, strict=True):
        free = 1 - 1 / n - (x - mx) ** 2 / sxx
        others = (rss - e * e / free) / (n - 3)
        if others <= 1e-12 * rss:
            result.append(0.0 if e * e > 1e-6 * rss else 1.0)
        else:
            result.append(min(1.0, n * t_p_value(e / sqrt(others * free), n - 3)))
    return result


def benjamini_hochberg(p_values: Sequence[float]) -> list[float]:
    """Probabilités corrigées du nombre de tests : plus on cherche, plus on trouve par hasard."""
    order = sorted(range(len(p_values)), key=lambda i: p_values[i], reverse=True)
    result, best = [1.0] * len(p_values), 1.0
    for position, i in enumerate(order):
        best = min(best, p_values[i] * len(p_values) / (len(p_values) - position))
        result[i] = best
    return result
