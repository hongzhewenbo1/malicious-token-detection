"""Name heuristic, structural rules, and a multinomial logistic regression.

The logistic model sees only structural features. Name features stay with
the heuristic, so a high score cannot be explained by the word "mint".
"""

from __future__ import annotations

import math
import random
import re

from .dataset import LABELS
from .features import FEATURES, extract, parse_functions, strip_comments

STRUCTURAL = [name for name in FEATURES if not name.startswith("name_")]


def name_baseline(source: str) -> str:
    functions, _mods = parse_functions(strip_comments(source))
    names = " ".join(fn.name.lower() for fn in functions)
    if re.search(r"mint|airdrop", names):
        return "hidden_mint"
    if re.search(r"blacklist|blocklist|blocked", names):
        return "blacklist"
    if re.search(r"fee|tax", names):
        return "unbounded_fee"
    if re.search(r"pair|honeypot", names):
        return "honeypot"
    if re.search(r"trading|launch", names):
        return "trading_switch"
    return "benign"


def rule_baseline(source: str) -> str:
    features = extract(source)
    if features["priv_uncapped_mint"] and not features["capped_mint"]:
        return "hidden_mint"
    if features["transfer_sell_block"]:
        return "honeypot"
    if features["priv_unbounded_fee"] and not features["bounded_fee"]:
        return "unbounded_fee"
    if features["priv_blacklist_write"] and features["transfer_denylist"]:
        return "blacklist"
    if features["owner_exempt_gate"] and not features["symmetric_pause"]:
        return "trading_switch"
    return "benign"


def structural_vector(source: str) -> list[float]:
    features = extract(source)
    return [float(features[name]) for name in STRUCTURAL]


class LogisticModel:
    def __init__(self, weights: list[list[float]], bias: list[float], mean: list[float], std: list[float]):
        self.weights = weights
        self.bias = bias
        self.mean = mean
        self.std = std

    def _scale(self, row: list[float]) -> list[float]:
        return [(value - mu) / sigma for value, mu, sigma in zip(row, self.mean, self.std)]

    def predict_proba(self, source: str) -> list[float]:
        scaled = self._scale(structural_vector(source))
        logits = []
        for weights, bias in zip(self.weights, self.bias):
            logits.append(bias + sum(w * x for w, x in zip(weights, scaled)))
        peak = max(logits)
        exps = [math.exp(value - peak) for value in logits]
        total = sum(exps)
        return [value / total for value in exps]

    def predict(self, source: str) -> str:
        probabilities = self.predict_proba(source)
        return LABELS[max(range(len(LABELS)), key=probabilities.__getitem__)]

    def top_weights(self, limit: int = 3) -> list[tuple[str, list[tuple[str, float]]]]:
        rows = []
        for label, weights in zip(LABELS, self.weights):
            ranked = sorted(zip(STRUCTURAL, weights), key=lambda item: item[1], reverse=True)
            rows.append((label, ranked[:limit]))
        return rows


def train(samples, epochs: int = 500, lr: float = 0.35, l2: float = 0.02, seed: int = 7) -> LogisticModel:
    rows = [structural_vector(sample.source) for sample in samples]
    targets = [LABELS.index(sample.label) for sample in samples]
    width = len(STRUCTURAL)
    mean = [sum(row[i] for row in rows) / len(rows) for i in range(width)]
    var = [sum((row[i] - mean[i]) ** 2 for row in rows) / len(rows) for i in range(width)]
    std = [math.sqrt(value) if value > 1e-12 else 1.0 for value in var]
    scaled = [[(value - mu) / sigma for value, mu, sigma in zip(row, mean, std)] for row in rows]
    rng = random.Random(seed)
    weights = [[(rng.random() - 0.5) * 0.01 for _ in range(width)] for _ in LABELS]
    bias = [0.0 for _ in LABELS]
    n = len(scaled)
    for _epoch in range(epochs):
        grad_w = [[0.0 for _ in range(width)] for _ in LABELS]
        grad_b = [0.0 for _ in LABELS]
        for row, target in zip(scaled, targets):
            logits = [bias[k] + sum(weights[k][j] * row[j] for j in range(width)) for k in range(len(LABELS))]
            peak = max(logits)
            exps = [math.exp(value - peak) for value in logits]
            total = sum(exps)
            probs = [value / total for value in exps]
            for k in range(len(LABELS)):
                error = probs[k] - (1.0 if k == target else 0.0)
                grad_b[k] += error
                for j in range(width):
                    grad_w[k][j] += error * row[j]
        for k in range(len(LABELS)):
            bias[k] -= lr * grad_b[k] / n
            for j in range(width):
                weights[k][j] -= lr * (grad_w[k][j] / n + l2 * weights[k][j])
    return LogisticModel(weights, bias, mean, std)
