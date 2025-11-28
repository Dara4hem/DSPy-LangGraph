"""
DSPy optimization module.
Trains and optimizes the NL-to-SQL module using a small dataset.
"""
import dspy
from dspy.teleprompt import BootstrapFewShot, MIPROv2
from typing import List, Dict, Any
import json

from agent.tools.sqlite_tool import get_db_tool
from agent.dspy_signatures import NLToSQLModule, format_constraints_for_llm


# ============================================================================
# TRAINING DATA (small synthetic dataset for optimization)
# ============================================================================

TRAINING_EXAMPLES = [
    {
        "question": "What are the top 5 products by revenue?",
        "constraints": {},
        "format_hint": "list[{product:str, revenue:float}]",
        "expected_sql": """SELECT p.ProductName, SUM(od.UnitPrice * od.Quantity * (1 - od.Discount)) as revenue
FROM Products p
JOIN "Order Details" od ON p.ProductID = od.ProductID
GROUP BY p.ProductName
ORDER BY revenue DESC
LIMIT 5"""
    },
    {
        "question": "How many orders were placed in June 1997?",
        "constraints": {"date_start": "1997-06-01", "date_end": "1997-06-30"},
        "format_hint": "int",
        "expected_sql": """SELECT COUNT(*) FROM Orders WHERE OrderDate BETWEEN '1997-06-01' AND '1997-06-30'"""
    },
    {
        "question": "What is the total revenue for Beverages category?",
        "constraints": {"categories": "Beverages"},
        "format_hint": "float",
        "expected_sql": """SELECT SUM(od.UnitPrice * od.Quantity * (1 - od.Discount)) as revenue
FROM "Order Details" od
JOIN Products p ON od.ProductID = p.ProductID
JOIN Categories c ON p.CategoryID = c.CategoryID
WHERE c.CategoryName = 'Beverages'"""
    },
    {
        "question": "Which customer has the most orders?",
        "constraints": {},
        "format_hint": "{customer:str, order_count:int}",
        "expected_sql": """SELECT c.CompanyName, COUNT(o.OrderID) as order_count
FROM Customers c
JOIN Orders o ON c.CustomerID = o.CustomerID
GROUP BY c.CompanyName
ORDER BY order_count DESC
LIMIT 1"""
    },
    {
        "question": "Total quantity sold for Condiments in June 1997?",
        "constraints": {"date_start": "1997-06-01", "date_end": "1997-06-30", "categories": "Condiments"},
        "format_hint": "int",
        "expected_sql": """SELECT SUM(od.Quantity) as total_qty
FROM "Order Details" od
JOIN Orders o ON od.OrderID = o.OrderID
JOIN Products p ON od.ProductID = p.ProductID
JOIN Categories c ON p.CategoryID = c.CategoryID
WHERE c.CategoryName = 'Condiments'
AND o.OrderDate BETWEEN '1997-06-01' AND '1997-06-30'"""
    },
    {
        "question": "Average order value across all orders?",
        "constraints": {"kpi_type": "AOV"},
        "format_hint": "float",
        "expected_sql": """SELECT SUM(UnitPrice * Quantity * (1 - Discount)) / COUNT(DISTINCT OrderID) as aov
FROM "Order Details" """
    },
    {
        "question": "Top 3 categories by revenue in December 1997?",
        "constraints": {"date_start": "1997-12-01", "date_end": "1997-12-31"},
        "format_hint": "list[{category:str, revenue:float}]",
        "expected_sql": """SELECT c.CategoryName, SUM(od.UnitPrice * od.Quantity * (1 - od.Discount)) as revenue
FROM "Order Details" od
JOIN Orders o ON od.OrderID = o.OrderID
JOIN Products p ON od.ProductID = p.ProductID
JOIN Categories c ON p.CategoryID = c.CategoryID
WHERE o.OrderDate BETWEEN '1997-12-01' AND '1997-12-31'
GROUP BY c.CategoryName
ORDER BY revenue DESC
LIMIT 3"""
    },
]


# ============================================================================
# METRIC: SQL Executability
# ============================================================================

def sql_executability_metric(example, pred, trace=None):
    """
    Metric: Does the generated SQL execute successfully?
    Returns 1.0 if SQL runs, 0.0 if it fails.
    """
    db_tool = get_db_tool()
    
    try:
        sql = pred.sql_query.strip()
        result = db_tool.execute_query(sql)
        
        if result.success:
            return 1.0
        else:
            return 0.0
    
    except Exception:
        return 0.0


# ============================================================================
# TRAINING FUNCTIONS
# ============================================================================

class NLToSQLExample(dspy.Example):
    """Training example for NL-to-SQL."""
    pass


