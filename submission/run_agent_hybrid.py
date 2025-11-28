"""
CLI entrypoint for Retail Analytics Copilot.
Runs batch evaluation on questions from JSONL file.

Usage:
    python run_agent_hybrid.py --batch sample_questions_hybrid_eval.jsonl --out outputs_hybrid.jsonl
"""
import click
import json
import dspy
from rich.console import Console
from rich.progress import Progress
from typing import List, Dict, Any

from agent.graph_hybrid import HybridAgent
from agent.llm_provider import get_llm_for_agent, print_llm_info, LLMConfig


console = Console()


def load_questions(jsonl_path: str) -> List[Dict[str, Any]]:
    """Load questions from JSONL file."""
    questions = []
    with open(jsonl_path, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if line:
                questions.append(json.loads(line))
    return questions


def save_output(output_path: str, results: List[Dict[str, Any]]):
    """Save results to JSONL file."""
    with open(output_path, 'w', encoding='utf-8') as f:
        for result in results:
            f.write(json.dumps(result) + '\n')


def format_output(state: Dict[str, Any]) -> Dict[str, Any]:
    """Format agent state into required output contract."""
    return {
        "id": state["question_id"],
        "final_answer": state["final_answer"],
        "sql": state.get("sql_query", ""),
        "confidence": round(state["confidence"], 2),
        "explanation": state["explanation"],
        "citations": state.get("citations", [])
    }


@click.command()
@click.option('--batch', required=True, help='Path to input JSONL file with questions')
@click.option('--out', required=True, help='Path to output JSONL file for results')
@click.option('--model', default=None, help='(Legacy) Ollama model name. Use LLM_BACKEND env var instead.')
@click.option('--verbose', is_flag=True, help='Print detailed trace logs')
def main(batch: str, out: str, model: str, verbose: bool):
    """
    Run Retail Analytics Copilot on batch questions.
    
    LLM Backend Configuration (via environment variables):
        LLM_BACKEND:    "ollama_phi" (default) or "qwen30b"
        LLM_BASE_URL:   Override base URL (optional)
        LLM_MODEL_NAME: Override model name (optional)
    
    Examples:
        # Default (Phi-3.5 via Ollama)
        python run_agent_hybrid.py --batch questions.jsonl --out results.jsonl
        
        # Qwen3-30B via local server
        export LLM_BACKEND=qwen30b
        export LLM_BASE_URL=http://localhost:8080/v1
        python run_agent_hybrid.py --batch questions.jsonl --out results.jsonl
    """
    console.print("[bold blue]Retail Analytics Copilot - Batch Evaluation[/bold blue]")
    console.print(f"Input: {batch}")
    console.print(f"Output: {out}")
    console.print()
    
    # Setup LLM
    console.print("[yellow]Setting up local LLM...[/yellow]")
    
    # Handle legacy --model flag for backward compatibility
    if model is not None:
        console.print(f"[yellow]Using legacy --model flag: {model}[/yellow]")
        config = LLMConfig(backend="ollama_phi", model_name=model)
        lm = get_llm_for_agent(config=config)
    else:
        # Use environment configuration (new default path)
        lm = get_llm_for_agent()
    
    if verbose:
        print_llm_info()
    
    console.print("[yellow]Initializing agent...[/yellow]")
    agent = HybridAgent(dspy_lm=lm)
    
    # Load questions
    console.print(f"[yellow]Loading questions from {batch}...[/yellow]")
    questions = load_questions(batch)
    console.print(f"Loaded {len(questions)} questions")
    console.print()
    
    # Process questions
    results = []
    
    with Progress() as progress:
        task = progress.add_task("[cyan]Processing questions...", total=len(questions))
        
        for q in questions:
            question_id = q['id']
            question_text = q['question']
            format_hint = q['format_hint']
            
            console.print(f"\n[bold]Question {question_id}:[/bold]")
            console.print(f"  {question_text}")
            
            try:
                # Run agent
                final_state = agent.run(
                    question=question_text,
                    question_id=question_id,
                    format_hint=format_hint
                )
                
                # Format output
                output = format_output(final_state)
                results.append(output)
                
                # Display result
                console.print(f"[green]  Answer: {output['final_answer']}[/green]")
                console.print(f"  Confidence: {output['confidence']}")
                console.print(f"  Citations: {len(output['citations'])} items")
                
                if verbose:
                    console.print(f"  Route: {final_state['route']}")
                    console.print(f"  SQL: {output['sql'][:100]}..." if output['sql'] else "  SQL: (none)")
                    console.print(f"  Trace events: {len(final_state.get('trace', []))}")
                
            except Exception as e:
                console.print(f"[red]  Error: {e}[/red]")
                # Still save a result with error info
                results.append({
                    "id": question_id,
                    "final_answer": None,
                    "sql": "",
                    "confidence": 0.0,
                    "explanation": f"Error: {str(e)}",
                    "citations": []
                })
            
            progress.update(task, advance=1)
    
    # Save results
    console.print(f"\n[yellow]Saving results to {out}...[/yellow]")
    save_output(out, results)
    
    console.print(f"[bold green]Done! Processed {len(questions)} questions.[/bold green]")


if __name__ == '__main__':
    main()

