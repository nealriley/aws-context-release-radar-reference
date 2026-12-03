# F4 ontology

- [x] Author `ontology/release-radar.ttl` and validate it in the pytest suite run by CI.
- [ ] Register the seed in AWS Context and verify its published status and extracted template.
- [ ] Run one seeded induction over ten F2 documents. Compare its draft with the seed before deciding whether to publish the induced ontology.

The seed models an observation separately from its subject. Availability belongs to a statement about an offering, so the graph need not turn an example region into service-wide GA. A price statement refers to a rate dimension and its unit, rather than assigning a single price to a service. Statements link to versioned sources, carrying retrieval and publication times separately. An absent publication date stays unknown. Vendor claims and independent measurements are separate classes; contradictory statements can both remain in the graph.

Local validation on 2026-12-03: 14 OWL classes, 116 RDF triples, 4,193 bytes, and at most eight declared properties per class counting inherited properties. `uv run --locked pytest tests/test_ontology.py` checks Turtle parsing, object-property endpoints and the extraction limits without AWS credentials.

The live CLI requires an owned, published seed for `start-ontology-induction`. The result is a separate draft. Review differences in class and property meanings, claim scope and provenance; an induced draft should not be published automatically.
