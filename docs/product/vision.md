# Reval: The Context Integrity Platform

> **The world changes. Your agent's memory should too.**

We're not building a simple stale-memory detector. That's a feature, not the full product.

Reval should become an infrastructure layer responsible for maintaining the integrity of everything an AI agent knows, believes, assumes and acts upon.

Think of **Git** for version control, **OpenTelemetry** for observability, and **Reval** for context integrity.

The hackathon submission is our first public release. It shouldn't define the boundaries of the product.

---

## 01. Product identity

**THE CONTEXT INTEGRITY PLATFORM**  
*Knowledge that keeps up with reality.*  
`REMEMBER · VERIFY · EVOLVE`

| Attribute | Definition |
| --- | --- |
| **Brand** | Reval |
| **Pronunciation** | Ree-val |
| **Category** | Context Integrity Infrastructure |
| **Core problem** | Context rot |
| **Primary audience** | AI engineers and agent developers |
| **Secondary audience** | Enterprises, knowledge workers, researchers |
| **Product model** | Open-source core + managed platform |
| **Architecture** | Embedded, local-first, graph-native |
| **Foundation** | Relate by Neo4j |
| **North star** | Reliable context at the point of action |
| **Mission** | Enable AI systems to reason with knowledge that remains current, traceable and appropriate for their tasks. |
| **Vision** | Become the context integrity standard across the AI agent ecosystem, regardless of which model, memory provider, framework or application an agent uses. |

**Product philosophy:** Memory is not an archive. It is a living network of beliefs, evidence, dependencies and decisions. When reality changes, that network must evolve.

---

## 02. The problem space

Context rot is not a single failure mode. Reval should address an entire family of context integrity problems.

| Problem | Example |
| --- | --- |
| **Temporal decay** | An agent remembers an outdated API price. |
| **Source drift** | A specification changes, but the agent's memory doesn't. |
| **Dependency decay** | A decision relies on an assumption that is no longer valid. |
| **Contradictory context** | Two authoritative documents disagree. |
| **Context contamination** | Unverified information enters persistent memory. |
| **Orphaned knowledge** | A fact remains after its supporting evidence disappears. |
| **Cascading invalidation** | One changed fact affects dozens of downstream decisions. |
| **Context fragmentation** | Different agents hold incompatible versions of reality. |
| **Context overgrowth** | Redundant and irrelevant knowledge accumulates indefinitely. |
| **Provenance loss** | Nobody remembers why an agent believes something. |
| **Scope leakage** | A fact valid in one environment is applied to another. |
| **Premature certainty** | An agent treats an unverified hypothesis as established knowledge. |

> The most dangerous context isn't obviously wrong context. It's context that used to be right.

### Why this matters

Imagine an autonomous software engineering agent operating continuously over six months. During that time, APIs change, dependencies are upgraded, documentation is rewritten, business requirements evolve and architecture decisions are reversed.

The agent can accumulate thousands of memories without having a reliable mechanism to determine which ones remain applicable.

Reval treats context as infrastructure that requires maintenance, just like code, databases and distributed systems.

---

## 03. Where Reval sits in the AI ecosystem

Reval is not a foundation model, vector database, agent framework or replacement for existing memory products.

It is a **context control plane**.

*(Proposed logical architecture. Third-party framework integrations are planned, not yet implemented.)*

Reval can act as middleware between agents and their existing context providers, or provide its own native context store through Relate.

That flexibility is strategically important. Developers shouldn't have to abandon their existing infrastructure to adopt Reval.

---

## 04. The complete product ecosystem

Reval will be a modular platform consisting of ten connected product capabilities.

| Module | Role | Description |
| --- | --- | --- |
| **Reval Core** | Context integrity engine | Dependency traversal, state management, impact analysis and invalidation. |
| **Reval Sentinel** | Source monitoring | Continuously observes files, repositories, documents, APIs and external sources for meaningful changes. |
| **Reval Verify** | Evidence verification | Checks supporting evidence, detects contradictions and evaluates whether context remains applicable. |
| **Reval Repair** | Knowledge reconciliation | Revalidates affected knowledge, generates replacement candidates and propagates repairs through the dependency graph. |
| **Reval Graph** | Living context graph | Persistent facts, temporal relationships, assumptions, evidence and decision dependencies powered by Relate. |
| **Reval Gate** | Context access gateway | Filters, ranks and packages context according to freshness, scope, permissions and application policies. |
| **Reval Studio** | Developer and operator workspace | Interactive graph exploration, event timelines, source management, repair queues and context health monitoring. |
| **Reval Connect** | Integration ecosystem | SDKs, MCP tools, memory adapters, source connectors and agent framework integrations. |
| **Reval Lab** | Evaluation and simulation | Tests agents against changing information, simulates context failures and measures recovery effectiveness. |
| **Reval Cloud** | Managed enterprise control plane | Fleet-wide monitoring, team collaboration, centralized policies and governed synchronization. |

