import json
import re
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

SLUG = "atomic"
NAME = "B \u00b7 atomic concepts"
ABOUT = "Knowledge-first decomposition of each Moodle session into textbook-style atomic concepts with generous prerequisite links."

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "splits" / f"{SLUG}.js"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def slugify(text):
    text = text.lower()
    text = text.replace("&", " and ")
    text = re.sub(r"[^a-z0-9]+", "-", text)
    return re.sub(r"-+", "-", text).strip("-") or "topic"


def clean_ws(text):
    return re.sub(r"\s+", " ", text or "").strip()


def strip_course_name(fullname):
    main = fullname.split(",", 1)[1].split(",", 1)[0].strip()
    main = re.sub(r"^(VL\s*/\s*UE|VL|UE)\s+", "", main).strip()
    return main


def course_kind(fullname):
    main = fullname.split(",", 1)[1].split(",", 1)[0].strip()
    if main.startswith("VL / UE"):
        return "VL/UE"
    if main.startswith("UE"):
        return "UE"
    return "VL"


def short_session_name(section, activity, index):
    raw = clean_ws(activity.get("name") or section.get("name") or f"Session {index:02d}")
    raw = re.sub(r"^Slides?\s*[-:]?\s*", "", raw, flags=re.I)
    raw = re.sub(r"\s*\(Slides?\)\s*$", "", raw, flags=re.I)
    if "Lecture" in raw:
        return raw
    if re.search(r"\bLec(ture)?\s*\d+", raw, flags=re.I):
        return raw
    sec = clean_ws(section.get("name") or "")
    if re.match(r"^(Unit|LECTURE|Assignment)\b", sec, flags=re.I):
        return f"{sec}: {raw}" if raw not in sec else sec
    return raw


def first_text(path, limit=40000):
    try:
        return path.read_text(encoding="utf-8", errors="ignore")[:limit]
    except FileNotFoundError:
        return ""


def spec(name, summary, ontology=None, prereq_keys=None, children=None):
    return {
        "name": name,
        "summary": summary,
        "ontology": ontology,
        "prereq_keys": prereq_keys or [],
        "children": children or [],
    }


FOUNDATION_IDS = {
    "vectors": "foundations/linear-algebra/vectors",
    "matrices": "foundations/linear-algebra/matrices",
    "dot-product": "foundations/linear-algebra/dot-products",
    "matrix-multiply": "foundations/linear-algebra/matrix-multiplication",
    "eigenvectors": "foundations/linear-algebra/eigenvectors",
    "norms": "foundations/linear-algebra/norms",
    "probability": "foundations/probability/probability-spaces",
    "conditional-probability": "foundations/probability/conditional-probability",
    "bayes-rule": "foundations/probability/bayes-rule",
    "expectation": "foundations/probability/expectation",
    "distributions": "foundations/probability/common-distributions",
    "chain-rule-prob": "foundations/probability/probability-chain-rule",
    "derivatives": "foundations/calculus/derivatives",
    "chain-rule": "foundations/calculus/chain-rule",
    "gradients": "foundations/calculus/gradients",
    "jacobians": "foundations/calculus/jacobians",
    "optimization": "foundations/calculus/optimization-basics",
    "python": "foundations/programming/python-arrays",
    "broadcasting": "foundations/programming/broadcasting",
    "autograd": "foundations/programming/automatic-differentiation",
    "numerics": "foundations/programming/numerical-stability",
}


FOUNDATIONS = {
    "Linear Algebra": [
        spec("Vectors", "Represent ordered numeric features as elements of a vector space.", "linear-algebra", children=[
            spec("Vector coordinates", "Read each coordinate as a scalar component in a chosen basis."),
            spec("Vector shape", "Track whether a vector is treated as a row, column, or batched tensor."),
            spec("Vector addition and scaling", "Combine vectors by componentwise addition and scalar multiplication."),
        ]),
        spec("Matrices", "Represent linear maps and tabular parameter blocks with matrices.", "linear-algebra", children=[
            spec("Matrix shape", "Use rows and columns to check whether an operation is well-defined."),
            spec("Transpose", "Swap axes to convert between row-wise and column-wise views."),
            spec("Identity and diagonal matrices", "Recognize do-nothing maps and independent coordinate scaling."),
        ]),
        spec("Dot Products", "Measure weighted alignment between two same-length vectors.", "linear-algebra", children=[
            spec("Componentwise multiply-sum", "Compute a dot product by multiplying matching entries and summing them."),
            spec("Geometric similarity", "Interpret a dot product through length and angle."),
            spec("Attention score primitive", "Use dot products as compatibility scores between queries and keys."),
        ]),
        spec("Matrix Multiplication", "Compose linear maps and batch many dot products at once.", "linear-algebra", children=[
            spec("Inner dimension agreement", "Check that the left column count equals the right row count."),
            spec("Linear layer form", "Read xW+b as a matrix multiplication followed by a bias addition."),
            spec("Batched tensor multiplication", "Preserve leading batch or sequence axes while multiplying feature axes."),
        ]),
        spec("Eigenvectors", "Identify directions that a linear map only rescales.", "linear-algebra", children=[
            spec("Eigenvalue equation", "Recognize Av = lambda v as the defining relation."),
            spec("Principal directions", "Connect dominant eigenvectors to variance directions in PCA."),
            spec("Spectral stability", "Relate eigenvalue magnitude to repeated linear dynamics."),
        ]),
        spec("Norms", "Measure vector or matrix size with task-appropriate distance functions.", "linear-algebra", children=[
            spec("L2 norm", "Compute Euclidean length as the square root of summed squares."),
            spec("L1 norm", "Compute sparsity-friendly size as the sum of absolute values."),
            spec("Frobenius norm", "Treat a matrix norm as an L2 norm over all entries."),
        ]),
    ],
    "Probability": [
        spec("Probability Spaces", "Model random outcomes with events, measures, and normalized mass.", "probability", children=[
            spec("Sample space", "List the possible outcomes a random experiment can produce."),
            spec("Event", "Treat an event as a subset of the sample space."),
            spec("Normalization", "Require total probability mass to equal one."),
        ]),
        spec("Conditional Probability", "Update event probabilities when another event is known.", "probability", children=[
            spec("Conditioning notation", "Read P(A | B) as probability of A under the restriction B."),
            spec("Product rule", "Rewrite P(A, B) as P(A | B)P(B)."),
            spec("Conditional independence", "Use P(A | B, C)=P(A | C) to express irrelevant information."),
        ]),
        spec("Bayes Rule", "Invert conditioning direction using likelihood, prior, and evidence.", "bayesian-inference", children=[
            spec("Prior", "Represent belief before seeing the observation."),
            spec("Likelihood", "Score how probable the observation is under a hypothesis."),
            spec("Posterior", "Normalize prior times likelihood into an updated distribution."),
        ]),
        spec("Expectation", "Summarize a random variable by its probability-weighted average.", "probability", children=[
            spec("Discrete expectation", "Sum value times probability over discrete outcomes."),
            spec("Linearity of expectation", "Move sums through expectations without requiring independence."),
            spec("Monte Carlo estimate", "Approximate an expectation by an empirical average of samples."),
        ]),
        spec("Common Distributions", "Recognize standard distributions used in models and losses.", "probability", children=[
            spec("Bernoulli and categorical", "Model binary or finite-class outcomes with normalized probabilities."),
            spec("Gaussian", "Model continuous noise with mean and covariance parameters."),
            spec("Exponential family", "Read log-linear distribution forms through sufficient statistics."),
        ]),
        spec("Probability Chain Rule", "Factor a joint distribution into ordered conditional factors.", "probability", children=[
            spec("Two-variable factorization", "Write P(A,B)=P(A|B)P(B) or P(B|A)P(A)."),
            spec("Sequence factorization", "Expand a sequence probability into next-step conditionals."),
            spec("Autoregressive modeling", "Use past tokens as conditions for the next-token distribution."),
        ]),
    ],
    "Calculus": [
        spec("Derivatives", "Measure local rate of change of scalar functions.", "calculus", children=[
            spec("Slope interpretation", "Read a derivative as local linear slope."),
            spec("Partial derivative", "Differentiate with respect to one variable while holding others fixed."),
            spec("Derivative of common activations", "Know the local slopes of sigmoid, tanh, ReLU, and softmax components."),
        ]),
        spec("Chain Rule", "Differentiate composed functions by multiplying local derivatives.", "calculus", children=[
            spec("Scalar chain rule", "Differentiate f(g(x)) as f'(g(x))g'(x)."),
            spec("Computational graph path", "Multiply derivative factors along graph edges."),
            spec("Backpropagation primitive", "Accumulate upstream gradient times local gradient."),
        ]),
        spec("Gradients", "Collect all partial derivatives of a scalar objective into one vector.", "multivariable-calculus", children=[
            spec("Gradient direction", "Interpret the gradient as steepest local increase."),
            spec("Negative gradient step", "Move opposite the gradient to reduce a loss."),
            spec("Gradient shape", "Match each gradient tensor to the parameter tensor it updates."),
        ]),
        spec("Jacobians", "Represent derivatives of vector-valued functions with matrices.", "multivariable-calculus", children=[
            spec("Jacobian entry", "Map output coordinate i and input coordinate j to a partial derivative."),
            spec("Vector-Jacobian product", "Propagate gradients without materializing the full Jacobian."),
            spec("Jacobian shape check", "Use output and input dimensions to verify derivative shape."),
        ]),
        spec("Optimization Basics", "Search parameter space for low-loss solutions.", "optimization", children=[
            spec("Objective function", "Define the scalar quantity to minimize or maximize."),
            spec("Learning rate", "Control the step size of iterative updates."),
            spec("Local minima and saddle points", "Recognize stationary points that affect gradient methods."),
        ]),
    ],
    "Programming": [
        spec("Python Arrays", "Represent numeric data as arrays with dtype, shape, and axes.", "python-numpy", children=[
            spec("Indexing", "Select elements, slices, and axes from tensors."),
            spec("Vectorized operation", "Apply one operation to many elements without explicit Python loops."),
            spec("Shape assertions", "Check expected dimensions before expensive computation."),
        ]),
        spec("Broadcasting", "Align singleton dimensions to combine arrays of compatible shapes.", "python-numpy", children=[
            spec("Singleton expansion", "Repeat a length-one axis conceptually without copying data."),
            spec("Batch dimension", "Keep examples independent along the leading axis."),
            spec("Broadcasting bug", "Detect unintended expansion from a missing axis."),
        ]),
        spec("Automatic Differentiation", "Record operations so gradients can be computed mechanically.", "backpropagation", children=[
            spec("Forward trace", "Store operations and tensors needed for derivative evaluation."),
            spec("Reverse mode", "Propagate adjoints backward from a scalar loss."),
            spec("Detach/no-grad", "Stop gradient flow through values that should be treated as constants."),
        ]),
        spec("Numerical Stability", "Rewrite computations to avoid overflow, underflow, and cancellation.", "optimization", children=[
            spec("Log-sum-exp trick", "Stabilize log probabilities by subtracting a maximum before exponentiating."),
            spec("Softmax stabilization", "Subtract the largest logit before exponentiating."),
            spec("Epsilon constants", "Add small constants to denominators or logs to avoid undefined values."),
        ]),
    ],
}


