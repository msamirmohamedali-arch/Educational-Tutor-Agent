"""Local question bank for the Question Generator stand-in.

Noureen owns the real Question Generator (rubrics, difficulty control,
misconception tags). Until her service is wired in, this module produces valid
`Question` documents that satisfy every rule in contracts/models.py:

  * rubric criteria always add up to max_score = 10
  * mcq questions carry at least two options, every other type has options None
  * every misconception hint comes from the fixed tag list for its topic
  * reference answers are computed by running the algorithm, not typed by hand

Each builder is `f(rng) -> QSpec`, so a request for 10 questions gets 10
distinct prompts with different data rather than 10 copies of one template.
"""
from __future__ import annotations

import inspect
import random
from dataclasses import dataclass, field
from typing import Callable

MAX_SCORE = 10


@dataclass
class QSpec:
    topic: str
    subtopic: str
    difficulty: str
    type: str
    prompt: str
    reference_answer: str
    criteria: tuple[tuple[str, str, int], ...]
    options: tuple[str, ...] | None = None
    hints: tuple[str, ...] = field(default_factory=tuple)


# --------------------------------------------------------------------------
# deterministic algorithms used to compute the reference answers
# --------------------------------------------------------------------------
def bubble_passes(values: list[int], passes: int) -> list[list[int]]:
    arr = list(values)
    out: list[list[int]] = []
    for i in range(passes):
        for j in range(len(arr) - 1 - i):
            if arr[j] > arr[j + 1]:
                arr[j], arr[j + 1] = arr[j + 1], arr[j]
        out.append(list(arr))
    return out


def insertion_steps(values: list[int]) -> list[list[int]]:
    arr = list(values)
    out = [list(arr)]
    for i in range(1, len(arr)):
        key = arr[i]
        j = i - 1
        while j >= 0 and arr[j] > key:
            arr[j + 1] = arr[j]
            j -= 1
        arr[j + 1] = key
        out.append(list(arr))
    return out


def merge_sort_steps(values: list[int]) -> tuple[list[int], list[list[int]]]:
    merges: list[list[int]] = []

    def sort(part: list[int]) -> list[int]:
        if len(part) <= 1:
            return part
        mid = len(part) // 2
        left, right = sort(part[:mid]), sort(part[mid:])
        merged: list[int] = []
        i = j = 0
        while i < len(left) and j < len(right):
            if left[i] <= right[j]:
                merged.append(left[i]); i += 1
            else:
                merged.append(right[j]); j += 1
        merged.extend(left[i:]); merged.extend(right[j:])
        merges.append(list(merged))
        return merged

    return sort(list(values)), merges


def bfs_order(graph: dict[str, list[str]], start: str) -> list[str]:
    seen = {start}
    order: list[str] = []
    queue = [start]
    while queue:
        node = queue.pop(0)
        order.append(node)
        for nxt in sorted(graph.get(node, [])):
            if nxt not in seen:
                seen.add(nxt)
                queue.append(nxt)
    return order


def bfs_distances(graph: dict[str, list[str]], start: str) -> dict[str, int]:
    dist = {start: 0}
    queue = [start]
    while queue:
        node = queue.pop(0)
        for nxt in sorted(graph.get(node, [])):
            if nxt not in dist:
                dist[nxt] = dist[node] + 1
                queue.append(nxt)
    return dist


def dfs_order(graph: dict[str, list[str]], start: str) -> list[str]:
    seen: set[str] = set()
    order: list[str] = []

    def visit(node: str) -> None:
        seen.add(node)
        order.append(node)
        for nxt in sorted(graph.get(node, [])):
            if nxt not in seen:
                visit(nxt)

    visit(start)
    return order


def topological_order(graph: dict[str, list[str]]) -> list[str] | None:
    indegree = {node: 0 for node in graph}
    for node in graph:
        for nxt in graph[node]:
            indegree[nxt] = indegree.get(nxt, 0) + 1
    ready = sorted(n for n, d in indegree.items() if d == 0)
    order: list[str] = []
    while ready:
        node = ready.pop(0)
        order.append(node)
        for nxt in sorted(graph[node]):
            indegree[nxt] -= 1
            if indegree[nxt] == 0:
                ready.append(nxt)
        ready.sort()
    return order if len(order) == len(indegree) else None