These are product modules, not ten separate microservices. Early versions should remain a modular monolith with an embedded database.

---

## 05. Target customers and user personas

1. **AI application developers**  
   Building agents with persistent memory and need a reliable way to maintain it.  
   *Goal:* Integrate Reval through a few SDK calls.
2. **AI platform and infrastructure teams**  
   Operate many agents across an organization and need visibility into context-related failures.  
   *Goal:* Monitor and govern agent knowledge.
3. **Enterprise knowledge and compliance teams**  
   Need internal AI systems to stop relying on superseded policies, regulations and procedures.  
   *Goal:* Reduce outdated-policy exposure.
4. **Researchers and knowledge workers**  
   Maintain evolving collections of evidence, hypotheses and conclusions.  
   *Goal:* Understand how new evidence changes existing conclusions.

The initial beachhead market is developers building persistent AI agents. They have the shortest adoption path and the strongest technical alignment with the product.

Enterprise expansion comes after we establish the core engine's reliability.

---

## 06. The full user journey

1. **Create a workspace** — Initialize a local, project-specific or organization-wide context graph.
2. **Connect sources** — Link repositories, documentation, files, APIs, conversations and existing memory systems.
3. **Build context** — Extract or explicitly register facts, evidence, dependencies and assumptions.
4. **Connect agents** — Agents retrieve context and register which facts influence their decisions.
5. **Detect changes** — Sentinel observes meaningful changes to connected sources.
6. **Analyze the blast radius** — Reval traces the affected dependency paths and flags potentially stale context.
7. **Enforce integrity policies** — Reval Gate determines whether affected knowledge should be blocked, annotated or revalidated.
8. **Repair knowledge** — Generate evidence-backed replacements, request approval where needed and revalidate dependent context.
9. **Resume agent operations** — Agents receive updated context, along with appropriate evidence and uncertainty.
10. **Learn from the incident** — Preserve an audit trail and use the event to improve future context maintenance.

The loop repeats throughout the lifetime of the application.

---

## 07. Core product capabilities

### 7.1 Context ingestion

Reval accepts knowledge through three primary channels.

| Channel | Examples |
| --- | --- |
| **Explicit registration** | SDK calls, structured facts, decision records |
| **Automated extraction** | Documents, conversations, source code |
| **Existing memory import** | Graph databases, vector stores, memory APIs |

Every imported context item should carry metadata about its origin, scope, extraction method, evidence and observed time.

Planned ingestion sources include GitHub, GitLab, local repositories, Markdown, PDF, Notion, Confluence, Slack, Google Drive, OpenAPI specifications, databases and external APIs.

### 7.2 Temporal knowledge

Reval should distinguish between:
- When something happened in the real world.
- When a fact became applicable.
- When Reval learned about the fact.
- When a fact was last verified.
- When a fact stopped being applicable.

This supports historical questions such as:  
*What did the agent believe on December 1, and was that belief justified by the evidence available at the time?*

Older facts remain available for historical analysis without being presented as current knowledge.

### 7.3 Dependency-aware reasoning

This is the defining technical capability.

Reval records not only that information is related, but how the validity of one claim depends on another. Dependencies can have different semantics:

| Dependency | Behavior when upstream changes |
| --- | --- |
| **Requires** | Dependent context needs review |
| **Supports** | Recalculate available support |
| **Contradicts** | Reassess the conflict |
| **Derived from** | Recompute or regenerate the result |
| **Constrained by** | Recheck compliance |
| **References** | Record impact, without automatic invalidation |
| **Supersedes** | Preserve history and prefer the applicable version |

This distinction prevents excessive invalidation. A citation is not necessarily a dependency. A dependency is not necessarily proof of causation.

### 7.4 Context blast-radius analysis

When context changes, Reval identifies which facts, decisions, plans, tasks, agents and artifacts may be affected.

The system should explain every affected node through an impact path, not just return a mysterious risk score.

### 7.5 Contradiction detection

Reval identifies incompatible claims concerning the same entity, property, scope and time. For example:

