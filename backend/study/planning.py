"""A* over 1-hour slots. items = [(name, hours:int, due_day:int, weight:int)].
g = weighted lateness so far; h = lateness the remaining hours already incur if run in the next slot (admissible, consistent)."""
import heapq, itertools


def _tard(items, daily):
    return lambda i, k: items[i][3] * max(0, k // daily - items[i][2])


def astar_plan(items, daily, cap=60000):
    daily = max(1, int(daily)); tard = _tard(items, daily)
    h = lambda k, rem: sum(r * tard(i, k) for i, r in enumerate(rem))
    start, c = (0, tuple(it[1] for it in items)), itertools.count()
    heap, best, parents, expanded = [(h(*start), 0, next(c), start, 0, None)], {}, {}, 0
    while heap and expanded < cap:
        f, _, _, s, g, par = heapq.heappop(heap)
        if s in best and best[s] <= g: continue
        best[s], parents[s], expanded = g, par, expanded + 1
        k, rem = s
        if not any(rem):
            seq = []
            while parents[s]: s, i = parents[s]; seq.append(i)
            return seq[::-1], g, expanded
        for i, r in enumerate(rem):
            if r:
                ns, ng = (k + 1, rem[:i] + (r - 1,) + rem[i + 1:]), g + tard(i, k)
                if ns not in best or best[ns] > ng:
                    heapq.heappush(heap, (ng + h(*ns), -(k + 1), next(c), ns, ng, (s, i)))  # ties: go deeper first
    return None


def greedy_cost(items, daily, order):
    tard, k, cost = _tard(items, max(1, int(daily))), 0, 0
    for i in order:
        for _ in range(items[i][1]): cost += tard(i, k); k += 1
    return cost
