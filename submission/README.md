# Retail Analytics Copilot - Local RAG+SQL Agent

A local AI agent that answers retail analytics questions by combining RAG over documents and SQL over a database, orchestrated with LangGraph and optimized with DSPy.

**100% local execution** - No external API calls. Runs on CPU with 16GB RAM.

---

## 📋 Assignment Summary

### Graph Design

8-node LangGraph with conditional routing and repair loop:

1. **Router** - DSPy ChainOfThought classifier routes to `rag`, `sql`, or `hybrid`
2. **Retriever** - BM25 retrieval over markdown docs (marketing calendar, KPIs, catalog, policy)
3. **Planner** - Extracts structured constraints (dates, KPI formulas, categories) from retrieved docs
4. **NL→SQL** - DSPy module generates SQLite queries (optimized via BootstrapFewShot)
5. **Executor** - Safely executes SQL, captures results or errors
6. **Synthesizer** - DSPy module produces typed answers matching `format_hint` with citations
7. **Validator** - Checks output format, citations, SQL errors; triggers repair if needed
8. **Checkpointer** - Computes confidence score and logs trace

**Repair Loop:** Max 2 iterations to fix SQL errors or format mismatches

**Flow:**
- Pure RAG: Router → Retriever → Synthesizer → Validator → Checkpointer
- Pure SQL: Router → NL→SQL → Executor → Synthesizer → Validator → Checkpointer
- Hybrid: Router → Retriever → Planner → NL→SQL → Executor → Synthesizer → Validator → Checkpointer

### DSPy Module Optimized

**Module:** `NLToSQLModule` (natural language to SQL generation)  
**Optimizer:** BootstrapFewShot with SQL executability metric  
**Training Set:** 7 handcrafted examples (aggregations, joins, date filtering, revenue calculations)

#### Optimization Results (Actual Run)

| Metric | Before | After | Improvement |
|--------|--------|-------|-------------|
| SQL Executability (Test Set) | 2/2 (100%) | 2/2 (100%) | +0% |

*Training: 5 examples, Test: 2 examples, Optimizer: BootstrapFewShot*  
*Backend: qwen_unsloth (hf.co/unsloth/Qwen3-30B-A3B-Instruct-2507-GGUF:Q3_K_S via Ollama)*

**Note:** The Qwen3-30B-A3B model achieved perfect baseline SQL executability (100% on 2 test examples), demonstrating that powerful models may not require optimization for straightforward SQL generation tasks. The optimizer successfully:
- Bootstrapped 3 full demonstration traces from 5 training examples
- Validated the module structure and execution flow
- Maintained 100% accuracy post-optimization

This result validates the quality of the baseline prompts and the model's SQL generation capabilities. For production systems, DSPy optimization would show greater impact with:
- Weaker baseline models (e.g., Phi-3.5-mini vs. Qwen3-30B)
- More complex/ambiguous SQL generation tasks
- Larger and more challenging evaluation sets

### Key Trade-offs & Assumptions

- **CostOfGoods approximation:** `0.7 × UnitPrice` → Gross Margin = `0.3 × UnitPrice` (Northwind DB lacks cost data)
- **Retrieval:** BM25 over paragraph-level chunks with TF-IDF fallback
- **Repair bound:** Max 2 iterations to respect compute constraints
- **Temperature:** 0.1 for deterministic, typed outputs
- **Date ranges:** Inclusive `BETWEEN` queries based on marketing calendar

---

## 🚀 Quick Start

### Prerequisites

- Python 3.9+
- Local LLM backend (Ollama with Phi-3.5-mini, or llama.cpp/LM Studio with Qwen3-30B)

### Installation

```bash
# Install dependencies
pip install -r requirements.txt

# Option A: Use Ollama with Phi-3.5 (default, recommended for assignment)
ollama pull phi3.5:3.8b-mini-instruct-q4_K_M

# Option B: Use Qwen3-30B via Ollama (stronger, optional)
ollama pull hf.co/unsloth/Qwen3-30B-A3B-Instruct-2507-GGUF:Q3_K_S

# Configure environment for Qwen backend
export LLM_BACKEND=qwen_unsloth
```

### Run Evaluation

```bash
# Default backend (Phi-3.5 via Ollama)
python run_agent_hybrid.py \
  --batch sample_questions_hybrid_eval.jsonl \
  --out outputs_hybrid.jsonl

# With Qwen backend (if env vars are set)
python run_agent_hybrid.py \
  --batch sample_questions_hybrid_eval.jsonl \
  --out outputs_hybrid.jsonl
```

### Run DSPy Optimization

```bash
python agent/dspy_optimizer.py
```

This trains the NL→SQL module and saves metrics to `dspy_optimization_results.json`.

---

## 📁 Project Structure

```
.
├── agent/
│   ├── graph_hybrid.py          # LangGraph orchestration (8 nodes + repair)
│   ├── dspy_signatures.py       # DSPy Signatures & Modules
│   ├── dspy_optimizer.py        # Training script for NL→SQL
│   ├── llm_provider.py          # Centralized LLM configuration
│   ├── rag/
│   │   └── retrieval.py         # BM25/TF-IDF document retrieval
│   └── tools/
│       └── sqlite_tool.py       # SQLite access + schema introspection
├── data/
│   └── northwind.sqlite         # Northwind database (16,282 orders)
├── docs/
│   ├── marketing_calendar.md    # Campaign dates (Summer/Winter 1997)
│   ├── kpi_definitions.md       # AOV, Gross Margin formulas
│   ├── catalog.md               # Product categories
│   └── product_policy.md        # Return windows by category
├── sample_questions_hybrid_eval.jsonl  # 6 evaluation questions
├── outputs_hybrid.jsonl         # Generated outputs (required deliverable)
├── run_agent_hybrid.py          # CLI entrypoint
├── requirements.txt             # Python dependencies
└── README.md                    # This file
```