| Evidence | Claim |
| --- | --- |
| Security policy v4 | Session timeout is 15 minutes |
| Engineering specification | Session timeout is 60 minutes |
| Production configuration | Session timeout is 30 minutes |

Reval preserves all three claims, identifies the inconsistency and applies a resolution policy. It must not assume that the newest statement is automatically correct.

### 7.6 Context policies

Developers define how an agent should behave when knowledge becomes unreliable.

| Policy | Behavior |
| --- | --- |
| **Strict** | Block potentially stale context |
| **Advisory** | Return context with a warning |
| **Auto-repair** | Attempt approved revalidation procedures |
| **Human approval** | Require review before accepting replacements |
| **Historical** | Return context applicable at a requested time |
| **Risk-aware** | Apply stricter requirements to consequential actions |

Example proposed policy configuration:

```yaml
workspace: production-engineering
policies:
  authentication:
    freshness: strict
    revalidation: human_approval
    required_evidence: 2
  documentation:
    freshness: advisory
    revalidation: automatic
  billing:
    freshness: strict
    max_verification_age: 24h
defaults:
  allow_unverified: false
  preserve_history: true
  propagate_dependency_changes: true
```

### 7.7 Selective context repair

Repair is more than changing a status from stale to fresh:

1. **Change detected** — Identify the exact source revision
2. **Impact analysis** — Traverse affected dependencies
3. **Collect evidence** — Retrieve updated authoritative information
4. **Generate candidate** — Produce a corrected context record
5. **Validate candidate** — Check evidence and applicable policies
6. **Commit revision** — Preserve the old version and register the new one
7. **Propagate repair** — Reassess downstream knowledge

Repairs can be deterministic, human-assisted or AI-assisted.

Reval's core must remain usable without an LLM. LLMs assist in interpreting and repairing context; they are not the final authority on its validity.

### 7.8 Decision intelligence

A particularly valuable capability is recording what an agent relied upon when making a decision. Every important decision can retain:
- Supporting facts and assumptions.
- Alternatives considered and recorded.
- Applicable constraints.
- Evidence references.
- Decision output and execution status.
- Relevant model and tool metadata.

When something changes, Reval can identify whether a decision has become questionable, including decisions that have already been executed.

An executed decision cannot necessarily be undone. Reval should create a review or remediation task rather than silently rewriting history.

### 7.9 Context portability

A workspace can be packaged as a portable graph artifact containing context, evidence references, dependency relationships, temporal history, policies and repair events.

A coding agent could hand over its structured project knowledge to another agent without requiring both to use the same centralized memory service. Relate's embedded deployment model makes this a particularly natural capability.

### 7.10 Multi-agent coordination

Multiple agents may reason from different context snapshots. Reval should support shared workspaces, per-agent views, revision notifications, conflict detection, scoped permissions and coordination around repair tasks.

For example, when a research agent identifies new evidence, a planning agent can be notified that its previous plan requires reconsideration.

---

## 08. Context lifecycle and state machine

Every context record should have an explicit integrity state. Transitions must be validated against evidence and policy.

| State | Meaning |
| --- | --- |
| **Unverified** | Recorded but not adequately validated |
| **Verified** | Meets the current verification policy |
| **Stale** | A change potentially affects applicability |
| **Disputed** | Conflicting evidence remains unresolved |
| **Revalidating** | A verification or repair process is underway |
| **Invalid** | Evidence establishes that the record is no longer applicable |
| **Superseded** | Replaced by a newer context revision |
| **Archived** | Retained for history, outside normal retrieval |

Verified does not mean universally true. It means the item satisfies a defined verification policy given the evidence available.

Freshness, confidence, authority and relevance should remain separate dimensions, rather than being collapsed into one misleading number.

---

## 09. Complete system architecture

Connectors communicate with the engine through defined interfaces; they do not write unvalidated data directly into storage.

### Technology stack

| Layer | Proposed technology |
| --- | --- |
| **Language** | Python, TypeScript |
| **Graph database** | Relate |
| **Graph query language** | Cypher |
| **Backend** | FastAPI, Pydantic |
| **Dashboard** | React, Vite |
| **Styling** | Tailwind CSS, shadcn/ui |
| **Graph visualization** | Cytoscape.js |
| **Charts** | Recharts |
| **Local file monitoring** | Watchdog |
| **Agent interface** | MCP |
| **Python SDK** | Native Python package |
| **JavaScript SDK** | TypeScript package |
| **Semantic extraction** | Structured LLM outputs |
| **Observability** | OpenTelemetry |
| **Testing** | pytest, Vitest, Playwright |
| **Packaging** | PyPI, npm, Docker |
| **CI/CD** | GitHub Actions |
| **Desktop application** | Tauri, planned |
| **Enterprise storage** | Embedded workspace graphs and optional centralized synchronization |

