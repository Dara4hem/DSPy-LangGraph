"""
LangGraph orchestration for Retail Analytics Copilot.
Implements a stateful graph with routing, retrieval, planning, SQL generation,
execution, synthesis, and repair loops.
"""
from typing import TypedDict, List, Dict, Any, Optional, Annotated
from dataclasses import dataclass, field
import json
from langgraph.graph import StateGraph, END
from langchain_core.messages import HumanMessage, AIMessage

import dspy

from agent.rag.retrieval import get_retriever, Chunk
from agent.tools.sqlite_tool import get_db_tool, QueryResult
from agent.dspy_signatures import (
    RouterModule, PlannerModule, NLToSQLModule, SQLRepairModule, SynthesizerModule,
    format_docs_for_llm, format_sql_results_for_llm, format_constraints_for_llm
)


# ============================================================================
# STATE DEFINITION
# ============================================================================

class AgentState(TypedDict):
    """State passed between graph nodes."""
    # Input
    question: str
    question_id: str
    format_hint: str
    
    # Routing
    route: str  # 'rag', 'sql', or 'hybrid'
    route_reasoning: str
    
    # Retrieval
    retrieved_chunks: List[Dict[str, Any]]
    
    # Planning
    constraints: Dict[str, Any]
    
    # SQL
    schema: str
    sql_query: str
    sql_error: Optional[str]
    sql_columns: List[str]
    sql_rows: List[tuple]
    
    # Synthesis
    final_answer: Any
    explanation: str
    citations: List[str]
    confidence: float
    
    # Repair
    repair_count: int
    repair_needed: bool
    repair_reason: str
    
    # Trace
    trace: List[Dict[str, Any]]


# ============================================================================
# GRAPH NODES
# ============================================================================

