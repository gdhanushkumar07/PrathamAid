from __future__ import annotations

import heapq
import math
import random
import uuid
from typing import Any


SERVICE_TIME_BY_LEVEL_MINS = {
    1: 18.0,
    2: 14.0,
    3: 10.0,
    4: 7.0,
    5: 5.0,
}

# In-memory simulation store for demo/audit retrieval
SIMULATION_STORE: dict[str, dict[str, Any]] = {}


def _percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    idx = min(len(s) - 1, int(math.ceil(p * len(s))) - 1)
    return round(s[max(0, idx)], 2)


def run_queue_simulation(
    *,
    num_patients: int = 200,
    num_doctors: int = 2,
    seed: int = 42,
) -> dict[str, Any]:
    """
    Discrete-event simulation comparing FCFS vs PrathamAid Triage-Ordered queue
    with bursty morning OPD arrivals and assumed service times per level (PRD A-08).
    """
    rng = random.Random(seed)
    arrivals: list[tuple[float, int, int, bool]] = []
    t = 0.0
    for i in range(num_patients):
        # Bursty morning peak (~150/hr -> ~0.4 min mean interarrival)
        t += rng.expovariate(1.0 / 0.45)
        r = rng.random()
        if r < 0.01:
            lvl = 1
        elif r < 0.05:
            lvl = 2
        elif r < 0.30:
            lvl = 3
        elif r < 0.70:
            lvl = 4
        else:
            lvl = 5
        is_emerg = lvl <= 2
        arrivals.append((t, i, lvl, is_emerg))

    def _simulate(policy: str) -> dict[str, Any]:
        doctor_free_at = [0.0 for _ in range(num_doctors)]
        all_waits: list[float] = []
        emerg_waits: list[float] = []

        if policy == "fcfs":
            for arr_t, _, lvl, is_emerg in arrivals:
                earliest = min(range(num_doctors), key=lambda d: doctor_free_at[d])
                start = max(arr_t, doctor_free_at[earliest])
                wait = start - arr_t
                doctor_free_at[earliest] = start + SERVICE_TIME_BY_LEVEL_MINS[lvl]
                all_waits.append(wait)
                if is_emerg:
                    emerg_waits.append(wait)
        else:
            # Priority queue ordered by (level, arrival_time)
            heap: list[tuple[int, float, int, bool]] = []
            idx = 0
            while idx < len(arrivals) or heap:
                next_doc_idx = min(range(num_doctors), key=lambda d: doctor_free_at[d])
                next_doc_t = doctor_free_at[next_doc_idx]

                if not heap and idx < len(arrivals) and arrivals[idx][0] > next_doc_t:
                    next_doc_t = arrivals[idx][0]

                while idx < len(arrivals) and arrivals[idx][0] <= next_doc_t:
                    arr_t, _, lvl, is_emerg = arrivals[idx]
                    heapq.heappush(heap, (lvl, arr_t, lvl, is_emerg))
                    idx += 1

                if heap:
                    _, arr_t, lvl, is_emerg = heapq.heappop(heap)
                    start = max(arr_t, doctor_free_at[next_doc_idx])
                    wait = start - arr_t
                    doctor_free_at[next_doc_idx] = start + SERVICE_TIME_BY_LEVEL_MINS[lvl]
                    all_waits.append(wait)
                    if is_emerg:
                        emerg_waits.append(wait)

        return {
            "policy": policy,
            "mean_wait_minutes": round(sum(all_waits) / max(1, len(all_waits)), 2),
            "p90_wait_minutes": _percentile(all_waits, 0.90),
            "emergency_mean_wait_minutes": round(sum(emerg_waits) / max(1, len(emerg_waits)), 2),
            "emergency_p90_wait_minutes": _percentile(emerg_waits, 0.90),
            "emergency_count": len(emerg_waits),
        }

    sim_id = str(uuid.uuid4())
    result = {
        "simulation_id": sim_id,
        "assumptions": {
            "num_patients": num_patients,
            "num_doctors": num_doctors,
            "seed": seed,
            "service_times_minutes": SERVICE_TIME_BY_LEVEL_MINS,
            "note": "Synthetic arrival simulation per PRD Assumption A-08.",
        },
        "fcfs": _simulate("fcfs"),
        "triage": _simulate("triage"),
    }
    SIMULATION_STORE[sim_id] = result
    return result