def gd_steps(w0: float, lr: float, steps: int, grad_fn: Callable[[float], float] = lambda w: 2 * w) -> list[float]:
    out = [w0]
    w = w0
    for _ in range(steps):
        w = w - lr * grad_fn(w)
        out.append(w)
    return out


# --------------------------------------------------------------------------
# fixtures the builders draw from
# --------------------------------------------------------------------------
ARRAYS = [
    [5, 1, 4, 2, 8],
    [3, 9, 2, 7, 4],
    [7, 2, 6, 3, 5, 1],
    [4, 8, 1, 9, 2],
    [6, 3, 8, 2, 7, 5],
    [2, 5, 1, 6, 3],
]

GRAPHS = {
    "A": {"A": ["B", "C"], "B": ["D"], "C": ["D", "E"], "D": ["F"], "E": ["F"], "F": []},
    "B": {"A": ["B", "D"], "B": ["C", "E"], "C": ["F"], "D": ["E"], "E": ["F"], "F": []},
    "C": {"A": ["B", "C"], "B": ["E"], "C": ["D"], "D": ["F"], "E": ["F"], "F": []},
}

DAGS = {
    "course": {"A": ["B", "C"], "B": ["D"], "C": ["D"], "D": ["E"], "E": []},
    "build": {"A": ["C"], "B": ["C", "D"], "C": ["E"], "D": ["E"], "E": []},
}

GD_CASES = [(4.0, 0.1), (3.0, 0.05), (5.0, 0.2), (2.0, 0.25), (6.0, 0.1)]


def _fmt(value: float) -> str:
    return f"{value:.3f}".rstrip("0").rstrip(".")


def _crit(*rows: tuple[str, str, int]) -> tuple[tuple[str, str, int], ...]:
    assert sum(r[2] for r in rows) == MAX_SCORE, "rubric must add up to 10"
    return rows


# --------------------------------------------------------------------------
# sorting
# --------------------------------------------------------------------------
def sorting_bubble_trace(rng: random.Random, difficulty: str, passes: int) -> QSpec:
    arr = rng.choice(ARRAYS)
    steps = bubble_passes(arr, passes)
    prompt = (
        f"Trace bubble sort on the array {arr}. Show the array after each pass, "
        f"up to and including pass {passes}."
    )
    return QSpec(
        topic="sorting", subtopic="bubble_sort", difficulty=difficulty, type="trace_steps",
        prompt=prompt,
        reference_answer="After each pass: " + " then ".join(str(s) for s in steps),
        criteria=_crit(
            ("c1", "The final array after the requested passes is correct", 6),
            ("c2", "Each intermediate pass is shown, not only the final array", 4),
        ),
        hints=("wrong_pass_count", "swaps_vs_comparisons"),
    )


def sorting_pass_guarantee(rng: random.Random, difficulty: str) -> QSpec:
    return QSpec(
        topic="sorting", subtopic="bubble_sort", difficulty=difficulty, type="short_answer",
        prompt="What does one full pass of bubble sort guarantee about the array?",
        reference_answer=(
            "One pass guarantees that the largest element among the elements still being considered "
            "moves to its final position at the end of that range, so the next pass can stop one element earlier."
        ),
        criteria=_crit(
            ("c1", "States that the largest remaining element reaches its final position", 6),
            ("c2", "Notes that the next pass can be shortened by one element", 4),
        ),
        hints=("wrong_pass_count",),
    )


