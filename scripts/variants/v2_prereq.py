"""Generate the v2 prerequisite-map variant data from the local Moodle scrape.

Run from backend with:
    uv run python ../scripts/variants/v2_prereq.py
"""

from __future__ import annotations

import json
import re
from collections import defaultdict, deque
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
COURSES_PATH = ROOT / "data" / "moodle" / "courses.json"
DETAILS_PATH = ROOT / "data" / "moodle" / "details.json"
OUT = ROOT / "data" / "variants" / "v2_prereq.js"
OUT_JSON = ROOT / "data" / "variants" / "v2_prereq.json"


def slug(value: str) -> str:
    value = value.lower().replace("&", " and ")
    value = re.sub(r"[^a-z0-9]+", "-", value).strip("-")
    return value or "item"


def clean(value: str | None, limit: int = 360) -> str:
    value = re.sub(r"\s+", " ", value or "").strip()
    return value[: limit - 1] + "…" if len(value) > limit else value


def parse_fullname(fullname: str) -> tuple[str, str, str]:
    parts = [p.strip() for p in fullname.split(",")]
    code = parts[0] if parts else ""
    title = parts[1] if len(parts) > 1 else fullname
    match = re.match(r"^(VL\s*/\s*UE|VL|UE|KV|PR|SE)\s+(.+)$", title)
    if match:
        return code, match.group(1).replace(" ", ""), match.group(2)
    return code, "COURSE", title


def expand(lines: str) -> list[str]:
    return [clean(line) for line in lines.strip().splitlines() if clean(line)]


FOUNDATION = expand(
    """
    Vectors and matrices
    Matrix dimensions
    Dot product similarity
    Matrix multiplication
    Eigenvectors
    Singular value decomposition
    Probability distributions
    Conditional probability
    Bayes rule
    Random variables
    Expected value
    Variance
    Covariance
    Maximum likelihood estimation
    Log likelihood
    Negative log likelihood
    Cross entropy loss
    Softmax probabilities
    One-hot labels
    Empirical risk
    Train validation split
    Bias variance tradeoff
    Overfitting
    Regularization
    L2 weight decay
    Gradient vector
    Chain rule
    Backpropagation
    Gradient descent update
    Stochastic gradient descent
    Minibatches
    Learning rate
    Momentum update
    Adam optimizer
    """
)

PROB = FOUNDATION[:18] + expand(
    """
    Graphical model factorization
    Bayesian network
    Directed acyclic graph
    Conditional independence
    D-separation
    Markov blanket
    Variable elimination
    Belief propagation
    Factor graph
    Hidden Markov model
    Forward algorithm
    Backward algorithm
    Viterbi algorithm
    Baum Welch algorithm
    Expectation maximization
    Gaussian mixture model
    Latent variables
    Priors and posteriors
    Maximum a posteriori estimate
    Conjugate prior
    Sampling from distributions
    Monte Carlo estimate
    Markov chain Monte Carlo
    Gibbs sampling
    Variational inference
    Evidence lower bound
    Kalman filter state
    Particle filter
    Probabilistic classification
    Naive Bayes assumption
    Logistic likelihood
    Softmax classifier
    Entropy
    KL divergence
    Mutual information
    """
)

CV = FOUNDATION[:12] + expand(
    """
    Digital image grid
    Color channels
    Camera projection
    Image convolution
    Cross correlation
    Gaussian smoothing
    Image gradient
    Edge detection
    Corner detection
    Feature descriptor
    Scale invariant features
    RANSAC fitting
    Homography
    Epipolar geometry
    Fundamental matrix
    Stereo correspondence
    Depth from disparity
    Optical flow field
    Lucas Kanade flow
    Horn Schunck flow
    Semantic segmentation
    Instance segmentation
    Object detection
    Bounding box regression
    Intersection over union
    Non maximum suppression
    Anchor boxes
    Region proposal
    CNN feature map
    Pooling layer
    Upsampling
    3D reconstruction
    Point cloud
    Structure from motion
    Pose estimation
    """
)

VIS = FOUNDATION[:15] + expand(
    """
    Visualization pipeline
    Visual encoding channel
    Marks and channels
    Perceptual ranking
    Color map design
    Interaction technique
    Overview and detail
    Coordinated multiple views
    Dimensionality reduction
    Principal component analysis
    t-SNE projection
    UMAP projection
    Explaining black box models
    Feature attribution
    Saliency map
    Integrated gradients
    SHAP values
    LIME explanation
    Counterfactual explanation
    Activation maximization
    Neuron feature visualization
    Confusion matrix visualization
    Embedding projector
    Uncertainty visualization
    Human in the loop evaluation
    Visual analytics workflow
    Generative AI for visualization
    Visualization for model debugging
    """
)