Relate provides embedded language bindings, Cypher querying and multiple deployment options, including an optional server. We can exploit that flexibility as the product expands.

---

## 10. The Reval context graph

This is the intellectual and technical foundation of the platform.

### Node ontology

| Node | Responsibility |
| --- | --- |
| **Workspace** | Isolation and ownership boundary |
| **Agent** | Context consumer or producer |
| **Source** | Origin of information |
| **SourceRevision** | Immutable source snapshot |
| **Evidence** | Supporting or opposing information |
| **Entity** | Canonical real-world subject |
| **Claim** | Structured assertion |
| **ContextRevision** | Versioned representation of a context item |
| **Assumption** | Uncertain premise |
| **Hypothesis** | Candidate explanation |
| **Decision** | Recorded conclusion or choice |
| **Action** | Executed or proposed operation |
| **Constraint** | Rule governing applicability |
| **Policy** | Context integrity requirements |
| **ChangeEvent** | Observed source modification |
| **InvalidationEvent** | Recorded impact assessment |
| **RepairTask** | Required verification work |
| **Verification** | Evidence-backed assessment |
| **ContextSnapshot** | Versioned view of a workspace |
| **Artifact** | Report, code, plan or generated output |

### Relationship ontology

| Relationship | Purpose |
| --- | --- |
| **SUPPORTED_BY** | Supporting evidence |
| **CONTRADICTED_BY** | Opposing evidence |
| **DEPENDS_ON** | Validity dependency |
| **DERIVED_FROM** | Derivation provenance |
| **ASSERTS** | Source or agent assertion |
| **ABOUT** | Claim subject |
| **SUPERSEDES** | Revision history |
| **HAS_REVISION** | Version membership |
| **USED_CONTEXT** | Recorded decision input |
| **CONSTRAINED_BY** | Applicability restriction |
| **AFFECTS** | Impact relationship |
| **TRIGGERED** | Event causation |
| **GENERATED** | Artifact or output provenance |
| **VERIFIED_BY** | Verification assessment |
| **BELONGS_TO** | Workspace isolation |
| **AUTHORIZED_BY** | Permission or approval |

Not every relationship propagates invalidation. Only relationships with appropriate dependency semantics participate in that traversal.

### Example context record

```json
{
  "id": "ctx_auth_001",
  "workspace_id": "engineering",
  "kind": "fact",
  "claim": {
    "subject": "authentication_service",
    "predicate": "uses",
    "object": "JWT"
  },
  "scope": {
    "environment": "production"
  },
  "status": "verified",
  "revision": 3,
  "valid_from": "2026-11-01T00:00:00Z",
  "valid_to": null,
  "observed_at": "2026-11-01T12:00:00Z",
  "verified_at": "2026-12-06T10:30:00Z",
  "evidence": [
    "evidence_auth_spec_v3"
  ],
  "dependencies": [
    "ctx_security_policy_004"
  ],
  "verification_policy": "strict"
}
```

The underlying graph remains the authoritative representation. JSON is simply the external exchange format.

---

## 11. The context integrity engine

The full engine should support six major classes of algorithms:

| Algorithm | Function |
| --- | --- |
| **Change detection** | Find structural or semantic source changes |
| **Entity resolution** | Determine whether claims concern the same subject |
| **Dependency analysis** | Trace relevant transitive relationships |
| **Conflict resolution** | Evaluate incompatible claims and their evidence |
| **Incremental repair** | Recompute only context requiring reassessment |
| **Integrity-aware retrieval** | Return appropriate context under current policies |

### Invalidation algorithm

```python
def on_source_changed(source_id, revision):
    changes = compare_revisions(source_id, revision)
    roots = identify_affected_claims(changes)
    impacted = traverse_dependencies(
        roots,
        propagating_relationships_only=True,
    )
    for context in impacted:
        assess_impact(context)
        if requires_revalidation(context):
            mark_stale(context)
            create_repair_task(context)
    enforce_retrieval_policies()
    publish_invalidation_event()
```

For correctness, source revision registration, status updates and associated events should be coordinated transactionally or through a recoverable event-processing mechanism.

### Advanced dependency semantics

Consider the following:
- Claim A requires both B and C.
- Claim D can be supported independently by either B or E.
- Claim F merely references B.

