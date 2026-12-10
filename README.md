# BIS Mitra - AI-Powered Intelligent Assistant for Indian Standards

**Problem Statement 26107**: AI-Powered Intelligent Assistant for Indian Standards and BIS Services (Department of Consumer Affairs, Ministry of Consumer Affairs, Food & Public Distribution)

## 🏗️ Architecture Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                        BIS Mitra MVP                            │
├─────────────────────────────────────────────────────────────────┤
│  Frontend (Next.js + TypeScript + Tailwind)                    │
│  ├── Chat Interface with Streaming                             │
│  ├── Citation Inspector (Live Source Panel)                    │
│  ├── Product Compliance Checker                                │
│  ├── Persona Selector (MSME/Consumer/Student)                  │
│  └── Language Selector (EN/HI/TA/BN/MR)                        │
├─────────────────────────────────────────────────────────────────┤
│  Backend (FastAPI + LangGraph)                                 │
│  ├── /api/chat (Streaming)                                     │
│  ├── /api/compliance-check                                     │
│  ├── /api/labs                                                 │
│  └── /api/health                                               │
├─────────────────────────────────────────────────────────────────┤
│  Agent (LangGraph Multi-Tool)                                  │
│  ├── search_bis_standards_hybrid()  (Vector + BM25 + Rerank)  │
│  ├── recommend_applicable_standards() (QCO + HSN mapping)      │
│  ├── find_testing_labs()           (SQL + Geo filter)          │
│  ├── get_certification_roadmap()   (Scheme + Fees + Timeline)  │
│  └── hallmarking_and_consumer_guide() (HUID + Complaints)      │
├─────────────────────────────────────────────────────────────────┤
│  Data Layer                                                    │
│  ├── Qdrant (Hybrid Vector Search)                             │
│  ├── PostgreSQL (Structured: Labs, QCO, Fees, Hallmarking)     │
│  └── Redis (Semantic Cache)                                    │
└─────────────────────────────────────────────────────────────────┘
```

## 🚀 Quick Start

### Prerequisites
- Docker & Docker Compose
- Node.js 18+ & npm
- Python 3.11+
- LLM API Key (Gemini/Groq/OpenAI)

### 1. Start Infrastructure
```powershell
# Start Qdrant, PostgreSQL, Redis
docker-compose up -d

# Verify services
docker-compose ps
# Should show: bismitra-qdrant, bismitra-postgres, bismitra-redis (all healthy)
```

### 2. Configure Environment
```powershell
# Copy and edit environment file
cp .env.example .env

# Add your LLM API key (choose one):
# GEMINI_API_KEY=your_gemini_key
# GROQ_API_KEY=your_groq_key  
# OPENAI_API_KEY=your_openai_key
```

### 3. Backend Setup
```powershell
cd backend

# Create virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# Install dependencies
pip install -r requirements.txt

# Ingest seed data into PostgreSQL & Qdrant
python -m scripts.ingest

# Verify ingestion
python -m scripts.verify_ingestion

# Run tests
pytest -v

# Start API server
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

### 4. Frontend Setup
```powershell
cd frontend

# Install dependencies
npm install

# Run linting
npm run lint

# Build for production
npm run build

# Start development server
npm run dev
```

### 5. Access Application
- **Frontend**: http://localhost:3000
- **API Docs**: http://localhost:8000/docs
- **Health Check**: http://localhost:8000/api/health

## 🧪 Running Evaluations

```powershell
cd evals
python run_evals.py
```

Expected output: Overall score ≥ 90%

## 📁 Project Structure

