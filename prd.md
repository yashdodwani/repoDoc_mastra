# Product Requirements Document (PRD): RepoDoc

## 1. Executive Summary
RepoDoc is an autonomous, AI-powered code review and bug-fixing system designed to accelerate engineering velocity. By implementing a "Shift-Left" strategy, RepoDoc combines a local-first CLI tool with a remote autonomous backend. The system utilizes **Mastra** for sophisticated agent orchestration, **Qdrant** for retrieval-augmented generation (RAG) and "fix memory," and **Enkrypt AI** as a critical safety and compliance layer. RepoDoc doesn't just find bugs; it autonomously generates, verifies, and proposes fixes while enforcing organizational guardrails before code ever reaches the remote repository.

## 2. Problem Statement
Engineering teams face three primary bottlenecks:
1.  **Velocity Loss:** Manual bug triage and slow PR turnaround times consume significant developer hours.
2.  **High Remediation Costs:** Security vulnerabilities (secrets, compliance violations) and architectural bad patterns are often caught late in the CI/CD pipeline or post-push, making them 10x more expensive to fix.
3.  **Inconsistent Standards:** Guardrail enforcement is often manual or fragmented across different tools, leading to "hallucinated" fixes or non-compliant code entering production.

## 3. Goals & Objectives
*   **Shift-Left Enforcement:** Block non-compliant code at the developer's terminal before it is committed.
*   **Autonomous Healing:** Automatically detect and fix bugs in remote repositories using an OODA (Observe-Decide-Act-Verify) loop.
*   **Context-Aware Fixes:** Utilize historical "fix memory" and codebase embeddings to provide high-accuracy, project-specific code suggestions.
*   **Safety-First AI:** Ensure all agent-generated code and developer diffs pass a specialized security evaluation layer to prevent hallucinations or guardrail bypasses.

## 4. Target Users / Stakeholders
*   **Software Engineers:** Benefit from immediate feedback at the CLI and automated PRs for bug fixes.
*   **Tech Leads / Architects:** Define and enforce organizational guardrails across all repositories.
*   **Security/Compliance Teams:** Ensure secrets and unsafe patterns never leave the local environment.
*   **DevOps/SRE:** Reduce the volume of failing builds and production bugs.

## 5. Functional Requirements

### 5.1 Local CLI Layer (The Sentinel)
*   **Initialization:** Developers must be able to run `repodoc init` to authenticate via OrgID and pull local guardrail profiles.
*   **Pre-push Guardrails:** Intercept git commits/pushes to evaluate diffs against pattern-based and LLM-based rules.
*   **Local Mastra Agent:** Orchestrate a quick-check workflow locally to run linting, tests, and Enkrypt AI validation.
*   **Autonomous Local Fixes:** Suggest or apply immediate fixes for simple guardrail violations (e.g., removing debug statements or formatting).

### 5.2 Remote Backend (The Autonomous Brain)
*   **Watcher Service:** Continuously poll GitHub repositories or listen to webhooks for new commits and issues.
*   **Mastra OODA Loop:**
    *   **Observe:** Pull repository state and context.
    *   **Decide:** Analyze bugs and plan fixes using Qdrant-backed RAG.
    *   **Act:** Generate code changes using Gemini/LLMs.
    *   **Verify:** Execute test suites and static analysis to validate the fix.
*   **PR Management:** Automatically open GitHub PRs with detailed descriptions of the detected bug and the applied fix.

### 5.3 Intelligence & Safety
*   **RAG-Enhanced Fixes:** Use Qdrant to retrieve codebase embeddings and "Fix Memory" (successful past PRs) to inform the agent's decisions.
*   **Safety Gate (Enkrypt AI):** Mandatory validation of all agent-generated code and developer diffs to catch unsafe patterns, secret leakage, or compliance violations.

### 5.4 Administration & Visibility
*   **Admin Dashboard:** React-based interface to manage OrgIDs, define guardrail profiles, and view autonomous agent history.
*   **Notifications:** Real-time alerts via Telegram for PR creation, failed local checks, or critical guardrail violations.

## 6. Non-Functional Requirements
*   **Performance:** Local CLI guardrail checks must complete in < 5 seconds to avoid disrupting developer flow.
*   **Reliability:** The OODA loop must be idempotent; it should not open duplicate PRs for the same issue.
*   **Scalability:** The backend must support multiple organizations and hundreds of concurrent repository watches.
*   **Security:** OrgIDs and API keys must be handled securely; Enkrypt AI must act as a hard gate for any code movement.

