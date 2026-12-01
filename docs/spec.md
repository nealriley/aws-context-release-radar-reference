# Managed Context-as-a-Service

**Date:** 1 December 2026  
**Status:** Concept / technical validation  
**Initial demonstrator:** AWS re:Invent knowledge graph

## 1. Core proposition

Build, maintain and operate trustworthy context infrastructure that customers and their agents can consume independently of their chosen agent harness.

The product is not an MCP server. MCP is an interoperability interface to a maintained body of knowledge, relationships, provenance and customer-specific understanding.

AWS re:Invent provides an immediate demonstration opportunity. AWS publishes a substantial volume of announcements, documentation, pricing information and regional availability updates across disparate sources.

Even experienced customers struggle to maintain a coherent understanding of:

- What has changed.
- What capabilities are available today.
- What those capabilities cost.
- How different services relate to one another.
- Which developments are relevant to their existing infrastructure.

The opportunity is to turn this fragmented information into an accessible, continuously maintained context layer.

## 2. Public context

The public service maintains a shared graph of AWS knowledge, including:

- Product and feature announcements.
- Technical documentation.
- Service capabilities.
- Pricing and commercial models.
- Regional availability.
- Release and preview status.
- Service dependencies.
- Architectural relationships.
- Primary sources and supporting evidence.

A publicly readable MCP interface allows compatible agent harnesses to consume this knowledge without requiring AWS credentials.

The public context graph becomes a maintained representation of AWS's capabilities, rather than a static collection of documentation.

## 3. Customer-specific context

The enhanced service builds a graph alongside each customer.

This graph captures their AWS estate, resource configuration, usage, permissions and, optionally, commercial data.

The service applies the shared public knowledge to the customer's specific circumstances.

For example, the public graph knows that a new EC2 instance family has launched, its regional availability and pricing. The customer's graph knows which instances they are running, their architecture, utilization and costs.

Combining these contexts allows an agent to identify potential migration candidates, evaluate commercial implications and provide recommendations grounded in the customer's actual environment.

The public and private graphs should initially be federated at query time, with selected relationships materialized where performance justifies it.

Customer data must never flow into the public graph.

## 4. Technical architecture

The proposed architecture consists of six layers.

| Layer | Responsibility |
|---|---|
| Sources | Documentation, websites, APIs, repositories and customer infrastructure |
| Ingestion | Discovery, parsing, synchronization, deduplication and versioning |
| Storage | Amazon S3 and supporting metadata infrastructure |
| Knowledge | Bedrock Knowledge Bases and AWS Context |
| Service | Context resolution, permissions, tenancy, metering and caching |
| Consumption | MCP, REST APIs and native integrations |

AWS Context is the candidate semantic and relationship engine. Bedrock Knowledge Bases provide document retrieval, while S3 holds the underlying source corpus.

The customer-facing interface should remain independent of the graph implementation, allowing alternative knowledge engines to be introduced without disrupting existing consumers.

## 5. Deployment model

The enhanced proposition is managed context infrastructure, rather than merely authenticated MCP access.

Three deployment models are possible:

### Shared public service

A centrally operated public knowledge graph, accessible through a constrained, read-only interface.

This provides a low-friction way for customers to experience the capability.

### Vendor-hosted private deployment

Dedicated or logically isolated customer context infrastructure operated within the service provider's AWS environment.

### Customer-owned deployment

Private context infrastructure deployed directly into the customer's AWS account.

The service provider operates the provisioning, ingestion, synchronization, ontology management, maintenance and evaluation capabilities through a managed control plane.

The customer retains ownership and control of their private data and infrastructure.

This third model is particularly interesting as an enterprise proposition because it addresses data sovereignty, security, procurement and platform lock-in concerns.

## 6. AWS account integration

Customer authentication and AWS resource authorization are separate concerns.

Where the service requires access to a customer's AWS environment, it should use narrowly scoped IAM roles and temporary credentials rather than permanent access keys.

Initial integrations should be read-only.

Potential customer context includes resource inventories, infrastructure configuration, regional deployment, utilization, costs, service dependencies and organizational structure.

Access must be explicitly authorized, auditable and revocable.

## 7. Commercial proposition

The commercial value is not access to an MCP endpoint.

It is the continuous operation of useful context infrastructure on behalf of a customer.

The downstream proposition is:

**We keep your AWS context useful and let any compatible agent consume it.**

Potential commercial models include:

