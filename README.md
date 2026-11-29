# SupportPilot

**Multi-Tenant AI-Powered Customer Support Platform with RAG, AI Agents, and Event-Driven Architecture.**

SupportPilot is an AI-powered customer support platform designed to help organizations manage customer support operations, knowledge articles, tickets, and AI-assisted workflows.

It combines Retrieval-Augmented Generation (RAG), large language models, AI agents, and event-driven processing to provide contextual support assistance while maintaining tenant-level data isolation.

---

## Table of Contents

- [Overview](#overview)
- [Key Features](#key-features)
- [System Architecture](#system-architecture)
- [Technology Stack](#technology-stack)
- [Project Structure](#project-structure)
- [Prerequisites](#prerequisites)
- [Getting Started](#getting-started)
- [Backend Configuration](#backend-configuration)
- [Frontend Configuration](#frontend-configuration)
- [Database Setup](#database-setup)
- [Kafka Setup](#kafka-setup)
- [Running SupportPilot](#running-supportpilot)
- [Testing](#testing)
- [API Documentation](#api-documentation)
- [Troubleshooting](#troubleshooting)
- [Security Notes](#security-notes)
- [Project Status](#project-status)
- [License](#license)

---

## Overview

SupportPilot brings together traditional customer support operations and AI-powered assistance.

The platform uses a multi-tenant architecture, allowing organizations to manage their support data independently.

Its AI capabilities use existing knowledge articles as a source of information. Documents are processed, split into chunks, converted into vector embeddings, and stored in PostgreSQL using pgvector. When a user asks a question, the RAG pipeline retrieves relevant information and uses it to generate a contextual response.

Event-driven processing with Apache Kafka supports asynchronous knowledge article processing.

## Key Features

### Customer Support Management

- User authentication and registration.
- Multi-tenant organization support.
- Customer management.
- Ticket management and ticket conversations.
- Ticket events and resolution workflows.
- Knowledge article management.

### Retrieval-Augmented Generation (RAG)

- Knowledge article ingestion.
- Document chunking and versioning.
- Vector embeddings using Sentence Transformers.
- PostgreSQL vector storage with pgvector.
- Hybrid retrieval combining semantic and full-text search.
- Reciprocal Rank Fusion (RRF).
- Cross-encoder reranking.
- Context-aware AI answer generation.
- Source-based citations.

### AI and LLM Integration

- Groq and Google Gemini provider integration.
- Configurable primary and fallback LLM providers.
- AI-assisted responses.
- AI agents and workflow orchestration.
- PII detection and protection before LLM generation.

### Event-Driven Processing

- Apache Kafka integration.
- Transactional outbox pattern.
- Asynchronous knowledge article events.
- Dedicated Kafka consumer.
- Dead-letter queue (DLQ).
- Processed-event tracking and duplicate-event protection.

---

## System Architecture

The following diagram illustrates the main application components and their relationships.

```mermaid
flowchart TB
    U[Users] --> FE[Next.js Frontend]
    FE --> API[FastAPI Backend]

    API --> AUTH[Authentication and Tenant Validation]
    API --> DB[(PostgreSQL + pgvector)]
    API --> RAG[RAG Pipeline]
    API --> LLM[LLM Generation]

    RAG --> RET[Hybrid Retrieval]
    RET --> EMB[Sentence Transformer Embeddings]
    RET --> VDB[(Vector Search)]
    RET --> FTS[Full-Text Search]
    RET --> RR[Cross-Encoder Reranker]

    RR --> LLM
    LLM --> GROQ[Groq]
    LLM --> GEMINI[Google Gemini]

    API --> OUTBOX[Transactional Outbox]
    OUTBOX --> KAFKA[Apache Kafka]
    KAFKA --> CONSUMER[Kafka Consumer]
    CONSUMER --> INGEST[RAG Ingestion]
    INGEST --> DB
```

### RAG Processing Flow

1. Knowledge articles are created or updated.
2. Article events are recorded through the transactional outbox.
3. The outbox publisher publishes events to Kafka.
4. The Kafka consumer receives and validates events.
5. The RAG ingestion service processes the tenant's knowledge articles.
6. Articles are split into smaller chunks.
7. Sentence Transformer generates vector embeddings.
8. Chunks and embeddings are stored in PostgreSQL using pgvector.
9. When a question is submitted, hybrid retrieval searches relevant content.
10. The cross-encoder reranks the retrieved results.
11. Relevant context is passed to the configured LLM provider.
12. The generated answer includes supporting source information.

---

## Technology Stack

| Category | Technologies |
|---|---|
| Frontend | Next.js, React, TypeScript |
| Backend | Python, FastAPI |
| Database | PostgreSQL |
| Vector Search | pgvector |
| ORM | SQLAlchemy |
| Migrations | Alembic |
| AI / LLM | Groq, Google Gemini |
| Embeddings | Sentence Transformers |
| Reranking | Cross-Encoder |
| PII Protection | Microsoft Presidio, spaCy |
| Event Streaming | Apache Kafka |
| Kafka Client | confluent-kafka |
| Testing | Pytest, Vitest, Playwright |
| Version Control | Git, GitHub |

---

## Project Structure

```text
supportpilot/
│
├── apps/
│   ├── api/
│   │   ├── app/
│   │   │   ├── api/
│   │   │   │   └── v1/
│   │   │   │       └── endpoints/
│   │   │   ├── core/
│   │   │   ├── db/
│   │   │   ├── models/
│   │   │   ├── schemas/
│   │   │   ├── services/
│   │   │   ├── workers/
│   │   │   └── main.py
│   │   │
│   │   ├── migrations/
│   │   ├── tests/
│   │   ├── .env.example
│   │   ├── requirements.txt
│   │   ├── requirements-dev.txt
│   │   └── alembic.ini
│   │
│   └── web/
│       ├── src/
│       ├── public/
│       ├── tests/
│       ├── package.json
│       └── .env.example
│
├── docker-compose.kafka.yml
├── .gitignore
└── README.md
```

---

## Prerequisites

Install the following software before running the application.

| Software | Requirement |
|---|---|
| Python | 3.11 recommended |
| Node.js | 18 or later |
| npm | Included with Node.js |
| PostgreSQL | Version supporting pgvector |
| pgvector | PostgreSQL vector extension |
| Docker Desktop | Required for the provided Kafka Compose setup |
| Git | For cloning the repository |

You will also need API credentials for the LLM providers you intend to use.

---

## Getting Started

### 1. Clone the repository

```bash
git clone <YOUR_GITHUB_REPOSITORY_URL>
cd supportpilot
```

### 2. Backend Setup

Navigate to the backend directory:

```powershell
cd apps/api
```

Create a Python virtual environment:

```powershell
python -m venv .venv
```

Activate the virtual environment:

```powershell
.\.venv\Scripts\Activate.ps1
```

Install dependencies:

```powershell
python -m pip install -r requirements.txt
```

Install the spaCy English language model:

```powershell
python -m spacy download en_core_web_sm
```

This model is used by the Presidio-based PII detection service.

### 3. Configure Backend Environment

Create the backend environment file using the example:

```powershell
Copy-Item .env.example .env
```

Configure the required database connection, authentication secret, LLM provider credentials, and Kafka settings.

See [Backend Configuration](#backend-configuration).

### 4. Frontend Setup

Open another terminal from the project root:

```powershell
cd apps/web
```

Install dependencies:

```powershell
npm install
```

Configure the frontend environment:

```powershell
Copy-Item .env.example .env.local
```

Set the API base URL to the backend origin.

See [Frontend Configuration](#frontend-configuration).

---

## Backend Configuration

The backend reads configuration from:

```text
apps/api/.env
```

Important configuration settings include:

| Variable | Purpose |
|---|---|
| `APP_NAME` | Application name |
| `APP_ENV` | Application environment |
| `API_V1_PREFIX` | API version prefix |
| `FRONTEND_ORIGIN` | Allowed frontend origin(s) |
| `DATABASE_URL` | PostgreSQL connection URL |
| `TEST_DATABASE_URL` | Test database connection URL |
| `JWT_SECRET_KEY` | JWT signing secret |
| `GROQ_API_KEY` | Groq API credentials |
| `GEMINI_API_KEY` | Google Gemini API credentials |
| `LLM_PRIMARY_PROVIDER` | Primary LLM provider |
| `LLM_FALLBACK_PROVIDER` | Fallback LLM provider |
| `GROQ_MODEL` | Configured Groq model |
| `GEMINI_MODEL` | Configured Gemini model |
| `KAFKA_BOOTSTRAP_SERVERS` | Kafka broker address |
| `KAFKA_CLIENT_ID` | Kafka client identifier |
| `KAFKA_PUBLISH_TIMEOUT_SECONDS` | Kafka publishing timeout |
| `KAFKA_CONSUMER_TOPIC` | Kafka consumer input topic |
| `KAFKA_DLQ_TOPIC` | Kafka dead-letter topic |
| `KAFKA_CONSUMER_GROUP_ID` | Kafka consumer group identifier |
| `KAFKA_POLL_TIMEOUT_SECONDS` | Kafka consumer polling timeout |
| `KAFKA_MAX_PROCESSING_RETRIES` | Maximum event processing retries |
| `KAFKA_RETRY_BASE_DELAY_SECONDS` | Initial retry delay |
| `KAFKA_RETRY_MAX_DELAY_SECONDS` | Maximum retry delay |
| `OUTBOX_BATCH_SIZE` | Outbox publishing batch size |
| `OUTBOX_POLL_INTERVAL_SECONDS` | Outbox polling interval |
| `OUTBOX_LEASE_SECONDS` | Outbox event lease duration |
| `OUTBOX_LEASE_SAFETY_MARGIN_SECONDS` | Outbox lease safety margin |
| `OUTBOX_MAX_ATTEMPTS` | Maximum publishing attempts |

Use strong, unique secrets for production. Do not commit `.env` files or expose API keys.

---

## Frontend Configuration

The frontend environment file is:

```text
apps/web/.env.local
```

The active REST API client uses:

| Variable | Purpose |
|---|---|
| `NEXT_PUBLIC_API_BASE_URL` | Backend API origin |
| `NEXT_PUBLIC_WS_URL` | Optional WebSocket endpoint configuration |

Example for local development:

```env
NEXT_PUBLIC_API_BASE_URL=http://localhost:8000
NEXT_PUBLIC_WS_URL=ws://localhost:8000/ws
```

The active REST client builds API paths from the API base URL. Do not append `/api/v1` to `NEXT_PUBLIC_API_BASE_URL` when using the existing endpoint paths.

`NEXT_PUBLIC_WS_URL` is optional for the separate WebSocket client and is not required for the core REST API setup.

Next.js `NEXT_PUBLIC_` variables are exposed to browser-side code. Never put secrets in them.

---

## Database Setup

SupportPilot uses PostgreSQL and pgvector.

### 1. Create a PostgreSQL database

Create a dedicated database and database user using your PostgreSQL administration tools.

### 2. Enable pgvector

Connect to the application database and execute:

```sql
CREATE EXTENSION IF NOT EXISTS vector;
```

The vector extension is required for RAG embedding storage and similarity search.

### 3. Configure DATABASE_URL

Set the database connection string in:

```text
apps/api/.env
```

Use the SQLAlchemy-compatible PostgreSQL connection URL with the psycopg driver.

### 4. Apply database migrations

From `apps/api`, with the virtual environment activated:

```powershell
python -m alembic upgrade head
```

Check the current migration version:

```powershell
python -m alembic current
```

List available migration heads:

```powershell
python -m alembic heads
```

---

## Kafka Setup

SupportPilot uses Apache Kafka for asynchronous knowledge article event processing.

The repository includes a Kafka Docker Compose configuration:

```text
docker-compose.kafka.yml
```

### 1. Start Kafka

Run from the project root:

```powershell
docker compose -f docker-compose.kafka.yml up -d
```

Verify the Kafka container:

```powershell
docker ps --filter "name=supportpilot-kafka"
```

View Kafka logs:

```powershell
docker logs supportpilot-kafka
```

### 2. Create the required topics

Create the main event topic:

```powershell
docker exec supportpilot-kafka /opt/kafka/bin/kafka-topics.sh --bootstrap-server localhost:9092 --create --if-not-exists --topic knowledge.article.events --partitions 3 --replication-factor 1
```

Create the dead-letter queue topic:

```powershell
docker exec supportpilot-kafka /opt/kafka/bin/kafka-topics.sh --bootstrap-server localhost:9092 --create --if-not-exists --topic knowledge.article.events.dlq --partitions 3 --replication-factor 1
```

### 3. Verify the topics

List available topics:

```powershell
docker exec supportpilot-kafka /opt/kafka/bin/kafka-topics.sh --bootstrap-server localhost:9092 --list
```

Describe the main event topic:

```powershell
docker exec supportpilot-kafka /opt/kafka/bin/kafka-topics.sh --bootstrap-server localhost:9092 --describe --topic knowledge.article.events
```

Describe the dead-letter topic:

```powershell
docker exec supportpilot-kafka /opt/kafka/bin/kafka-topics.sh --bootstrap-server localhost:9092 --describe --topic knowledge.article.events.dlq
```

The application uses these event topics:

| Topic | Purpose |
|---|---|
| `knowledge.article.events` | Knowledge article events |
| `knowledge.article.events.dlq` | Dead-letter events |

The topics must exist before the workers process events.

### 4. Configure the Kafka connection

Configure `KAFKA_BOOTSTRAP_SERVERS` according to where the application runs:

- When the API and workers run directly on the host, use `localhost:9092`.
- When application containers run on the same Docker Compose network, use `broker:19092`.

**Important:** The supplied Kafka configuration uses a single broker with replication factor 1. It is suitable for local development and testing, but does not provide production broker redundancy.

### 5. Stop Kafka

To stop the Kafka container:

```powershell
docker compose -f docker-compose.kafka.yml down
```

---

## Running SupportPilot

Run each component in a separate terminal.

### 1. Start the Backend API

From `apps/api`:

```powershell
.\.venv\Scripts\Activate.ps1
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Backend URL:

```text
http://localhost:8000
```

### 2. Start the Frontend

From `apps/web`:

```powershell
npm run dev
```

Frontend URL:

```text
http://localhost:3000
```

### 3. Start the Kafka Consumer

From `apps/api`:

```powershell
.\.venv\Scripts\Activate.ps1
python -m app.workers.kafka_consumer
```

### 4. Start the Outbox Publisher

Open another terminal in `apps/api`:

```powershell
.\.venv\Scripts\Activate.ps1
python -m app.workers.outbox_publisher
```

The Kafka consumer processes article events, while the outbox publisher publishes pending database events to Kafka.

---

## Testing

### Backend Tests

From `apps/api`:

```powershell
python -m pytest -q
```

Run an individual test file:

```powershell
python -m pytest .\tests\test_rag_ingestion.py -q
```

### Frontend Tests

From `apps/web`, run Vitest in one-shot mode:

```powershell
npm run test -- --run
```

### TypeScript Validation

```powershell
npx tsc --noEmit
```

### Production Build

```powershell
npm run build
```

### End-to-End Tests

```powershell
npm run test:e2e
```

---

## API Documentation

FastAPI provides interactive API documentation.

After starting the backend, visit:

| Documentation | URL |
|---|---|
| Swagger UI | http://localhost:8000/docs |
| ReDoc | http://localhost:8000/redoc |
| Health Endpoint | http://localhost:8000/api/v1/health |

---

## Troubleshooting

### PostgreSQL Connection Failed

- Verify PostgreSQL is running.
- Check the database name, username, password and port.
- Verify that `DATABASE_URL` points to the intended database.
- Confirm that the pgvector extension is available and enabled.

### pgvector Extension Error

Connect to the application database and check:

```sql
SELECT * FROM pg_extension WHERE extname = 'vector';
```

If the extension is available but not enabled:

```sql
CREATE EXTENSION IF NOT EXISTS vector;
```

### spaCy Model Not Found

Run:

```powershell
python -m spacy download en_core_web_sm
```

### Kafka Connection Failed

Check whether the broker is running:

```powershell
docker ps --filter "name=supportpilot-kafka"
```

Inspect Kafka logs:

```powershell
docker logs supportpilot-kafka
```

Verify that `KAFKA_BOOTSTRAP_SERVERS` points to the correct broker address for the application's runtime environment.

### Frontend Cannot Connect to Backend

- Verify that the backend is running.
- Check `NEXT_PUBLIC_API_BASE_URL`.
- Confirm that the frontend origin is included in the backend's `FRONTEND_ORIGIN`.
- Restart the Next.js development server after changing environment variables.

---

## Security Notes

- Never commit `.env` or `.env.local` files.
- Never expose JWT signing secrets or LLM API keys.
- Use separate credentials for development, testing and production.
- Keep PostgreSQL and Kafka inaccessible from the public internet.
- Configure production CORS origins explicitly.
- Protect database backups and Kafka dead-letter data because they may contain sensitive information.
- Use HTTPS in production.

---

## Project Status

SupportPilot's application implementation includes the frontend, backend, RAG pipeline, AI integrations, database persistence, and Kafka-based asynchronous processing.

Production deployment and infrastructure configuration are separate from the local development instructions in this README.

---

## License

Add the appropriate license before distributing or accepting contributions to this repository.