# SafeDesk

**The support agent that asks before it acts.**

[![CI](https://github.com/SharmilaKumar-15/safedesk/actions/workflows/ci.yml/badge.svg)](https://github.com/SharmilaKumar-15/safedesk/actions/workflows/ci.yml)

SafeDesk answers customers from a business's own help articles, and does real work through its APIs, such as refunds and cancellations. Safe actions run at once. Risky ones wait until a person approves them.

It is not tied to one industry. The demo has an online shop, a clinic and a hotel, all running on the same code.

![A customer asks for a refund on the left. On the right, the agent stops and asks for approval.](docs/images/try-it.jpg)

## Try it

You need Docker. No API key is needed.

```bash
git clone https://github.com/SharmilaKumar-15/safedesk.git && cd safedesk
docker compose up --build
```

Open **http://localhost:8080**, choose **Urban Cart**, and send these messages:

| Message | What happens |
|---|---|
| How long does delivery take? | Answered from a help article |
| I want a refund for ORD-1002, the case does not fit | ₹349 is under the ₹500 limit, so it runs at once |
| I want a refund for ORD-1001, it arrived damaged | ₹2,499 is over the limit, so it waits for you |
| Please delete my account | Blocked by a rule |

By default a small rule-based model answers, so the demo is free and works offline. [Switch to Claude](#use-a-real-ai-model) for real conversations.

## Why it exists

Businesses want AI to help their customers, but one wrong refund or cancelled booking costs money and trust. SafeDesk gives the AI a clear limit:

- **The AI suggests, code decides.** Every action passes a rule written in plain code. A clever message cannot talk its way around it.
- **People keep the last word.** Approvals wait in an inbox, and the customer gets an update after the decision.
- **Everything is recorded.** Each run keeps its steps, decisions, time and cost.

## How it works

```mermaid
flowchart LR
    C[Customer chat] --> API[API<br/>FastAPI]
    S[Staff dashboard] --> API
    API --> DB[(PostgreSQL<br/>+ pgvector)]
    API -- run id --> Q[[RabbitMQ]]
    Q --> W[Workers]
    W --> DB
    W --> M[AI model]
    W --> B[Business APIs]
```

One customer message becomes one **run**:

```mermaid
flowchart TD
    A[Search the help articles] --> T[Ask the model]
    T -- reply --> R[Answer the customer]
    T -- wants an action --> P{Safety rule}
    P -- allow --> X[Call the business API]
    P -- block --> T
    P -- ask --> H[Save and wait for a person]
    H -- approve --> X
    H -- reject --> T
    X --> T
```

While a run waits for approval, no worker is busy. The state is in the database, so any worker can continue it hours later.

## Built to survive failures

| What goes wrong | What SafeDesk does |
|---|---|
| A worker dies during a refund | Another worker continues, and an idempotency key stops a second refund |
| RabbitMQ is down | The message is saved, and a sweeper queues it when RabbitMQ is back |
| The same job arrives twice | The database lets only one worker take it |
| Two people click Approve together | The first one counts, the second is told who decided |
| A business API is slow or failing | Retries with a growing delay, then tells the customer the truth |
| A customer splits one big refund into small ones | The limit counts the whole day, not one request |
| The agent loops or costs too much | Limits on model calls per run and on spending per day |

Each row has an automated test, except the RabbitMQ outage, which was checked by hand on the running system. The reasons behind these choices are in **[docs/DESIGN.md](docs/DESIGN.md)**.

## Screens

| Approvals | Overview |
|---|---|
| ![Approval inbox](docs/images/approvals.jpg) | ![Overview with charts](docs/images/overview.jpg) |

There are also pages for runs, help articles, and actions with their rules. Customers get their own page at `/chat/urban-cart`.

## Read the code

Start with these three files:

1. [`backend/app/policy.py`](backend/app/policy.py): the safety rules
2. [`backend/app/agent.py`](backend/app/agent.py): the agent loop
3. [`backend/app/approvals.py`](backend/app/approvals.py): how a decision continues a run

```
backend/app/
  agent.py        the agent loop
  policy.py       allow, ask or block
  approvals.py    approve, reject, expire
  actions.py      calls to business APIs, with retries
  knowledge.py    help article search
  queue.py        RabbitMQ
  worker.py       worker process and sweeper
  models.py       database tables
  llm/            Claude, and the offline demo model
  api/            HTTP endpoints
  demo/           sample businesses
frontend/src/
  pages/          one file per screen
  components/     chat, timeline, charts
```

## Use a real AI model

```bash
cp .env.example .env
```

In `.env`, set `LLM_PROVIDER=claude` and your `ANTHROPIC_API_KEY`, then run `docker compose up` again. To use another provider, add one class with a `complete` method in [`backend/app/llm`](backend/app/llm).

## Use it for your own business

1. In `.env`, set `DEMO_MODE=false`, a random `SECRET_KEY`, and your API's host in `ACTION_ALLOWED_HOSTS`.
2. Create the business. This prints your staff key once:
   ```bash
   docker compose run --rm api python -m app.add_business my-shop "My Shop" "Online shop" "Asha"
   ```
3. Sign in with the key, add help articles, and add actions that point to your API.

Your API should check `X-Customer-Email` and respect `Idempotency-Key`. Please read the [known limits](docs/DESIGN.md#known-limits) before using it with real customers.

## Development

```bash
docker compose up -d db rabbitmq

# Backend tests (they use a real PostgreSQL)
cd backend
python3.12 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
.venv/bin/pytest

# Frontend with live reload (needs the API: docker compose up -d api worker)
cd ../frontend
npm install && npm run dev
```

API docs are at http://localhost:8000/docs, and RabbitMQ is at http://localhost:15673 (user and password: `safedesk`).

**Built with** Python, FastAPI, PostgreSQL, pgvector, RabbitMQ, React, TypeScript, Docker and GitHub Actions.
