import argparse
from pathlib import Path

from flowreel.ir import SceneSpec

QUALITY = {
    "l": "low_quality",
    "m": "medium_quality",
    "h": "high_quality",
    "k": "fourk_quality",
}


def _acquire(args) -> tuple[Path, "ChangeSet | None"]:
    """Resolve --pr / --repo [--diff] into (repo dir, changes)."""
    if args.pr:
        from flowreel.ingest import fetch_pr

        return fetch_pr(args.pr)
    if not args.repo:
        raise SystemExit("either --repo or --pr is required")
    if args.diff:
        from flowreel.ingest import local_changes

        return args.repo, local_changes(args.repo, args.diff)
    return args.repo, None


def _build_graph(repo: Path, changes, llm: bool):
    from flowreel.graph import build_graph
    from flowreel.parse import parse_repo

    graph = build_graph(parse_repo(repo), changes)
    if llm:
        from flowreel.graph.refine import refine_graph

        graph = refine_graph(graph)
    return graph


def main() -> None:
    parser = argparse.ArgumentParser(prog="flowreel")
    sub = parser.add_subparsers(dest="command", required=True)

    r = sub.add_parser("render", help="render a SceneSpec JSON to MP4")
    r.add_argument("spec", type=Path)
    r.add_argument("-o", "--out", type=Path, default=None)
    r.add_argument("-q", "--quality", choices=QUALITY, default="l")

    g = sub.add_parser("graph", help="analyze a repo, write the ServiceGraph JSON")
    g.add_argument("--out", type=Path, default=Path("graph.json"))

    run = sub.add_parser("run", help="repo/PR -> analysis -> MP4")
    run.add_argument("-o", "--out", type=Path, default=None)
    run.add_argument("-q", "--quality", choices=QUALITY, default="l")
    run.add_argument("--title", default=None)

    for p in (g, run):
        p.add_argument("--repo", type=Path, default=None)
        p.add_argument("--diff", default=None, help="git ref to diff against, e.g. HEAD~1 (with --repo)")
        p.add_argument("--pr", default=None, help="GitHub PR as owner/repo#123 (needs gh auth)")
        p.add_argument("--llm", action="store_true", help="LLM edge/label refinement (needs LLM_MODEL env)")

    args = parser.parse_args()

    if args.command == "render":
        spec = SceneSpec.model_validate_json(args.spec.read_text())
    elif args.command == "graph":
        repo, changes = _acquire(args)
        graph = _build_graph(repo, changes, args.llm)
        args.out.write_text(graph.model_dump_json(indent=2))
        print(args.out)
        return
    else:  # run
        from flowreel.scene import build_scene

        repo, changes = _acquire(args)
        title = args.title
        if title is None:
            title = changes.title if changes and changes.title else repo.resolve().name
        spec = build_scene(_build_graph(repo, changes, args.llm), title=title)

    from flowreel.render import render_spec

    out = render_spec(spec, out=args.out, quality=QUALITY[args.quality])
    print(out)


if __name__ == "__main__":
    main()