def make_specs(root, summary, ontology, prereqs, leaves_by_group):
    return [spec(root, summary, ontology, prereqs, [
        spec(group, group_summary, None, [], [spec(leaf, leaf_summary) for leaf, leaf_summary in leaves])
        for group, group_summary, leaves in leaves_by_group
    ])]


CATEGORY_LIBRARY = {
    "law-basics": make_specs("Legal Foundations for AI", "Connect AI systems to basic legal concepts and sources of law.", None, ["python"], [
        ("Sources of law", "Identify where binding rules come from.", [("Statutes", "Recognize enacted law as a primary legal source."), ("Regulations", "Distinguish directly applicable regulations from national statutes."), ("Case law", "Use court decisions as interpretations of legal norms.")]),
        ("Legal reasoning", "Apply legal rules to facts through structured argument.", [("Issue spotting", "Find legally relevant facts in a scenario."), ("Subsumption", "Map factual conditions to legal elements."), ("Balancing", "Weigh competing rights or interests when rules require it.")]),
        ("AI system actors", "Separate the roles that matter for legal responsibility.", [("Provider", "Identify who develops or places an AI system on the market."), ("Deployer", "Identify who uses an AI system in an organizational context."), ("Affected person", "Identify whose rights or interests are impacted.")]),
    ]),
    "ai-law-liability": make_specs("AI Liability", "Reason about who may be responsible when AI systems cause harm.", None, ["probability"], [
        ("Fault and causation", "Connect harmful outcomes to legally relevant behavior.", [("Duty of care", "State the expected conduct standard."), ("Breach", "Identify conduct below the expected standard."), ("Causal link", "Trace harm back to system behavior or human action.")]),
        ("Product liability", "Treat defective AI systems as products or components.", [("Defect", "Explain why a product is unsafe relative to expected use."), ("Producer", "Identify the legally responsible producer or importer."), ("Damage", "Separate covered damage from pure inconvenience.")]),
        ("Evidence and explainability", "Use technical evidence to support liability claims.", [("Audit trail", "Preserve logs that reconstruct system behavior."), ("Model opacity", "Explain why black-box behavior complicates proof."), ("Risk management", "Connect documented controls to liability reduction.")]),
    ]),
    "gdpr": make_specs("GDPR for AI", "Apply data-protection concepts to machine-learning workflows.", None, ["probability"], [
        ("Personal data", "Decide whether data relates to an identifiable person.", [("Identifier", "Recognize direct and indirect identifiers."), ("Pseudonymization", "Distinguish reversible pseudonyms from anonymization."), ("Special categories", "Flag sensitive data with stricter rules.")]),
        ("Lawful processing", "Choose and justify a legal basis for data use.", [("Consent", "Check whether consent is informed, specific, and revocable."), ("Legitimate interest", "Balance controller interest against data-subject rights."), ("Purpose limitation", "Restrict later use to compatible purposes.")]),
        ("Automated decisions", "Analyze rights around profiling and automated decision-making.", [("Profiling", "Recognize automated evaluation of personal aspects."), ("Meaningful information", "Describe logic and consequences at an understandable level."), ("Human intervention", "Provide a route to contest consequential automated decisions.")]),
    ]),
    "probability-foundations": make_specs("Probabilistic Modeling Basics", "Represent uncertainty with variables, events, and factorizations.", "probability", ["probability", "conditional-probability"], [
        ("Random variables", "Use variables to name uncertain quantities.", [("Outcome mapping", "Map sample outcomes to variable values."), ("Joint assignment", "Specify values for several variables at once."), ("Domain", "List possible values for a discrete variable.")]),
        ("Joint distributions", "Represent uncertainty over multiple variables.", [("Probability table", "Read entries as masses for joint assignments."), ("Marginalization", "Sum out variables that are not queried."), ("Normalization check", "Verify that all joint masses sum to one.")]),
        ("Independence", "Exploit irrelevant variables to simplify models.", [("Marginal independence", "Recognize P(X,Y)=P(X)P(Y)."), ("Conditional independence", "Recognize independence after conditioning on another variable."), ("D-separation intuition", "Connect graph structure to independence claims.")]),
    ]),
    "bayesian-networks": make_specs("Bayesian Networks", "Factor joint distributions with directed acyclic graphs.", "bayesian-inference", ["conditional-probability", "chain-rule-prob"], [
        ("Graph semantics", "Read directed edges as direct probabilistic dependence.", [("Node variable", "Associate every graph node with a random variable."), ("Parent set", "Find variables that condition a node distribution."), ("Acyclicity", "Ensure directed edges do not form feedback loops.")]),
        ("Local CPDs", "Attach conditional probability distributions to nodes.", [("CPT row", "Read a conditional distribution for one parent assignment."), ("Parameter sharing", "Understand how graph sparsity reduces parameters."), ("Root prior", "Use an unconditional distribution for nodes without parents.")]),
        ("Factorization", "Multiply local CPDs into a joint distribution.", [("Product over nodes", "Write P(x)=prod_i P(x_i|pa_i)."), ("Markov blanket", "Identify parents, children, and co-parents as the local relevance set."), ("Explaining away", "Recognize dependence induced by conditioning on a common effect.")]),
    ]),
    "exact-inference": make_specs("Exact Inference", "Answer probabilistic queries without approximation when structure permits it.", "bayesian-inference", ["bayes-rule", "matrix-multiply"], [
        ("Variable elimination", "Eliminate non-query variables by multiplying and summing factors.", [("Factor scope", "Track which variables a factor contains."), ("Elimination order", "Choose an order that controls intermediate factor size."), ("Query normalization", "Normalize the final factor into a distribution.")]),
        ("Junction tree", "Transform graph structure for calibrated clique inference.", [("Moralization", "Connect co-parents before triangulation."), ("Clique potential", "Store factors over maximal cliques."), ("Message passing", "Send summaries between neighboring cliques.")]),
        ("Complexity", "Relate exact inference cost to graph treewidth.", [("Induced width", "Measure largest intermediate factor size."), ("Treewidth bottleneck", "Explain why dense graphs become intractable."), ("Sparse graph advantage", "Use conditional independence to keep factors small.")]),
    ]),
    "approximate-inference": make_specs("Approximate Inference", "Estimate probabilistic queries when exact inference is too expensive.", "bayesian-inference", ["expectation", "distributions"], [
        ("Sampling", "Approximate distributions by simulated samples.", [("Prior sampling", "Generate variables in topological order."), ("Rejection sampling", "Keep only samples matching evidence."), ("Likelihood weighting", "Weight samples by evidence likelihood instead of rejecting them.")]),
        ("MCMC", "Construct a Markov chain whose stationary distribution is the target.", [("Gibbs update", "Resample one variable from its Markov blanket."), ("Burn-in", "Discard early samples before the chain mixes."), ("Autocorrelation", "Recognize dependence among nearby samples.")]),
        ("Variational inference", "Optimize a simpler distribution to approximate a hard posterior.", [("Evidence lower bound", "Use the ELBO as an optimizable proxy."), ("KL direction", "Know which divergence is being minimized."), ("Mean-field factorization", "Assume independent variational factors for tractability.")]),
    ]),
    "parameter-learning": make_specs("Bayes Net Parameter Learning", "Estimate local distribution parameters from complete or incomplete data.", "mle", ["conditional-probability", "optimization"], [
        ("Maximum likelihood counts", "Estimate discrete CPT rows from observed frequencies.", [("Sufficient statistic", "Count parent-child assignments needed for a parameter."), ("Row normalization", "Normalize counts within each parent assignment."), ("Zero-count issue", "Recognize overconfident zeros from scarce data.")]),
        ("Bayesian parameter learning", "Use priors to smooth parameter estimates.", [("Dirichlet prior", "Add pseudo-counts to categorical parameters."), ("Posterior update", "Combine prior counts and observed counts."), ("Posterior predictive", "Predict by integrating over parameter uncertainty.")]),
        ("Incomplete data", "Learn when some variables are hidden or missing.", [("Latent variable", "Represent unobserved causes in the model."), ("E-step", "Infer expected sufficient statistics."), ("M-step", "Update parameters from expected counts.")]),
    ]),
    "structure-learning": make_specs("Bayes Net Structure Learning", "Search over graph structures that explain data while controlling complexity.", "bayesian-inference", ["optimization", "conditional-probability"], [
        ("Score-based search", "Optimize a graph score over candidate DAGs.", [("Likelihood term", "Reward structures that fit data well."), ("Complexity penalty", "Penalize unnecessary parents or parameters."), ("Local move", "Add, remove, or reverse an edge during search.")]),
        ("Constraint-based search", "Use conditional independence tests to recover graph structure.", [("Independence test", "Assess whether dependence remains after conditioning."), ("Skeleton", "Find the undirected adjacency pattern first."), ("Collider orientation", "Orient v-structures from separating sets.")]),
        ("Causal caveats", "Separate statistical fit from causal interpretation.", [("Markov equivalence", "Recognize multiple DAGs with the same independences."), ("Hidden confounder", "Account for unobserved common causes."), ("Intervention need", "Use interventions to orient otherwise ambiguous edges.")]),
    ]),
    "causality": make_specs("Causal Modeling", "Use graphical models to reason about interventions rather than only observations.", "bayesian-inference", ["conditional-probability"], [
        ("Interventions", "Represent actions that set variables externally.", [("do-operator", "Distinguish P(Y|X) from P(Y|do(X))."), ("Graph surgery", "Remove incoming edges to an intervened variable."), ("Interventional distribution", "Compute outcomes under a forced treatment.")]),
        ("Confounding", "Identify spurious association from common causes.", [("Backdoor path", "Find non-causal paths from treatment to outcome."), ("Adjustment set", "Condition on variables that block backdoor paths."), ("Collider bias", "Avoid conditioning on common effects.")]),
        ("Counterfactuals", "Ask what would have happened under a different action.", [("Abduction", "Infer latent state from evidence."), ("Action", "Modify the structural model for the hypothetical intervention."), ("Prediction", "Evaluate the outcome in the modified model.")]),
    ]),
    "probabilistic-programming": make_specs("Probabilistic Programming", "Specify generative models as programs with random choices.", "python-numpy", ["probability", "python"], [
        ("Generative program", "Write code that samples latent variables and observations.", [("Sample statement", "Create a named random choice."), ("Observe statement", "Condition execution on measured data."), ("Trace", "Record sampled values and log probabilities.")]),
        ("Inference engine", "Use generic algorithms to infer latent variables.", [("Importance sampling", "Weight traces by observation likelihood."), ("MCMC kernel", "Propose trace changes and accept or reject them."), ("Variational guide", "Define an approximating program for posterior inference.")]),
        ("Model checking", "Debug probabilistic programs by simulating and comparing.", [("Prior predictive check", "Sample from the model before conditioning."), ("Posterior predictive check", "Generate replicated data after inference."), ("Identifiability", "Detect parameters the data cannot determine.")]),
    ]),
    "cv-cameras": make_specs("Image Formation", "Explain how physical scenes become digital images.", "cnn", ["vectors", "matrix-multiply"], [
        ("Camera geometry", "Map 3D rays to 2D image coordinates.", [("Pinhole model", "Project 3D points through a camera center."), ("Focal length", "Relate focal length to field of view and scale."), ("Intrinsic matrix", "Represent focal length and principal point in matrix form.")]),
        ("Sampling and sensors", "Convert continuous light into discrete pixels.", [("Pixel grid", "Discretize image position into rows and columns."), ("Quantization", "Map analog intensity to finite digital levels."), ("Aliasing", "Recognize artifacts from undersampling high frequencies.")]),
        ("Color", "Represent spectral light with channel measurements.", [("RGB channels", "Store color as three sensor responses."), ("Demosaicing", "Interpolate full color from a color filter array."), ("White balance", "Correct color casts from illumination.")]),
    ]),
    "cv-image-processing": make_specs("Digital Image Processing", "Transform images with local and frequency-domain operations.", "cnn", ["matrix-multiply", "norms"], [
        ("Filtering", "Apply kernels to compute local image responses.", [("Convolution kernel", "Slide weights across an image neighborhood."), ("Smoothing", "Reduce noise by averaging nearby pixels."), ("Sharpening", "Enhance high-frequency detail with contrastive kernels.")]),
        ("Edges and gradients", "Detect intensity changes that indicate boundaries.", [("Finite difference", "Approximate image derivatives by neighboring differences."), ("Gradient magnitude", "Combine horizontal and vertical derivatives into edge strength."), ("Nonmaximum suppression", "Thin edges by keeping local maxima along gradient direction.")]),
        ("Morphology and segmentation", "Process binary or region masks.", [("Thresholding", "Separate foreground by intensity criteria."), ("Erosion and dilation", "Shrink or expand binary regions with structuring elements."), ("Connected components", "Group neighboring foreground pixels into objects.")]),
    ]),
    "cv-ml": make_specs("Machine Learning for Vision", "Train models that map images to labels, boxes, or dense predictions.", "supervised-learning", ["gradients", "python"], [
        ("Feature learning", "Replace hand-crafted descriptors with learned representations.", [("Training set", "Pair images with target outputs."), ("Feature hierarchy", "Build low-level to high-level visual features."), ("Transfer learning", "Reuse pretrained visual features for a new task.")]),
        ("Evaluation", "Measure model quality on held-out visual data.", [("Train/test split", "Separate fitting data from evaluation data."), ("Confusion matrix", "Count predicted versus true classes."), ("IoU", "Measure overlap between predicted and target regions.")]),
        ("Overfitting controls", "Improve generalization beyond memorized images.", [("Data augmentation", "Perturb images while preserving labels."), ("Regularization", "Constrain model complexity during training."), ("Validation curve", "Compare train and validation errors across settings.")]),
    ]),
    "cv-recognition": make_specs("Recognition and Detection", "Identify objects and localize them in images.", "cnn", ["probability", "gradients"], [
        ("Classification", "Assign an image or crop to a category.", [("Logit", "Produce an unnormalized class score."), ("Softmax probability", "Normalize logits into class probabilities."), ("Top-k accuracy", "Count whether the true class appears among the k largest scores.")]),
        ("Object detection", "Predict object categories and locations.", [("Bounding box", "Represent object extent with rectangle coordinates."), ("Anchor or proposal", "Generate candidate regions before classification."), ("Nonmaximum suppression", "Remove duplicate boxes with high overlap.")]),
        ("Segmentation", "Assign labels at pixel or region level.", [("Semantic segmentation", "Predict a class for every pixel."), ("Instance segmentation", "Separate object identities within the same class."), ("Mean IoU", "Average intersection-over-union across classes.")]),
    ]),
    "cv-geometry": make_specs("Multi-view Geometry", "Recover spatial relations from multiple images.", None, ["matrix-multiply", "vectors"], [
        ("Homographies", "Map points between views of a plane.", [("Homogeneous coordinates", "Represent points up to scale."), ("Projective transform", "Use a 3x3 matrix to warp image coordinates."), ("RANSAC", "Fit geometry robustly despite outlier matches.")]),
        ("Stereo", "Estimate depth from two calibrated views.", [("Epipolar line", "Constrain corresponding points to a line."), ("Disparity", "Measure horizontal shift related to depth."), ("Triangulation", "Recover 3D position from matching rays.")]),
        ("Optical flow", "Estimate apparent motion between frames.", [("Brightness constancy", "Assume a moving point keeps its intensity."), ("Aperture problem", "Recognize ambiguous motion from local edge evidence."), ("Dense flow field", "Predict a motion vector for each pixel.")]),
    ]),
    "visualization-fundamentals": make_specs("AI Visualization Fundamentals", "Use visual encodings to inspect data, models, and explanations.", None, ["vectors"], [
        ("Visual variables", "Map data attributes to perceivable graphical channels.", [("Position", "Use spatial location as a high-precision channel."), ("Color", "Encode category or magnitude with hue or luminance."), ("Size", "Represent magnitude with area or length while avoiding perceptual distortion.")]),
        ("Interaction", "Support exploration by letting users change views.", [("Filtering", "Hide data outside selected criteria."), ("Brushing and linking", "Connect selections across multiple views."), ("Details on demand", "Reveal precise values after overview navigation.")]),
        ("Task abstraction", "Describe what a user needs to discover or verify.", [("Lookup", "Find a known item or value."), ("Compare", "Judge similarities or differences among items."), ("Summarize", "Understand aggregate patterns rather than individual records.")]),
    ]),
    "explainable-ai": make_specs("Explainable AI Foundations", "Clarify why model explanations are needed and what they can claim.", None, ["probability"], [
        ("Explanation goals", "Match an explanation to a user and decision context.", [("Transparency", "Expose model internals when they are directly understandable."), ("Post-hoc explanation", "Approximate reasons after prediction."), ("Faithfulness", "Ask whether an explanation reflects the model's actual computation.")]),
        ("Model behavior", "Describe global and local decision patterns.", [("Global explanation", "Summarize behavior over many inputs."), ("Local explanation", "Explain one prediction for one input."), ("Counterfactual explanation", "State minimal changes that would alter a prediction.")]),
        ("Human factors", "Account for how people read and trust explanations.", [("Cognitive load", "Limit detail to what users can process."), ("Actionability", "Prefer explanations that support decisions."), ("Misleading simplicity", "Detect explanations that are easy but unfaithful.")]),
    ]),
    "projections": make_specs("Projection-Based Explanation", "Use dimensionality reduction to show high-dimensional data or embeddings.", "pca", ["eigenvectors", "norms"], [
        ("Linear projections", "Map high-dimensional points to fewer axes with linear transforms.", [("PCA direction", "Choose axes of maximum variance."), ("Explained variance", "Quantify retained variability per component."), ("Loading", "Interpret how original features contribute to a component.")]),
        ("Nonlinear embeddings", "Preserve selected neighborhood relations in a low-dimensional display.", [("t-SNE neighborhood", "Model local neighbor probabilities before projection."), ("UMAP graph", "Build a fuzzy neighbor graph before layout."), ("Crowding problem", "Recognize distortion from squeezing high-dimensional neighborhoods into 2D.")]),
        ("Projection reading", "Avoid overclaiming from 2D layouts.", [("Cluster separation", "Treat visible gaps as hypotheses to verify."), ("Distance distortion", "Remember that displayed distances may not match original distances."), ("Stability check", "Compare layouts across seeds or parameters.")]),
    ]),
    "visual-explanations": make_specs("Visual Explanation Techniques", "Show model evidence and uncertainty through visual artifacts.", None, ["gradients", "probability"], [
        ("Attribution maps", "Highlight input regions that influence a prediction.", [("Gradient saliency", "Use input gradients as local sensitivity."), ("Integrated gradients", "Accumulate gradients from a baseline to the input."), ("Occlusion sensitivity", "Measure prediction changes after hiding regions.")]),
        ("Surrogate explanations", "Fit simpler models around complex model behavior.", [("LIME neighborhood", "Sample perturbed inputs near one instance."), ("Local surrogate", "Fit an interpretable model to local predictions."), ("Kernel weighting", "Weight perturbations by closeness to the explained point.")]),
        ("Uncertainty display", "Communicate confidence and ambiguity visually.", [("Confidence interval", "Display a plausible value range."), ("Calibration plot", "Compare predicted probabilities with empirical frequencies."), ("Ensemble disagreement", "Show variation across multiple models.")]),
    ]),
    "generative-ai-vis": make_specs("Generative AI and Visualization", "Use visualization to understand, steer, and critique generative models.", "transformers", ["probability", "attention"], [
        ("Prompt and output inspection", "Analyze how prompts shape generated artifacts.", [("Prompt token", "Treat prompt text as model input units."), ("Output sampling", "Recognize stochastic generation from next-token probabilities."), ("Temperature", "Control randomness by scaling logits before sampling.")]),
        ("Latent space exploration", "Navigate internal generative representations.", [("Latent vector", "Represent hidden generative factors numerically."), ("Interpolation", "Move between latent points to observe smooth semantic changes."), ("Concept direction", "Identify latent directions associated with a semantic attribute.")]),
        ("Evaluation and provenance", "Assess quality, bias, and origin of generated content.", [("Hallucination check", "Verify claims against external evidence."), ("Bias probe", "Compare outputs across sensitive contexts."), ("Watermark or metadata", "Use provenance signals when available.")]),
    ]),
    "dl-history-notation": make_specs("Deep Learning Notation and History", "Place neural-network models in context and read the notation used later.", "mlp", ["vectors", "matrices"], [
        ("Neural computation", "Model a unit as weighted input followed by a nonlinearity.", [("Activation", "Compute a unit output from its preactivation."), ("Weight", "Represent learnable connection strength."), ("Bias", "Shift the activation threshold independently of inputs.")]),
        ("Tensor notation", "Track examples, features, layers, and parameters with symbols.", [("Batch axis", "Index multiple examples together."), ("Feature axis", "Index measured or learned attributes."), ("Parameter tensor", "Store trainable weights in shaped arrays.")]),
        ("Historical motifs", "Connect modern networks to perceptrons and connectionism.", [("Perceptron rule", "Update weights after classification mistakes."), ("Representation learning", "Learn features rather than hand-designing them."), ("Depth", "Stack transformations to build hierarchical representations.")]),
    ]),
    "single-layer": make_specs("Single-Layer Neural Networks", "Map inputs directly to outputs with one trainable layer.", "perceptron", ["dot-product", "derivatives"], [
        ("Linear neuron", "Predict with a weighted sum and optional bias.", [("Affine score", "Compute w^T x + b as a scalar score."), ("Squared loss", "Penalize regression errors quadratically."), ("Closed-form versus iterative fit", "Distinguish analytic least squares from gradient training.")]),
        ("Perceptron", "Classify with a thresholded linear score.", [("Decision boundary", "Interpret w^T x+b=0 as a separating hyperplane."), ("Mistake update", "Adjust weights toward misclassified examples."), ("Linear separability", "Know when a perfect separating hyperplane exists.")]),
        ("Logistic unit", "Convert a linear score into a Bernoulli probability.", [("Sigmoid", "Squash any real-valued score into (0,1)."), ("Log loss", "Penalize confident wrong binary predictions."), ("Odds interpretation", "Read a weight as changing log-odds per feature unit.")]),
    ]),
    "softmax-classification": make_specs("Softmax Classification", "Train multi-class linear models with normalized exponential scores.", "logistic-regression", ["probability", "numerics"], [
        ("Logits", "Represent one unnormalized score per class.", [("Class score vector", "Collect all class scores before normalization."), ("Argmax prediction", "Choose the class with the largest logit."), ("Logit shift invariance", "Know that adding a constant to all logits does not change softmax probabilities.")]),
        ("Softmax", "Normalize exponentiated logits into a categorical distribution.", [("Exponentiation", "Turn score differences into positive ratios."), ("Partition function", "Sum exponentials to normalize probabilities."), ("Temperature", "Scale logits to sharpen or flatten probabilities.")]),
        ("Cross-entropy", "Fit categorical probabilities by minimizing negative log probability of the true class.", [("One-hot target", "Represent the correct class as a unit vector."), ("Negative log likelihood", "Use -log probability assigned to the true class."), ("Softmax gradient", "Use predicted probability minus target as the logit gradient.")]),
    ]),
    "mlp-backprop": make_specs("MLP Forward and Backward Pass", "Compose layers and train them by reverse-mode differentiation.", "backpropagation", ["chain-rule", "matrix-multiply"], [
        ("Forward pass", "Compute layer activations from input to output.", [("Preactivation", "Compute affine input before nonlinearity."), ("Hidden activation", "Apply nonlinearity to create learned features."), ("Output layer", "Map final hidden features to predictions.")]),
        ("Backward pass", "Propagate loss gradients from output back to earlier parameters.", [("Upstream gradient", "Receive derivative of loss with respect to a layer output."), ("Local derivative", "Differentiate the layer operation with respect to inputs and parameters."), ("Gradient accumulation", "Sum contributions when a value feeds multiple downstream paths.")]),
        ("Training loop", "Repeat prediction, loss, gradient, and update steps.", [("Mini-batch", "Estimate gradients from a subset of examples."), ("Parameter update", "Modify weights using optimizer-provided steps."), ("Learning curve", "Track loss over epochs to diagnose training.")]),
    ]),
    "generalization": make_specs("Generalization", "Explain why low training error may or may not transfer to new data.", "bias-variance", ["probability"], [
        ("Risk and empirical risk", "Separate expected loss from measured training loss.", [("Data distribution", "Assume examples are drawn from an underlying distribution."), ("Empirical estimate", "Approximate risk by averaging over a dataset."), ("Generalization gap", "Compare validation loss to training loss.")]),
        ("Bias-variance", "Decompose prediction error into systematic and sample-driven parts.", [("High bias", "Underfit because the model class is too restrictive."), ("High variance", "Overfit because the model changes too much with data."), ("Model complexity", "Control the tradeoff through capacity choices.")]),
        ("Evaluation protocol", "Design measurements that estimate future performance.", [("Validation set", "Tune choices without touching the test set."), ("Cross-validation", "Rotate validation folds to reduce estimate variance."), ("Data leakage", "Avoid using test information during training or preprocessing.")]),
    ]),
    "optimizers": make_specs("Gradient-Based Optimizers", "Turn gradients into parameter updates for neural networks.", "sgd-optimizers", ["gradients", "optimization"], [
        ("Gradient descent", "Update parameters in the negative gradient direction.", [("Step size", "Scale update magnitude by a learning rate."), ("Convergence", "Approach a stationary point through repeated updates."), ("Divergence", "Recognize exploding loss from too-large steps.")]),
        ("Stochastic optimization", "Use noisy mini-batch gradients for scalable learning.", [("SGD noise", "Understand gradient variance from sampled batches."), ("Momentum", "Smooth updates with a velocity term."), ("Batch size effect", "Trade gradient noise against computation and memory.")]),
        ("Adaptive methods", "Rescale updates using gradient statistics.", [("RMSProp accumulator", "Track squared-gradient scale."), ("Adam moments", "Combine momentum and adaptive second moments."), ("Bias correction", "Correct moment estimates early in training.")]),
    ]),
    "cnn": make_specs("Convolutional Neural Networks", "Exploit local spatial structure and weight sharing in images.", "cnn", ["matrix-multiply", "gradients"], [
        ("Convolution layer", "Apply shared kernels over spatial neighborhoods.", [("Kernel", "Learn a small spatial weight pattern."), ("Stride", "Control how far the kernel moves between outputs."), ("Padding", "Add border values to control output size.")]),
        ("Feature maps", "Represent spatial responses of learned filters.", [("Channel", "Store one feature response plane."), ("Receptive field", "Track which input pixels can affect one activation."), ("Hierarchical feature", "Build edges, parts, and objects across layers.")]),
        ("Pooling and architectures", "Reduce spatial resolution and build standard CNN blocks.", [("Max pooling", "Keep the largest local response."), ("LeNet pattern", "Alternate convolution, nonlinearity, and pooling."), ("Parameter count", "Compute trainable weights from kernel and channel dimensions.")]),
    ]),
    "regularization": make_specs("Regularization", "Reduce overfitting by constraining or perturbing training.", "regularization", ["generalization", "optimization"], [
        ("Weight penalties", "Add parameter-size costs to the objective.", [("L2 weight decay", "Penalize squared weights to discourage large parameters."), ("L1 penalty", "Encourage sparse weights through absolute values."), ("Bayesian prior view", "Interpret penalties as log priors over parameters.")]),
        ("Dropout", "Randomly mask activations during training.", [("Dropout mask", "Sample binary gates for units or features."), ("Inverted dropout", "Scale kept activations so expected magnitude is preserved."), ("Inference scaling", "Use deterministic activations or Monte Carlo dropout at test time.")]),
        ("Early stopping and augmentation", "Use training procedure choices to improve validation performance.", [("Patience", "Stop after validation loss fails to improve."), ("Data augmentation", "Generate label-preserving transformed examples."), ("Noise injection", "Improve robustness by perturbing inputs or activations.")]),
    ]),
    "rnn": make_specs("Recurrent Neural Networks", "Process sequences by sharing a transition across time.", "rnn", ["matrix-multiply", "chain-rule"], [
        ("State recurrence", "Update hidden state from current input and previous state.", [("Hidden state", "Carry information from earlier time steps."), ("Shared weights", "Reuse transition parameters at every time step."), ("Unrolled graph", "View recurrence as a deep computation graph over time.")]),
        ("Sequence tasks", "Map variable-length sequences to outputs.", [("Many-to-one", "Produce one output after reading a sequence."), ("Many-to-many", "Produce an output at each time step."), ("Teacher forcing", "Feed ground-truth previous tokens during training.")]),
        ("BPTT", "Train recurrent networks by backpropagating through time.", [("Temporal gradient path", "Multiply derivatives across time steps."), ("Vanishing gradient", "Lose signal when repeated derivatives are small."), ("Exploding gradient", "Destabilize training when repeated derivatives are large.")]),
    ]),
    "lstm": make_specs("Long Short-Term Memory", "Use gated memory cells to preserve information over long sequences.", "lstm", ["rnn", "chain-rule"], [
        ("Cell state", "Maintain a nearly linear memory path across time.", [("Constant error carousel", "Preserve gradient flow through self-connection."), ("Memory content", "Store information separately from exposed hidden output."), ("State initialization", "Choose initial hidden and cell states.")]),
        ("Gates", "Control write, keep, and expose operations with sigmoids.", [("Input gate", "Regulate how much candidate content enters memory."), ("Forget gate", "Regulate how much previous memory is retained."), ("Output gate", "Regulate how much memory is exposed as hidden state.")]),
        ("Variants and applications", "Adapt LSTM structure for sequence domains.", [("Peephole connection", "Let gates inspect cell state."), ("Bidirectional LSTM", "Process sequences in forward and backward directions."), ("Conv-LSTM", "Replace dense operations with convolutions for image sequences.")]),
    ]),
    "attention": [
        spec("Attention", "Compute context-dependent weighted combinations instead of compressing everything into a fixed vector.", "attention", ["rnn", "softmax"], [
            spec("Motivation", "Explain why encoder-decoder RNNs need content-dependent access to source states.", children=[
                spec("Fixed-length bottleneck", "Recognize loss of source detail when one vector must summarize a whole sequence."),
                spec("Alignment", "Associate each output step with relevant input positions."),
                spec("Context vector", "Build a decoder-specific summary from aligned source information."),
            ]),
            spec("Queries, Keys, and Values", "Separate what is being looked for, what is being matched, and what is returned.", children=[
                spec("Query projection W_Q", "Map the current token or decoder state into a query vector."),
                spec("Key projection W_K", "Map candidate source positions into comparable key vectors."),
                spec("Value projection W_V", "Map candidate positions into value vectors that will be averaged."),
                spec("Dimensions d_model, d_k, d_v", "Track model, key/query, and value dimensions through attention."),
            ]),
            spec("Scoring", "Turn query-key compatibility into unnormalized attention logits.", children=[
                spec("Dot-product score", "Compute compatibility as q dot k.", children=[
                    spec("Component alignment", "Interpret large scores as strong query-key alignment."),
                    spec("Matrix form QK^T", "Compute all query-key scores as one matrix multiplication."),
                ]),
                spec("Scaled dot product", "Divide q dot k by sqrt(d_k) before softmax.", children=[
                    spec("Variance grows with d_k", "Explain why summing more random components makes raw dot products larger."),
                    spec("Softmax saturation", "Recognize that huge logits make softmax nearly one-hot and gradients small."),
                    spec("Scale by sqrt(d_k)", "Use the square-root dimension factor to keep logits in a useful range."),
                ]),
                spec("Additive Bahdanau score", "Use a learned small network to score decoder state and encoder state pairs.", children=[
                    spec("Concatenate or combine states", "Feed source and target state information into a scoring network."),
                    spec("Learned compatibility vector", "Project the hidden scoring representation to one scalar logit."),
                ]),
            ]),
            spec("Softmax Normalisation", "Convert scores into nonnegative weights that sum to one.", children=[
                spec("Attention weights", "Interpret softmax outputs as a distribution over positions."),
                spec("Temperature", "Sharpen or flatten the attention distribution by scaling logits."),
                spec("Numerical stability", "Subtract the maximum logit before exponentiating."),
            ]),
            spec("Weighted Sum of Values", "Produce the attention output as a convex combination of value vectors.", children=[
                spec("Value weighting", "Multiply each value vector by its attention weight."),
                spec("Output shape", "Preserve one value dimension vector per query position."),
                spec("Soft lookup interpretation", "Read attention as differentiable retrieval from a memory table."),
            ]),
            spec("Masking", "Prevent attention to positions that should be unavailable.", children=[
                spec("Padding mask", "Block padded tokens from receiving probability mass."),
                spec("Causal mask", "Block future tokens in autoregressive decoding."),
                spec("Minus infinity logits", "Add a very negative value before softmax to force near-zero probability."),
            ]),
            spec("Self- and Cross-Attention", "Distinguish attention within one sequence from attention over another sequence.", children=[
                spec("Self-attention", "Use the same sequence to produce queries, keys, and values."),
                spec("Cross-attention", "Use decoder queries with encoder keys and values."),
                spec("Permutation sensitivity need", "Recognize that attention needs positional information to distinguish order."),
            ]),
            spec("Multi-Head Attention", "Run several attention operations in parallel and combine them.", children=[
                spec("Head splitting", "Partition projected features into h separate heads."),
                spec("Per-head projections", "Learn separate W_Q, W_K, and W_V matrices per head or equivalent packed matrices."),
                spec("Concatenation", "Join head outputs along the feature dimension."),
                spec("Output projection W_O", "Mix concatenated head information back into model dimension."),
                spec("Why multiple heads", "Allow different heads to focus on different relations or positions."),
            ]),
            spec("Complexity", "Account for the computational and memory cost of attention.", children=[
                spec("Pairwise score matrix", "Form an n by n matrix for self-attention over n tokens."),
                spec("O(n squared) length cost", "Recognize sequence length as the quadratic bottleneck."),
                spec("Memory bottleneck", "Store attention probabilities or logits during training."),
            ]),
        ])
    ],
    "transformer": make_specs("Transformer Architecture", "Build sequence models from attention, feed-forward blocks, residuals, and normalization.", "transformers", ["attention", "matrix-multiply"], [
        ("Encoder block", "Transform a source sequence with self-attention and an MLP.", [("Self-attention sublayer", "Let every token gather information from other source tokens."), ("Position-wise MLP", "Apply the same feed-forward network independently at each position."), ("Residual connection", "Add sublayer input to sublayer output to ease optimization.")]),
        ("Decoder block", "Generate tokens with masked self-attention and optional cross-attention.", [("Masked self-attention", "Prevent a position from seeing future target tokens."), ("Encoder-decoder attention", "Attend from decoder states to encoded source states."), ("Autoregressive factorization", "Predict each next token conditioned on previous tokens.")]),
        ("Positional information", "Inject order into an otherwise permutation-equivariant attention stack.", [("Sinusoidal encoding", "Add deterministic sine/cosine position vectors."), ("Learned positional embedding", "Learn a vector for each position index."), ("Relative position idea", "Represent offsets between tokens rather than absolute positions.")]),
        ("Training and output", "Convert hidden states into token probabilities.", [("Layer normalization", "Normalize features to stabilize deep stacks."), ("Vocabulary projection", "Map hidden states to logits over tokens."), ("Sampling choices", "Use greedy, temperature, top-k, or nucleus sampling at generation time.")]),
    ]),
    "llm-architectures": make_specs("Modern LLM Architectures", "Compare transformer variants used in recent large language models.", "transformers", ["attention", "softmax"], [
        ("Pretraining objectives", "Define self-supervised signals for language models.", [("Causal language modeling", "Predict the next token from previous tokens."), ("Masked language modeling", "Predict hidden tokens from bidirectional context."), ("Instruction tuning", "Fine-tune models to follow prompt-response examples.")]),
        ("Attention variants", "Reduce or restructure attention cost.", [("Multi-query attention", "Share keys and values across query heads."), ("Grouped-query attention", "Share keys and values within head groups."), ("Sliding-window attention", "Restrict each token to a local context window.")]),
        ("Mixture of experts", "Increase capacity with sparsely activated feed-forward experts.", [("Router", "Choose which experts process a token."), ("Top-k expert selection", "Activate only a small number of experts per token."), ("Load balancing", "Encourage tokens to distribute across experts.")]),
    ]),
    "linear-attention": make_specs("Linear Attention and Outer Product Memories", "Replace quadratic pairwise attention with recurrent or kernelized memory updates.", "attention", ["matrix-multiply", "rnn"], [
        ("Associative memory", "Store key-value information in an outer-product matrix.", [("Outer product update", "Write a key-value pair as k v^T or related memory update."), ("Retrieval", "Read values by multiplying memory with a query."), ("Capacity interference", "Recognize collisions when many associations share a memory.")]),
        ("Kernelized attention", "Rewrite softmax-like attention using feature maps.", [("Positive feature map", "Map queries and keys into nonnegative features."), ("Prefix sums", "Accumulate key-value statistics over positions."), ("Linear sequence cost", "Process tokens with O(n) memory updates rather than O(n^2) score matrices.")]),
        ("Comparison with transformers", "Understand when linear attention helps or hurts.", [("Long-context advantage", "Reduce cost for very long sequences."), ("Expressivity tradeoff", "Lose exact pairwise softmax interactions."), ("Causal streaming", "Update memory incrementally for online inference.")]),
    ]),
    "mamba": make_specs("Mamba and State Space Models", "Model long sequences with selective state updates instead of explicit attention matrices.", None, ["rnn", "matrix-multiply"], [
        ("State space model", "Update a latent state with input-dependent dynamics.", [("State transition", "Move state forward through a learned linear dynamics operator."), ("Input projection", "Inject current token information into the state."), ("Output projection", "Read hidden state into model features.")]),
        ("Selectivity", "Make state updates depend on the current input.", [("Input-dependent parameters", "Generate update coefficients from token features."), ("Gating", "Control how much information enters or leaves state."), ("Content-aware memory", "Store or forget information based on token content.")]),
        ("Hardware-aware scan", "Compute recurrent-looking updates efficiently on parallel hardware.", [("Associative scan", "Parallelize structured recurrences."), ("Linear-time sequence processing", "Scale compute linearly with sequence length."), ("Inference cache", "Carry compact state instead of a growing key-value cache.")]),
    ]),
    "xlstm": make_specs("xLSTM", "Extend LSTM ideas with modern gating, memory, and scaling strategies.", "lstm", ["lstm", "matrix-multiply"], [
        ("sLSTM", "Use scalar memory with exponential gating and stabilization.", [("Exponential gate", "Use positive gates with normalization for stable memory control."), ("Memory mixing", "Combine previous memory and new candidate in a normalized way."), ("State tracking", "Preserve discrete or formal-language state over long horizons.")]),
        ("mLSTM", "Use matrix memory to store key-value associations.", [("Matrix memory", "Represent memory as a matrix rather than a scalar cell per unit."), ("Covariance update", "Accumulate associative information through matrix updates."), ("Parallelizable recurrence", "Train sequence recurrences efficiently with scan-style computation.")]),
        ("Applications and scaling", "Compare xLSTM with transformer alternatives.", [("Language modeling perplexity", "Evaluate token prediction quality."), ("Vision-LSTM", "Apply recurrent memory blocks to visual tasks."), ("Inference efficiency", "Relate recurrent state size to deployment constraints.")]),
    ]),
    "generative-models": make_specs("Deep Generative Models", "Learn distributions that can synthesize or reconstruct data.", "vae", ["probability", "gradients"], [
        ("Variational autoencoders", "Train latent-variable models with an encoder, decoder, and ELBO.", [("Encoder distribution", "Map data to an approximate posterior over latents."), ("Reparameterization trick", "Express latent samples as differentiable functions of noise and parameters."), ("KL regularizer", "Pull approximate posterior toward the prior.")]),
        ("Diffusion models", "Generate data by learning to reverse gradual noise corruption.", [("Forward noising process", "Add noise over a sequence of time steps."), ("Reverse denoising process", "Predict a cleaner sample from a noisy one."), ("Noise schedule", "Control signal-to-noise ratio across diffusion time.")]),
        ("GANs and adversarial training", "Train a generator against a discriminator signal.", [("Generator", "Map random noise to synthetic data."), ("Discriminator", "Distinguish real from generated samples."), ("Minimax objective", "Optimize competing losses for generator and discriminator.")]),
    ]),
    "assignment-programming": make_specs("Implementation Practice", "Translate mathematical models into working notebooks and checked submissions.", "python-numpy", ["python", "autograd"], [
        ("Notebook workflow", "Organize experiments in executable cells.", [("Cell state", "Track values created by previous cells."), ("Reproducibility", "Set seeds and rerun notebooks from a clean kernel."), ("Submission artifact", "Provide the exact file requested by the exercise.")]),
        ("Numerical implementation", "Turn formulas into array code.", [("Shape debugging", "Print or assert tensor dimensions at key steps."), ("Vectorization", "Replace slow loops with array operations where appropriate."), ("Unit test", "Check small known cases before scaling up.")]),
        ("Experiment reporting", "Communicate results and assumptions.", [("Metric table", "Report losses or scores consistently."), ("Plot", "Visualize training curves or model outputs."), ("Interpretation", "Explain what the result shows about the method.")]),
    ]),
}


