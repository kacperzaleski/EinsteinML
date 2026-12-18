# Research: reusable methods and libraries for EinsteinML learning

Scope: diagnosis over a prerequisite graph, spaced repetition, concept extraction, and tutor projects.
Constraint: no torch, LangChain or DB server. PyPI facts (versions, licenses) were checked on 2026-12-18.
A second pass on 2026-12-18 fetched the GitHub/arXiv/Wikipedia/d2l pages below. Anything I could not open is marked *(not checked)*. Stars are as shown on GitHub that day.

## 1. Diagnosing knowledge state with few questions

| Method / lib | What it gives us | Package / size / license | Maturity | How we plug it in |
|---|---|---|---|---|
| **Knowledge Space Theory / ALEKS** ([Doignon & Falmagne](https://en.wikipedia.org/wiki/Knowledge_space), [ALEKS](https://www.aleks.com/about_aleks/knowledge_space_theory)) | A knowledge state is a set of mastered items closed under prerequisites. The **outer fringe** is the items the student is ready to learn. The **inner fringe** is the items they just mastered. An adaptive assessment asks the item that splits the remaining states about 50/50. | No usable Python lib. A GitHub search for "knowledge space theory python" found 4 repos; the only relevant one, [ishwar6/KST-Learning-Path](https://github.com/ishwar6/KST-Learning-Path), has 4 stars and no maintained package. PyPI has no `kst` page that I could read. R packages (`kst`, `pks`) *(not checked)*. The core is about 50 lines on `networkx` (BSD-3-Clause). Fringe definitions are confirmed on [Wikipedia: Knowledge space](https://en.wikipedia.org/wiki/Knowledge_space). | Proven (ALEKS), but the theory is classical and has no maintained Python tooling. Write it ourselves. | Treat our concept DAG as the surface relation. Compute the fringes from mastery > 0.7. Ask about concepts in the outer fringe (ready to learn) and the inner fringe (to verify). |
| **Bayesian Knowledge Tracing** ([pyBKT](https://github.com/CAHLR/pyBKT), [paper](https://arxiv.org/abs/1906.11256)) | Per-skill P(known), with learn/slip/guess/forget parameters. It updates after each answer. | `pyBKT` 1.5.0, MIT, py>=3.10, 298 stars (CAHLR, Berkeley). Its README describes a scikit-learn-style fit on pandas DataFrames, so expect numpy/pandas/sklearn-class deps *(install size not checked)*. | Academic, released Nov 2026 (maintained). The [paper link](https://arxiv.org/abs/1906.11256) *(not checked)*. | **Don't depend on it.** The BKT update is 5 lines of pure Python, with fixed priors (p_init 0.3, learn 0.2, slip 0.1, guess 0.2). Use pyBKT only if we later fit parameters offline. |
| **IRT / CAT** ([catsim](https://github.com/douglasrizzo/catsim), [py-irt](https://github.com/nd-ball/py-irt), [girth](https://github.com/eribean/girth)) | Item difficulty/discrimination and max-information item selection. | `catsim` 0.21 (BSD-3-Clause, numpy/scipy/sklearn). `py-irt` 0.8.3 (MIT, **needs torch + pyro: heavy**). `girth` 0.8 (MIT, numpy/scipy, last release 2021). | Mature but built for large item banks calibrated on many students. | **Skip it for the hackathon.** We have no response data to calibrate on. Borrow one idea: pick the next question with maximum uncertainty (p near 0.5). |
| **Deep Knowledge Tracing** ([Piech 2015](https://arxiv.org/abs/1506.05431)) | An LSTM predicts the next response from a student's history. | Needs torch. | Research. | **Too heavy, and it needs a lot of log data.** Note it and move on. |
| **Binary search over prerequisite chains** (our own) | Probing a mid-chain concept tells us a lot. If the student knows it, assume everything below it is known. If not, go down. | Pure Python. | n/a | This is the core of "row back" (see the pseudocode below). It takes O(log depth) questions per chain. |
| **LLM-as-examiner / Socratic tutor** ([Tutor CoPilot](https://arxiv.org/abs/2410.03017) (arXiv, CC BY; about human-AI support for tutors, checked); [SocraticLM](https://github.com/Ljyustc/SocraticLM) (NeurIPS'24 Spotlight, 188 stars, code Apache-2.0); Khanmigo *(not checked)*. My earlier SocraticLM arXiv link (2501.05581) was wrong: it is an astronomy paper) | Open-ended probe questions graded by an LLM into `{correct, partial, wrong, misconception}`. SocraticLM ships the **SocraTeach** dataset (35K Socratic multi-round dialogues with six simulated student types) and a fine-tuned Qwen2.5-Math-7B, which is too heavy for us. We can borrow the dialogue style from the dataset. | We already have the Claude helper. | Pattern, not a library. | Use `structured()` with a Pydantic `Judgement(concept_id, score 0..1, misconception, confidence)`. Feed `score` into a BKT-style update. Tell the prompt to ask short, diagnostic questions and never reveal the answer. |
| **Mastery learning** ([Bloom 1968/1984](https://en.wikipedia.org/wiki/Mastery_learning); [Khan Academy](https://support.khanacademy.org/hc/en-us/articles/5548760867853--How-do-Khan-Academy-s-Mastery-levels-work)) | A student advances only after reaching a threshold (about 80–90%) on the prerequisites. | Policy. | Well evidenced (the "2 sigma" effect). | Gate: a concept counts as mastered at p >= 0.85 over 2+ correct answers. Don't tutor forward until that holds. |

## 2. Spaced repetition

| Lib | What it gives us | Package / license / size | Maturity | Plug-in |
|---|---|---|---|---|
| **FSRS** ([py-fsrs](https://github.com/open-spaced-repetition/py-fsrs), [ts-fsrs](https://github.com/open-spaced-repetition/ts-fsrs), [algorithm wiki](https://github.com/open-spaced-repetition/fsrs4anki/wiki/The-Algorithm)) | The state-of-the-art scheduler. It models stability, difficulty and retrievability, and uses 4 grades (Again/Hard/Good/Easy). | `fsrs` 6.3.4 on PyPI, MIT, py>=3.10, 549 stars. The README says the scheduler uses 21 default model weights (`parameters`). Checked with `uv pip compile`: the core install is only `fsrs` + `typing-extensions` (the heavier entries in the metadata are optional extras such as the optimizer). `ts-fsrs` (MIT, 921 stars). | Active (last PyPI release Nov 2026). Used by Anki *(not re-checked)*. | Store a `Card` JSON per concept in `data/`. Call `Scheduler().review_card(card, rating)` after each quiz. Quiz concepts where `get_card_retrievability()` < 0.9. Map the LLM judgement to a rating (wrong=Again, partial=Hard, right=Good, fast and right=Easy). |
| **SM-2** ([SuperMemo](https://super-memory.com/english/ol/sm2.htm)) | A simple ease-factor scheduler. | About 20 lines to write ourselves. | Old but fine. | Fallback only. FSRS is better and is also one package. |
| **genanki** ([github](https://github.com/kerrickstaley/genanki)) | Exports `.apkg` Anki decks. | `genanki` 0.13.1, MIT, 2.8k stars. Last PyPI release Nov 2020. | Stable but quiet. | Optional "Export to Anki" button. Nice to have for a demo, not core. |

## 3. Concept extraction from lecture PDFs

| Tool | What it gives us | Package / license | Notes / plug-in |
|---|---|---|---|
| **PyMuPDF / pymupdf4llm** ([docs](https://pymupdf.readthedocs.io/), [pymupdf4llm](https://github.com/pymupdf/pymupdf4llm)) | Fast per-page text and Markdown from slides. It handles headings and images. | `pymupdf` 2.3 is **AGPL-3.0 or commercial**. | Fast and small, but the AGPL is a risk if we ever ship this as a service. Fine for a hackathon. |
| **pypdf** ([github](https://github.com/py-pdf/pypdf)) | Pure-Python text extraction. | `pypdf` 7.4.1, BSD-3-Clause, no heavy deps. | **Safest licence.** Text quality on slides is worse. |
| **docling** ([IBM](https://github.com/docling-project/docling)) | Layout, tables and formula-aware conversion. | Code MIT, 72.1k stars; model licenses are per-model (README). It runs layout models (heavy deps, install size not measured). | Too heavy. Skip it. |
| **marker** ([github](https://github.com/datalab-to/marker)) | High-quality PDF to Markdown, with OCR and LaTeX equations. | `marker-pdf` 2.2.1, code Apache-2.0, 41.3k stars. The repo also has a separate `MODEL_LICENSE` file for the weights *(terms not read)*. A "fast" mode runs on CPU with small ONNX weights, but the default path needs torch. | Too heavy. Skip it. |
| **unstructured** ([github](https://github.com/Unstructured-IO/unstructured)) | A generic document partitioner. | Apache-2.0. Large deps. | Skip it. |
| **KeyBERT / YAKE** ([KeyBERT](https://github.com/MaartenGr/KeyBERT), [YAKE](https://github.com/LIAAD/yake)) | Keyword candidates. | KeyBERT needs sentence-transformers (torch). `yake` 0.7.3 is LGPLv3 and light. | An LLM does this better. Use YAKE only as an offline sanity check. |
| **LLM structured extraction** (Claude via `structured()`) | Per slide chunk: `{concepts:[{id,name,definition,prereqs:[id], evidence_page}]}`. | Already available. | **Main path.** Chunk about 5 slides at a time. Pass in the existing concept ids so the model links to them instead of making duplicates. Verify the edges afterwards (see below). |

**Linking and prerequisite research:**
- Prerequisite-relation datasets: [LectureBank / LectureBankCD](https://github.com/Yale-LILY/LectureBank) (NLP lecture slides with concept prerequisite pairs). [Pan et al. 2017](https://aclanthology.org/P17-1171/), (the `suderoy/PrereqCourse` link I listed earlier returns 404; removed). LectureBank has 136 stars, no license shown on the repo page, and a 320-topic **NLP-only** taxonomy (`taxonomy.csv`). Pan et al. *(not checked)*. Larger, other-domain options: [MOOCCubeX](https://github.com/THU-KEG/MOOCCubeX) (214 stars, GPL-3.0; MOOC concept graph, 114,563 concepts per the dataset page) and the ML-course data in [ConLearn](https://github.com/sunhaonlp/ConLearn) (2 stars) and [GKROM](https://github.com/wisejw/GKROM) (14 stars, AAAI 2025). These are research dumps, not ML/DL-specific. They are useful as a **sanity check or few-shot examples**, not as a direct seed for our fine-grained tree.
- Wikidata/Wikipedia linking: [`wikipedia-api`](https://pypi.org/project/Wikipedia-API/) or the MediaWiki API. Linking gives a canonical `wikipedia_url` per concept and helps dedupe synonyms ("self-attention" = "scaled dot-product attention"). Optional.
- Seed ontologies for ML/DL: [Dive into Deep Learning TOC](https://d2l.ai/) (30.2k stars; text is CC BY-SA 4.0 per the repo `LICENSE`, sample code has its own `LICENSE-SAMPLECODE`). The current TOC has a good chapter skeleton: 10 Attention → 10.1 Queries, Keys, and Values; 10.2 Attention Scoring and Masking; 10.3 Self-Attention and Multiple Heads; 10.4 Positional Information; 10.5 The Cost of Attention; 10.6 Windowed and Linear Attention; 11 Transformers → 11.1 The Transformer Block; 11.2 Decoder-Only Language Models (GPT). Softmax is in 3.1. The old Bahdanau section is no longer in this edition's chapter 10. [MIT OCW 6.S191 / 6.036](https://ocw.mit.edu/) (CC BY-NC-SA). [Stanford CS231n/CS224n](https://cs224n.stanford.edu/) syllabi. [ACM CCS](https://dl.acm.org/ccs) is too coarse (down to "Machine learning" and "Neural networks" only). The Wikipedia ML category tree *(not checked; the page came back empty)*.
- **Suggested fine-grained seed.** Write about 80–150 hand-written nodes into `fixtures/`, and let the LLM extend them per course. Example chain: `vectors/dot product → softmax → matrix multiplication → linear layer → embeddings → dot-product similarity → scaled dot-product attention (QKᵀ/√d) → Q/K/V projections → causal/padding masking → multi-head attention → positional encoding → transformer block`.
- **Edge verification (cheap):** for each candidate edge A→B, ask the LLM "Can you understand B without A?" yes/no, and keep the edge only if it says no. Run it with `networkx` to reject cycles (`is_directed_acyclic_graph`), and apply a transitive reduction (`nx.transitive_reduction`).

## 4. Open-source tutor projects worth borrowing from

| Project | What to borrow | License / notes |
|---|---|---|
| [**OATutor**](https://github.com/CAHLR/OATutor) | Step-by-step hints, a content schema with skills per problem, and BKT-driven problem selection. JS/React, runs from static JSON. | MIT, 292 stars, 1,064 commits. Described as an adaptive tutor using **BKT** for skill mastery, in ReactJS with optional Firebase logging. Close to our stack; the hint/scaffold data model is worth copying. |
| [**awesome-socratic-tutor**](https://github.com/nodo-labs-uk/awesome-socratic-tutor) | A curated list of Socratic tutoring research, prompts, models and apps. CC0, but only 4 stars. | Use it as a pointer list only. A GitHub search for "socratic tutor llm" returns 112 repos, mostly small hobby projects (e.g. BloomTutor, llm-socratic-tutor). I did not evaluate them. |
| [**MOOCCubeX**](https://github.com/THU-KEG/MOOCCubeX) | Concept-centric educational data with a dataset-builder toolkit. | GPL-3.0. Reference only. |
| [**Open edX adaptive**](https://github.com/openedx) | A heavy platform. Nothing to import. Read only for the idea of the course/skill structure. | License *(not checked)*. Skip. |
| [**AutoTutor**](https://sites.memphis.edu/iis/projects/autotutor/) | The classic dialogue pattern: ask → expected answer vs misconceptions → pump → hint → prompt → assertion. | Research system *(page not checked; a GitHub repo `jaroslov/autotutor` surfaced in search but looks unrelated)*. Borrow the **hint ladder** in the system prompt. |
| Socratic LLM tutors ([Khan Khanmigo write-ups](https://blog.khanacademy.org/), [SocraticLM](https://arxiv.org/abs/2501.05581), many GitHub "socratic-tutor" repos) | Prompt patterns: never give the answer first, ask one question at a time, diagnose the misconception, then scaffold. | Prompting only. No dependency. |
| Question generation ([`questgen`](https://github.com/ramsrigouthamg/Questgen.ai) *(not checked; I recall it as T5-based)*; LLM prompting is simpler) | LLM-generated MCQ and short-answer questions per concept, with a rubric. | Use Claude `structured()` with `Question(concept_id, prompt, rubric, difficulty)`. Cache it in JSON. |

## Recommended stack

- **Diagnosis:** a custom KST-flavoured **binary search on the prerequisite DAG** and a **pure-Python BKT-style update** (no pyBKT). The LLM grades the answers and returns a score in 0..1 plus a misconception tag. Use the mastery-learning gate of p >= 0.85.
- **SRS:** **`fsrs` (py-fsrs, MIT)** for the card state in a JSON file, with an optional `genanki` export.
- **Extraction:** `pypdf` (or `pymupdf` for a speed boost, mindful of the AGPL) → chunk by slide → **Claude `structured()`** with the existing concept ids as context → `networkx` for cycle checks and transitive reduction → an LLM yes/no check per edge. Seed from a small hand-written ML/DL tree based on the d2l.ai TOC.
- **Tutor:** a prompt-only Socratic, hint-ladder tutor (AutoTutor-style) and LLM-generated questions per concept. Take the scaffold data model from OATutor.
- **Only new deps:** `fsrs`, `networkx`, `pypdf`. All are small and permissively licensed.

## "Row back" algorithm (pseudocode)

```python
# G: prerequisite DAG (edge a->b means a is a prerequisite of b). m[c]: P(mastered), the prior from stored mastery.
KNOWN, UNKNOWN, ASKED = 0.85, 0.4, 5   # thresholds and per-concept question budget

def row_back(assignment_concepts):
    plan = []                                         # concepts to teach, in order
    for c in assignment_concepts:
        probe(c)                                      # ask 1-3 diagnostic questions, update m[c]
        if m[c] >= KNOWN: continue
        frontier = [c]
        while frontier:
            x = frontier.pop()
            if x in plan: continue
            gaps = [p for p in G.predecessors(x) if m[p] < KNOWN]   # prereqs we cannot assume known
            # probe the most informative one first: uncertain (m near 0.5) and with many ancestors
            for p in sorted(gaps, key=lambda p: (abs(m[p] - 0.5), -len(nx.ancestors(G, p)))):
                if m[p] > UNKNOWN: probe(p)           # fuzzy, so ask to be sure
            weak = [p for p in G.predecessors(x) if m[p] < KNOWN]
            if not weak: plan.append(x)               # x's prereqs are all solid: teach x here
            else: frontier += weak; plan_later.append(x)   # row back further, teach x afterwards
            # If p is confirmed known, propagate up: m[a] = max(m[a], 0.9) for a in ancestors(p)
            # If p is confirmed unknown, propagate down: m[d] = min(m[d], 0.3) for d in descendants(p)
    return topo_sort(plan + plan_later, G)            # teach in prerequisite order, then re-probe and tutor forward
```

Notes: bound the total questions by a budget (about 8–12 per session). Propagation after a probe makes this a binary search along the chain. Use a topological sort so we teach "forward" toward the assignment, and re-probe each concept after teaching it. Feed the final mastery to FSRS: after a concept is taught and passed, create its card.
