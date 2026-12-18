# Graph UI Tools Research

EinsteinML needs an offline, double-clickable knowledge-map UI for a hierarchy of study program -> module -> course -> lecture type -> lecture/session -> topic -> atomic concept, plus prerequisite edges, assignment requirements, mastery coloring, and jumps into quiz/tutor flows. The current constraint is strong: a view should open from `file://` on a user's PC without a server, so any browser library must be vendorable as local JS or bundled into one static file.

## Verification Pass

Checked with the Olostep scraper on Dec 18, 2026, plus BundlePhobia/npm metadata where noted. Verified current package pages for Cytoscape (`3.35.1`, published 9 days ago), `@xyflow/react` (`13.1.0`, published 8 days ago), `elkjs` (`0.12.2`, published 23 days ago), sigma (`4.1.2`, published a day ago), vis-network (`10.1.7`, published 9 days ago), force-graph (`1.52.1`, published 21 days ago), 3d-force-graph (`1.81.0`, published a day ago), d3-hierarchy (`3.1.3`, published 2 months ago), Mermaid (`13.0.0`, published 2 days ago), TiddlyWiki (`5.4.1`, published 5 months ago), markmap CLI (`0.18.13`, published a month ago, deprecated in favor of `@markmap/*`), and genanki (`0.13.1`). Verified official pages for Obsidian licensing, JSON Canvas spec, H5P licensing, H5P single-bundle exporter, and GitHub repo license summaries for Logseq, Foam, Dendron, and Quartz. Exact desktop-app bundle sizes, VS Code extension sizes, and GitHub release dates for Obsidian, Logseq, Foam, Dendron, and Quartz were not checked.

## Comparison

Fit scores: High = natural fit, Med = usable with modeling/UI work, Low = poor or indirect fit. Size is approximate minified/gzipped or offline bundle size where available.