CATEGORY_RULES = [
    ("gdpr", ["gdpr", "data protection", "personal data", "profiling"]),
    ("ai-law-liability", ["liability", "damage", "fault", "product liability"]),
    ("law-basics", ["basics of law", "legal", "law"]),
    ("causality", ["causal", "intervention", "counterfactual"]),
    ("probabilistic-programming", ["probabilistic programming", "pyro", "stan"]),
    ("structure-learning", ["structure learning", "score-based", "constraint-based"]),
    ("parameter-learning", ["parameter learning", "em algorithm", "dirichlet"]),
    ("approximate-inference", ["approximate inference", "sampling", "mcmc", "gibbs", "variational"]),
    ("exact-inference", ["exact inference", "variable elimination", "junction tree"]),
    ("bayesian-networks", ["bayes net", "bayesian network", "markov blanket", "d-separation"]),
    ("probability-foundations", ["probability", "random variable", "conditional independence"]),
    ("cv-geometry", ["homography", "stereo", "optical flow", "multi-view", "epipolar"]),
    ("cv-recognition", ["recognition", "detection", "segmentation", "classification"]),
    ("cv-image-processing", ["image processing", "filter", "edge", "morphology"]),
    ("cv-cameras", ["capturing", "camera", "sensor", "image formation"]),
    ("cv-ml", ["machine learning", "training", "validation"]),
    ("generative-ai-vis", ["generative ai", "prompt", "latent space"]),
    ("visual-explanations", ["visual explanation", "saliency", "lime", "attribution", "uncertainty"]),
    ("projections", ["projection", "pca", "tsne", "t-sne", "umap"]),
    ("explainable-ai", ["explain", "xai", "interpretability"]),
    ("visualization-fundamentals", ["visualization", "visualisation", "visual analytics"]),
    ("generative-models", ["vae", "variational", "diffusion", "gan", "generative modeling"]),
    ("regularization", ["regularization", "dropout", "weight decay", "early stopping"]),
    ("cnn", ["cnn", "convolution", "pooling", "lenet"]),
    ("optimizers", ["optimizer", "gradient descent", "adam", "momentum"]),
    ("generalization", ["generalization", "bias", "variance", "risk"]),
    ("mlp-backprop", ["backprop", "backward pass", "multi-layer", "mlp"]),
    ("softmax-classification", ["softmax", "logistic regression", "cross-entropy"]),
    ("single-layer", ["single-layer", "perceptron", "linear neuron"]),
    ("dl-history-notation", ["history", "notation", "neural network"]),
    ("xlstm", ["xlstm", "slstm", "mlstm"]),
    ("mamba", ["mamba", "state space", "ssm"]),
    ("linear-attention", ["linear attention", "outer product memories", "kernelized attention"]),
    ("llm-architectures", ["llm", "bert", "gpt", "mixture of experts", "grouped-query"]),
    ("transformer", ["transformer", "positional", "encoder-decoder"]),
    ("attention", ["attention", "query", "key", "value", "bahdanau", "multi-head"]),
    ("lstm", ["lstm", "long short-term", "cell state", "forget gate"]),
    ("rnn", ["recurrent", "rnn", "bptt", "sequence"]),
    ("assignment-programming", ["assignment", "exercise", "notebook", "implementation"]),
]


