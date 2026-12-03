# F4 ontology

- [x] Author `ontology/release-radar.ttl` and validate it in the pytest suite run by CI.
- [x] Registered the seed in AWS Context in `us-east-1`; `GetOntology` returned `PUBLISHED`, version `1.0.0`, with a derived template.
- [x] Ran one seeded induction over ten F2 documents and compared its draft with the seed. Kept the induced ontology unpublished.

The seed models an observation separately from its subject. Availability belongs to a statement about an offering, so the graph need not turn an example region into service-wide GA. A price statement refers to a rate dimension and its unit, rather than assigning a single price to a service. Statements link to versioned sources, carrying retrieval and publication times separately. An absent publication date stays unknown. Vendor claims and independent measurements are separate classes; contradictory statements can both remain in the graph.

Local validation on 2026-12-03: 14 OWL classes, 116 RDF triples, 4,193 bytes, and at most eight declared properties per class counting inherited properties. `uv run --locked pytest tests/test_ontology.py` checks Turtle parsing, object-property endpoints and the extraction limits without AWS credentials.

The live CLI requires an owned, published seed for `start-ontology-induction`. The result is a separate draft. Review differences in class and property meanings, claim scope and provenance; an induced draft should not be published automatically.

On 2026-12-03 `CreateOntology` published the seed directly. AWS synthesized instance labels on all 14 classes and node identifiers on 13. In particular, the subclasses of `Statement` did not inherit `statementId` as their identity key. Verify source-version and statement identity against the F3 keys before accepting any graph merges.

Started one tagged induction from the published seed with 10 current F2 Markdown announcements (17,099 bytes total). Selection used sorted announcement IDs and the first document for each distinct primary service until ten were selected. The prompt requested source-version provenance, separation of feature claims, catalog listings, prices and independent measurements, and extensions justified by the sample.

Both the completed induction and the generated ontology reported `DRAFT`. Comparing OWL term names in the two Turtle documents:

| Term | Seed | Draft | New |
|---|---:|---:|---:|
| Classes | 14 | 34 | 20 |
| Object properties | 10 | 30 | 20 |
| Datatype properties | 17 | 73 | 56 |

No seed term name was missing. This checks vocabulary coverage, not semantic equivalence. The draft adds useful claim qualifications (`baselineDescription`, `claimMetric`, `claimQualifier`) and explicit IDs for some statement types. It also adds product-specific classes such as `OpenSearchDomain` and `Router`. Keep the narrower published seed as the F5 baseline. Evaluate claim qualifiers and class-specific identity on held-out sources before adopting a replacement; the ten-document sample does not justify publishing the expanded draft wholesale.
