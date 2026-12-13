"""Построение и визуализация семантической сети (networkx + matplotlib).

Дуги берутся из Prolog-предиката link/3, так что картинка всегда
соответствует базе знаний.
"""
from __future__ import annotations

import io

import matplotlib

matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402
import networkx as nx  # noqa: E402

from .kb import get_kb  # noqa: E402

KIND_STYLE = {
    'genre': ('#DCE9F7', '#3E5C8A'),
    'era': ('#FCE8C8', '#A0681C'),
    'instrument': ('#DFF0DC', '#3C7A3A'),
    'group': ('#EFEFEF', '#666666'),
    'trait': ('#F6DDE6', '#9A3A5E'),
}
REL_STYLE = {
    'is_a': ('#3E5C8A', 'solid'),
    'influenced': ('#C0392B', 'dashed'),
    'period': ('#A0681C', 'dotted'),
    'typical_instrument': ('#3C7A3A', 'solid'),
    'typical_trait': ('#9A3A5E', 'solid'),
    'instrument_group': ('#888888', 'dotted'),
}
REL_RU = {
    'is_a': 'является', 'influenced': 'повлиял на', 'period': 'эпоха',
    'typical_instrument': 'типичный инструмент', 'typical_trait': 'характерный приём',
    'instrument_group': 'группа',
}


def build_graph() -> nx.MultiDiGraph:
    kb = get_kb()
    g = nx.MultiDiGraph()
    for a, rel, b in kb.links():
        for node in (a, b):
            if node not in g:
                g.add_node(node, kind=_kind(node), label=_label(node))
        g.add_edge(a, b, rel=rel)
    return g


def _kind(node: str) -> str:
    kb = get_kb()
    if node.startswith('group_'):
        return 'group'
    if node in kb.genres or node == 'music':
        return 'genre'
    if node in kb.instruments:
        return 'instrument'
    if node in kb.traits:
        return 'trait'
    return 'era'


def _label(node: str) -> str:
    if node.startswith('group_'):
        return node[len('group_'):]
    return get_kb().name(node)


def subgraph(g: nx.MultiDiGraph, relations: set[str] | None = None,
             center: str | None = None, radius: int = 1) -> nx.MultiDiGraph:
    h = g
    if relations is not None:
        edges = [(a, b, k) for a, b, k, d in g.edges(keys=True, data=True) if d['rel'] in relations]
        h = g.edge_subgraph(edges).copy()
    if center is not None and center in h:
        nodes = nx.ego_graph(h.to_undirected(as_view=True), center, radius=radius).nodes
        h = h.subgraph(nodes).copy()
    return h


def render(h: nx.MultiDiGraph, title: str = '', size=(13, 9), fmt: str = 'png',
           seed: int = 7, spread: float | None = None) -> bytes:
    fig, ax = plt.subplots(figsize=size, dpi=150)
    pos = nx.kamada_kawai_layout(h.to_undirected()) if len(h) > 2 else nx.spring_layout(h, seed=seed)
    if spread:
        # Раздвинуть узлы, слипшиеся после kamada_kawai на плотных участках.
        pos = nx.spring_layout(h.to_undirected(), pos=pos, k=spread, iterations=200, seed=seed)
    for rel, (color, style) in REL_STYLE.items():
        edges = [(a, b) for a, b, d in h.edges(data=True) if d['rel'] == rel]
        if edges:
            nx.draw_networkx_edges(h, pos, edgelist=edges, edge_color=color, style=style,
                                   arrows=True, arrowsize=10, width=1.1, ax=ax,
                                   node_size=2300, connectionstyle='arc3,rad=0.06')
    for kind, (fill, border) in KIND_STYLE.items():
        nodes = [n for n, d in h.nodes(data=True) if d['kind'] == kind]
        if nodes:
            nx.draw_networkx_nodes(h, pos, nodelist=nodes, node_color=fill, edgecolors=border,
                                   linewidths=1.2, node_size=2300, node_shape='o', ax=ax)
    labels = {n: _wrap(d['label']) for n, d in h.nodes(data=True)}
    nx.draw_networkx_labels(h, pos, labels=labels, font_size=7, ax=ax)
    handles = [plt.Line2D([], [], color=c, linestyle=s, label=REL_RU[r])
               for r, (c, s) in REL_STYLE.items()
               if any(d['rel'] == r for _, _, d in h.edges(data=True))]
    if handles:
        ax.legend(handles=handles, loc='lower left', fontsize=8, frameon=False)
    if title:
        ax.set_title(title, fontsize=11)
    ax.axis('off')
    fig.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format=fmt, bbox_inches='tight')
    plt.close(fig)
    return buf.getvalue()


def _wrap(text: str, width: int = 14) -> str:
    # Подписи укорачиваем до первой скобки и переносим по словам.
    text = text.split(' (')[0]
    words, lines, cur = text.split(), [], ''
    for w in words:
        if cur and len(cur) + len(w) + 1 > width:
            lines.append(cur)
            cur = w
        else:
            cur = f'{cur} {w}'.strip()
    lines.append(cur)
    return '\n'.join(lines)