def create_training_set(examples: List[Dict[str, Any]]) -> List[dspy.Example]:
    """Convert training examples to DSPy format."""
    db_tool = get_db_tool()
    schema = db_tool.get_schema_text()
    
    dspy_examples = []
    for ex in examples:
        dspy_ex = dspy.Example(
            question=ex["question"],
            schema=schema,
            constraints=format_constraints_for_llm(ex["constraints"]),
            format_hint=ex["format_hint"],
            sql_query=ex["expected_sql"].strip()
        ).with_inputs("question", "schema", "constraints", "format_hint")
        
        dspy_examples.append(dspy_ex)
    
    return dspy_examples


def evaluate_module(module: NLToSQLModule, test_examples: List[dspy.Example]) -> float:
    """Evaluate module on test examples."""
    total = len(test_examples)
    if total == 0:
        return 0.0
    
    correct = 0
    for ex in test_examples:
        pred = module.forward(
            question=ex.question,
            schema=ex.schema,
            constraints=ex.constraints,
            format_hint=ex.format_hint
        )
        score = sql_executability_metric(ex, pred)
        correct += score
    
    return correct / total


def train_nl_to_sql_module(lm, use_mipro: bool = False) -> tuple[NLToSQLModule, Dict[str, float]]:
    """
    Train/optimize the NL-to-SQL module.
    
    Returns:
        - Optimized module
        - Metrics dict with before/after scores
    """
    dspy.settings.configure(lm=lm)
    
    # Create training set
    train_examples = create_training_set(TRAINING_EXAMPLES[:5])  # Use first 5 for training
    test_examples = create_training_set(TRAINING_EXAMPLES[5:])   # Use rest for testing
    
    # Baseline module
    baseline_module = NLToSQLModule()
    
    # Evaluate baseline
    print("Evaluating baseline NL-to-SQL module...")
    baseline_score = evaluate_module(baseline_module, test_examples)
    print(f"Baseline SQL executability: {baseline_score:.2%}")
    
    # Optimize
    print(f"\nOptimizing with {'MIPROv2' if use_mipro else 'BootstrapFewShot'}...")
    
    if use_mipro:
        # MIPROv2 optimizer (more sophisticated but slower)
        optimizer = MIPROv2(
            metric=sql_executability_metric,
            num_candidates=3,
            init_temperature=1.0
        )
    else:
        # BootstrapFewShot (simpler, faster)
        optimizer = BootstrapFewShot(
            metric=sql_executability_metric,
            max_bootstrapped_demos=3,
            max_labeled_demos=3
        )
    
    try:
        optimized_module = optimizer.compile(
            baseline_module,
            trainset=train_examples
        )
    except Exception as e:
        print(f"Optimization failed: {e}")
        print("Returning baseline module.")
        optimized_module = baseline_module
    
    # Evaluate optimized
    print("\nEvaluating optimized module...")
    optimized_score = evaluate_module(optimized_module, test_examples)
    print(f"Optimized SQL executability: {optimized_score:.2%}")
    
    # Get backend info
    from agent.llm_provider import get_current_config
    config = get_current_config()
    
    metrics = {
        "module": "NLToSQLModule",
        "baseline_executability": baseline_score,
        "optimized_executability": optimized_score,
        "improvement": optimized_score - baseline_score,
        "train_examples": len(train_examples),
        "eval_examples": len(test_examples),
        "backend": config.backend,
        "optimizer": "MIPROv2" if use_mipro else "BootstrapFewShot",
        "metric": "SQL executability"
    }
    
    print(f"\nImprovement: {metrics['improvement']:+.2%}")
    
    return optimized_module, metrics


def save_optimizer_results(metrics: Dict[str, Any], output_path: str = "dspy_optimization_results.json"):
    """Save optimization metrics to file."""
    with open(output_path, 'w') as f:
        json.dump(metrics, f, indent=2)
    print(f"\nMetrics saved to {output_path}")


# ============================================================================
# STANDALONE SCRIPT
# ============================================================================

if __name__ == "__main__":
    """Run DSPy optimization standalone."""
    print("DSPy NL-to-SQL Optimization")
    print("=" * 60)
    
    # Setup LLM using centralized provider
    from agent.llm_provider import get_llm_for_agent, print_llm_info
    
    print("\nSetting up local LLM...")
    # Force reload to ensure we use the correct backend from environment
    lm = get_llm_for_agent(force_reload=True)
    
    # Print config for transparency
    print_llm_info()
    
    # Train
    optimized_module, metrics = train_nl_to_sql_module(lm, use_mipro=False)
    
    # Save results
    save_optimizer_results(metrics)
    
    print("\nOptimization complete!")