def topic_id(course_slug, session_slug, path):
    return f"{course_slug}/{session_slug}/{'/'.join(slugify(p) for p in path)}"


def build_topic_tree(course_slug, session_slug, specs, pages, existing_ids, parent_id=None, path_prefix=None):
    path_prefix = path_prefix or []
    result = []
    for item in specs:
        path = path_prefix + [item["name"]]
        base_id = topic_id(course_slug, session_slug, path)
        unique_id = base_id
        n = 2
        while unique_id in existing_ids:
            unique_id = f"{base_id}-{n}"
            n += 1
        existing_ids.add(unique_id)
        prereqs = []
        if parent_id:
            prereqs.append(parent_id)
        for key in item.get("prereq_keys", []):
            fid = FOUNDATION_IDS.get(key)
            if fid:
                prereqs.append(fid)
        node = {
            "id": unique_id,
            "name": item["name"],
            "summary": item["summary"],
            "pages": pages,
            "ontology": item.get("ontology"),
            "prereqs": sorted(dict.fromkeys(prereqs)),
            "children": build_topic_tree(course_slug, session_slug, item.get("children", []), pages, existing_ids, unique_id, path),
        }
        result.append(node)
    return result


def foundation_sessions():
    sessions = []
    existing = set()
    for area, specs in FOUNDATIONS.items():
        session_slug = slugify(area)
        topics = build_topic_tree("foundations", session_slug, specs, None, existing)
        # Force stable ids matching FOUNDATION_IDS by removing duplicated area segment for roots.
        def rewrite(nodes):
            for node in nodes:
                old = node["id"]
                parts = old.split("/")
                if len(parts) >= 3:
                    node["id"] = f"foundations/{session_slug}/{slugify(node['name'])}"
                for child in node["children"]:
                    child["prereqs"] = [node["id"] if p == old else p for p in child["prereqs"]]
                rewrite(node["children"])
        rewrite(topics)
        sessions.append({
            "id": f"foundations-{session_slug}",
            "name": area,
            "source": None,
            "topics": topics,
        })
    return sessions