def sorting_complexity_mcq(rng: random.Random, difficulty: str) -> QSpec:
    algo = rng.choice(["bubble sort", "insertion sort", "merge sort", "quicksort"])
    cases = {
        "bubble sort": ("O(n^2) average and worst case, O(n) best case with the early-exit check",
                        "O(n log n) in every case", "O(n) average case", "O(log n) in every case"),
        "insertion sort": ("O(n^2) worst case, close to O(n) on nearly sorted input",
                           "O(n log n) in every case", "O(n) worst case", "O(1) extra time per element"),
        "merge sort": ("O(n log n) in every case with O(n) extra memory",
                       "O(n^2) worst case", "O(n) in every case", "O(n log n) best case only"),
        "quicksort": ("O(n log n) average case and O(n^2) worst case with a bad pivot",
                      "O(n log n) in every case", "O(n) average case", "O(n^2) average case"),
    }
    correct, *distractors = cases[algo]
    options = [correct, *distractors]
    rng.shuffle(options)
    return QSpec(
        topic="sorting", subtopic=algo.replace(" ", "_"), difficulty=difficulty, type="mcq",
        prompt=f"Which statement about the running time of {algo} is correct?",
        reference_answer=correct,
        criteria=_crit(("c1", "Selects the correct complexity statement", 10)),
        options=tuple(options),
        hints=("confuses_best_worst_case", "confuses_merge_and_quick"),
    )


def sorting_insertion_explain(rng: random.Random, difficulty: str) -> QSpec:
    return QSpec(
        topic="sorting", subtopic="insertion_sort", difficulty=difficulty, type="explain",
        prompt="Explain why insertion sort is fast on an array that is already nearly sorted.",
        reference_answer=(
            "Insertion sort inserts each element into the sorted prefix by shifting larger elements right. "
            "When the array is nearly sorted, each new element is already close to its place, so the inner "
            "while loop shifts very few elements and the total work is close to O(n) instead of O(n^2)."
        ),
        criteria=_crit(
            ("c1", "Describes inserting each element into a sorted prefix by shifting", 5),
            ("c2", "Explains that few shifts happen when elements are already close to place", 3),
            ("c3", "Concludes the cost drops from O(n^2) toward O(n)", 2),
        ),
        hints=("confuses_best_worst_case",),
    )


def sorting_stability(rng: random.Random, difficulty: str) -> QSpec:
    return QSpec(
        topic="sorting", subtopic="stability", difficulty=difficulty, type="short_answer",
        prompt="What does it mean for a sorting algorithm to be stable, and which of merge sort and quicksort is stable?",
        reference_answer=(
            "A stable sort keeps equal elements in their original relative order. Merge sort is stable because "
            "the merge takes from the left half when the keys are equal; quicksort is not stable because "
            "partitioning swaps distant elements."
        ),
        criteria=_crit(
            ("c1", "Defines stability as preserving the relative order of equal keys", 6),
            ("c2", "Names merge sort as stable and quicksort as not stable", 4),
        ),
        hints=("confuses_merge_and_quick",),
    )


def sorting_comparison_count(rng: random.Random, difficulty: str) -> QSpec:
    arr = rng.choice(ARRAYS)
    n = len(arr)
    passes = 2 if difficulty != "hard" else n - 1
    steps = bubble_passes(arr, passes)
    comparisons = sum(n - 1 - i for i in range(passes))
    return QSpec(
        topic="sorting", subtopic="bubble_sort", difficulty=difficulty, type="short_answer",
        prompt=(
            f"For bubble sort on an array of {n} elements, how many element comparisons happen in the "
            f"first {passes} pass{'es' if passes > 1 else ''}? Show the count."
        ),
        reference_answer=(
            f"The first pass compares {n - 1} pairs and each later pass compares one fewer, so {passes} "
            f"passes make {comparisons} comparisons. After {passes} pass the array is {steps[-1]}."
        ),
        criteria=_crit(
            ("c1", "Counts comparisons per pass as n-1, n-2, and so on", 6),
            ("c2", "Gives the correct total number of comparisons", 4),
        ),
        hints=("swaps_vs_comparisons",),
    )


def sorting_merge_trace(rng: random.Random, difficulty: str) -> QSpec:
    arr = rng.choice([a[:4] for a in ARRAYS if len(a) >= 4])
    merged, merges = merge_sort_steps(arr)
    return QSpec(
        topic="sorting", subtopic="merge_sort", difficulty=difficulty, type="trace_steps",
        prompt=f"Trace merge sort on the array {arr}: show the halves it splits into and the arrays produced by each merge.",
        reference_answer=(
            f"The array is split until single elements remain, then merged in order: "
            + " then ".join(str(m) for m in merges)
            + f", giving the sorted array {merged}."
        ),
        criteria=_crit(
            ("c1", "Splits the array down to single elements", 4),
            ("c2", "Shows the merges in the correct order with the correct intermediate arrays", 6),
        ),
        hints=("confuses_merge_and_quick",),
    )


