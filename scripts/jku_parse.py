"""Parse the scraped JKU Studienhandbuch pages into a curriculum tree and map courses to ontology concepts.

Reads  fixtures/jku/ai_bsc.md, fixtures/jku/ai_msc.md, fixtures/ontology.json
Writes fixtures/jku/curriculum.json  program -> module -> ... -> course (VL/UE parts merged)
       fixtures/courses_jku.json     flat list in the shared Course shape
       docs/jku-data.js              same data as a JS global, so docs/jku-courses.html works from file://

Run from the repo root:  python scripts/jku_parse.py
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROGRAMS = [
    ("ai-bsc", "AI Bachelor (UK 033/536)", "fixtures/jku/ai_bsc.md", "https://studienhandbuch.jku.at/uk033536"),
    ("ai-msc", "AI Master (UK 066/993)", "fixtures/jku/ai_msc.md", "https://studienhandbuch.jku.at/uk066993"),
]

GROUP_RE = re.compile(r"^(\.*)\s*\*\*\[(.+?)\]\((\S+?)\)\*\*\s*$")
COURSE_RE = re.compile(r"^(\.*)\s*\[([A-Z]{2,3})\s+(.+?)\]\((\S+?)\)\s*$")
ECTS_RE = re.compile(r"^\*\*([0-9.,/]+)\*\*\s*$")

# Keyword -> ontology ids. Heuristic: a course gets the union of every rule whose pattern matches its name.
# Courses that match nothing stay empty; that marks concepts the ontology doesn't have yet.
RULES: list[tuple[str, list[str]]] = [
    (r"mathematics for ai i$", ["linear-algebra", "calculus"]),
    (r"mathematics for ai ii$", ["linear-algebra", "multivariable-calculus"]),
    (r"mathematics for ai iii$", ["probability", "multivariable-calculus"]),
    (r"numerical optimization|optimierung|^optimization|special topics optimization|mathematical programming"
     r"|operations research|numerik und optimierung", ["optimization"]),
    (r"numerical optimization", ["gradient-descent"]),
    (r"statistic", ["statistics", "probability"]),
    (r"probabilit|stochastic|markov chains|wahrscheinlichkeit", ["probability"]),
    (r"statistical machine learning", ["mle", "bayesian-inference", "supervised-learning"]),
    (r"supervised techniques", ["supervised-learning", "linear-regression", "logistic-regression", "knn",
                                "decision-trees", "svm", "loss-functions", "eval-metrics", "cross-validation",
                                "bias-variance", "regularization"]),
    (r"unsupervised techniques", ["unsupervised-learning", "pca", "clustering", "em-algorithm"]),
    (r"machine learning: basic techniques", ["supervised-learning", "linear-regression", "gradient-descent",
                                             "loss-functions", "eval-metrics"]),
    (r"pattern classification", ["supervised-learning", "bayesian-inference", "knn", "svm", "eval-metrics"]),
    (r"machine learning: advanced", ["ensembles", "svm", "regularization", "bayesian-inference"]),
    (r"reinforcement learning", ["mdp", "q-learning", "policy-gradient"]),
    (r"deep reinforcement", ["mlp"]),
    (r"deep learning: basic", ["perceptron", "mlp", "backpropagation", "sgd-optimizers", "regularization", "cnn"]),
    (r"architectures and generative", ["cnn", "autoencoders", "vae", "gans", "diffusion"]),
    (r"geometric techniques", ["embeddings", "attention"]),
    (r"lstm & transformers", ["rnn", "attention", "transformers", "embeddings"]),
    (r"computer vision|image processing|medical imaging", ["cnn"]),
    (r"natural language", ["embeddings", "rnn", "transformers"]),
    (r"probabilistic models", ["probability", "bayesian-inference", "em-algorithm"]),
    (r"programming in python", ["python-numpy"]),
    (r"hands-on ai", ["python-numpy", "supervised-learning"]),
    (r"hands-on ai ii", ["mlp"]),
    (r"signal processing", ["linear-algebra"]),
    (r"user-generated data|multimedia search", ["embeddings", "eval-metrics"]),
    (r"data analytics|principles of data science", ["statistics"]),
    (r"scientific machine learning", ["mlp", "optimization"]),
    (r"inverse problems", ["optimization", "regularization"]),
    (r"numerical|numerik", ["linear-algebra"]),
    (r"information theory", ["information-theory"]),
]


def clean(name: str) -> str:
    return re.sub(r"\s+", " ", name.replace(r"(\*)", "").replace("\\", "")).strip()


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def concepts_for(name: str, known: set[str]) -> list[str]:
    n = name.lower()
    out: list[str] = []
    for pat, ids in RULES:
        if re.search(pat, n):
            out += [i for i in ids if i in known and i not in out]
    return out


def ects_value(s: str | None) -> float | str | None:
    if s is None:
        return None
    return float(s.replace(",", ".")) if "/" not in s else s.replace(",", ".")


def parse(md: str) -> list[dict]:
    """Return top-level modules; nesting comes from the leading dots (8 per level)."""
    lines = md.splitlines()
    start = next(i for i, l in enumerate(lines) if l.strip() == "ECTS Credits") + 1
    roots: list[dict] = []
    stack: list[tuple[int, dict]] = []  # (depth, group)
    i = start
    while i < len(lines):
        line = lines[i].strip("\n")
        if line.strip() == "* * *":
            break
        g, c = GROUP_RE.match(line), COURSE_RE.match(line)
        if not (g or c):
            i += 1
            continue
        depth = len((g or c).group(1)) // 8
        ects = None
        j = i + 1
        while j < len(lines) and not lines[j].strip():
            j += 1
        if j < len(lines) and (m := ECTS_RE.match(lines[j].strip())):
            ects, i = m.group(1), j
        while stack and stack[-1][0] >= depth:
            stack.pop()
        if g:
            node = {"kind": "group", "name": clean(g.group(2)), "url": g.group(3),
                    "ects": ects_value(ects), "children": []}
            (stack[-1][1]["children"] if stack else roots).append(node)
            stack.append((depth, node))
        else:
            part = {"type": c.group(2), "ects": ects_value(ects), "url": c.group(4)}
            parent = stack[-1][1]["children"] if stack else roots
            name = clean(c.group(3))
            same = next((x for x in parent if x["kind"] == "course" and x["name"].lower() == name.lower()), None)
            if same:
                same["parts"].append(part)
            else:
                parent.append({"kind": "course", "name": name, "parts": [part]})
        i += 1
    return roots


def finish(nodes: list[dict], prefix: str, known: set[str], flat: list[dict], program: str) -> None:
    """Assign ids, total ECTS and concepts; collect courses into `flat`."""
    for n in nodes:
        n["id"] = f"{prefix}/{slug(n['name'])}"
        if n["kind"] == "group":
            finish(n["children"], n["id"], known, flat, program)
        else:
            n["ects"] = sum(p["ects"] for p in n["parts"] if isinstance(p["ects"], float))
            n["url"] = n["parts"][0]["url"]
            n["concept_ids"] = concepts_for(n["name"], known)
            flat.append({
                "id": n["id"], "title": n["name"], "semester": program,
                "description": " + ".join(f"{p['type']} {p['ects']} ECTS" for p in n["parts"]),
                "concept_ids": n["concept_ids"], "assignments": [], "source_url": n["url"],
            })


def main() -> None:
    ontology = json.loads((ROOT / "fixtures/ontology.json").read_text(encoding="utf-8"))
    known = {c["id"] for c in ontology["concepts"]}
    programs, courses = [], []
    for pid, title, path, url in PROGRAMS:
        modules = parse((ROOT / path).read_text(encoding="utf-8"))
        flat: list[dict] = []
        finish(modules, pid, known, flat, title)
        # A course offered in several modules (e.g. Area of Specialization) is listed once in the flat file.
        seen = {c["id"] for c in courses}
        courses += [c for c in flat if c["id"] not in seen]
        programs.append({"id": pid, "name": title, "url": url, "children": modules,
                         "course_count": len(flat),
                         "mapped_count": sum(1 for c in flat if c["concept_ids"])})
        print(f"{title}: {len(modules)} modules, {len(flat)} courses, "
              f"{programs[-1]['mapped_count']} mapped to concepts")

    (ROOT / "fixtures/jku/curriculum.json").write_text(
        json.dumps({"programs": programs}, indent=1, ensure_ascii=False), encoding="utf-8")
    (ROOT / "fixtures/courses_jku.json").write_text(
        json.dumps(courses, indent=1, ensure_ascii=False), encoding="utf-8")
    data = {"programs": programs,
            "concepts": {c["id"]: {"name": c["name"], "domain": c["domain"]} for c in ontology["concepts"]}}
    (ROOT / "docs/jku-data.js").write_text(
        "// Generated by scripts/jku_parse.py. Do not edit by hand.\nwindow.JKU = "
        + json.dumps(data, ensure_ascii=False) + ";\n", encoding="utf-8")


if __name__ == "__main__":
    main()