def category_score(blob, keywords):
    score = 0
    for kw in keywords:
        score += blob.count(kw)
    return score


def choose_categories(course_name, session_name, file_name, text):
    blob = f"{course_name} {session_name} {file_name} {text[:12000]}".lower()
    file_lower = file_name.lower()
    session_lower = session_name.lower()
    if "lstm" in course_name.lower() and "lstm_small" in file_lower:
        return ["rnn", "lstm", "attention", "transformer"]
    if "lstm" in course_name.lower() and "script_small" in file_lower:
        return ["llm-architectures", "mamba", "xlstm"]
    if "lstm" in course_name.lower() and "lecture_notes" in file_lower:
        return []
    if "deep_learning_and_neural_networks" in file_lower:
        return []
    if "chap4" in file_lower or "basics" in file_lower and "deep learning" in course_name.lower():
        return ["single-layer", "softmax-classification", "mlp-backprop"]
    if "chapter6" in file_lower or "cnns" in file_lower:
        return ["cnn", "cv-recognition"]
    if "chapter7" in file_lower:
        return ["optimizers"]
    if "chapter8" in file_lower:
        return ["regularization", "generalization"]
    if "a4" in file_lower and "advanced" in course_name.lower():
        return ["generative-models", "assignment-programming"]
    if "assignment" in session_lower or file_lower.endswith(".ipynb"):
        cats = []
        if any(k in blob for k in ["diffusion", "vae", "variational"]):
            cats.append("generative-models")
        elif "lstm" in blob:
            cats.append("lstm")
        elif "rnn" in blob or "recurrent" in blob:
            cats.append("rnn")
        elif "transformer" in blob:
            cats.append("transformer")
        if not cats:
            cats.append("assignment-programming")
        return list(dict.fromkeys(cats))[:1]
    scored = []
    for cat, keywords in CATEGORY_RULES:
        score = category_score(blob, keywords)
        if score:
            if any(kw in session_lower or kw in file_lower for kw in keywords):
                score += 10
            scored.append((score, cat))
    scored.sort(reverse=True)
    cats = [cat for _, cat in scored]
    if "probabilistic models" in course_name.lower() and not cats:
        cats = ["probability-foundations", "bayesian-networks"]
    if "computer vision" in course_name.lower() and not cats:
        cats = ["cv-cameras", "cv-image-processing"]
    if "visualization" in course_name.lower() and not cats:
        cats = ["visualization-fundamentals", "explainable-ai"]
    if "deep learning" in course_name.lower() and not cats:
        cats = ["dl-history-notation", "mlp-backprop"]
    if not cats and any(x in blob for x in ["exam", "zoom", "recording", "transcript"]):
        return []
    if not cats:
        cats = ["assignment-programming"]
    limit = 1
    return list(dict.fromkeys(cats))[:limit]