# --------------------------------------------------------------------------
# graph traversal
# --------------------------------------------------------------------------
def _graph_text(graph: dict[str, list[str]]) -> str:
    return "; ".join(f"{node} -> {', '.join(nbrs) if nbrs else '(none)'}" for node, nbrs in sorted(graph.items()))


def graph_bfs_trace(rng: random.Random, difficulty: str) -> QSpec:
    name = rng.choice(list(GRAPHS))
    graph = GRAPHS[name]
    order = bfs_order(graph, "A")
    return QSpec(
        topic="graph_traversal", subtopic="bfs", difficulty=difficulty, type="trace_steps",
        prompt=f"Given the directed graph {_graph_text(graph)}, list the nodes in the order breadth-first search visits them starting from A. Assume neighbours are visited in alphabetical order.",
        reference_answer=f"BFS visits {' , '.join(order)}. It uses a queue, marking nodes visited when they are enqueued.",
        criteria=_crit(
            ("c1", "The visit order is correct for a level-by-level traversal", 6),
            ("c2", "Mentions that a queue holds the frontier", 4),
        ),
        hints=("queue_stack_mixup", "wrong_visit_order"),
    )


def graph_dfs_trace(rng: random.Random, difficulty: str) -> QSpec:
    name = rng.choice(list(GRAPHS))
    graph = GRAPHS[name]
    order = dfs_order(graph, "A")
    return QSpec(
        topic="graph_traversal", subtopic="dfs", difficulty=difficulty, type="trace_steps",
        prompt=f"Given the directed graph {_graph_text(graph)}, list the nodes in the order depth-first search visits them starting from A, going as deep as possible before backtracking. Assume neighbours are visited in alphabetical order.",
        reference_answer=f"DFS visits {' , '.join(order)}. It follows one path to the end before backtracking, which is why the order dives down instead of going level by level.",
        criteria=_crit(
            ("c1", "The visit order follows depth first, not level by level", 6),
            ("c2", "Explains the backtracking that produces the order", 4),
        ),
        hints=("wrong_visit_order", "queue_stack_mixup"),
    )


def graph_queue_stack_mcq(rng: random.Random, difficulty: str) -> QSpec:
    correct = "BFS uses a queue and DFS uses a stack or recursion"
    options = [
        correct,
        "BFS uses a stack and DFS uses a queue",
        "Both use a queue, but DFS pops from the end",
        "Both use a stack, but BFS pushes neighbours in reverse",
    ]
    rng.shuffle(options)
    return QSpec(
        topic="graph_traversal", subtopic="bfs", difficulty=difficulty, type="mcq",
        prompt="Which data structure does each traversal use for its frontier?",
        reference_answer=correct,
        criteria=_crit(("c1", "Selects the correct pairing of traversal and data structure", 10)),
        options=tuple(options),
        hints=("queue_stack_mixup",),
    )


def graph_visited_set(rng: random.Random, difficulty: str) -> QSpec:
    return QSpec(
        topic="graph_traversal", subtopic="visited_set", difficulty=difficulty, type="short_answer",
        prompt="Why does every graph traversal need a visited set, and what happens without one?",
        reference_answer=(
            "The visited set records which nodes have already been reached so each node is processed once. "
            "Without it, a cycle sends the traversal back into a node it has already seen, so BFS and DFS "
            "loop forever or revisit nodes and report wrong visit orders."
        ),
        criteria=_crit(
            ("c1", "States that the visited set prevents processing a node twice", 6),
            ("c2", "Explains that a cycle makes the traversal loop or revisit nodes", 4),
        ),
        hints=("ignores_visited_set",),
    )


