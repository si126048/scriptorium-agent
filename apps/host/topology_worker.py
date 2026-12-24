"""Deterministic topology of a directed, unweighted projection."""

import json
import sys

import networkx as nx


def analyze(data):
    graph = nx.DiGraph()
    graph.add_nodes_from(sorted(data["nodes"]))
    graph.add_edges_from(sorted(data["edges"]))
    undirected = graph.to_undirected()
    centrality = nx.betweenness_centrality(graph, normalized=True)
    groups = (
        nx.community.louvain_communities(undirected, seed=0)
        if graph.edges
        else [{n} for n in graph]
    )
    communities = {n: i for i, group in enumerate(sorted(groups, key=min), 1) for n in group}
    components = [
        sorted(group) for group in nx.strongly_connected_components(graph) if len(group) > 1
    ]
    metrics = {
        node: {
            "incoming": graph.in_degree(node),
            "outgoing": graph.out_degree(node),
            "betweenness": round(centrality[node], 8),
            "community": communities[node],
        }
        for node in graph
    }
    path = None
    if data["path"]:
        try:
            path = nx.shortest_path(graph, *data["path"])
        except nx.NetworkXNoPath:
            path = []
    return {
        "metrics": metrics,
        "components": sorted(components),
        "path": path,
        "bridges": sorted(sorted(pair) for pair in nx.bridges(undirected)),
        "version": nx.__version__,
        "seed": 0,
        "projection": "directed simple unweighted",
    }


if __name__ == "__main__":
    data = json.loads(sys.stdin.buffer.read(4 << 20))
    sys.stdout.write(json.dumps(analyze(data)))
