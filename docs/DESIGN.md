# Design

This page explains the main choices, what they cost, and what is still missing.

## The parts

| Part | Job | Can run many? |
|---|---|---|
| API | Saves messages, serves the dashboard. Never calls the AI model | Yes, it keeps no state* |
| Worker | Runs the agent loop | Yes: `docker compose up --scale worker=3` |
| PostgreSQL | The only source of truth: chats, runs, approvals, audit log, search vectors | One |
| RabbitMQ | Tells workers that a run is ready | One |

*The sample business APIs inside it keep their data in memory. They are only for the demo.

## The life of a run

```mermaid
stateDiagram-v2
    [*] --> queued
    queued --> running: a worker takes it
    running --> waiting_approval: a rule says ask
    waiting_approval --> queued: a person decides
    running --> queued: temporary error, try later
    running --> completed
    running --> failed: 3 tries, or a limit is reached
    failed --> queued: staff presses Try again
```

An action the agent asks for has its own life: `pending → approved → running → succeeded`, or it ends as `rejected`, `blocked` or `failed`.

## Decisions

### 1. The database is the truth, the queue is only a signal

A queue message holds only a run id. All state is in PostgreSQL.

**Why:** saving to a database and publishing to a queue cannot happen in one transaction. If the process dies between the two, a normal design loses the job. Here the run is already saved as `queued`, and a sweeper sends it again.

**Cost:** a small query every few seconds, and sometimes a duplicate message. Duplicates are safe, see decision 2.

**Could PostgreSQL alone be the queue?** Yes, at this size. RabbitMQ gives instant delivery to waiting workers without constant polling, and spreads work evenly between them.

### 2. A worker must claim a run

```sql
UPDATE runs SET status = 'running', lock_token = :mine WHERE id = :id AND status = 'queued'
```

Only one worker can change that row, so duplicate messages do nothing. The worker checks its token at every save. If it was frozen and another worker took over, its saves are refused.

### 3. Waiting for a person does not use a worker

The full conversation with the model is saved after each step. When approval is needed, the worker saves and moves on. The decision puts the run back in the queue, and any worker continues it. A run can wait a full day at almost no cost.

### 4. Rules are code, not prompt text

The prompt also tells the model to behave, but the safety does not depend on it. [`policy.py`](../backend/app/policy.py) checks every request after the model makes it. Three details matter:

- A missing, negative or strange amount always goes to a person.
- The limit counts the customer's whole day, so many small refunds cannot replace a big one.
- The rule is checked again just before the call, in case someone blocked the action after approving it.

### 5. No double refunds

A network call can succeed while its answer is lost, so "try again" is dangerous. Each action has a fixed id, sent as `Idempotency-Key` on every attempt, even after a crash. The business API does the work once per key.

**Cost:** the business API must support the key. This is common for payment APIs, but not for all others.

### 6. The model never chooses the customer

The customer's email comes from the conversation and is sent as `X-Customer-Email`. It is not one of the model's inputs. A message like "refund the order of john@example.com" cannot change whose account is used.

### 7. Every business sees only its own data

The staff key decides the business. No endpoint accepts a business id from the browser, and every query filters by it. Saved API credentials are encrypted and never returned. Actions can call only hosts on an allow list, so nobody can point one at an internal service.

### 8. Polling instead of WebSockets

The screens ask for news every one to four seconds. This is simple, works behind any proxy, and recovers by itself. With thousands of open screens, server-sent events would be the next step.

### 9. A demo model

A small rule-based model returns the same data shapes as Claude, so anyone can run the project for free and the tests give the same result every time. It is not intelligent, and it does not show how a real model handles unusual messages.

## Load check

100 customers sent a message at the same time with 3 workers on a laptop. All 100 had an answer after 2.6 seconds. This used the demo model, so it measures the queue, the database and the workers. A real model needs seconds per call, so the number of workers would then set the speed.

## Known limits

These need work before real customers use it:

- **Customer identity:** the chat trusts the email that is typed in. A real site should pass a signed token of the logged-in customer. Until then, only allow actions that are safe for anyone who knows an email and an order number.
- **Search:** it matches words, not meaning, so "money back" does not find "refund policy". Replacing `embed()` in [`knowledge.py`](../backend/app/knowledge.py) with an embedding model fixes this.
- **Abuse:** the daily budget limits the cost, but there is no request limit per visitor.
- **Staff roles:** every staff member can approve and change rules. A bigger team needs roles, and single sign-on instead of keys.
- **Quality checks:** the code is tested, but there is no evaluation set yet that measures how good a real model's answers are.
