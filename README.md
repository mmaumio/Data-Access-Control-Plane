# Data Access Control Plane

A full stack app for requesting, reviewing and auditing access to datasets, with a **LangGraph agent** that reviews every request.

Analysts ask for access to a dataset and state a business purpose. The agent walks the dataset's **lineage graph**, applies policy, scores risk and then either auto-approves, denies, or routes the request to the data owner with a written rationale. Owners decide in a review queue. Every sign-in, request, agent review, decision and refused action lands in an append-only audit log.

![Review queue: requests routed by the agent, with risk, inherited classification and reasoning](docs/review-queue.png)

![Catalogue: lineage shows where inherited sensitivity comes from](docs/catalogue.png)

## Why it is built this way

**Rules decide, the LLM explains.** In a regulated environment an access decision has to be reproducible and auditable. So the decision comes from deterministic policy code. The LLM only writes the plain-English rationale afterwards. It is told the outcome and cannot change it (there is a test for exactly that). If the LLM call fails, a template rationale is used, so reviews never block on a model provider.

**Sensitivity flows down lineage.** `daily_pnl` is labelled *internal*, but it is built from `trade_executions`, which is *confidential*. The control plane treats it as confidential. Without this, sensitive data leaks through derived datasets that look harmless. The UI shows the lineage and where the inherited level comes from.

**Least privilege everywhere.** Role-based access on every route; owners only see requests for their own datasets; nobody can approve their own request (admins included); request details return 404 rather than 403 to people who shouldn't know they exist; and refused actions are themselves audited.

## Architecture

```mermaid
flowchart LR
  subgraph Browser
    UI[React + TypeScript]
  end
  subgraph API[FastAPI]
    Auth[JWT auth + RBAC]
    Svc[Service layer]
    Audit[(Audit log)]
  end
  subgraph Agent[LangGraph review agent]
    L[resolve_lineage] --> P[evaluate_policy]
    P -- blocking finding --> D[decide]
    P -- otherwise --> R[score_risk] --> D
    D --> E[explain]
  end
  DB[(PostgreSQL)]
  LLM[[Optional LLM]]
  LS[[LangSmith traces + evals]]

  UI -- /api --> Auth --> Svc
  Svc --> DB
  Svc --> Agent
  E -.-> LLM
  Agent -.-> LS
  Svc --> Audit --> DB
```

| Layer | Stack |
| --- | --- |
| Frontend | React 19, TypeScript (strict), Vite, Vitest + Testing Library |
| Backend | Python 3.12, FastAPI, SQLAlchemy 2, Pydantic 2, PyJWT |
| Agent | LangGraph, LangChain `init_chat_model` (any provider), LangSmith tracing and evals |
| Data | PostgreSQL (SQLite for quick local runs) |
| Delivery | Docker, Docker Compose, GitHub Actions CI/CD with AWS OIDC |
| Infrastructure | Terraform: ECR, App Runner, RDS, Secrets Manager, S3 + CloudFront |

### Data model

- `users`: role (`analyst`, `data_owner`, `admin`) and department
- `datasets`: domain, classification, PII flag, owner
- `dataset_lineage`: upstream to downstream edges (a graph, walked breadth-first with cycle protection)
- `access_requests`: the request plus the agent's output (risk score, effective classification, findings, rationale) and the owner's decision
- `audit_events`: append-only log of who did what, when

### The review agent

| Node | Does |
| --- | --- |
| `resolve_lineage` | Inherits the highest classification and any PII flag from upstream datasets |
| `evaluate_policy` | Produces findings with a severity: `block`, `review` or `info` |
| `score_risk` | 0 to 100, from classification, access level, PII, cross-domain access, inheritance and duration (skipped when a finding already blocks) |
| `decide` | Any `block` denies. Any `review`, or risk above 30, routes to the owner. Otherwise auto-approve |
| `explain` | LLM rationale when `LLM_MODEL` is set, template otherwise |

Policy lives in [`backend/app/agent/policy.py`](backend/app/agent/policy.py) and is plain Python, so it is easy to read, test and change.

## Run it

### With Docker (Postgres included)

```bash
cp .env.example .env
docker compose up --build
```