When B becomes stale, these three claims should not necessarily receive the same treatment. This is where Reval evolves beyond simple graph traversal into a proper truth-maintenance and dependency-management system.

---

## 12. Developer experience

Reval should be adoptable without requiring developers to become graph database experts. *(Target API designs.)*

### Python SDK

```python
from reval import Reval

reval = Reval.open("./workspace.rl")
source = reval.sources.register(
    uri="./docs/authentication.md",
    watch=True,
)
fact = reval.context.remember(
    content="Authentication uses JWT",
    evidence=[source],
    kind="fact",
)
decision = reval.decisions.record(
    content="Implement JWT validation middleware",
    depends_on=[fact.id],
)
context = reval.context.retrieve(
    query="How does authentication work?",
    policy="strict",
)
print(context)
```

When the authentication specification changes, Reval identifies affected knowledge and adjusts retrieval behavior according to policy.

### TypeScript SDK

```ts
import { Reval } from "@reval/sdk";

const reval = new Reval({
  workspace: "engineering",
  endpoint: "http://localhost:8787",
});

const context = await reval.retrieve({
  query: "Current authentication architecture",
  policy: "strict",
  includeEvidence: true,
});

const impact = await reval.analyzeImpact({
  sourceId: "authentication-spec",
});
```

### CLI

```bash
reval init
reval source add ./docs
reval watch
reval remember "Authentication uses JWT"
reval inspect ctx_auth_001
reval impact auth-spec
reval repair --pending
reval health
reval export workspace.rl
reval serve
```

### MCP integration

| Tool | Function |
| --- | --- |
| `remember_context` | Register knowledge and evidence |
| `retrieve_context` | Retrieve policy-compliant knowledge |
| `inspect_context` | Examine provenance and dependencies |
| `record_decision` | Register decision inputs |
| `check_context` | Assess current integrity |
| `report_change` | Register an observed change |
| `analyze_impact` | Explore downstream consequences |
| `request_revalidation` | Create a repair task |
| `context_health` | Inspect workspace status |

---

## 13. Full product UI and experience

Reval Studio should feel like a combination of an observability platform, a graph explorer and a version control interface.

### Visual identity

| Token | Value | Usage |
| --- | --- | --- |
| **Graphite** | `#0B1210` | Background surface |
| **Reval Mint** | `#55E6A5` | Primary accent; context satisfying its verification policy |
| **Amber** | `#FFB66C` | Uncertainty / needs review |
| **Coral** | `#EF6767` | Established integrity failure |
| **Geist** | — | Interface typography |
| **JetBrains Mono** | — | Code and technical data |

The aesthetic is dark, precise, restrained and technical. Amber signals uncertainty, red signals established integrity failures and mint signals context that satisfies its verification policy.

### Application information architecture

| Route | Purpose |
| --- | --- |
| `/overview` | Context health dashboard |
| `/graph` | Interactive knowledge graph |
| `/context` | Context registry |
| `/context/:id` | Evidence, dependencies and revisions |
| `/sources` | Connected source management |
| `/changes` | Source change feed |
| `/incidents` | Context integrity incidents |
| `/repairs` | Revalidation task management |
| `/decisions` | Agent decision registry |
| `/agents` | Connected agents and activity |
| `/timeline` | Historical knowledge evolution |
| `/policies` | Integrity policy configuration |
| `/evaluate` | Benchmarks and simulations |
| `/integrations` | SDKs, connectors and MCP |
| `/settings` | Workspace and security configuration |

### Additional UX requirements

The full interface should support graph filtering, dependency-path highlighting, semantic search, revision diffs, historical playback, keyboard shortcuts, command palette, accessibility, configurable notifications, exportable reports and human review workflows.

Graph visualization should answer questions, not simply display a magnificent hairball of nodes.

---

## 14. Real-world product use cases

- **Software engineering:** A repository's API contract changes. Reval identifies affected agent memories, implementation plans, tests and architecture decisions. *Outcome: Coding agents stop repeatedly implementing obsolete requirements.*
- **Enterprise knowledge:** A company changes its remote-work policy. Reval identifies outdated HR assistant responses, onboarding instructions and dependent workflows. *Outcome: Employees receive information based on the applicable policy version.*
- **Research intelligence:** A study is corrected or withdrawn. Reval identifies conclusions that depended on its findings. *Outcome: Researchers can selectively reassess affected hypotheses.*
- **Customer support:** A subscription plan changes its refund eligibility. Reval flags customer-support agent memories and response templates relying on the old policy. *Outcome: Reduced risk of outdated promises to customers.*
- **Financial operations:** A vendor pricing API changes. Reval identifies projections, budgets and procurement recommendations relying on previous prices. *Outcome: Decision-makers know which calculations require refreshing.*
- **Multi-agent workflows:** A research agent revises a factual assertion. Planning and execution agents discover that their downstream tasks depended on the original assertion. *Outcome: Shared context evolves without every agent rebuilding its complete knowledge.*
- **Personal AI assistants:** A user's travel plans, preferences or commitments change. Reval preserves historical information while identifying which future recommendations need adjustment. *Outcome: Persistent personalization without blindly trusting obsolete preferences.*

