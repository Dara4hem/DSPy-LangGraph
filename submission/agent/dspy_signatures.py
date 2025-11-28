"""
DSPy Signatures and Modules for the Retail Analytics Copilot.
Defines input/output schemas and optimizable modules for:
- Router (classify question type)
- NL-to-SQL (generate SQL from natural language)
- Synthesizer (produce typed answers with citations)
"""
import dspy
from typing import List, Dict, Any, Optional, Literal
import json


# ============================================================================
# SIGNATURES (Input/Output schemas for LLM calls)
# ============================================================================

class RouterSignature(dspy.Signature):
    """Classify question into one of three routes: rag, sql, or hybrid."""
    question = dspy.InputField(desc="The user's question")
    format_hint = dspy.InputField(desc="Expected output format (e.g., int, float, dict, list)")
    
    route = dspy.OutputField(desc="One of: 'rag', 'sql', or 'hybrid'")
    reasoning = dspy.OutputField(desc="Brief explanation for route choice")


class PlannerSignature(dspy.Signature):
    """Extract constraints from question and retrieved docs."""
    question = dspy.InputField(desc="The user's question")
    retrieved_docs = dspy.InputField(desc="Retrieved document chunks as JSON")
    
    date_start = dspy.OutputField(desc="Start date (YYYY-MM-DD) or empty")
    date_end = dspy.OutputField(desc="End date (YYYY-MM-DD) or empty")
    categories = dspy.OutputField(desc="Product categories mentioned (comma-separated) or empty")
    kpi_type = dspy.OutputField(desc="KPI type (AOV, GM, Revenue, or empty)")
    entities = dspy.OutputField(desc="Other entities (customer, product names, etc.) or empty")


class NLToSQLSignature(dspy.Signature):
    """Generate SQLite query from natural language question and constraints."""
    question = dspy.InputField(desc="The user's question")
    schema = dspy.InputField(desc="Database schema (table and column definitions)")
    constraints = dspy.InputField(desc="Extracted constraints (dates, categories, KPIs) as JSON")
    format_hint = dspy.InputField(desc="Expected output format")
    
    sql_query = dspy.OutputField(desc="Valid SQLite query (use double quotes for 'Order Details')")
    explanation = dspy.OutputField(desc="Brief explanation of the query")


class SQLRepairSignature(dspy.Signature):
    """Fix a broken SQL query based on error message."""
    original_sql = dspy.InputField(desc="The SQL query that failed")
    error_message = dspy.InputField(desc="The error from SQLite")
    schema = dspy.InputField(desc="Database schema")
    question = dspy.InputField(desc="Original question")
    
    fixed_sql = dspy.OutputField(desc="Corrected SQL query")
    changes = dspy.OutputField(desc="What was changed")


class SynthesizerSignature(dspy.Signature):
    """Synthesize final answer from SQL results and/or docs."""
    question = dspy.InputField(desc="The user's question")
    format_hint = dspy.InputField(desc="Expected output format (int, float, dict, list)")
    sql_results = dspy.InputField(desc="SQL query results (columns and rows) as JSON, or empty")
    retrieved_docs = dspy.InputField(desc="Retrieved doc chunks as JSON, or empty")
    
    final_answer = dspy.OutputField(desc="Answer matching format_hint exactly")
    explanation = dspy.OutputField(desc="1-2 sentence explanation")
    citations = dspy.OutputField(desc="Comma-separated list of tables and doc chunk IDs used")


# ============================================================================
# MODULES (Callable components that can be optimized)
# ============================================================================

class RouterModule(dspy.Module):
    """Routes questions to rag/sql/hybrid path."""
    
    def __init__(self):
        super().__init__()
        self.predict = dspy.ChainOfThought(RouterSignature)
    
    def forward(self, question: str, format_hint: str) -> dspy.Prediction:
        """Run router classification."""
        return self.predict(question=question, format_hint=format_hint)


class PlannerModule(dspy.Module):
    """Extracts constraints from question and docs."""
    
    def __init__(self):
        super().__init__()
        self.predict = dspy.ChainOfThought(PlannerSignature)
    
    def forward(self, question: str, retrieved_docs: str) -> dspy.Prediction:
        """Extract structured constraints."""
        return self.predict(question=question, retrieved_docs=retrieved_docs)


class NLToSQLModule(dspy.Module):
    """Generates SQL from natural language (optimizable)."""
    
    def __init__(self):
        super().__init__()
        self.predict = dspy.ChainOfThought(NLToSQLSignature)
    
    def forward(self, question: str, schema: str, constraints: str, format_hint: str) -> dspy.Prediction:
        """Generate SQL query."""
        return self.predict(
            question=question,
            schema=schema,
            constraints=constraints,
            format_hint=format_hint
        )


class SQLRepairModule(dspy.Module):
    """Repairs broken SQL queries."""
    
    def __init__(self):
        super().__init__()
        self.predict = dspy.ChainOfThought(SQLRepairSignature)
    
    def forward(self, original_sql: str, error_message: str, schema: str, question: str) -> dspy.Prediction:
        """Fix SQL based on error."""
        return self.predict(
            original_sql=original_sql,
            error_message=error_message,
            schema=schema,
            question=question
        )


class SynthesizerModule(dspy.Module):
    """Synthesizes final typed answer with citations."""
    
    def __init__(self):
        super().__init__()
        self.predict = dspy.ChainOfThought(SynthesizerSignature)
    
    def forward(self, question: str, format_hint: str, sql_results: str, retrieved_docs: str) -> dspy.Prediction:
        """Produce final answer."""
        return self.predict(
            question=question,
            format_hint=format_hint,
            sql_results=sql_results,
            retrieved_docs=retrieved_docs
        )


# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

def format_docs_for_llm(chunks: List[Any]) -> str:
    """Format retrieved chunks as JSON string for LLM."""
    docs = []
    for chunk in chunks:
        docs.append({
            'id': chunk.id,
            'content': chunk.content,
            'source': chunk.source,
            'score': chunk.score
        })
    return json.dumps(docs, indent=2)


def format_sql_results_for_llm(columns: List[str], rows: List[tuple]) -> str:
    """Format SQL results as JSON string for LLM."""
    if not columns:
        return "{}"
    
    result = {
        'columns': columns,
        'rows': [list(row) for row in rows],
        'row_count': len(rows)
    }
    return json.dumps(result, indent=2)


def format_constraints_for_llm(constraints: Dict[str, Any]) -> str:
    """Format constraints dict as JSON string."""
    return json.dumps(constraints, indent=2)

