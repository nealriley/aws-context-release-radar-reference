from pathlib import Path

from rdflib import OWL, RDF, RDFS, Graph, Namespace


def test_release_radar_extraction_schema():
    path = Path("ontology/release-radar.ttl")
    assert path.stat().st_size <= 400_000
    graph = Graph().parse(path, format="turtle")
    rr = Namespace(
        "https://github.com/nealriley/aws-context-release-radar-reference/ontology#"
    )
    classes = set(graph.subjects(RDF.type, OWL.Class))
    assert {
        rr.Source,
        rr.Statement,
        rr.PriceStatement,
        rr.AvailabilityStatement,
    } <= classes
    assert len(classes) <= 128
    for cls in classes:
        domains = set(graph.transitive_objects(cls, RDFS.subClassOf))
        properties = {
            p for domain in domains for p in graph.subjects(RDFS.domain, domain)
        }
        assert len(properties) <= 49, cls
    assert (rr.supportedBy, RDFS.range, rr.Source) in graph
    for prop in graph.subjects(RDF.type, OWL.ObjectProperty):
        assert graph.value(prop, RDFS.domain) in classes
        assert graph.value(prop, RDFS.range) in classes