---

## 15. Competitive landscape and differentiation

Context invalidation is not an entirely unexplored space. Both Graphiti and Mem0 already provide relevant capabilities.

| Technology | Existing focus |
| --- | --- |
| **Mem0** | Persistent agent memory, memory updates and deletion |
| **Zep** | Temporal context graphs and agent context |
| **Graphiti** | Temporal knowledge graphs, provenance and fact invalidation |
| **Vector databases** | Semantic similarity retrieval |
| **Traditional truth-maintenance systems** | Maintaining consistency among supported beliefs |
| **Agent observability platforms** | Execution traces, debugging and monitoring |
| **Reval** | Proposed cross-system context integrity, dependency impact analysis and repair |

Graphiti explicitly supports temporal fact invalidation and preserving historical knowledge. Mem0 also supports memory updates, including changing existing records. We should not market Reval as the first system capable of detecting or replacing outdated memories.

### Our differentiation

Reval competes on the combination of these capabilities:
- **Dependency-aware:** Trace consequences beyond the original changed fact.
- **Repair-oriented:** Manage the full lifecycle of context reconciliation.
- **Policy-enforced:** Control what agents can retrieve and rely upon.
- **Embedded:** Run alongside agents without a mandatory database server.
- **Portable:** Transfer persistent context graphs between workflows.
- **Interoperable:** Complement existing agent memory providers.

Our strongest differentiation is not that we know a fact changed. It is that we can tell an agent everything it may need to reconsider because that fact changed, and manage that recovery process.

---

## 16. Why Relate is essential

Relate is not merely a dependency; it enables the product architecture.

| Reval requirement | Relate contribution |
| --- | --- |
| **Transitive dependency analysis** | Cypher graph traversal |
| **Local-first agents** | Embedded database engine |
| **Durable context** | Persistent graph storage |
| **Context portability** | Transferable database artifacts |
| **Evidence provenance** | Explicit graph relationships |
| **Temporal history** | Versioned nodes and relationships |
| **Project-specific context** | Independent workspace databases |
| **Offline operation** | Local queries without a required remote DB |
| **Browser and desktop evolution** | WebAssembly and embedded bindings |
| **Enterprise interoperability** | Neo4j-compatible ecosystem capabilities |

Relate provides embedded Python, JavaScript, Rust and WebAssembly interfaces alongside optional server modes. Temporal reasoning, integrity policies, synchronization rules and repair algorithms remain Reval's responsibility; they are not automatically supplied by using a graph database.

---

## 17. Security, privacy and reliability

Reval sits directly in the agent context pipeline. That makes its security model a first-class product concern.

| Area | Requirement |
| --- | --- |
| **Privacy** | Local processing by default |
| **Data isolation** | Independent workspace boundaries |
| **Permissions** | Role-based and source-scoped access |
| **Encryption** | Protected storage and transport where configured |
| **Secret management** | Never persist connector credentials as ordinary context |
| **Provenance** | Trace knowledge back to its recorded source |
| **Prompt injection** | Treat retrieved content as untrusted data |
| **Auditability** | Record material integrity state changes |
| **Recovery** | Recover from interrupted or partially completed repair jobs |
| **Deletion** | Remove eligible private content under retention policies |
| **Concurrency** | Prevent conflicting revision updates |
| **Synchronization** | Explicit conflict resolution |
| **Human oversight** | Require approval for high-risk repairs |

Historical retention must not become an excuse to retain sensitive information indefinitely.

### Failure modes we must handle

| Failure | Correct response |
| --- | --- |
| **Source temporarily unavailable** | Mark verification unavailable rather than declaring the claim false |
| **LLM generates incorrect repair** | Reject or hold candidate for further review |
| **Circular dependencies** | Detect cycles and bound propagation |
| **Missing dependency relationships** | Report incomplete impact coverage |
| **Conflicting authoritative sources** | Preserve dispute until resolved |
| **Repair job fails** | Keep affected context in an appropriate restricted state |
| **Excessive source churn** | Batch and deduplicate updates |
| **Concurrent graph modifications** | Use revision checks and retry safely |