def walk_topics(nodes):
    for node in nodes:
        yield node
        yield from walk_topics(node["children"])


def part_for_activity(kind, combined, activity_type):
    if combined:
        return "UE" if activity_type in {"assign", "quiz", "checkmark"} else "VL"
    return kind


def summarize_assignment(detail, activity, section_name):
    bits = [
        clean_ws(activity.get("description")),
        clean_ws(detail.get("intro")),
        clean_ws(detail.get("content")),
    ]
    text = next((b for b in bits if b), "")
    if text:
        text = text[:260].rstrip()
        return text if text.endswith(".") else text + "."
    return f"Practice item for {clean_ws(section_name) or clean_ws(activity.get('name'))}, linked to the relevant session concepts."


def due_text(dates):
    if not dates:
        return ""
    for key in ["Due", "Fällig", "Closed", "Geschlossen"]:
        if key in dates:
            return dates[key]
    return "; ".join(f"{k}: {v}" for k, v in dates.items())


def status_text(status):
    if not status:
        return ""
    preferred = ["Submission status", "Abgabestatus", "Grading status", "Bewertungsstatus", "Time remaining", "Verbleibende Zeit"]
    vals = [status[k] for k in preferred if k in status]
    return "; ".join(clean_ws(v) for v in vals if v) or clean_ws(json.dumps(status, ensure_ascii=False))