Open http://localhost:8080 and pick a demo account. All demo passwords are `demo`.

### Without Docker

```bash
# API on :8000 (SQLite file by default)
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
uvicorn app.main:app --reload

# UI on :5173, proxying /api to :8000
cd frontend
npm install
npm run dev
```

API docs: http://localhost:8000/docs

### Try this

1. Sign in as **Alice** (finance analyst). Request `finance_calendar`: auto-approved.
2. Request `daily_pnl`: routed to the owner, because its lineage makes it confidential.
3. Request anything with the purpose "need it": denied.
4. Sign in as **Fiona** (finance data owner) and approve or deny from the review queue.
5. Sign in as **Carol** (admin) and read the audit log, including refused actions.

### Turn on the LLM and LangSmith

```bash
pip install langchain-anthropic          # or langchain-openai, langchain-groq
export LLM_MODEL=anthropic:claude-haiku-5-5
export ANTHROPIC_API_KEY=...
export LANGSMITH_TRACING=true LANGSMITH_API_KEY=...
```

Every graph run then shows up in LangSmith as a trace with one span per node.

## Testing

```bash
cd backend && pytest                  # 60 tests: policy, graph, API, RBAC, audit, regressions, evals
cd frontend && npm test               # 20 tests: components, form validation, API client
```

| Suite | Covers |
| --- | --- |
| `test_policy.py` | Every rule, lineage inheritance, risk bounds and the decision matrix |
| `test_graph.py` | Graph routing (blocked requests skip scoring), LLM used when present, LLM cannot change the decision, fallback when the provider fails |
| `test_api.py` | Login, token handling, request lifecycle, owner-only decisions, no self-approval, 404 for hidden requests, role-gated scopes, full audit trail |
| `test_regression.py` | Lineage cycles terminate, multi-hop lineage, stable seed catalogue |
| `test_evals.py` | The golden eval set, run on every commit |

CI runs the backend suite against a real PostgreSQL service, not just SQLite.

## Evals

[`backend/evals/cases.json`](backend/evals/cases.json) holds 13 golden cases, including hidden sensitivity through two lineage hops and a prompt injection in the purpose field. Three evaluators score each case:

- **decision_correct**: the decision matches the expected one
- **findings_correct**: required finding codes are present and excluded ones are not
- **rationale_consistent**: the rationale states the same outcome as the decision, which catches an LLM that contradicts or softens the rules

```bash
python -m evals.run_evals              # offline, used in CI; fails below 100%
python -m evals.run_evals --langsmith  # as a LangSmith experiment with a real LLM
```

The **LangSmith evals** workflow runs the second form on demand, so rationale quality can be compared across models and prompts.

## Deploy to AWS

```bash
cd infra/terraform
cp terraform.tfvars.example terraform.tfvars   # set github_repository
terraform init && terraform apply
```

This creates ECR, an App Runner service (reaching RDS through a VPC connector), RDS PostgreSQL with encrypted storage, secrets in Secrets Manager, a private S3 bucket behind CloudFront (which also routes `/api/*` to App Runner, so there is no CORS), and a GitHub OIDC role.

Copy the `terraform output` values into GitHub repository variables (listed at the top of [`deploy.yml`](.github/workflows/deploy.yml)). After that, every green build on `main` deploys automatically with no long-lived AWS keys.

## Project layout

```
backend/
  app/
    agent/        LangGraph graph, policy rules, rationale generation
    routers/      auth, datasets, requests, audit
    services.py   transactions, lineage walk, request lifecycle
    auth.py       JWT, password hashing, role checks
  evals/          golden cases and the eval runner
  tests/
frontend/
  src/
    components/   classification badge, lineage strip, risk meter, request form
    pages/        catalogue, my requests, review queue, audit log
infra/terraform/
.github/workflows/  ci, deploy, langsmith-evals
```

## What I would add next

- Alembic migrations instead of `create_all`
- Time-boxed grants that expire automatically, with a scheduled revocation job
- SSO (OIDC) instead of local passwords
- Policy as data (for example OPA/Rego) so governance teams can change rules without a deploy
- An LLM step that checks whether the stated purpose matches the dataset, feeding a `review` finding rather than a decision