---

## 18. Metrics and evaluation

The north-star metric should be the rate at which agents receive context that satisfies the relevant integrity policy. We must measure both safety and usefulness: blocking every memory would produce an impressively low stale-context retrieval rate and a spectacularly useless product.

| Metric | What it measures |
| --- | --- |
| **Stale exposure rate** | How often agents receive known stale context |
| **Invalidation precision** | How many flagged records actually require review |
| **Invalidation recall** | How many affected records were identified |
| **Repair accuracy** | How often accepted repairs are correct |
| **Repair amplification** | How much unaffected work is unnecessarily repeated |
| **Mean time to detect** | Delay between source change and detection |
| **Mean time to repair** | Time required to restore eligible context |
| **Context availability** | Proportion of useful context available to agents |
| **Dependency coverage** | Completeness of tracked validity dependencies |
| **Retrieval latency** | Performance overhead introduced by Reval |
| **Token efficiency** | Change in LLM context processing costs |
| **Decision recovery** | Whether downstream agent outputs improve after repair |

### Reval Lab evaluation strategy

Create an open benchmark suite called **ContextRotBench** to test agents under controlled scenarios involving outdated facts, conflicting documents, changed requirements, superseded policies, disappearing evidence, dependency cascades, temporal ambiguity and incomplete provenance—comparing Reval against naive retrieval, TTL-based expiration, periodic full refresh, temporal memory systems and manually managed context.

---

## 19. Business model

Open-source infrastructure with an optional commercial control plane *(hypothetical exploration; pricing, demand and operating economics have not been validated)*:

- **REVAL OSS (Free):** Individual developers and open-source projects — core integrity engine, local context graph, Python SDK and CLI, local Studio, MCP integration.
- **REVAL PRO (\$19–49/mo):** Independent developers and professionals — managed monitoring, cloud synchronization, advanced connectors, extended analytics.
- **REVAL TEAM (\$99–299/mo):** AI product teams and startups — shared workspaces, multi-agent governance, review workflows, team-wide monitoring.
- **REVAL ENTERPRISE (Custom):** Organizations operating critical AI systems — private deployment, enterprise permissions, compliance reporting, fleet-wide policies.

We should not monetize access to basic correctness features. That would weaken developer trust.

---

## 20. Full repository architecture

```text
reval/
├── apps/
│   ├── studio/
│   │   ├── src/
│   │   │   ├── routes/
│   │   │   ├── components/
│   │   │   ├── features/
│   │   │   ├── graph/
│   │   │   ├── hooks/
│   │   │   └── lib/
│   │   └── package.json
│   ├── api/
│   ├── desktop/
│   └── cloud/
├── packages/
│   ├── core/
│   │   ├── graph/
│   │   ├── context/
│   │   ├── temporal/
│   │   ├── dependencies/
│   │   ├── invalidation/
│   │   ├── verification/
│   │   ├── reconciliation/
│   │   ├── retrieval/
│   │   ├── policies/
│   │   ├── events/
│   │   └── security/
│   ├── sentinel/
│   ├── sdk-python/
│   ├── sdk-typescript/
│   ├── cli/
│   ├── mcp-server/
│   ├── ui/
│   └── shared/
├── integrations/
│   ├── sources/
│   │   ├── filesystem/
│   │   ├── github/
│   │   ├── notion/
│   │   ├── slack/
│   │   └── openapi/
│   ├── memory/
│   │   ├── mem0/
│   │   ├── graphiti/
│   │   └── vectorstores/
│   └── agents/
│       ├── langgraph/
│       ├── crewai/
│       └── custom/
├── benchmarks/
│   └── contextrotbench/
├── examples/
│   ├── coding-agent/
│   ├── enterprise-policy/
│   ├── research-agent/
│   └── multi-agent/
├── tests/
│   ├── unit/
│   ├── integration/
│   ├── property/
│   ├── performance/
│   └── e2e/
├── docs/
│   ├── product/
│   ├── architecture/
│   ├── api/
│   ├── guides/
│   ├── security/
│   └── adr/
├── assets/
│   ├── brand/
│   └── screenshots/
├── scripts/
├── .github/
├── README.md
├── CONTRIBUTING.md
├── SECURITY.md
├── LICENSE
└── pyproject.toml
```

