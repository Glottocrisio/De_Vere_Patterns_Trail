from __future__ import annotations

from dataclasses import dataclass, field
from typing import Sequence


@dataclass
class Extraction:
    positions: list[int]
    message: list[str]
    key: tuple[int, ...]
    start: int
    key_sum: int
    L: int
    N: int
    exhaustion: bool
    coverage_gap: int
    closure: bool
    closure_alt: bool | None
    k_next: int | None = None
    direction: str = "forward"
    extra: dict = field(default_factory=dict)

    @property
    def message_str(self) -> str:
        return " ".join(self.message)


def key_sum(key: Sequence[int]) -> int:
    return int(sum(key))


def extract(
    tokens: Sequence[str],
    key: Sequence[int],
    start: int = 0,
    *,
    closure_alt_enabled: bool = False,
    direction: str = "forward",
) -> Extraction:
    """Skip-count extraction.

    Positions are 1-indexed into `tokens`. Default start offset s=0 means
    p1 = k1.
    """
    if any(k <= 0 for k in key):
        raise ValueError("key values must be positive integers")
    seq = list(tokens)
    if direction == "reverse":
        seq = list(reversed(seq))
    n = len(seq)
    ks = tuple(int(k) for k in key)
    m = len(ks)
    s = int(start)
    positions: list[int] = []
    if n == 0 or m == 0:
        return Extraction(
            positions=[],
            message=[],
            key=ks,
            start=s,
            key_sum=sum(ks),
            L=0,
            N=n,
            exhaustion=False,
            coverage_gap=n,
            closure=False,
            closure_alt=None,
            k_next=ks[0] if m else None,
            direction=direction,
        )
    # p1 = s + k1
    p = s + ks[0]
    j = 1  # number of positions taken
    while p <= n:
        positions.append(p)
        # next increment uses k[(j mod m) + 1]  (1-based key index)
        k_idx = (j % m) + 1
        p = p + ks[k_idx - 1]
        j += 1
    message = [seq[i - 1] for i in positions]
    L = len(positions)
    p_L = positions[-1] if positions else 0
    exhaustion = bool(positions) and p_L == n
    gap = n - p_L if positions else n
    # next key after L steps: k[((L) mod m) + 1]
    k_next = ks[(L % m)] if L else ks[0]  # (L % m)+1 in 1-based = ks[L % m]
    # wrap test on the original (forward) index space of this sequence
    wrap_pos = ((p_L + k_next - 1) % n) + 1 if n and positions else None
    p1 = positions[0] if positions else None
    back_in_phase = k_next == ks[0]
    closure = bool(exhaustion and back_in_phase and wrap_pos == p1)
    closure_alt: bool | None = None
    if closure_alt_enabled:
        closure_alt = False  # O2 stub: proponent definition not supplied
    return Extraction(
        positions=positions,
        message=message,
        key=ks,
        start=s,
        key_sum=sum(ks),
        L=L,
        N=n,
        exhaustion=exhaustion,
        coverage_gap=gap,
        closure=closure,
        closure_alt=closure_alt,
        k_next=k_next,
        direction=direction,
    )


def closure_equivalent_to_n_mod_s(extraction: Extraction) -> bool:
    """With s=0, strict closure <=> exhaustion and N ≡ 0 (mod S)."""
    if extraction.start != 0 or extraction.direction != "forward":
        return False
    s = extraction.key_sum
    if s == 0:
        return False
    predicted = extraction.exhaustion and (extraction.N % s == 0)
    return predicted == extraction.closure
