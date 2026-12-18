"""Compare the joint A* planner with two simple baselines on SYNTHETIC student profiles. Usage: python manage.py evaluate_planner --n 50"""
import random, time
from django.core.management.base import BaseCommand
from study.planning import astar_plan, greedy_cost


class Command(BaseCommand):
    help = "Evaluate A* planning against baselines on synthetic data"

    def add_arguments(self, p):
        p.add_argument("--n", type=int, default=30); p.add_argument("--seed", type=int, default=1)

    def handle(self, *a, **o):
        rnd, rows = random.Random(o["seed"]), []
        for _ in range(o["n"]):
            daily = rnd.choice([3, 4, 5])
            items = [(f"task{i}", rnd.randint(2, 6), rnd.randint(1, 6), rnd.randint(1, 3), "task") for i in range(rnd.randint(2, 4))]
            items += [(f"rev{i}", rnd.randint(1, 2), rnd.randint(2, 6), rnd.randint(1, 4), "rev") for i in range(rnd.randint(2, 5))]
            tup = [x[:4] for x in items]; t0 = time.perf_counter(); r = astar_plan(tup, daily); ms = (time.perf_counter() - t0) * 1000
            if not r: continue
            idx = range(len(items))
            edf = greedy_cost(tup, daily, sorted(idx, key=lambda i: (items[i][2], -items[i][3])))
            tf = greedy_cost(tup, daily, sorted(idx, key=lambda i: (items[i][4] != "task", items[i][2], -items[i][3])))
            rows.append((r[1], edf, tf, r[2], ms))
        n = len(rows)
        avg = lambda j: sum(r[j] for r in rows) / n
        self.stdout.write(f"Synthetic profiles solved: {n} of {o['n']} (seed {o['seed']}). Cost = priority-weighted lateness in hours (lower is better).\n")
        self.stdout.write("| Method | Mean cost | Better than A* in |\n|---|---|---|")
        self.stdout.write(f"| Joint A* | {avg(0):.2f} | - |")
        self.stdout.write(f"| Deadline order (EDF) | {avg(1):.2f} | {sum(r[1] < r[0] for r in rows)} profiles |")
        self.stdout.write(f"| Tasks first, then revision | {avg(2):.2f} | {sum(r[2] < r[0] for r in rows)} profiles |")
        self.stdout.write(f"\nA* strictly better than EDF in {sum(r[0] < r[1] for r in rows)} of {n}; mean states expanded {avg(3):.0f}; mean time {avg(4):.1f} ms.")
        self.stdout.write("These are synthetic profiles, so the result shows planner behaviour, not benefit to real students.")