ADV_ML = FOUNDATION + expand(
    """
    Kernel trick
    Support vector machine
    Margin maximization
    Dual optimization
    Decision tree split
    Random forest ensemble
    Gradient boosting
    XGBoost regularization
    K nearest neighbors
    Principal component analysis
    Linear discriminant analysis
    Clustering objective
    K means assignment
    Density based clustering
    Gaussian process prior
    Gaussian process kernel
    Bayesian optimization
    Domain adaptation
    Covariate shift
    Importance weighting
    Semi supervised learning
    Self training
    Active learning
    Metric learning
    Contrastive loss
    Representation learning
    Causal graph
    Average treatment effect
    Fairness metric
    Calibration curve
    """
)

DL = FOUNDATION + expand(
    """
    Perceptron neuron
    Multilayer perceptron
    Hidden layer
    Activation function
    Sigmoid activation
    Tanh activation
    ReLU activation
    Leaky ReLU
    Softmax output layer
    Batch normalization
    Layer normalization
    Xavier initialization
    He initialization
    Dropout mask
    Early stopping
    Data augmentation
    Convolution kernel
    Local receptive field
    Shared weights
    Convolution stride
    Padding
    Feature map
    Max pooling
    Average pooling
    LeNet architecture
    Convolutional block
    Residual connection
    Skip connection
    Transfer learning
    Embedding vector
    Autoencoder bottleneck
    Variational autoencoder
    Generative adversarial network
    Diffusion denoising step
    """
)

SEQ = DL + expand(
    """
    Sequence modeling
    Jordan network
    Elman network
    Fully recurrent network
    Hidden state recurrence
    Backpropagation through time
    Truncated BPTT
    Vanishing gradient problem
    Exploding gradient problem
    Long term dependency
    LSTM cell state
    LSTM input gate
    LSTM forget gate
    LSTM output gate
    LSTM candidate state
    Constant error carousel
    Peephole connection
    Bidirectional LSTM
    Stacked LSTM
    Grid LSTM
    Gated recurrent unit
    Sequence to sequence model
    Encoder decoder architecture
    Teacher forcing
    Additive attention
    Multiplicative attention
    Local attention
    Self attention
    Query projection
    Key projection
    Value projection
    Dot product similarity
    Scaling by sqrt d_k
    Softmax attention weights
    Weighted sum of values
    Attention masking
    Multi head attention
    Positional encoding
    Transformer encoder
    Transformer decoder
    Residual stream
    Feed forward block
    BERT bidirectional pretraining
    GPT autoregressive decoding
    Linear attention
    Outer product memory
    State space model
    Selective state space
    Mamba block
    """
)

LAW = expand(
    """
    Legal norm hierarchy
    EU AI Act risk category
    GDPR personal data
    Data controller role
    Data processor role
    Legal basis for processing
    Consent requirement
    Transparency obligation
    Automated decision making
    Liability standard
    Product liability
    Copyright in training data
    Fundamental rights impact
    Compliance documentation
    """
)

COURSE_BUNDLES = {
    "probabilistic models": PROB,
    "computer vision": CV,
    "ai and visualization": VIS,
    "machine learning advanced techniques": ADV_ML,
    "deep learning basic techniques": DL,
    "lstm transformers": SEQ,
    "ai and law": LAW,
}