- Managed deployment fees.
- Recurring maintenance and support.
- Additional knowledge connectors.
- Customer-specific ontology development.
- Context quality evaluation.
- Usage-based retrieval.
- Enterprise operational support.

Customer-owned deployments may incur underlying AWS infrastructure charges directly.

The public service can demonstrate the value proposition and provide a route into the enhanced managed offering.

## 8. Initial demonstration: AWS re:Invent

The first implementation should apply AWS's context capabilities to AWS's own knowledge and awareness problem.

The objective is to demonstrate that a fragmented, rapidly changing corpus of AWS information can be transformed into a coherent context layer accessible through existing agent harnesses.

### Implementation

1. Identify a bounded corpus of 50–100 official re:Invent announcements and associated documentation.
2. Establish a source registry.
3. Build an ingestion pipeline into Amazon S3.
4. Preserve source URLs, publication dates, retrieval dates and content versions.
5. Create and synchronize a Bedrock Knowledge Base.
6. Validate and configure the AWS Context integration.
7. Establish an ontology covering services, features, releases, prices, regions and dependencies.
8. Expose the resulting knowledge through a constrained MCP interface.
9. Compare conventional document retrieval against graph-assisted retrieval.
10. Introduce a sandbox customer AWS account and demonstrate customer-specific context resolution.

### Demonstration questions

- Which AWS services announced at re:Invent are generally available today?
- Which are available in European regions?
- What are their actual prices and pricing units?
- Which capabilities remain in preview?
- Which newly announced services are relevant to my existing AWS infrastructure?
- What official sources support these conclusions?
- Where do different AWS sources disagree?

## 9. Primary-source graph

The initial source registry should include:

- AWS What's New — https://aws.amazon.com/new/
- AWS News Blog — https://aws.amazon.com/blogs/aws/
- AWS documentation — https://docs.aws.amazon.com/
- AWS pricing — https://aws.amazon.com/pricing/
- AWS regional availability — https://aws.amazon.com/about-aws/global-infrastructure/regional-product-services/
- AWS re:Invent — https://reinvent.awsevents.com/

The ingestion process should follow relationships between these sources into service-specific documentation, pricing pages, release notes and partner announcements.

Sources should be treated as first-class graph entities.

The graph should distinguish between an announcement, confirmed availability, published pricing, vendor performance claims and independently measured performance.

Changes and contradictory information should be recorded rather than silently overwritten.

## 10. Economics

The reported free creation and storage of AWS Context graphs is an interesting starting point for the commercial proposition.

However, free graph storage does not necessarily imply free retrieval.

The following costs need to be independently measured:

- Document ingestion and synchronization.
- Source storage.
- Knowledge-base retrieval.
- Graph reads and queries.
- Underlying data-source queries.
- Model inference.
- API and MCP gateway infrastructure.
- Continuous context maintenance.

The primary economic measure should be the cost per successfully answered question, rather than the cost of an isolated graph operation.

This should be evaluated alongside retrieval accuracy, latency, citation quality and freshness.

## 11. Implementation milestones

| Milestone | Deliverable |
|---|---|
| M1 | Verified AWS service access, pricing and working ingestion |
| M2 | Graph-backed retrieval with a conventional retrieval baseline |
| M3 | Public MCP demonstrator with citations and usage instrumentation |
| M4 | Private sandbox-account graph and customer-specific queries |
| M5 | Repeatable customer-account deployment and lifecycle management |
| M6 | Commercial packaging informed by measured unit economics |

## 12. Outstanding technical questions

- What exactly is metered when an AWS Context query executes?
- Which AWS regions and accounts currently support the required capabilities?
- Can AWS Context natively support federation between public and private graphs?
- Which ingestion and ontology-management capabilities require custom infrastructure?
- How should customer-owned deployments receive public knowledge updates?
- What is the minimum useful set of customer AWS permissions?
- How should customer offboarding and data portability work?
- What incremental value does graph-assisted retrieval provide over conventional RAG?

## 13. Strategic thesis

As agent harnesses become increasingly interchangeable, maintained context becomes a distinct infrastructure and service opportunity.

The defensible capability is the continuous operation of reliable, permission-aware, source-grounded knowledge that can be applied to an individual customer's circumstances.

MCP provides a standardized consumption interface, but it is not the underlying commercial proposition.

The AWS re:Invent knowledge graph is the first mechanical proof of this proposition, rather than the limit of its application.

The longer-term opportunity is to provide managed context infrastructure across different technology ecosystems, knowledge domains and customer environments.