def build_courses():
    courses_json = read_json(ROOT / "data" / "moodle" / "courses.json")
    details = read_json(ROOT / "data" / "moodle" / "details.json")["activities"]
    grouped = defaultdict(list)
    for course in courses_json["courses"]:
        grouped[strip_course_name(course["fullname"])].append(course)

    result = [{
        "name": "Foundations",
        "parts": [{
            "type": "VL",
            "moodle_url": None,
            "sessions": foundation_sessions(),
            "assignments": [],
        }],
    }]

    all_existing_ids = {node["id"] for session in result[0]["parts"][0]["sessions"] for node in walk_topics(session["topics"])}

    for subject in sorted(grouped):
        course_slug = slugify(subject)
        parts = {
            "VL": {"type": "VL", "moodle_url": None, "sessions": [], "assignments": []},
            "UE": {"type": "UE", "moodle_url": None, "sessions": [], "assignments": []},
        }
        has_part = {"VL": False, "UE": False}
        topic_roots_by_part = {"VL": [], "UE": []}
        assignment_sources = []

        for moodle_course in sorted(grouped[subject], key=lambda c: c["id"]):
            kind = course_kind(moodle_course["fullname"])
            combined = kind == "VL/UE"
            target_kinds = ["VL", "UE"] if combined else [kind]
            for target in target_kinds:
                has_part[target] = True
                if not parts[target]["moodle_url"]:
                    parts[target]["moodle_url"] = moodle_course.get("url")

            session_index = 1
            for section in moodle_course.get("sections", []):
                section_name = section.get("name", "")
                for activity in section.get("activities", []):
                    activity_type = activity.get("type")
                    url = activity.get("url") or ""
                    detail = details.get(url, {})
                    target = part_for_activity("VL" if kind == "VL/UE" else kind, combined, activity_type)
                    if activity_type in {"assign", "quiz", "checkmark"}:
                        assignment_sources.append((target, moodle_course, section, activity, detail))
                        continue
                    if activity_type not in {"resource", "folder", "url"}:
                        continue
                    files = detail.get("files", [])
                    if not files and activity_type == "url":
                        continue
                    for file in files:
                        file_name = file.get("name") or Path(file.get("path", "")).name
                        if any(x in file_name.lower() for x in ["recording", ".vtt", "transcript"]):
                            continue
                        session_name = short_session_name(section, activity, session_index)
                        pages = None
                        if file.get("pages"):
                            pages = f"1-{file['pages']}"
                        source = {"deck": file_name, "pages": pages} if file_name else None
                        text_path = file.get("text_path") or file.get("path")
                        text = first_text(ROOT / text_path) if text_path else ""
                        cats = choose_categories(subject, session_name, file_name, text)
                        session_slug = slugify(f"{session_index:02d}-{session_name}-{file_name}")
                        topics = []
                        for cat in cats:
                            topics.extend(build_topic_tree(course_slug, session_slug, CATEGORY_LIBRARY[cat], pages, all_existing_ids))
                        for root_topic in topics:
                            topic_roots_by_part[target].append(root_topic["id"])
                        parts[target]["sessions"].append({
                            "id": f"{course_slug}-{target.lower()}-{session_index:02d}",
                            "name": session_name,
                            "source": source,
                            "topics": topics,
                        })
                        session_index += 1

        for target, _moodle_course, section, activity, detail in assignment_sources:
            roots = topic_roots_by_part[target] or topic_roots_by_part["VL"] or [
                "foundations/programming/python-arrays",
                "foundations/calculus/gradients",
            ]
            requires = roots[:4]
            aid = f"{course_slug}-{target.lower()}-{slugify(activity.get('name') or 'assignment')}"
            base = aid
            n = 2
            existing_assignments = {a["id"] for p in parts.values() for a in p["assignments"]}
            while aid in existing_assignments:
                aid = f"{base}-{n}"
                n += 1
            kind = activity.get("type")
            summary = summarize_assignment(detail, activity, section.get("name", ""))
            task_name = clean_ws(activity.get("name")) or clean_ws(section.get("name")) or "Complete activity"
            parts[target]["assignments"].append({
                "id": aid,
                "name": task_name,
                "kind": kind,
                "due": due_text(detail.get("dates", {})),
                "status": status_text(detail.get("status", {})),
                "url": activity.get("url"),
                "summary": summary,
                "tasks": [{"name": task_name, "requires": requires[:3]}],
                "requires": requires,
            })

        ordered_parts = [parts[p] for p in ["VL", "UE"] if has_part[p]]
        result.append({"name": subject, "parts": ordered_parts})
    return result