def graph_bfs_shortest(rng: random.Random, difficulty: str) -> QSpec:
    return QSpec(
        topic="graph_traversal", subtopic="shortest_path", difficulty=difficulty, type="explain",
        prompt="Why does BFS find shortest paths in an unweighted graph while DFS does not?",
        reference_answer=(
            "BFS explores in layers, so the first time it reaches a node it does so along a path with the "
            "fewest edges; distances can be recorded when the node is enqueued. DFS commits to one branch "
            "and can reach a node by a long route, so the path it finds may have more edges than the shortest one."
        ),
        criteria=_crit(
            ("c1", "Explains that BFS reaches nodes in order of edge count", 5),
            ("c2", "Explains that DFS can reach a node by a longer route first", 3),
            ("c3", "Notes this holds for unweighted graphs, not weighted ones", 2),
        ),
        hints=("assumes_dfs_shortest_path",),
    )


def graph_topo_trace(rng: random.Random, difficulty: str) -> QSpec:
    name = rng.choice(list(DAGS))
    graph = DAGS[name]
    order = topological_order(graph) or []
    return QSpec(
        topic="graph_traversal", subtopic="topological_sort", difficulty=difficulty, type="trace_steps",
        prompt=f"Give a topological order of the DAG {_graph_text(graph)} and name the algorithm you used.",
        reference_answer=(
            f"One valid order is {' , '.join(order)}, produced by Kahn's algorithm: repeatedly take a node "
            "with in-degree zero, append it, and remove its outgoing edges."
        ),
        criteria=_crit(
            ("c1", "The order respects every edge direction", 6),
            ("c2", "Names a correct algorithm such as Kahn's or DFS reverse post-order", 4),
        ),
        hints=("wrong_visit_order",),
    )


def graph_bfs_distance(rng: random.Random, difficulty: str) -> QSpec:
    name = rng.choice(list(GRAPHS))
    graph = GRAPHS[name]
    dist = bfs_distances(graph, "A")
    pairs = ", ".join(f"{node}={d}" for node, d in sorted(dist.items()))
    return QSpec(
        topic="graph_traversal", subtopic="shortest_path", difficulty=difficulty, type="short_answer",
        prompt=f"For the unweighted graph {_graph_text(graph)}, give the number of edges on the shortest path from A to every other reachable node.",
        reference_answer=f"The BFS distances in edges are {pairs}, because BFS reaches each node first along a shortest path.",
        criteria=_crit(
            ("c1", "The distances are correct for each node", 7),
            ("c2", "States that BFS gives these distances", 3),
        ),
        hints=("assumes_dfs_shortest_path",),
    )


# --------------------------------------------------------------------------
# gradient descent
# --------------------------------------------------------------------------
def gd_one_step(rng: random.Random, difficulty: str) -> QSpec:
    w0, lr = rng.choice(GD_CASES)
    steps = gd_steps(w0, lr, 1)
    grad = 2 * w0
    return QSpec(
        topic="gradient_descent", subtopic="update_rule", difficulty=difficulty, type="trace_steps",
        prompt=(
            f"Minimise f(w) = w^2 with gradient descent. Starting from w = {_fmt(w0)} with learning rate "
            f"{_fmt(lr)}, compute the gradient and the next value of w. Show the update."
        ),
        reference_answer=(
            f"The gradient is 2w = {_fmt(grad)}. The update is w - learning_rate * gradient = "
            f"{_fmt(w0)} - {_fmt(lr)} * {_fmt(grad)} = {_fmt(steps[-1])}."
        ),
        criteria=_crit(
            ("c1", "Computes the gradient 2w at the starting point", 4),
            ("c2", "Applies the update rule w - learning_rate * gradient correctly", 6),
        ),
        hints=("wrong_gradient_direction", "wrong_lr_effect"),
    )


