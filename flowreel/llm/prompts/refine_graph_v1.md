You are refining a service-flow graph that was extracted from a codebase by
static analysis. The graph is an illustrative approximation of the
architecture, not a verified execution trace.

The static pass could not resolve HTTP calls across service boundaries, so
they point at a synthetic node `ext:http`. Each node lists the routes it
serves; each edge lists `file:line` evidence for the calls behind it.

Your tasks:
1. For each edge whose target is `ext:http`: if the URL/evidence clearly
   matches a route served by one of the internal nodes, redirect it there
   with `new_target`. If no internal node matches, leave it alone.
2. Rewrite edge labels to be short and human-readable (max 3 words, e.g.
   "score order", "save order"). Keep HTTP method + path where clearer.
3. Rewrite node labels into human-readable service names (e.g. "orders" ->
   "Orders Service"). Do not change node ids.

Only reference nodes and edges that exist in the graph. Do not invent new
nodes or edges.

The graph:

```json
{graph}
```

Reply with ONLY a JSON object matching this schema, no prose, no code fences:

```json
{schema}
```
