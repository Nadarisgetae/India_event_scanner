import pandas as pd
import numpy as np
from typing import Dict, Any, List, Optional, Tuple


def calculate_abnormal_returns(
    stock_returns: pd.Series,
    benchmark_returns: pd.Series
) -> pd.Series:
    """
    Computes abnormal returns AR_t = R_stock,t - R_benchmark,t
    """
    aligned = pd.concat([stock_returns, benchmark_returns], axis=1).dropna()
    aligned.columns = ["stock", "benchmark"]
    return aligned["stock"] - aligned["benchmark"]


def calculate_car(
    stock_prices: pd.Series,
    benchmark_prices: pd.Series,
    event_idx: int,
    windows: Optional[List[Tuple[int, int]]] = None
) -> Dict[str, float]:
    """
    Computes Cumulative Abnormal Returns (CAR) across specified event windows.
    Aligns positional event_idx accurately against the underlying price series index.
    """
    if windows is None:
        windows = [(0, 1), (0, 5), (0, 20)]

    stock_ret = stock_prices.pct_change()
    bench_ret = benchmark_prices.pct_change()
    ar = calculate_abnormal_returns(stock_ret, bench_ret)

    results: Dict[str, float] = {}
    price_n = len(stock_prices)
    if price_n == 0 or event_idx < 0 or event_idx >= price_n or ar.empty:
        for start_offset, end_offset in windows:
            results[f"CAR[{start_offset:+d},{end_offset:+d}]"] = 0.0
        return results

    # Align by exact timestamp/label when possible, otherwise account for leading dropped NaN
    event_label = stock_prices.index[event_idx]
    if event_label in ar.index:
        ar_pos = int(ar.index.get_loc(event_label))
    else:
        ar_pos = event_idx - 1

    ar_n = len(ar)
    for start_offset, end_offset in windows:
        w_start = max(0, ar_pos + start_offset)
        w_end = min(ar_pos + end_offset + 1, ar_n)

        if 0 <= w_start < w_end <= ar_n:
            window_ar = ar.iloc[w_start:w_end]
            car_val = float(window_ar.sum() * 100)
            results[f"CAR[{start_offset:+d},{end_offset:+d}]"] = round(car_val, 2)
        else:
            results[f"CAR[{start_offset:+d},{end_offset:+d}]"] = 0.0

    return results


def evaluate_directional_hit(
    predicted_score: float,
    realized_car: float,
    threshold: float = 0.5
) -> bool:
    """
    Tests whether the predicted direction (+ / -) matches realized cumulative abnormal return.
    If both positive or both negative, returns True.
    If predicted neutral (|score| < threshold), considered hit if realized |car| is small (< 1.5%).
    """
    if abs(predicted_score) < threshold:
        return abs(realized_car) < 1.5

    if predicted_score > 0 and realized_car > 0:
        return True
    if predicted_score < 0 and realized_car < 0:
        return True

    return False
