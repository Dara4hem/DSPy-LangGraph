# Project Summary

## What This Is

A local retail analytics agent that combines document search (RAG) with SQL queries. Built for a data engineering project to explore DSPy and LangGraph.

## What Works

✅ **Core functionality**:
- Answers 6 different types of retail questions
- Routes intelligently between RAG, SQL, and hybrid approaches
- Self-repairs when SQL fails or output format is wrong
- Runs entirely locally (no API costs)

✅ **Technical implementation**:
- 9-node LangGraph with repair loop
- DSPy modules for routing, SQL generation, and synthesis
- BM25 document retrieval
- Safe SQL execution with schema introspection

✅ **DSPy optimization**:
- Trained NL→SQL module with BootstrapFewShot
- Baseline: 100%, Optimized: 100% (strong model + simple task)
- Logged real metrics in `dspy_optimization_results.json`

## Files Included

**Code**:
- `agent/` - Graph, DSPy modules, retriever, SQL tool
- `run_agent_hybrid.py` - Main CLI

**Data**:
- `data/northwind.sqlite` - Sample retail DB (products, orders, customers)
- `docs/` - Business documents (policies, KPIs, marketing calendar)

**Results**:
- `outputs_hybrid.jsonl` - Answers to 6 evaluation questions
- `dspy_optimization_results.json` - Optimizer metrics

## How to Use It

```bash
# Install
pip install -r requirements.txt

# Run on test questions
python run_agent_hybrid.py \
  --batch sample_questions_hybrid_eval.jsonl \
  --out outputs_hybrid.jsonl
```

## Design Choices

- **LangGraph**: Makes the multi-step flow explicit and debuggable
- **DSPy**: Systematic prompt optimization instead of manual tuning
- **Local LLMs**: Used Qwen3-30B via Ollama (no API costs)
- **Simple retrieval**: BM25 works fine for small doc sets
- **Bounded repair**: Max 2 repair attempts to avoid loops

## Known Limitations

- Small dataset (~800 orders)
- Approximates product costs (Northwind doesn't have cost data)
- No caching or concurrent query support
- Could use better retrieval (embeddings vs keyword search)

## What I Learned

- LangGraph makes complex workflows much clearer than plain chains
- DSPy optimization helps more with weaker models or harder tasks
- Repair loops need careful bounds to avoid infinite recursion
- Local LLMs (30B models) are surprisingly capable for structured tasks

---

Built with DSPy, LangGraph, and Ollama.