```
bismitra/
├── backend/
│   ├── agent/                 # LangGraph agent & tools
│   │   ├── graph.py          # Agent workflow
│   │   ├── state.py          # State definition
│   │   ├── router.py         # Intent classification
│   │   ├── guardrails.py     # Citation enforcement
│   │   ├── cache.py          # Semantic cache
│   │   ├── multilingual.py   # Translation layer
│   │   └── tools/            # 5 core tools
│   ├── api/                  # FastAPI routes
│   ├── ingestion/            # PDF parsing pipeline
│   ├── structured_db/        # SQLAlchemy models
│   ├── vector_store/         # Qdrant client & embeddings
│   ├── observability/        # Structured logging
│   ├── scripts/              # Ingestion & verification
│   ├── tests/                # Unit/integration tests
│   ├── config.py             # Settings management
│   ├── main.py               # FastAPI app entry
│   └── requirements.txt
├── frontend/
│   ├── app/                  # Next.js App Router pages
│   ├── components/
│   │   ├── chat/             # Chat interface
│   │   ├── citation/         # Citation drawer
│   │   ├── compliance/       # Compliance checker
│   │   ├── persona/          # Persona & language selectors
│   │   └── ui/               # Shared UI components
│   ├── lib/                  # API client & utilities
│   ├── package.json
│   ├── tsconfig.json
│   └── tailwind.config.ts
├── data/seed/                # Seed datasets
│   ├── qco_products.json     # 20+ QCO products
│   ├── bis_schemes.json      # 5 certification schemes
│   ├── testing_labs.csv      # 20 BIS-recognized labs
│   ├── certification_fees.json # Fee structures
│   ├── standards_metadata.json # 20 sample standards
│   └── hallmarking_consumer.json # HUID + complaints
├── evals/                    # Evaluation suite
├── docker-compose.yml        # Infrastructure
├── .env.example              # Environment template
└── PROGRESS.md              # Milestone tracker
```

## 🔧 Key Features

### 1. Hybrid RAG with Citations
- **Dense + Sparse (BM25)** search for exact code matching (IS 13252, CRS, HUID)
- **Cross-encoder reranking** for precision
- **Strict citation enforcement**: Every claim maps to `[IS Code, Clause X, Page Y]`
- **Hallucination guardrails**: Refuses when confidence < threshold

### 2. Multi-Persona Agent
| Persona | Focus | Tools Prioritized |
|---------|-------|-------------------|
| **MSME/Manufacturer** | Certification, compliance, fees | recommend_standards, get_roadmap, find_labs |
| **Consumer** | Hallmarking, complaints, safety | hallmarking_guide, search_standards |
| **Student/Researcher** | Deep standard lookup, clauses | search_standards, recommend_standards |

### 3. Structured Data Tools
- **Testing Labs**: 20 BIS-recognized labs with geo-filtering (city/state), NABL status
- **QCO Products**: 20+ mandatory products with HSN codes, IS mappings, gazette notifications
- **Certification Fees**: Complete fee schedules for all 5 schemes
- **Hallmarking**: HUID verification, purity grades, complaint workflow

### 4. Multilingual Support
- **Languages**: English, Hindi, Tamil, Bengali, Marathi
- **Providers**: Bhashini API (Govt. of India) + LLM fallback
- **Detection**: Automatic script/keyword-based detection

### 5. Semantic Caching
- **Similarity threshold**: ≥ 0.94
- **TTL**: 24 hours
- **Storage**: Qdrant cache collection

## 📊 Evaluation Metrics

| Metric | Target | Description |
|--------|--------|-------------|
| Citation Grounding | ≥ 90% | Expected IS codes present in citations |
| Lab Lookup Accuracy | ≥ 95% | Correct labs for IS code + location |
| Hallucination Refusal | ≥ 90% | Proper refusal on out-of-scope |
| Overall Score | ≥ 90% | Combined weighted score |

## 🔑 Environment Variables

| Variable | Required | Description |
|----------|----------|-------------|
| `GEMINI_API_KEY` | One of | Google Gemini API key |
| `GROQ_API_KEY` | One of | Groq API key |
| `OPENAI_API_KEY` | One of | OpenAI API key |
| `QDRANT_URL` | No | Qdrant URL (default: http://localhost:6333) |
| `DATABASE_URL` | No | PostgreSQL URL (default: postgresql://bismitra:bismitra_dev@localhost:5432/bismitra) |
| `REDIS_URL` | No | Redis URL (default: redis://localhost:6379/0) |
| `BHASHINI_API_KEY` | No | Bhashini API for translation |
| `EMBEDDING_MODEL` | No | Embedding model (default: all-MiniLM-L6-v2) |

## 🐳 Docker Services

| Service | Port | Health Check |
|---------|------|--------------|
| Qdrant | 6333, 6334 | `/health` |
| PostgreSQL | 5432 | `pg_isready` |
| Redis | 6379 | `PING` |

## 📝 Milestone Progress

See [PROGRESS.md](PROGRESS.md) for detailed milestone tracking.

## 🤝 Contributing

1. Follow the 6-milestone build plan in PROGRESS.md
2. Run `pytest` and `npm run lint` before committing
3. Ensure evaluation score ≥ 90% before merging

## 📄 License

Government of India - Department of Consumer Affairs Project
Built for SIH/DoCA Problem Statement 26107