This is the proposed mature repository structure. Create modules as they become necessary rather than populate dozens of empty folders for architectural theatre.

---

## 21. Product evolution roadmap

*(Capability milestones, not promised release dates.)*

- **v0.1 — Genesis (Foundation release):** Embedded context graph, source revisions, dependency registration, impact analysis, integrity-aware retrieval and Studio.
- **v0.2 — Sentinel (Continuous awareness):** Source connectors, background monitoring, semantic change detection and integrity incidents.
- **v0.3 — Renewal (Knowledge repair):** Automated verification, repair queues, evidence reconciliation, policy enforcement and approval workflows.
- **v0.4 — Connect (Developer ecosystem):** Stable Python and TypeScript SDKs, MCP server, memory adapters and agent framework integrations.
- **v0.5 — Chronos (Temporal intelligence):** Historical context snapshots, advanced dependency semantics, revision analysis and decision replay.
- **v1.0 — Reval Platform (Production-ready infrastructure):** Stable interfaces, reliability guarantees, portable workspaces, comprehensive testing and ContextRotBench.
- **v2.0 — Reval Cloud (Organizational scale):** Managed monitoring, multi-agent fleet governance, collaboration, secure synchronization and enterprise deployments.

The hackathon is Genesis, the first slice through the larger platform. Every feature implemented for it should have a legitimate home in the long-term architecture.

---

## 22. Long-term defensibility

If Reval becomes a real startup, its defensibility comes from:
- A mature dependency-aware context integrity engine.
- A comprehensive evaluation suite for context degradation.
- A growing ecosystem of agent and memory integrations.
- Reliable temporal and repair semantics.
- Strong developer experience.
- Organizational context governance workflows.
- Accumulated operational knowledge about context-related AI failures.

The embedded graph is the foundation. The integrity algorithms and ecosystem are the product.

---

## 23. Go-to-market strategy

Start with developers rather than enterprise sales. The first compelling adoption experience:

```bash
pip install reval-engine
```

Connect a source, register some context, change the source and immediately see the affected knowledge.

From there, publish technical articles on context rot, benchmark existing approaches, release integrations for popular agent frameworks, provide example applications and build an open-source community around context integrity.

---

## 24. Product manifesto

**The Reval Manifesto**

AI systems are learning to remember.  
But memory without maintenance is not intelligence. It is accumulation.

The world changes. Software evolves. Policies are rewritten. Evidence is challenged. Decisions become obsolete. What was correct yesterday may be dangerously wrong tomorrow.

We believe AI agents should understand not only what they know, but why they know it, when it was valid, what depends on it, and when it needs reconsideration.

- Knowledge should have provenance.
- Context should have integrity.
- Uncertainty should be visible.
- Change should be propagated.
- Mistakes should be repairable.
- History should be preserved responsibly.

Agents should never blindly trust stale knowledge simply because it was retrieved successfully.

Reval exists to make context a living, verifiable and evolving part of AI infrastructure.

We are not building a better archive.  
We are building the infrastructure that keeps knowledge alive.

**Remember. Verify. Evolve.**  
*Reval.*

---

## 25. Canonical product definition

**reval.** — *The context integrity platform for AI agents.*

Reval is an open-source, graph-native, local-first platform that helps AI systems maintain reliable context by connecting knowledge to evidence, tracking dependencies, detecting changes, analyzing downstream impact and selectively repairing affected information.

| Dimension | Value |
| --- | --- |
| **Problem** | Context rot |
| **Category** | Context integrity |
| **Foundation** | Relate by Neo4j |
| **Architecture** | Embedded · Graph-native |
| **Distribution** | Open-source first |
| **Business model** | OSS + managed platform |

---

## Decisions and outstanding validation

Strategic decisions adopted for the project: developer-first positioning, open-source distribution, a modular product ecosystem, Python-first implementation, a dark technical visual identity, and eventual enterprise expansion.

These are proposed product decisions, not validated business outcomes. Brand availability, competitive uniqueness, SDK compatibility, pricing, scalability and the soundness of automatically extracted dependencies still require validation. The interfaces, dashboard data and advanced capabilities above describe the target product, not completed software.

The most significant engineering challenge will be establishing accurate dependency relationships. If an agent fails to register a dependency, Reval cannot reliably identify its downstream consequences. That deserves as much attention as the invalidation algorithm itself.

Going forward, treat this document as the project's canonical reference, with implementation specifications derived from it. Reval is not an AI memory app. It is the maintenance infrastructure for AI knowledge. That distinction should guide every design decision, every line of code and every product pitch.
