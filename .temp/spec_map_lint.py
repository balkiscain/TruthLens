#!/usr/bin/env python3
"""
Spec Map linter: checks `board` sections and the notes / plans / views they link.

Usage (from the project root):
    python .temp/spec_map_lint.py [folder ...] [--root DIR] [--json]

Default folder: meta/docs. Exit code 1 when there are errors.
"""
import argparse
import json
import re
import sys
from pathlib import Path

try:
    import yaml
except ImportError:  # pragma: no cover
    sys.exit("spec_map_lint: PyYAML is required (pip install pyyaml)")

KINDS = {"box", "sticky", "image", "frame"}
VIEWPORT_RE = re.compile(r"^\s*(\d{2,5})\s*[x×*,]\s*(\d{2,5})\s*$", re.I)
COLORS = {"gray", "blue", "green", "yellow", "orange", "red", "purple", "teal"}
KEY_RE = re.compile(r"^[a-z0-9][a-z0-9_-]*$")
MAX_NODES = 9
IMAGE_EXT = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg")

DEFAULT_W = {"box": 220, "sticky": 180, "image": 280, "frame": 360}
CHARS_PER_LINE = 28

REQ_RE = re.compile(r"^\s*[-*]?\s*(~~)?\s*(R\d+)\b")
TC_RE = re.compile(r"^\s*[-*]?\s*(~~)?\s*(TC\d+)\s*\(([^)]*)\)")
CHECK_RE = re.compile(r"^\s*[-*]\s*\[([ xX])\]")


def frontmatter(text):
    m = re.match(r"^---\r?\n(.*?)\r?\n---", text, re.S)
    out = {}
    if m:
        for line in m.group(1).splitlines():
            mm = re.match(r"^([A-Z_]+):\s*(.*)$", line)
            if mm:
                out[mm.group(1)] = mm.group(2).strip()
    return out


def read_field(text, name):
    """Field value (block fields dedented) or None when absent."""
    lines = text.splitlines()
    head = re.compile("^" + re.escape(name) + r":(.*)$")
    for i, line in enumerate(lines):
        m = head.match(line)
        if not m:
            continue
        inline = m.group(1).strip()
        if not re.match(r"^[|>][+-]?$", inline):
            return inline
        last = i
        j = i + 1
        while j < len(lines) and (lines[j].strip() == "" or lines[j][:1] in (" ", "\t")):
            if lines[j].strip():
                last = j
            j += 1
        block = lines[i + 1:last + 1]
        ind = [len(l) - len(l.lstrip()) for l in block if l.strip()]
        cut = min(ind) if ind else 0
        return "\n".join(l[cut:] for l in block)
    return None


def as_list(v):
    if v is None or v == "":
        return []
    return [str(x) for x in (v if isinstance(v, list) else [v]) if str(x).strip()]


def split_paths(v):
    if not v or "<" in v:
        return []
    return [p.strip() for p in v.split(",") if p.strip()]