## 7. System Architecture Overview
The system follows a dual-layer architecture:
1.  **Synchronous Local Path:** CLI -> Local Mastra Agent -> Enkrypt AI -> Local Git.
2.  **Asynchronous Remote Path:** Watcher -> Mastra OODA Agent -> Qdrant (RAG) -> Enkrypt AI -> GitHub API.
Both paths share a centralized Intelligence Layer (Qdrant + Enkrypt AI) to ensure consistency between local prevention and remote healing.

## 8. Tech Stack
*   **Orchestration:** Mastra (Workflows, Agents), LangGraph.
*   **Vector Database:** Qdrant (Codebase embeddings, Guardrails, Fix Memory).
*   **Safety/Evaluation:** Enkrypt AI.
*   **LLMs:** Google Gemini (via Mastra).
*   **Frontend:** React, Tailwind CSS, Vite.
*   **Backend/CLI:** Python, Click (CLI), FastAPI (API Gateway).
*   **Integrations:** GitHub API (REST/GraphQL), Telegram Bot API.

## 9. Data Requirements
*   **Vector Store (Qdrant):**
    *   `org_guardrails`: Collection of pattern-based and semantic rules.
    *   `codebase_embeddings`: Vectorized representation of the target repositories.
    *   `fix_memory`: Successful historical bug-fix patterns for RAG.
*   **Metadata:** Storage for OrgIDs, repository mapping, and agent execution logs (PostgreSQL recommended for the API Gateway).

## 10. API Specifications
*   **GET `/api/v1/rules/{orgID}`:** Fetches the latest guardrail profile for the CLI.
*   **POST `/api/v1/validate`:** Endpoint for the CLI to send diffs for remote Enkrypt AI validation (if local resources are insufficient).
*   **POST `/api/v1/webhook/github`:** Receives events from GitHub to trigger the Watcher Service.
*   **GET `/api/v1/stats/{orgID}`:** Provides data for the Admin Dashboard.

## 11. Security Requirements
*   **Authentication:** CLI must authenticate using a unique `orgID` and developer token.
*   **Data Protection:** Code snippets sent to the backend for analysis must be encrypted in transit.
*   **Audit Log:** Every action taken by the OODA agent (Observe, Decide, Act, Verify) must be logged for compliance auditing.
*   **Enkrypt AI Integration:** Acts as the final "deny-by-default" gate for any code that violates security policies.

## 12. Deployment & Infrastructure
*   **Local:** CLI distributed via `pip` or `npm`.
*   **Cloud:** Backend services (Watcher, OODA Agent, API Gateway) hosted on AWS.
*   **Containerization:** Docker for consistent agent execution environments (to run tests/linting).
*   **CI/CD:** Automated testing for Mastra workflows to ensure agent logic remains robust.

## 13. Success Metrics
*   **Reduction in PR Cycle Time:** Target 30% reduction in time from bug detection to fix merge.
*   **Guardrail Efficacy:** 100% of secrets/non-compliant patterns blocked at the CLI.
*   **Autonomous Fix Rate:** Percentage of OODA-generated PRs merged without manual modification.
*   **Developer Adoption:** Number of active developers using the CLI tool.

## 14. Timeline & Milestones
*   **Phase 1 (Hackathon Core):** Mastra orchestration for local CLI and basic OODA loop; Qdrant integration for guardrail storage.
*   **Phase 2 (Safety & RAG):** Integration of Enkrypt AI safety gates and Qdrant "Fix Memory" for context-aware fixes.
*   **Phase 3 (Scaling):** Multi-org support in Admin Dashboard and Telegram notification bot.
*   **Phase 4 (Production):** Advanced OODA verification (running full CI suites within the agent loop).

## 15. Open Questions & Risks
*   **LLM Hallucinations:** Mitigated by Enkrypt AI and mandatory "Verify" (test) phase in the OODA loop.
*   **CLI Latency:** Large diffs may slow down the pre-push hook; requires optimized embedding generation.
*   **Context Window Limits:** Handling extremely large repositories in Qdrant requires efficient chunking and retrieval strategies.