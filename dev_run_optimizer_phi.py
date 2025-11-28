"""Run DSPy optimizer with Phi model (baseline)."""
import os
import sys

# Set environment to use Phi model
os.environ['LLM_BACKEND'] = 'ollama_phi'

# Change to submission directory
os.chdir('submission')

# Now run the optimizer directly
exec(open('agent/dspy_optimizer.py').read())