class Linter:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.issues = []
        self.plans = {}
        self.notes_checked = set()

    def rel(self, path):
        try:
            return Path(path).resolve().relative_to(self.root).as_posix()
        except ValueError:
            return str(path)

    def add(self, level, where, msg):
        self.issues.append({"level": level, "file": where, "msg": msg})

    def id_path(self, sid):
        return self.root / "meta" / (sid.replace(".", "/") + ".md")

    def section(self, sid):
        p = self.id_path(sid)
        return p.read_text(encoding="utf-8") if p.is_file() else None

    def project_file(self, path):
        clean = re.split(r"[?#]", path, 1)[0].lstrip("/")
        return (self.root / clean).is_file()

    def lint_board(self, path, text):
        where = self.rel(path)
        front = frontmatter(text)
        expected = where[len("meta/"):-len(".md")].replace("/", ".") if where.startswith("meta/") else None
        if expected and front.get("SECTION_ID") != expected:
            self.add("warning", where, f"SECTION_ID '{front.get('SECTION_ID')}' does not match path (expected '{expected}')")

        fields = {}
        for name, empty in (("NODES", {}), ("EDGES", []), ("LAYOUT", {})):
            raw = read_field(text, name)
            if raw is None or not raw.strip():
                fields[name] = empty
                continue
            try:
                v = yaml.safe_load(raw)
                fields[name] = empty if v is None else v
            except yaml.YAMLError as e:
                self.add("error", where, f"{name}: YAML error: {str(e).splitlines()[0]}")
                fields[name] = empty

        nodes = fields["NODES"]
        if not isinstance(nodes, dict):
            self.add("error", where, "NODES: expected a map of node keys")
            nodes = {}
        if len(nodes) > MAX_NODES:
            self.add("warning", where, f"{len(nodes)} nodes (> {MAX_NODES}): split into a child board via `opens`")

        leaves = [str(key) for key, raw in nodes.items()
                  if self.lint_node(where, str(key), raw if isinstance(raw, dict) else {"title": raw})]
        if leaves:
            self.add("warning", where, f"{len(leaves)} leaf node(s) without note: {', '.join(leaves)}")

        edges = fields["EDGES"]
        if not isinstance(edges, list):
            self.add("error", where, "EDGES: expected a list")
            edges = []
        for e in edges:
            if not isinstance(e, dict) or "from" not in e or "to" not in e:
                self.add("error", where, f"edge {e!r}: needs `from` and `to`")
                continue
            for end in ("from", "to"):
                if str(e[end]) not in nodes:
                    self.add("error", where, f"edge {e['from']} -> {e['to']}: unknown node '{e[end]}'")

        layout = fields["LAYOUT"]
        if isinstance(layout, dict):
            for k in layout:
                if str(k) not in nodes:
                    self.add("warning", where, f"LAYOUT: position for unknown node '{k}'")
            self.lint_layout(where, nodes, layout)

    @staticmethod
    def estimate_box(n, pos):
        n = n if isinstance(n, dict) else {"title": n}
        kind = n.get("kind", "box") or "box"
        w = pos.get("w") or DEFAULT_W.get(kind, 220)
        if pos.get("h"):
            return w, pos["h"]
        if kind == "image":
            return w, w * 0.75 + 40
        if kind == "frame":
            m = VIEWPORT_RE.match(str(n.get("viewport") or "360x640"))
            vw, vh = (int(m.group(1)), int(m.group(2))) if m else (360, 640)
            return w, vh * w / vw + 40
        text = str(n.get("text") or "")
        lines = 1 + sum(max(1, -(-len(s) // CHARS_PER_LINE)) for s in text.split("\n")) if text else 1
        return w, 56 + 20 * lines

    def lint_layout(self, where, nodes, layout):
        boxes = []
        missing = []
        for key, raw in nodes.items():
            pos = layout.get(key)
            num = (int, float)
            if not isinstance(pos, dict) or not isinstance(pos.get("x"), num) or not isinstance(pos.get("y"), num):
                missing.append(str(key))
                continue
            w, h = self.estimate_box(raw, pos)
            boxes.append((str(key), pos["x"], pos["y"], w, h))
        if missing:
            self.add("warning", where, f"LAYOUT: no position for {', '.join(missing)} (write non-overlapping x/y)")
        for i, (ka, xa, ya, wa, ha) in enumerate(boxes):
            for kb, xb, yb, wb, hb in boxes[i + 1:]:
                if xa < xb + wb and xa + wa > xb and ya < yb + hb and ya + ha > yb:
                    self.add("warning", where, f"LAYOUT: cards '{ka}' and '{kb}' overlap (estimated size)")

    def lint_asset_path(self, where, at, field, path):
        clean = re.split(r"[?#]", str(path), 1)[0].lstrip("/").replace("\\", "/")
        if clean.startswith("meta/"):
            self.add("error", where, f"{at}: {field} '{path}' is inside meta/ (meta holds sections only)")

    def lint_node(self, where, key, n):
        at = f"node '{key}'"
        if not KEY_RE.match(key):
            self.add("warning", where, f"{at}: key should be a lowercase slug")
        kind = n.get("kind", "box") or "box"
        if kind not in KINDS:
            self.add("error", where, f"{at}: unknown kind '{kind}' (use {', '.join(sorted(KINDS))})")
        color = n.get("color")
        if color and str(color) not in COLORS:
            self.add("error", where, f"{at}: color '{color}' is not a palette name")

        opens = n.get("opens")
        if opens:
            target = self.section(str(opens))
            if target is None:
                self.add("error", where, f"{at}: opens '{opens}' - section not found")
            elif frontmatter(target).get("TYPE") != "board":
                self.add("error", where, f"{at}: opens '{opens}' - not a board")

        notes = as_list(n.get("notes"))
        for sid in notes:
            text = self.section(sid)
            if text is None:
                self.add("error", where, f"{at}: note '{sid}' not found")
            else:
                self.lint_note(sid, text)

        for sid in as_list(n.get("plans")):
            text = self.section(sid)
            if text is None:
                self.add("error", where, f"{at}: plan '{sid}' not found")
            else:
                self.plans[sid] = self.plan_progress(text)

        for view in as_list(n.get("views")):
            if not self.project_file(view):
                self.add("error", where, f"{at}: view '{view}' not found")
            elif not re.split(r"[?#]", view, 1)[0].endswith((".html", ".htm")):
                self.add("warning", where, f"{at}: view '{view}' is not an .html page")

        image = n.get("image")
        if image:
            self.lint_asset_path(where, at, "image", image)
        if n.get("frame"):
            self.lint_asset_path(where, at, "frame", n["frame"])
        if image and not self.project_file(str(image)):
            self.add("error", where, f"{at}: image '{image}' not found")
        elif image and not str(image).lower().endswith(IMAGE_EXT):
            self.add("error", where, f"{at}: image '{image}' is not an image file")
        if kind == "image" and not image:
            self.add("error", where, f"{at}: kind image without `image`")

        self.lint_frame(where, at, kind, n)

        return kind == "box" and not opens and not notes

    def lint_frame(self, where, at, kind, n):
        frame, viewport = n.get("frame"), n.get("viewport")
        if kind == "frame" and not frame:
            self.add("error", where, f"{at}: kind frame without `frame`")
        elif frame and kind != "frame":
            self.add("warning", where, f"{at}: `frame` is ignored unless kind is frame")
        if frame:
            page = str(frame)
            if not self.project_file(page):
                self.add("error", where, f"{at}: frame '{page}' not found")
            elif not re.split(r"[?#]", page, 1)[0].lower().endswith((".html", ".htm")):
                self.add("error", where, f"{at}: frame '{page}' is not an .html page")
        if viewport:
            m = VIEWPORT_RE.match(str(viewport))
            if not m:
                self.add("error", where, f"{at}: viewport '{viewport}' must look like 360x640")
            elif not (120 <= int(m.group(1)) <= 4000 and 120 <= int(m.group(2)) <= 4000):
                self.add("warning", where, f"{at}: viewport '{viewport}' is outside 120..4000 px")
        if viewport and kind != "frame":
            self.add("warning", where, f"{at}: `viewport` is ignored unless kind is frame")

    def lint_note(self, sid, text):
        if sid in self.notes_checked:
            return
        self.notes_checked.add(sid)
        where = self.rel(self.id_path(sid))
        reqs, dropped, covered = {}, set(), set()
        for line in text.splitlines():
            r = REQ_RE.match(line)
            if r:
                rid = r.group(2)
                if rid in reqs or rid in dropped:
                    self.add("error", where, f"{rid} defined twice (never renumber, only append)")
                if r.group(1):
                    dropped.add(rid)
                else:
                    reqs[rid] = True
            t = TC_RE.match(line)
            if t and not t.group(1):
                for ref in re.findall(r"R\d+", t.group(3)):
                    if ref in dropped:
                        self.add("warning", where, f"{t.group(2)} tests dropped {ref}: strike it too")
                    elif ref not in reqs:
                        self.add("error", where, f"{t.group(2)} references missing {ref}")
                    covered.add(ref)
        for rid in reqs:
            if rid not in covered:
                self.add("warning", where, f"{rid} has no test case")
        for name in ("IMPL", "TESTS"):
            for p in split_paths(read_field(text, name)):
                if not (self.root / p).exists():
                    self.add("error", where, f"{name}: '{p}' not found")

    @staticmethod
    def plan_progress(text):
        marks = [m.group(1) for m in map(CHECK_RE.match, text.splitlines()) if m]
        return {"done": sum(1 for m in marks if m in "xX"), "total": len(marks)}

    def run(self, folders):
        boards = 0
        for folder in folders:
            base = (self.root / folder) if not Path(folder).is_absolute() else Path(folder)
            files = [base] if base.is_file() else sorted(base.rglob("*.md"))
            for path in files:
                text = path.read_text(encoding="utf-8")
                if frontmatter(text).get("TYPE") == "board":
                    boards += 1
                    self.lint_board(path, text)
        return boards


def main():
    ap = argparse.ArgumentParser(description="Lint Spec Map boards and linked notes/plans/views.")
    ap.add_argument("folders", nargs="*", default=["meta/docs"])
    ap.add_argument("--root", default=".", help="project root (default: current dir)")
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    args = ap.parse_args()

    lint = Linter(args.root)
    boards = lint.run(args.folders)
    errors = [i for i in lint.issues if i["level"] == "error"]
    warnings = [i for i in lint.issues if i["level"] == "warning"]

    if args.json:
        print(json.dumps({"boards": boards, "notes": len(lint.notes_checked), "plans": lint.plans,
                          "errors": len(errors), "warnings": len(warnings), "issues": lint.issues}, indent=1))
    else:
        for i in lint.issues:
            print(f"{i['level'].upper():8} {i['file']}: {i['msg']}")
        for sid, p in lint.plans.items():
            print(f"PLAN     {sid}: {p['done']}/{p['total']}")
        print(f"Spec Map: {boards} boards, {len(lint.notes_checked)} notes, "
              f"{len(errors)} errors, {len(warnings)} warnings")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
