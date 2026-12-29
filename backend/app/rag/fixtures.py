"""Demo corpus used when no retrieval service is configured.

This is NOT the course material. It is a small set of notes written to exercise
the pipeline end to end, and every source it returns says so in the document
name (`demo_fixture/...`). Hana's retrieval service replaces it: set
RAG_BASE_URL and these fixtures are never read.
"""
from __future__ import annotations

DEMO_CORPUS: list[dict] = [
    {
        "doc": "demo_fixture/sorting.md",
        "page": 1,
        "topic": "sorting",
        "text": (
            "Bubble sort repeatedly walks the array and swaps neighbouring elements that are out of "
            "order. After pass k the largest k elements are in their final positions at the end of the "
            "array, so each pass can stop one element earlier. It needs n-1 passes in the worst case, "
            "about n^2/2 comparisons and up to n^2/2 swaps, which makes it O(n^2) in the average and "
            "worst case and O(n) on an already sorted array if the implementation stops when a pass "
            "makes no swaps."
        ),
    },
    {
        "doc": "demo_fixture/sorting.md",
        "page": 2,
        "topic": "sorting",
        "text": (
            "Insertion sort grows a sorted prefix one element at a time: it takes the next element and "
            "shifts the larger elements of the prefix right until the element fits. It is O(n^2) in the "
            "worst case (reverse sorted input) but close to O(n) on nearly sorted input, and it is "
            "stable. Merge sort splits the array in half, sorts each half recursively and merges the two "
            "sorted halves in linear time, giving O(n log n) in every case and a stable result, at the "
            "cost of O(n) extra memory. Quicksort partitions around a pivot and recurses, averaging "
            "O(n log n) with O(log n) stack space but degrading to O(n^2) when the pivot is always the "
            "smallest or largest element. Quicksort is not stable; merge sort is."
        ),
    },
    {
        "doc": "demo_fixture/sorting.md",
        "page": 3,
        "topic": "sorting",
        "text": (
            "A sorting algorithm is stable when elements with equal keys keep their relative order. "
            "Comparisons are the count of pairwise key comparisons; swaps (or writes) are the count of "
            "element moves. The two counts differ: insertion sort makes O(n^2) comparisons but O(n^2) "
            "shifts, selection sort makes exactly n(n-1)/2 comparisons and at most n-1 swaps. Lower bound: "
            "any comparison sort needs at least log2(n!) comparisons, about n log n, so O(n log n) is "
            "optimal for comparison sorting."
        ),
    },
    {
        "doc": "demo_fixture/graph_traversal.md",
        "page": 1,
        "topic": "graph_traversal",
        "text": (
            "Breadth-first search explores a graph level by level from a start node using a queue: it "
            "enqueues the start, then repeatedly dequeues a node, visits its unvisited neighbours, marks "
            "them visited and enqueues them. Depth-first search uses a stack (or recursion) and goes as "
            "deep as possible before backtracking. Both are O(V+E) with an adjacency list and both need a "
            "visited set, otherwise a cycle makes them loop forever or revisit nodes."
        ),
    },
    {
        "doc": "demo_fixture/graph_traversal.md",
        "page": 2,
        "topic": "graph_traversal",
        "text": (
            "In an unweighted graph BFS finds shortest paths in edge count: the first time a node is "
            "reached it is reached by a shortest path, so distances can be recorded when a node is "
            "enqueued. DFS does not have this property; a DFS path can be much longer than the shortest "
            "path. On a weighted graph neither BFS nor DFS gives shortest paths by weight; Dijkstra's "
            "algorithm is needed for non-negative weights."
        ),
    },
    {
        "doc": "demo_fixture/graph_traversal.md",
        "page": 3,
        "topic": "graph_traversal",
        "text": (
            "A topological order lists the nodes of a directed acyclic graph so that every edge u to v has "
            "u before v. Kahn's algorithm repeatedly takes a node with in-degree zero, appends it to the "
            "order and removes its outgoing edges; if the order ends before every node is emitted, the "
            "graph has a cycle. DFS-based topological sort pushes each node onto the front of the order "
            "after its descendants are finished, which is the reverse post-order."
        ),
    },
    {
        "doc": "demo_fixture/gradient_descent.md",
        "page": 1,
        "topic": "gradient_descent",
        "text": (
            "Gradient descent minimises a loss by stepping against the gradient: w_new = w - learning_rate "
            "* gradient. The gradient points in the direction of steepest increase, so subtracting it moves "
            "toward lower loss. The learning rate controls step size: too small converges slowly, too large "
            "can overshoot and diverge, oscillating or growing instead of settling."
        ),
    },
    {
        "doc": "demo_fixture/gradient_descent.md",
        "page": 2,
        "topic": "gradient_descent",
        "text": (
            "Batch gradient descent computes the gradient over the whole training set per step, which is "
            "stable but expensive. Stochastic gradient descent uses one example per step: cheap, noisy, and "
            "able to escape shallow regions, but the loss jitters. Mini-batch sits between them. Momentum "
            "keeps a running velocity v = beta * v - learning_rate * gradient and updates w = w + v, so "
            "consistent gradient directions accumulate speed and zig-zag directions cancel, which damps "
            "oscillation and speeds up convergence in ravine-shaped loss surfaces."
        ),
    },
    {
        "doc": "demo_fixture/gradient_descent.md",
        "page": 3,
        "topic": "gradient_descent",
        "text": (
            "For a convex quadratic loss with Lipschitz gradient L, gradient descent with a fixed learning "
            "rate converges when the learning rate is below 2/L; at or above it the iterates can diverge. "
            "Convergence is linear in the number of steps, and the rate depends on the condition number of "
            "the problem: badly conditioned problems zig-zag and need many steps, which is what momentum "
            "and adaptive methods such as Adam improve."
        ),
    },
]

TOPIC_ALIASES = {
    "sorting": ["sort", "sorting", "bubble", "insertion", "merge", "quick", "stable", "comparison"],
    "graph_traversal": ["graph", "bfs", "dfs", "traversal", "queue", "stack", "topological", "shortest"],
    "gradient_descent": ["gradient", "descent", "learning rate", "momentum", "sgd", "batch", "loss"],
}