def gd_two_steps(rng: random.Random, difficulty: str) -> QSpec:
    w0, lr = rng.choice(GD_CASES)
    steps = gd_steps(w0, lr, 2)
    return QSpec(
        topic="gradient_descent", subtopic="update_rule", difficulty=difficulty, type="trace_steps",
        prompt=(
            f"Minimise f(w) = w^2 by gradient descent from w = {_fmt(w0)} with learning rate {_fmt(lr)}. "
            "Show two update steps."
        ),
        reference_answer=(
            f"Step 1: w = {_fmt(w0)} - {_fmt(lr)} * {_fmt(2 * w0)} = {_fmt(steps[1])}. "
            f"Step 2: gradient {_fmt(2 * steps[1])}, w = {_fmt(steps[1])} - {_fmt(lr)} * {_fmt(2 * steps[1])} = {_fmt(steps[2])}."
        ),
        criteria=_crit(
            ("c1", "First step is computed correctly", 5),
            ("c2", "Second step uses the new gradient and is correct", 5),
        ),
        hints=("wrong_gradient_direction",),
    )


def gd_direction_mcq(rng: random.Random, difficulty: str) -> QSpec:
    correct = "Subtract the gradient, because it points toward increasing loss"
    options = [
        correct,
        "Add the gradient, because it points toward decreasing loss",
        "Subtract the gradient only when the loss is convex",
        "Add the learning rate and ignore the gradient",
    ]
    rng.shuffle(options)
    return QSpec(
        topic="gradient_descent", subtopic="update_rule", difficulty=difficulty, type="mcq",
        prompt="In the update w = w - learning_rate * gradient, why is the gradient subtracted?",
        reference_answer=correct,
        criteria=_crit(("c1", "Selects the correct reason for subtracting the gradient", 10)),
        options=tuple(options),
        hints=("wrong_gradient_direction",),
    )


def gd_lr_effect(rng: random.Random, difficulty: str) -> QSpec:
    return QSpec(
        topic="gradient_descent", subtopic="learning_rate", difficulty=difficulty, type="short_answer",
        prompt="What happens when the learning rate is too small, and what happens when it is too large?",
        reference_answer=(
            "A learning rate that is too small takes tiny steps, so training converges very slowly and may "
            "stall. A learning rate that is too large overshoots the minimum, so the loss oscillates or "
            "grows and training can diverge."
        ),
        criteria=_crit(
            ("c1", "Too small: slow convergence", 5),
            ("c2", "Too large: overshooting, oscillation or divergence", 5),
        ),
        hints=("wrong_lr_effect",),
    )


def gd_momentum(rng: random.Random, difficulty: str) -> QSpec:
    return QSpec(
        topic="gradient_descent", subtopic="momentum", difficulty=difficulty, type="explain",
        prompt="What does momentum add to gradient descent, and why does it help on a ravine-shaped loss surface?",
        reference_answer=(
            "Momentum keeps a velocity that accumulates past gradients: v = beta * v - learning_rate * gradient, "
            "and the update is w = w + v. Along a consistent direction the steps add up and speed up, while "
            "zig-zag directions cancel out, which damps oscillation across a ravine and speeds convergence."
        ),
        criteria=_crit(
            ("c1", "Describes the velocity term that accumulates gradients", 5),
            ("c2", "Explains that consistent directions accelerate", 3),
            ("c3", "Explains that zig-zag components cancel and oscillation is damped", 2),
        ),
        hints=("momentum_misunderstood",),
    )


def gd_sgd_vs_batch(rng: random.Random, difficulty: str) -> QSpec:
    correct = "SGD uses one example per step, so its loss is noisy but each step is cheap"
    options = [
        correct,
        "SGD uses the whole training set per step and is therefore more stable",
        "SGD and batch gradient descent compute exactly the same gradient",
        "SGD removes the need for a learning rate",
    ]
    rng.shuffle(options)
    return QSpec(
        topic="gradient_descent", subtopic="sgd_vs_batch", difficulty=difficulty, type="mcq",
        prompt="Which statement about stochastic gradient descent compared with batch gradient descent is correct?",
        reference_answer=correct,
        criteria=_crit(("c1", "Selects the correct description of SGD", 10)),
        options=tuple(options),
        hints=("sgd_vs_batch_confused",),
    )