CUSTOM_REQUIRES = {
    "Conditional probability": ["Probability distributions"],
    "Bayes rule": ["Conditional probability"],
    "Maximum likelihood estimation": ["Probability distributions"],
    "Negative log likelihood": ["Log likelihood"],
    "Cross entropy loss": ["Negative log likelihood"],
    "Softmax probabilities": ["Dot product similarity"],
    "Softmax classifier": ["Softmax probabilities", "Cross entropy loss"],
    "Bayesian network": ["Directed acyclic graph", "Conditional probability"],
    "D-separation": ["Bayesian network"],
    "Variable elimination": ["Graphical model factorization"],
    "Belief propagation": ["Factor graph"],
    "Hidden Markov model": ["Conditional probability", "Latent variables"],
    "Forward algorithm": ["Hidden Markov model"],
    "Backward algorithm": ["Hidden Markov model"],
    "Viterbi algorithm": ["Hidden Markov model"],
    "Baum Welch algorithm": ["Expectation maximization", "Hidden Markov model"],
    "Gaussian mixture model": ["Latent variables", "Maximum likelihood estimation"],
    "Expectation maximization": ["Latent variables", "Maximum likelihood estimation"],
    "KL divergence": ["Entropy"],
    "Evidence lower bound": ["KL divergence", "Variational inference"],
    "Gradient descent update": ["Gradient vector", "Learning rate"],
    "Stochastic gradient descent": ["Gradient descent update", "Minibatches"],
    "Momentum update": ["Gradient descent update"],
    "Adam optimizer": ["Momentum update"],
    "Backpropagation": ["Chain rule", "Gradient vector"],
    "Multilayer perceptron": ["Perceptron neuron", "Backpropagation"],
    "Softmax output layer": ["Softmax probabilities", "Multilayer perceptron"],
    "Convolution kernel": ["Matrix multiplication"],
    "Feature map": ["Convolution kernel"],
    "Pooling layer": ["Feature map"],
    "Max pooling": ["Feature map"],
    "Convolutional block": ["Convolution kernel", "ReLU activation"],
    "Residual connection": ["Convolutional block"],
    "Object detection": ["CNN feature map", "Bounding box regression"],
    "Non maximum suppression": ["Intersection over union", "Bounding box regression"],
    "Optical flow field": ["Image gradient"],
    "Epipolar geometry": ["Camera projection"],
    "Structure from motion": ["Epipolar geometry", "RANSAC fitting"],
    "Principal component analysis": ["Covariance", "Eigenvectors"],
    "t-SNE projection": ["Dimensionality reduction"],
    "UMAP projection": ["Dimensionality reduction"],
    "Feature attribution": ["Explaining black box models"],
    "SHAP values": ["Feature attribution"],
    "LIME explanation": ["Feature attribution"],
    "Counterfactual explanation": ["Explaining black box models"],
    "Support vector machine": ["Margin maximization", "Kernel trick"],
    "Random forest ensemble": ["Decision tree split"],
    "Gradient boosting": ["Decision tree split", "Empirical risk"],
    "Gaussian process kernel": ["Gaussian process prior"],
    "Bayesian optimization": ["Gaussian process prior"],
    "Sequence modeling": ["Hidden state recurrence"],
    "Backpropagation through time": ["Backpropagation", "Hidden state recurrence"],
    "Truncated BPTT": ["Backpropagation through time"],
    "Vanishing gradient problem": ["Backpropagation through time"],
    "LSTM cell state": ["Vanishing gradient problem", "Long term dependency"],
    "LSTM input gate": ["LSTM cell state"],
    "LSTM forget gate": ["LSTM cell state"],
    "LSTM output gate": ["LSTM cell state"],
    "Gated recurrent unit": ["LSTM cell state"],
    "Sequence to sequence model": ["Encoder decoder architecture", "LSTM cell state"],
    "Additive attention": ["Sequence to sequence model"],
    "Multiplicative attention": ["Sequence to sequence model", "Dot product similarity"],
    "Self attention": ["Multiplicative attention"],
    "Query projection": ["Self attention", "Matrix multiplication"],
    "Key projection": ["Self attention", "Matrix multiplication"],
    "Value projection": ["Self attention", "Matrix multiplication"],
    "Scaling by sqrt d_k": ["Dot product similarity", "Key projection"],
    "Softmax attention weights": ["Scaling by sqrt d_k", "Softmax probabilities"],
    "Weighted sum of values": ["Softmax attention weights", "Value projection"],
    "Attention masking": ["Softmax attention weights"],
    "Multi head attention": ["Query projection", "Key projection", "Value projection", "Weighted sum of values"],
    "Positional encoding": ["Sequence modeling"],
    "Transformer encoder": ["Multi head attention", "Positional encoding"],
    "Transformer decoder": ["Transformer encoder", "Attention masking"],
    "BERT bidirectional pretraining": ["Transformer encoder"],
    "GPT autoregressive decoding": ["Transformer decoder"],
    "Linear attention": ["Self attention", "Outer product memory"],
    "Mamba block": ["State space model", "Selective state space"],
    "EU AI Act risk category": ["Legal norm hierarchy"],
    "GDPR personal data": ["Legal norm hierarchy"],
    "Automated decision making": ["GDPR personal data"],
}

ALIASES = {
    "Scaling by sqrt d_k": ["sqrt", "scaling"],
    "Softmax attention weights": ["attention weights", "softmax"],
    "Weighted sum of values": ["weighted sum", "values"],
    "Query projection": ["query"],
    "Key projection": ["key"],
    "Value projection": ["value"],
    "Backpropagation through time": ["bptt", "backpropagation through time"],
    "Non maximum suppression": ["nms", "non maximum"],
    "Intersection over union": ["iou", "intersection over union"],
    "EU AI Act risk category": ["ai act", "risk"],
}


