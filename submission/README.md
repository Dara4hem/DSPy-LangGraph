# Retail Analytics Copilot

A local AI agent that answers business questions about retail data by combining document retrieval (RAG) with SQL queries against a database. Built with LangGraph for orchestration and DSPy for optimizing LLM prompts.

**Runs entirely locally** - no external API calls needed.

---

## Overview

This tool helps answer questions like:
- "What was our average order value in December 1997?"
- "Which product category sold the most during summer?"
- "What's the return policy for beverages?"

It routes questions intelligently:
- **RAG-only** for policy/document lookups
- **SQL-only** for pure database queries
- **Hybrid** for questions needing both context and data

The agent uses a multi-step graph to plan, execute, and validate answers with proper citations.

---

## How It Works

### Architecture

The system uses a **LangGraph** state machine with 9 nodes:

1. **Router** - Classifies questions (rag/sql/hybrid) using DSPy
2. **Retriever** - BM25 search over markdown docs
3. **Planner** - Extracts constraints (dates, categories, KPIs)
4. **NL→SQL** - Generates SQLite queries using DSPy
5. **Executor** - Runs queries safely, captures results
6. **Synthesizer** - Produces typed answers with citations
7. **Validator** - Checks output format and citations
8. **Repair** - Fixes SQL errors or invalid outputs (max 2 attempts)
9. **Checkpointer** - Logs trace and computes confidence

**Example flow (hybrid question):**
```
Router → Retriever → Planner → NL→SQL → Executor → Synthesizer → Validator → Checkpointer
```

### Data Sources

- **Database**: Northwind SQLite (~800 orders, products, customers)
- **Documents**: 
  - `marketing_calendar.md` - Campaign dates
  - `kpi_definitions.md` - Formulas for AOV, gross margin
  - `catalog.md` - Product categories
  - `product_policy.md` - Return policies

### DSPy Optimization

I used DSPy's `BootstrapFewShot` optimizer on the NL→SQL module:
- **Training**: 5 handcrafted examples
- **Test**: 2 examples
- **Metric**: SQL executability (queries run without errors)

**Results**: Baseline 100% → Optimized 100%

The strong model (Qwen3-30B) already handles these queries perfectly, so optimization didn't change much. In practice, DSPy helps more with weaker models or harder tasks.

---

## Installation

**Requirements:**
- Python 3.9+
- Local LLM via Ollama (I use Qwen3-30B)

**Setup:**
```bash
# Install Python dependencies
pip install -r requirements.txt

# Pull the model (if using Ollama)
ollama pull hf.co/unsloth/Qwen3-30B-A3B-Instruct-2507-GGUF:Q3_K_S
```

---

## Usage

### Run on Example Questions

```bash
python run_agent_hybrid.py \
  --batch sample_questions_hybrid_eval.jsonl \
  --out outputs_hybrid.jsonl
```

This processes 6 evaluation questions and writes answers to `outputs_hybrid.jsonl`.

### Configure LLM Backend

By default, uses Phi-3.5 via Ollama. To use a different model:

```bash
# Set environment variables
export LLM_BACKEND=qwen_unsloth
export LLM_MODEL_NAME="hf.co/unsloth/Qwen3-30B-A3B-Instruct-2507-GGUF:Q3_K_S"

# Run
python run_agent_hybrid.py --batch questions.jsonl --out results.jsonl
```

### Run DSPy Optimizer

```bash
cd submission
python agent/dspy_optimizer.py
```

Outputs metrics to `dspy_optimization_results.json`.

---

## Project Structure

```
submission/
├── agent/
│   ├── graph_hybrid.py       # LangGraph orchestration
│   ├── dspy_signatures.py    # DSPy modules (Router, NL→SQL, Synthesizer)
│   ├── dspy_optimizer.py     # Optimization script
│   ├── llm_provider.py       # Centralized LLM config
│   ├── rag/retrieval.py      # BM25 document retriever
│   └── tools/sqlite_tool.py  # Safe SQL execution
├── data/northwind.sqlite     # Sample retail database
├── docs/                     # Business documents for RAG
├── run_agent_hybrid.py       # Main CLI
└── outputs_hybrid.jsonl      # Example results
```

---

## Design Decisions

### Trade-offs

- **Cost approximation**: Northwind lacks cost data, so I approximate `CostOfGoods ≈ 0.7 × UnitPrice` for margin calculations
- **Retrieval method**: BM25 is simple and works well for small doc sets; more sophisticated embedding methods would help at scale
- **Repair limit**: Bounded to 2 repair attempts to avoid infinite loops
- **Local-only**: All LLM calls go through Ollama - no external APIs, no costs

### Why These Tools?

- **LangGraph**: Makes the multi-step reasoning explicit and debuggable
- **DSPy**: Lets me optimize prompts systematically instead of hand-tuning
- **SQLite**: Lightweight, no server needed
- **Ollama**: Free, local model serving

---

## Limitations & Future Work

- **Small dataset**: Only ~800 orders; real systems need more data
- **Simple retrieval**: BM25 works but misses semantic similarity
- **No learning from feedback**: Could log corrections and retrain
- **Approximate costs**: Need actual cost data for real margin analysis
- **Single-user**: No concurrent queries or caching

Future improvements:
- Add vector embeddings for better retrieval
- Support streaming responses
- Add a web UI
- Expand to more data sources (APIs, CSVs, etc.)

---

## Example Questions & Answers

See `sample_questions_hybrid_eval.jsonl` for 6 test questions like:
- Return policy lookups (RAG)
- Top products by revenue (SQL)
- Category performance in specific time periods (hybrid)

Answers in `outputs_hybrid.jsonl` include the final value, SQL used, confidence score, and citations.

---

## License

MIT

---

Built with [DSPy](https://github.com/stanfordnlp/dspy), [LangGraph](https://github.com/langchain-ai/langgraph), and [Ollama](https://ollama.ai/).