def gd_convergence(rng: random.Random, difficulty: str) -> QSpec:
    w0, lr = rng.choice(GD_CASES)
    return QSpec(
        topic="gradient_descent", subtopic="convergence", difficulty=difficulty, type="explain",
        prompt="Why can a fixed learning rate make gradient descent diverge, and what does the size of the gradient bound have to do with it?",
        reference_answer=(
            "Each step moves by learning_rate times the gradient. If the gradient changes quickly, a step can "
            "land further on the other side of the minimum, and the next step overshoots further, so the "
            "iterates grow instead of settling. For a convex quadratic with Lipschitz constant L, convergence "
            "needs a learning rate below 2/L; above that the loss can diverge."
        ),
        criteria=_crit(
            ("c1", "Explains overshooting the minimum and growing steps", 5),
            ("c2", "Connects the safe step size to the gradient's rate of change (2/L bound)", 3),
            ("c3", "States that too large a step causes divergence", 2),
        ),
        hints=("wrong_lr_effect",),
    )


# --------------------------------------------------------------------------
# catalogue: (topic, difficulty) -> builders
# --------------------------------------------------------------------------
def _bind_difficulty(fn: Callable[..., QSpec], difficulty: str) -> Callable[[random.Random], QSpec]:
    def bound(rng: random.Random) -> QSpec:
        return fn(rng, difficulty)

    return bound


def build_catalogue() -> dict[tuple[str, str], list[Callable[[random.Random], QSpec]]]:
    catalogue: dict[tuple[str, str], list[Callable[[random.Random], QSpec]]] = {}

    def add(topic: str, difficulty: str, fn: Callable[..., QSpec]) -> None:
        # Builders that also take the difficulty are bound to it here, so every
        # entry in the catalogue is a plain `f(rng) -> QSpec`.
        if len(inspect.signature(fn).parameters) == 2:
            fn = _bind_difficulty(fn, difficulty)
        catalogue.setdefault((topic, difficulty), []).append(fn)

    add("sorting", "easy", lambda r: sorting_bubble_trace(r, "easy", 1))
    add("sorting", "easy", sorting_pass_guarantee)
    add("sorting", "easy", sorting_complexity_mcq)
    add("sorting", "easy", sorting_insertion_explain)
    add("sorting", "medium", lambda r: sorting_bubble_trace(r, "medium", 2))
    add("sorting", "medium", sorting_stability)
    add("sorting", "medium", sorting_comparison_count)
    add("sorting", "medium", sorting_complexity_mcq)
    add("sorting", "hard", lambda r: sorting_bubble_trace(r, "hard", 3))
    add("sorting", "hard", sorting_merge_trace)
    add("sorting", "hard", sorting_comparison_count)
    add("sorting", "hard", sorting_stability)

    add("graph_traversal", "easy", graph_bfs_trace)
    add("graph_traversal", "easy", graph_queue_stack_mcq)
    add("graph_traversal", "easy", graph_visited_set)
    add("graph_traversal", "easy", graph_dfs_trace)
    add("graph_traversal", "medium", graph_bfs_distance)
    add("graph_traversal", "medium", graph_dfs_trace)
    add("graph_traversal", "medium", graph_bfs_shortest)
    add("graph_traversal", "medium", graph_queue_stack_mcq)
    add("graph_traversal", "hard", graph_topo_trace)
    add("graph_traversal", "hard", graph_bfs_shortest)
    add("graph_traversal", "hard", graph_bfs_distance)
    add("graph_traversal", "hard", graph_visited_set)

    add("gradient_descent", "easy", gd_one_step)
    add("gradient_descent", "easy", gd_direction_mcq)
    add("gradient_descent", "easy", gd_lr_effect)
    add("gradient_descent", "easy", gd_sgd_vs_batch)
    add("gradient_descent", "medium", gd_two_steps)
    add("gradient_descent", "medium", gd_lr_effect)
    add("gradient_descent", "medium", gd_momentum)
    add("gradient_descent", "medium", gd_sgd_vs_batch)
    add("gradient_descent", "hard", gd_two_steps)
    add("gradient_descent", "hard", gd_convergence)
    add("gradient_descent", "hard", gd_momentum)
    add("gradient_descent", "hard", gd_direction_mcq)

    return catalogue


CATALOGUE = build_catalogue()