| Tool | Solves for us | Offline / `file://` / vendorable | License | Integration effort | Hierarchy drill-down | Prereq DAG | Mastery overlay | Quiz/tutor links |
|---|---|---|---|---|---|---|---|---|
| [Obsidian](https://obsidian.md/) | Generated vault of Markdown concept notes, backlinks, graph, Canvas, plugins | Works offline as installed desktop app; vault is files; not a vendorable web lib | App free for all use, proprietary terms; [JSON Canvas](https://jsoncanvas.org/) MIT; many plugins MIT | Low for export, high to make our app feel native inside it | Med | Med | Med via frontmatter/CSS/plugins | Med via links/URI/plugin conventions |
| [Logseq](https://github.com/logseq/logseq) | Local-first outliner graph with backlinks and built-in cards | Works offline as installed app over Markdown/Org or DB graph; not a file-only web export | AGPL-3.0 | Med; generated Markdown/Org works, UX is block-oriented | Med | Med | Med via properties/tags | Med via links/cards |
| [TiddlyWiki](https://tiddlywiki.com/) | Single-file browsable wiki with tiddlers, tags, plugins | Excellent: one HTML file, no dependencies; can embed plugins/data | BSD | Med; generate tiddlers and optional graph plugin | High | Med | High via fields/classes/macros | High via local links/buttons |
| [Foam](https://github.com/foambubble/foam) / [Dendron](https://github.com/dendronhq/dendron) | VS Code Markdown knowledge base with wikilinks, backlinks, graph | Offline as VS Code extensions; not target-user `file://` UI | Foam MIT; Dendron Apache-2.0, maintenance-only | Low export, poor end-user fit unless users use VS Code | Med | Low-Med | Low-Med | Low-Med |
| [Quartz](https://quartz.jzhao.xyz/) | Publish generated Obsidian-style vault as static website with backlinks, search, graph | Static output; best hosted or opened as built files; graph may need locally vendored assets | MIT | Med; requires Node build step, good as export pipeline | Med | Med | Med via frontmatter/CSS | Med via links |
| [markmap](https://markmap.js.org/) | Markdown hierarchy -> interactive foldable mind map | Excellent: current docs support one offline HTML; old `markmap-cli` npm package is deprecated in favor of `@markmap/*` | MIT | Low | High | Low | Med via style/text | Med via links |
| [Cytoscape.js + dagre/elk/cola/expand-collapse](https://js.cytoscape.org/) | Rich graph renderer with compound nodes, graph algorithms, DAG layouts, expand/collapse | Excellent: plain script tags, no server; Cytoscape about ~139 KB gzipped; add extensions/ELK as needed | MIT for Cytoscape and listed extensions; `elkjs` EPL-2.0 or GPL-3.0-or-later | Low-Med because we already use Cytoscape | High with compound nodes/expand-collapse | High with dagre/ELK | High via stylesheet/data classes | High via click handlers |
| [sigma.js + graphology](https://www.sigmajs.org/) | Very large interactive 2D network exploration | Good: UMD bundles work offline; sigma ~96 KB gzipped plus graphology | MIT | Med; needs external layout/precomputed positions | Low | Med | High | High |
| [vis-network](https://github.com/visjs/vis-network) | Simple canvas graph with physics, hierarchical layout, clustering | Excellent: standalone UMD, ~116 KB gzipped; inlined single-file examples common | Apache-2.0 or MIT | Low | Med | Med-High | High | High |
| [force-graph / 3d-force-graph](https://github.com/vasturiano/force-graph) | Attractive force-directed 2D/3D concept graph | Good: local dist file works; 2D ~75 KB gzipped, 3D ~417 KB gzipped / ~1.3 MB dist | MIT | Low-Med | Low-Med | Med | High | High |
| [React Flow / xyflow + elkjs](https://reactflow.dev/) | React-native node editor/diagram with draggable nodes and custom components | Good in Vite build; `@xyflow/react` ~88 KB gzipped plus React; `elkjs` ~438 KB gzipped | React Flow MIT; `elkjs` EPL-2.0 or GPL-3.0-or-later | Med-High; needs app build, state model, layout pipeline | Med | High | High | High |
| [D3 hierarchy](https://d3js.org/d3-hierarchy) | Collapsible tree, indented tree, sunburst, icicle, treemap | Excellent: `d3-hierarchy` ~5.6 KB gzipped, vendorable UMD/ESM | ISC | Low-Med | High | Low | High | High |
| [Mermaid](https://mermaid.js.org/) | Declarative diagrams from text | Good if vendoring `mermaid.min.js`; standalone bundle can be large (~1.1-2.5 MB depending version) | MIT | Low for static diagrams, high for rich interaction | Low-Med | Med | Low-Med | Low |
| [JSON Canvas](https://jsoncanvas.org/spec/1.0/) | Open interchange/export format for spatial concept boards | File format, not renderer; opens in Obsidian and other tools | MIT | Low for export | Med | Med | Med via colors/text | Med via file/link nodes |
| [Anki/APKG via genanki](https://pypi.org/project/genanki/) | Spaced-repetition deck export from concepts/quizzes | Offline `.apkg` imported into installed Anki; not graph UI | genanki MIT; Anki ecosystem separate | Low for backend/export script | Low | Low | High for practice state outside app | High as external study path |
| [H5P](https://h5p.org/) | Interactive quizzes/content packages and standalone HTML via Lumi/exporter | Good: all-in-one HTML possible; files grow with media | H5P code mostly MIT with GPL caveat in PHP purifier; content license is author-chosen | Med-High; content-type ecosystem adds ceremony | Low | Low | Med | High |

## Tool Notes

**Obsidian.** Generating a vault is the strongest "do not build everything" answer: create one Markdown note per concept, topic, lecture/session, assignment, etc.; encode hierarchy with folders or frontmatter; encode prerequisites as `[[wikilinks]]`; add mastery as YAML properties/tags; and optionally emit `.canvas` maps. Obsidian's graph and backlinks then work immediately, and Canvas stores open [JSON Canvas](https://obsidian.md/blog/json-canvas/) files. The catch is product fit: the user must install Obsidian, graph layout is not tailored to prerequisite-path questions, and quiz/tutor jumps require links to our generated files/URLs or a custom plugin.

**Logseq.** Logseq is worth considering if the desired UX is an outline of blocks rather than pages. It gives backlinks, graph view, local files, and built-in flashcards, so generated concept blocks tagged as cards could be useful. Its AGPL license and app-centric workflow make it better as an optional export than as our embedded viewer.

**TiddlyWiki.** TiddlyWiki is the best "single-file knowledge app" candidate. It directly matches the no-server constraint: one HTML file contains application, data, CSS, and plugins. We could generate tiddlers for concepts and assignments, use tags/fields for hierarchy and mastery, add buttons linking to quiz/tutor routes or generated quiz tiddlers, and optionally use graph plugins such as TW5-Graph. It is less graph-native than Cytoscape, but much stronger as a portable browsable knowledge base.

**Foam / Dendron.** These are developer knowledge-base tools inside VS Code. They are useful for us or power users because generated Markdown with wikilinks works well, but they are not a realistic end-user UI for a hackathon learning app. Foam is still a lightweight MIT convention set; Dendron has stronger hierarchy ideas but active development has ceased.

**Quartz.** Quartz is a strong static publishing route for an Obsidian-style vault: backlinks, search, graph view, and nice reading pages from Markdown. It is less attractive for the specific `file://` requirement because it introduces a Node build step and static-site asset assumptions; with assets vendored it can be an export target, not the primary in-app graph.

**markmap.** Markmap is the fastest prototype for hierarchy drill-down. Our study hierarchy maps naturally to Markdown headings/lists, and offline one-file export is built into the current Markmap toolchain. The old `markmap-cli` package is still MIT and recently published, but npm marks it deprecated and points users to the `@markmap/*` packages. Markmap does not solve arbitrary prerequisite DAGs, but it gives a crisp "where am I in the curriculum?" view and can color/link individual nodes with custom rendering.

**Cytoscape.js extensions.** Cytoscape remains the best core graph technology for our current path. Compound nodes model the hierarchy, `dagre`/`elk` handle prerequisite DAG layouts, `cola` handles exploratory force layouts, and expand/collapse manages complexity. Because we already have a Cytoscape static page, this is the least risky way to add mastery coloring, prerequisite-chain highlighting, assignment overlays, and click-through quiz/tutor actions while staying `file://` compatible.

**sigma.js / graphology.** Sigma is a performance renderer for large free-form networks. It is excellent if the concept graph grows to hundreds of thousands of edges, but it lacks compound/hierarchy affordances. It needs precomputed or external layouts, so it is a "global graph explorer" candidate rather than the main hierarchy-plus-DAG interface.

**vis-network.** vis-network is pragmatic: a standalone script, simple data model, hierarchical layout, physics, clustering, and easy event handlers. It is less semantically rich than Cytoscape but very good for quickly prototyping a self-contained "how far back do I need to go?" prerequisite explorer.

**force-graph / 3d-force-graph.** These are good demo candy for an explorable concept galaxy. The 2D version is reasonable offline; the 3D version is heavier and less useful for precise learning tasks. Use only if we want an alternate playful view, not as the authoritative prerequisite/hierarchy UI.

**React Flow / xyflow + elkjs.** This is the most app-like option inside the React frontend. Custom React nodes make mastery badges, quiz buttons, assignment chips, and tooltips easy; ELK gives solid DAG layout. The trade-off is complexity: it wants a bundled app, React state, and layout orchestration, so it is better for the main Vite UI than for a minimal static `file://` artifact.

**D3 hierarchy.** D3 hierarchy is tiny and ideal for alternate hierarchy views: collapsible tree, indented tree, sunburst, icicle, or treemap. It does not handle prerequisite DAGs, but it cleanly answers "browse/expand the curriculum" and can share the same concept IDs and click actions as the graph view.

**Mermaid.** Mermaid is useful for static documentation diagrams or quick prerequisite snippets, not for this interactive product surface. The browser bundle can be vendored, but the interaction model is too limited for mastery overlays, expansion state, and quiz actions.

**JSON Canvas.** JSON Canvas is an export/interchange layer, not a runtime UI. It is valuable because Obsidian can open it, and our generated canvases can group courses/modules visually while drawing labeled prerequisite arrows. It should complement Markdown vault export.

**Anki/APKG via genanki.** Anki export does not solve visualization, but it is a high-value companion to quiz/tutor links. From atomic concepts and generated quiz cards we can emit `.apkg` decks with stable IDs, letting learners practice offline in Anki.

**H5P.** H5P is useful if we want portable interactive exercises as all-in-one HTML files, especially through Lumi or the Node HTML exporter. It is heavier than our own quiz UI and introduces content-type tooling, so treat it as an export format for polished quiz objects rather than the graph layer.

## Recommendation

Prototype three alternate views against the same exported graph JSON:

1. **Cytoscape.js "Learning Map Pro"**: keep Cytoscape as the primary file-only graph. Add compound hierarchy, expand/collapse, dagre/ELK prerequisite-chain layout, mastery classes, assignment badges, and concept click actions for quiz/tutor. This best satisfies all four product needs under `file://`.
2. **D3/markmap "Curriculum Drilldown"**: add a tiny hierarchy-first view, either D3 collapsible tree/icicle or markmap offline HTML. This gives users a clean way to browse the study program without the prerequisite DAG visual noise.
3. **Obsidian/TiddlyWiki export**: generate an optional Obsidian vault plus JSON Canvas for users who have Obsidian installed, and evaluate a TiddlyWiki single-file export for users who do not. Obsidian is best for personal knowledge-base reuse; TiddlyWiki is best for zero-install sharing.

Generating an Obsidian vault is worth it as an export, not as a replacement for our UI. The user would need the free Obsidian desktop app installed; optional plugins such as Dataview, Spaced Repetition, and Excalidraw would need manual install or clear instructions. We can generate plain Markdown, frontmatter, `[[wikilinks]]`, and `.canvas` files without depending on plugins, then the vault remains portable even if the user never installs anything beyond Obsidian. For the no-server PC constraint, however, the primary deliverable should stay a self-contained HTML/JS view.