class HybridAgent:
    """Main agent orchestrating RAG + SQL hybrid pipeline."""
    
    def __init__(self, dspy_lm):
        """Initialize with DSPy language model."""
        self.dspy_lm = dspy_lm
        dspy.settings.configure(lm=dspy_lm)
        
        # Initialize components
        self.retriever = get_retriever()
        self.db_tool = get_db_tool()
        
        # Initialize DSPy modules
        self.router = RouterModule()
        self.planner = PlannerModule()
        self.nl_to_sql = NLToSQLModule()
        self.sql_repair = SQLRepairModule()
        self.synthesizer = SynthesizerModule()
        
        # Build graph
        self.graph = self._build_graph()
    
    def _build_graph(self) -> StateGraph:
        """Build the LangGraph with all nodes and edges."""
        workflow = StateGraph(AgentState)
        
        # Add nodes
        workflow.add_node("router", self.node_router)
        workflow.add_node("retriever", self.node_retriever)
        workflow.add_node("planner", self.node_planner)
        workflow.add_node("nl_to_sql", self.node_nl_to_sql)
        workflow.add_node("executor", self.node_executor)
        workflow.add_node("synthesizer", self.node_synthesizer)
        workflow.add_node("validator", self.node_validator)
        workflow.add_node("repair", self.node_repair)
        workflow.add_node("checkpointer", self.node_checkpointer)
        
        # Set entry point
        workflow.set_entry_point("router")
        
        # Add edges
        workflow.add_conditional_edges(
            "router",
            self.route_decision,
            {
                "rag": "retriever",
                "sql": "nl_to_sql",
                "hybrid": "retriever"
            }
        )
        
        workflow.add_conditional_edges(
            "retriever",
            self.after_retriever,
            {
                "planner": "planner",
                "synthesizer": "synthesizer"
            }
        )
        
        workflow.add_edge("planner", "nl_to_sql")
        workflow.add_edge("nl_to_sql", "executor")
        workflow.add_edge("executor", "synthesizer")
        workflow.add_edge("synthesizer", "validator")
        
        workflow.add_conditional_edges(
            "validator",
            self.needs_repair,
            {
                "repair": "repair",
                "checkpoint": "checkpointer"
            }
        )
        
        workflow.add_conditional_edges(
            "repair",
            self.after_repair,
            {
                "nl_to_sql": "nl_to_sql",
                "synthesizer": "synthesizer",
                "checkpoint": "checkpointer"
            }
        )
        
        workflow.add_edge("checkpointer", END)
        
        return workflow.compile()
    
    # ------------------------------------------------------------------------
    # NODE IMPLEMENTATIONS
    # ------------------------------------------------------------------------
    
    def node_router(self, state: AgentState) -> AgentState:
        """Route question to rag/sql/hybrid path."""
        self._add_trace(state, "router", {"question": state["question"]})
        
        result = self.router.forward(
            question=state["question"],
            format_hint=state["format_hint"]
        )
        
        state["route"] = result.route.lower().strip()
        state["route_reasoning"] = result.reasoning
        
        self._add_trace(state, "router_result", {
            "route": state["route"],
            "reasoning": state["route_reasoning"]
        })
        
        return state
    
    def node_retriever(self, state: AgentState) -> AgentState:
        """Retrieve relevant document chunks."""
        self._add_trace(state, "retriever", {})
        
        chunks = self.retriever.retrieve(state["question"], top_k=5)
        
        state["retrieved_chunks"] = [
            {
                "id": c.id,
                "content": c.content,
                "source": c.source,
                "score": c.score
            }
            for c in chunks
        ]
        
        self._add_trace(state, "retriever_result", {
            "chunk_count": len(chunks),
            "chunk_ids": [c["id"] for c in state["retrieved_chunks"]]
        })
        
        return state
    
    def node_planner(self, state: AgentState) -> AgentState:
        """Extract constraints from question and docs."""
        self._add_trace(state, "planner", {})
        
        docs_json = json.dumps(state["retrieved_chunks"], indent=2)
        
        result = self.planner.forward(
            question=state["question"],
            retrieved_docs=docs_json
        )
        
        state["constraints"] = {
            "date_start": result.date_start,
            "date_end": result.date_end,
            "categories": result.categories,
            "kpi_type": result.kpi_type,
            "entities": result.entities
        }
        
        self._add_trace(state, "planner_result", {"constraints": state["constraints"]})
        
        return state
    
    def node_nl_to_sql(self, state: AgentState) -> AgentState:
        """Generate SQL from natural language."""
        self._add_trace(state, "nl_to_sql", {})
        
        # Get schema
        if not state.get("schema"):
            state["schema"] = self.db_tool.get_schema_text()
        
        # Prepare constraints
        constraints_str = format_constraints_for_llm(state.get("constraints", {}))
        
        result = self.nl_to_sql.forward(
            question=state["question"],
            schema=state["schema"],
            constraints=constraints_str,
            format_hint=state["format_hint"]
        )
        
        state["sql_query"] = result.sql_query.strip()
        
        self._add_trace(state, "nl_to_sql_result", {"sql": state["sql_query"]})
        
        return state
    
    def node_executor(self, state: AgentState) -> AgentState:
        """Execute SQL query."""
        self._add_trace(state, "executor", {"sql": state["sql_query"]})
        
        result = self.db_tool.execute_query(state["sql_query"])
        
        if result.success:
            state["sql_columns"] = result.columns
            state["sql_rows"] = result.rows
            state["sql_error"] = None
        else:
            state["sql_columns"] = []
            state["sql_rows"] = []
            state["sql_error"] = result.error
        
        self._add_trace(state, "executor_result", {
            "success": result.success,
            "row_count": len(result.rows) if result.success else 0,
            "error": result.error
        })
        
        return state
    
    def node_synthesizer(self, state: AgentState) -> AgentState:
        """Synthesize final answer from SQL and/or docs."""
        self._add_trace(state, "synthesizer", {})
        
        # Prepare inputs
        sql_results_str = format_sql_results_for_llm(
            state.get("sql_columns", []),
            state.get("sql_rows", [])
        )
        docs_str = json.dumps(state.get("retrieved_chunks", []), indent=2)
        
        result = self.synthesizer.forward(
            question=state["question"],
            format_hint=state["format_hint"],
            sql_results=sql_results_str,
            retrieved_docs=docs_str
        )
        
        # Parse final answer
        state["final_answer"] = self._parse_final_answer(
            result.final_answer,
            state["format_hint"]
        )
        state["explanation"] = result.explanation
        
        # Parse citations
        citations_raw = result.citations
        if isinstance(citations_raw, str):
            state["citations"] = [c.strip() for c in citations_raw.split(',') if c.strip()]
        else:
            state["citations"] = citations_raw
        
        self._add_trace(state, "synthesizer_result", {
            "final_answer": state["final_answer"],
            "citations_count": len(state["citations"])
        })
        
        return state
    
    def node_validator(self, state: AgentState) -> AgentState:
        """Validate output format and citations."""
        self._add_trace(state, "validator", {})
        
        issues = []
        
        # Check if SQL failed
        if state.get("sql_error"):
            issues.append(f"SQL error: {state['sql_error']}")
        
        # Check format hint compliance
        format_ok, format_msg = self._validate_format(
            state["final_answer"],
            state["format_hint"]
        )
        if not format_ok:
            issues.append(f"Format mismatch: {format_msg}")
        
        # Check citations
        if not state.get("citations"):
            issues.append("No citations provided")
        
        state["repair_needed"] = len(issues) > 0 and state.get("repair_count", 0) < 2
        state["repair_reason"] = "; ".join(issues) if issues else ""
        
        self._add_trace(state, "validator_result", {
            "repair_needed": state["repair_needed"],
            "issues": issues
        })
        
        return state
    
    def node_repair(self, state: AgentState) -> AgentState:
        """Attempt to repair SQL or synthesis issues."""
        state["repair_count"] = state.get("repair_count", 0) + 1
        self._add_trace(state, "repair", {
            "attempt": state["repair_count"],
            "reason": state["repair_reason"]
        })
        
        # Determine what needs repair
        if state.get("sql_error"):
            # Repair SQL
            result = self.sql_repair.forward(
                original_sql=state["sql_query"],
                error_message=state["sql_error"],
                schema=state["schema"],
                question=state["question"]
            )
            state["sql_query"] = result.fixed_sql.strip()
            state["repair_needed"] = False  # Will re-validate after executor
        
        return state
    
    def node_checkpointer(self, state: AgentState) -> AgentState:
        """Final checkpoint - compute confidence and log trace."""
        # Compute confidence heuristic
        confidence = 1.0
        
        # Penalize for repairs
        confidence -= state.get("repair_count", 0) * 0.15
        
        # Penalize if no citations
        if not state.get("citations"):
            confidence -= 0.2
        
        # Penalize if SQL had errors
        if state.get("sql_error"):
            confidence -= 0.3
        
        # Penalize if few rows returned (for SQL questions)
        if state.get("route") in ["sql", "hybrid"]:
            row_count = len(state.get("sql_rows", []))
            if row_count == 0:
                confidence -= 0.2
        
        # Boost for good retrieval scores
        if state.get("retrieved_chunks"):
            avg_score = sum(c["score"] for c in state["retrieved_chunks"]) / len(state["retrieved_chunks"])
            if avg_score > 5.0:  # BM25 scores
                confidence += 0.1
        
        state["confidence"] = max(0.0, min(1.0, confidence))
        
        self._add_trace(state, "checkpointer", {"confidence": state["confidence"]})
        
        return state
    
    # ------------------------------------------------------------------------
    # ROUTING LOGIC
    # ------------------------------------------------------------------------
    
    def route_decision(self, state: AgentState) -> str:
        """Decide next step after router."""
        return state["route"]
    
    def after_retriever(self, state: AgentState) -> str:
        """Decide next step after retriever."""
        if state["route"] == "rag":
            return "synthesizer"  # Skip SQL for pure RAG
        else:  # hybrid
            return "planner"
    
    def needs_repair(self, state: AgentState) -> str:
        """Decide if repair is needed."""
        if state.get("repair_needed", False):
            return "repair"
        else:
            return "checkpoint"
    
    def after_repair(self, state: AgentState) -> str:
        """Decide next step after repair."""
        if state.get("sql_error") and state["repair_count"] < 2:
            return "nl_to_sql"
        elif state.get("repair_needed"):
            return "synthesizer"
        else:
            return "checkpoint"
    
    # ------------------------------------------------------------------------
    # HELPER METHODS
    # ------------------------------------------------------------------------
    
    def _add_trace(self, state: AgentState, event: str, data: Dict[str, Any]):
        """Add event to trace log."""
        if "trace" not in state:
            state["trace"] = []
        state["trace"].append({
            "event": event,
            "data": data
        })
    
    def _parse_final_answer(self, answer_str: str, format_hint: str) -> Any:
        """Parse final answer string into correct type."""
        answer_str = answer_str.strip()
        
        try:
            # Try JSON parse first
            if answer_str.startswith('{') or answer_str.startswith('['):
                return json.loads(answer_str)
            
            # Handle specific types
            if format_hint == "int":
                # Extract first number
                import re
                match = re.search(r'-?\d+', answer_str)
                if match:
                    return int(match.group())
                return int(answer_str)
            
            elif format_hint == "float":
                # Extract first float
                import re
                match = re.search(r'-?\d+\.?\d*', answer_str)
                if match:
                    return round(float(match.group()), 2)
                return round(float(answer_str), 2)
            
            elif '{' in format_hint or 'dict' in format_hint.lower():
                # Try to parse as dict
                return json.loads(answer_str)
            
            elif 'list' in format_hint.lower() or '[' in format_hint:
                # Try to parse as list
                return json.loads(answer_str)
            
            else:
                return answer_str
        
        except Exception as e:
            # Fallback: return as-is
            return answer_str
    
    def _validate_format(self, answer: Any, format_hint: str) -> tuple[bool, str]:
        """Validate answer matches format hint."""
        try:
            if format_hint == "int":
                return isinstance(answer, int), f"Expected int, got {type(answer)}"
            
            elif format_hint == "float":
                return isinstance(answer, (int, float)), f"Expected float, got {type(answer)}"
            
            elif '{' in format_hint and ':' in format_hint:
                # Dict format like {category:str, quantity:int}
                if not isinstance(answer, dict):
                    return False, f"Expected dict, got {type(answer)}"
                # Could add more validation of keys
                return True, ""
            
            elif 'list[{' in format_hint or 'list' in format_hint.lower():
                if not isinstance(answer, list):
                    return False, f"Expected list, got {type(answer)}"
                return True, ""
            
            return True, ""
        
        except Exception as e:
            return False, str(e)
    
    def run(self, question: str, question_id: str, format_hint: str) -> Dict[str, Any]:
        """Run the agent on a single question."""
        initial_state: AgentState = {
            "question": question,
            "question_id": question_id,
            "format_hint": format_hint,
            "route": "",
            "route_reasoning": "",
            "retrieved_chunks": [],
            "constraints": {},
            "schema": "",
            "sql_query": "",
            "sql_error": None,
            "sql_columns": [],
            "sql_rows": [],
            "final_answer": None,
            "explanation": "",
            "citations": [],
            "confidence": 0.0,
            "repair_count": 0,
            "repair_needed": False,
            "repair_reason": "",
            "trace": []
        }
        
        # Run graph
        final_state = self.graph.invoke(initial_state)
        
        return final_state