def validate(payload, js_text):
    errors = []
    exact = f'window.SPLITS = window.SPLITS || {{}};\nwindow.SPLITS["{SLUG}"] = '
    if not js_text.startswith(exact) or not js_text.rstrip().endswith(";"):
        errors.append("JS wrapper does not match required header/terminator")

    ids = {}
    prereq_edges = []
    leaves = 0
    max_depth = 0

    def visit(node, depth):
        nonlocal leaves, max_depth
        if node["id"] in ids:
            errors.append(f"duplicate topic id {node['id']}")
        ids[node["id"]] = node
        max_depth = max(max_depth, depth)
        if not node["children"]:
            leaves += 1
        for prereq in node.get("prereqs", []):
            prereq_edges.append((prereq, node["id"]))
        for child in node["children"]:
            visit(child, depth + 1)

    session_count = 0
    assignment_count = 0
    for course in payload["courses"]:
        if not course.get("parts"):
            errors.append(f"course without parts: {course['name']}")
        for part in course["parts"]:
            if part["type"] not in {"VL", "UE"}:
                errors.append(f"bad part type {part['type']}")
            for session in part["sessions"]:
                session_count += 1
                for topic in session["topics"]:
                    visit(topic, 1)
            for assignment in part["assignments"]:
                assignment_count += 1
                for req in assignment.get("requires", []):
                    prereq_edges.append((req, assignment["id"]))
                for task in assignment.get("tasks", []):
                    for req in task.get("requires", []):
                        prereq_edges.append((req, assignment["id"]))

    for prereq, target in prereq_edges:
        if target in ids and prereq not in ids:
            errors.append(f"unknown prereq {prereq} -> {target}")
        if target not in ids and prereq not in ids:
            errors.append(f"unknown assignment require {prereq} -> {target}")

    graph = defaultdict(list)
    for prereq, target in prereq_edges:
        if prereq in ids and target in ids:
            graph[prereq].append(target)
    visiting, visited = set(), set()

    def dfs(node_id):
        if node_id in visiting:
            errors.append(f"cycle at {node_id}")
            return
        if node_id in visited:
            return
        visiting.add(node_id)
        for nxt in graph[node_id]:
            dfs(nxt)
        visiting.remove(node_id)
        visited.add(node_id)

    for node_id in ids:
        dfs(node_id)

    stats = {
        "courses": len(payload["courses"]),
        "sessions": session_count,
        "topics": len(ids),
        "leaves": leaves,
        "max_depth": max_depth,
        "assignments": assignment_count,
        "prereq_edges": len([e for e in prereq_edges if e[0] in ids]),
    }
    if errors:
        raise SystemExit("VALIDATION FAILED\n" + "\n".join(errors[:50]))
    return stats, ids


def print_tree(node, indent=0):
    lines = ["  " * indent + f"- {node['name']} ({node['id']})"]
    for child in node["children"]:
        lines.extend(print_tree(child, indent + 1))
    return lines


def main():
    payload = {
        "name": NAME,
        "about": ABOUT,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "courses": build_courses(),
    }
    js_text = (
        'window.SPLITS = window.SPLITS || {};\n'
        f'window.SPLITS["{SLUG}"] = '
        + json.dumps(payload, ensure_ascii=False, indent=2)
        + ";\n"
    )
    OUT.write_text(js_text, encoding="utf-8")
    stats, ids = validate(payload, js_text)
    attention = next(
        node for node in ids.values()
        if node["name"] == "Attention" and node["id"].startswith("lstm-and-transformers/")
    )
    print("VALID atomic split")
    print(json.dumps(stats, indent=2))
    print("ATTENTION SUBTREE")
    print("\n".join(print_tree(attention)))


if __name__ == "__main__":
    main()