def bundle_for(title: str) -> list[str]:
    key = re.sub(r"[^a-z0-9]+", " ", title.lower()).strip()
    topics: list[str] = []
    for needle, bundle in COURSE_BUNDLES.items():
        if needle in key:
            topics.extend(bundle)
    return list(dict.fromkeys(topics or FOUNDATION[:20]))


def detail_text(details: dict, activity: dict) -> str:
    if not activity.get("url"):
        return ""
    item = details.get(activity["url"], {})
    chunks = [item.get("intro", ""), item.get("content", "")]
    for file in item.get("files", []):
        text_path = file.get("text_path")
        if text_path:
            path = ROOT / text_path
            if path.exists():
                chunks.append(path.read_text(encoding="utf-8", errors="ignore")[:20000])
    return "\n".join(chunks)


def text_matches(topic: str, text: str) -> bool:
    low = text.lower()
    names = [topic] + ALIASES.get(topic, [])
    return any(re.search(r"\b" + re.escape(name.lower()).replace(r"\ ", r"\s+") + r"s?\b", low) for name in names)


def main() -> None:
    courses_raw = json.loads(COURSES_PATH.read_text(encoding="utf-8"))["courses"]
    details = json.loads(DETAILS_PATH.read_text(encoding="utf-8"))["activities"] if DETAILS_PATH.exists() else {}

    concepts: dict[str, dict] = {}
    concept_courses: defaultdict[str, set[str]] = defaultdict(set)
    lectures: list[dict] = []
    assignments: list[dict] = []
    parts: list[dict] = []
    courses: dict[str, dict] = {}
    section_topics: dict[str, list[str]] = {}

    def add_concept(name: str, domain: str, course_id: str | None = None, lecture_id: str | None = None) -> str:
        cid = slug(name)
        concepts.setdefault(cid, {"id": cid, "name": name, "domain": domain, "lectures": [], "courses": []})
        if course_id:
            concept_courses[cid].add(course_id)
        if lecture_id and lecture_id not in concepts[cid]["lectures"]:
            concepts[cid]["lectures"].append(lecture_id)
        return cid

    for order, course in enumerate(courses_raw):
        code, part_type, title = parse_fullname(course["fullname"])
        base_id = slug(title)
        course_id = f"{base_id}-{slug(part_type)}-{course['id']}"
        part_id = course_id
        display_title = f"{part_type} {title}" if part_type != "COURSE" else title
        courses.setdefault(
            course_id,
            {"id": course_id, "baseId": base_id, "title": display_title, "baseTitle": title, "code": code, "parts": []},
        )
        courses[course_id]["parts"].append(part_id)
        parts.append({"id": part_id, "courseId": course_id, "courseTitle": title, "type": part_type, "moodleId": course["id"], "url": course.get("url")})

        bundle = bundle_for(title)
        domain = slug(title.split(":")[0])[:32]
        usable_sections = course.get("sections") or [{"name": title, "activities": []}]
        lecture_sections = [s for s in usable_sections if s.get("activities") or s.get("summary") or s.get("name")]
        course_lecture_ids: list[str] = []
        for idx, section in enumerate(lecture_sections):
            lecture_id = f"lec-{part_id}-{idx+1:02d}"
            course_lecture_ids.append(lecture_id)
            activities = section.get("activities", [])
            corpus = "\n".join(
                [section.get("name", ""), section.get("summary", "")]
                + [a.get("name", "") + "\n" + a.get("description", "") + "\n" + detail_text(details, a) for a in activities]
            )
            chunk = max(7, min(14, (len(bundle) + max(len(lecture_sections), 1) - 1) // max(len(lecture_sections), 1)))
            start = idx * chunk // 2
            seeded = bundle[start : start + chunk]
            matched = [topic for topic in bundle if text_matches(topic, corpus)]
            topic_names = list(dict.fromkeys(matched + seeded))[:22]
            topic_ids = [add_concept(name, domain, course_id, lecture_id) for name in topic_names]
            section_topics[lecture_id] = topic_ids
            lectures.append(
                {
                    "id": lecture_id,
                    "courseId": course_id,
                    "partId": part_id,
                    "title": clean(section.get("name") or f"Session {idx+1}", 120),
                    "index": idx + 1,
                    "topicIds": topic_ids,
                    "activityCount": len(activities),
                }
            )

            for a_i, activity in enumerate(activities):
                if activity.get("type") not in {"assign", "quiz", "checkmark"}:
                    continue
                url = activity.get("url")
                det = details.get(url, {}) if url else {}
                a_text = "\n".join([activity.get("name", ""), activity.get("description", ""), det.get("intro", ""), det.get("content", "")])
                req_names = [topic for topic in bundle if text_matches(topic, a_text)]
                if not req_names:
                    recent = []
                    for prev in lectures[max(0, len(lectures) - 4) :]:
                        if prev["courseId"] == course_id:
                            recent.extend(prev["topicIds"])
                    req_ids = list(dict.fromkeys(recent[-10:] or topic_ids[:8]))
                else:
                    req_ids = [add_concept(name, domain, course_id) for name in req_names[:12]]
                assignments.append(
                    {
                        "id": f"ass-{part_id}-{idx+1:02d}-{a_i+1:02d}",
                        "courseId": course_id,
                        "partId": part_id,
                        "lectureId": lecture_id,
                        "type": activity.get("type"),
                        "title": clean(activity.get("name"), 140),
                        "url": url,
                        "description": clean(activity.get("description") or det.get("intro"), 500),
                        "dates": det.get("dates", {}),
                        "status": det.get("status", {}),
                        "topicIds": req_ids,
                    }
                )

        # Ensure the complete course-specific topic decomposition appears at
        # lecture granularity, even when a PDF text extraction omits headings.
        if course_lecture_ids:
            present_names = {concepts[tid]["name"] for lid in course_lecture_ids for tid in section_topics.get(lid, [])}
            for i, name in enumerate(bundle):
                if name in present_names:
                    continue
                lid = course_lecture_ids[i % len(course_lecture_ids)]
                tid = add_concept(name, domain, course_id, lid)
                if tid not in section_topics[lid]:
                    section_topics[lid].append(tid)
                    for lecture in lectures:
                        if lecture["id"] == lid and tid not in lecture["topicIds"]:
                            lecture["topicIds"].append(tid)
                            break

    for cid, course_ids in concept_courses.items():
        concepts[cid]["courses"] = sorted(course_ids)

    edges = set()
    name_to_id = {c["name"]: c["id"] for c in concepts.values()}
    for topic, reqs in CUSTOM_REQUIRES.items():
        if topic not in name_to_id:
            continue
        for req in reqs:
            if req in name_to_id:
                edges.add((name_to_id[req], name_to_id[topic]))
    for bundle in COURSE_BUNDLES.values():
        present = [name_to_id[t] for t in bundle if t in name_to_id]
        for prev, nxt in zip(present, present[1:]):
            if prev != nxt:
                edges.add((prev, nxt))

    # Keep the graph readable by removing exact duplicates and obvious self loops.
    prereq_edges = [{"source": s, "target": t} for s, t in sorted(edges) if s != t]
    data = {
        "slug": "v2_prereq",
        "title": "Prerequisite map",
        "description": "Fine-grained concept DAG with lecture and assignment overlays, mastery toggles, and frontier highlighting.",
        "generatedAt": __import__("datetime").datetime.now().isoformat(timespec="seconds"),
        "courses": sorted(courses.values(), key=lambda x: x["title"]),
        "parts": parts,
        "lectures": lectures,
        "assignments": assignments,
        "concepts": sorted(concepts.values(), key=lambda x: x["name"]),
        "edges": prereq_edges,
    }
    data["stats"] = {
        "courses": len(data["courses"]),
        "parts": len(parts),
        "lectures": len(lectures),
        "topics": len(concepts),
        "assignments": len(assignments),
        "prereqEdges": len(prereq_edges),
    }

    attention_required = {
        "query-projection",
        "key-projection",
        "value-projection",
        "dot-product-similarity",
        "scaling-by-sqrt-d-k",
        "softmax-attention-weights",
        "weighted-sum-of-values",
        "attention-masking",
        "multi-head-attention",
        "positional-encoding",
    }
    concept_ids = set(concepts)
    assert data["stats"]["courses"] >= 10, data["stats"]
    assert any(p["type"] == "VL" for p in parts) and any(p["type"] == "UE" for p in parts), "VL/UE parts not separated"
    assert data["stats"]["lectures"] >= 10, data["stats"]
    assert data["stats"]["topics"] >= 150, data["stats"]
    assert assignments and all(a["topicIds"] for a in assignments), "assignments missing topics"
    assert attention_required <= concept_ids, sorted(attention_required - concept_ids)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    OUT.write_text(
        "window.VARIANT_DATA_V2_PREREQ = "
        + json.dumps(data, ensure_ascii=False, separators=(",", ":"))
        + ";\n",
        encoding="utf-8",
    )
    print(json.dumps(data["stats"], indent=2))


if __name__ == "__main__":
    main()