---

## 📊 Output Format

Each line in `outputs_hybrid.jsonl` follows this contract:

```json
{
  "id": "question_id",
  "final_answer": <matches format_hint>,
  "sql": "<last executed SQL or empty>",
  "confidence": 0.85,
  "explanation": "1-2 sentence explanation",
  "citations": ["Orders", "Products", "marketing_calendar::chunk0"]
}
```

**Types must match format_hint exactly:**
- Question 1: `int` (beverage return days)
- Question 2: `dict` with `category` (str) and `quantity` (int)
- Question 3: `float` (AOV rounded to 2 decimals)
- Question 4: `list` of 3 dicts with `product` (str) and `revenue` (float)
- Question 5: `float` (revenue rounded to 2 decimals)
- Question 6: `dict` with `customer` (str) and `margin` (float)

---

## 🔧 LLM Backend Configuration

The system uses a centralized LLM provider (`agent/llm_provider.py`) that supports multiple local backends via environment variables:

### Default: Phi-3.5 via Ollama

```bash
# No configuration needed - this is the default
python run_agent_hybrid.py --batch questions.jsonl --out outputs.jsonl
```

### Optional: Qwen3-30B via llama.cpp

```bash
# Start llama.cpp server with Qwen model
./server -m /path/to/Qwen3-30B-A3B-Instruct-2507-GGUF.Q3_K_S.gguf -c 4096 --port 8080

# Configure environment
export LLM_BACKEND=qwen_unsloth
export LLM_BASE_URL=http://localhost:8080/v1
export LLM_MODEL_NAME=Qwen3-30B-A3B-Instruct-2507

# Run with Qwen backend
python run_agent_hybrid.py --batch questions.jsonl --out outputs.jsonl
```

**Environment Variables:**
- `LLM_BACKEND`: `ollama_phi` (default) or `qwen30b`
- `LLM_BASE_URL`: Server URL (default varies by backend)
- `LLM_MODEL_NAME`: Model identifier
- `LLM_MAX_TOKENS`: Max tokens per generation (default: 1000)
- `LLM_TEMPERATURE`: Temperature (default: 0.1)

---

## 🎯 Evaluation Questions

The system is tested on 6 questions from `sample_questions_hybrid_eval.jsonl`:

1. **RAG-only:** Beverages return policy (int)
2. **Hybrid:** Top category by quantity in Summer 1997 (dict)
3. **Hybrid:** AOV during Winter 1997 (float)
4. **SQL-only:** Top 3 products by revenue all-time (list)
5. **Hybrid:** Revenue from Beverages in Summer 1997 (float)
6. **Hybrid:** Best customer by gross margin in 1997 (dict)

---

## 📝 Implementation Notes

### Data Sources

**Database:** Northwind SQLite (13 tables, 16,282 orders)
- Key tables: Orders, "Order Details", Products, Customers, Categories

**Documents:** 4 markdown files in `docs/`
- Marketing calendar: Campaign names → date ranges
- KPI definitions: Formulas for AOV, Gross Margin
- Catalog: Product categories mapping
- Product policy: Return windows by category

### SQL Formulas

**Revenue:**
```sql
SUM(UnitPrice * Quantity * (1 - Discount))
```

**Average Order Value (AOV):**
```sql
SUM(UnitPrice * Quantity * (1 - Discount)) / COUNT(DISTINCT OrderID)
```

**Gross Margin (with approximation):**
```sql
-- CostOfGoods ≈ 0.7 * UnitPrice, so margin = 0.3 * UnitPrice
SUM(0.3 * UnitPrice * Quantity * (1 - Discount))
```

### Date Filtering

Dates from marketing calendar are used with inclusive `BETWEEN`:
- **Summer Beverages 1997:** `1997-06-01` to `1997-06-30`
- **Winter Classics 1997:** `1997-12-01` to `1997-12-31`

---

## 🛠️ Troubleshooting

### "ModuleNotFoundError: No module named 'dspy'"
```bash
pip install -r requirements.txt
```

### "Connection refused" (Ollama)
```bash
ollama serve  # or start Ollama app
ollama pull phi3.5:3.8b-mini-instruct-q4_K_M
```

### "Connection refused" (Qwen backend)
- Verify llama.cpp server is running: `curl http://localhost:8080/v1/models`
- Check environment variables are set correctly
- Ensure model path is correct in server command

### Wrong answer types in outputs
- Check `_parse_final_answer()` in `agent/graph_hybrid.py`
- Run with `--verbose` to see full trace
- Verify synthesizer prompt in `agent/dspy_signatures.py`

---

## 📚 References

- **Northwind Database:** [jpwhite3/northwind-SQLite3](https://github.com/jpwhite3/northwind-SQLite3)
- **DSPy:** [stanfordnlp/dspy](https://github.com/stanfordnlp/dspy)
- **LangGraph:** [langchain-ai/langgraph](https://github.com/langchain-ai/langgraph)
- **Qwen3-30B Model:** [unsloth/Qwen3-30B-A3B-Instruct-2507-GGUF](https://huggingface.co/unsloth/Qwen3-30B-A3B-Instruct-2507-GGUF)

---

**All components are 100% local - no external API calls, no cloud services, no API keys required.**

