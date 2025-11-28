"""
Centralized LLM provider configuration for the Retail Analytics Copilot.

Supports multiple local LLM backends with environment-based configuration:
- ollama_phi (default): Phi-3.5-mini via Ollama
- qwen_unsloth: Qwen3-30B-A3B via Ollama (hf.co/unsloth/Qwen3-30B-A3B-Instruct-2507-GGUF:Q3_K_S)

All backends are 100% local - no external API calls.

Environment Variables:
    LLM_BACKEND: Backend type ("ollama_phi" or "qwen_unsloth", default: "ollama_phi")
    LLM_BASE_URL: Base URL for the LLM server (default varies by backend)
    LLM_MODEL_NAME: Model name/identifier (default varies by backend)
    LLM_MAX_TOKENS: Max tokens per generation (default: 1000)
    LLM_TEMPERATURE: Temperature for generation (default: 0.1)
"""
import os
from typing import Any, Optional
import dspy


# ============================================================================
# DEFAULT CONFIGURATIONS
# ============================================================================

DEFAULT_BACKENDS = {
    "ollama_phi": {
        "base_url": "http://localhost:11434",
        "model_name": "phi3.5:3.8b-mini-instruct-q4_K_M",
        "provider_type": "ollama"
    },
    "qwen_unsloth": {
        "base_url": "http://localhost:11434",
        "model_name": "hf.co/unsloth/Qwen3-30B-A3B-Instruct-2507-GGUF:Q3_K_S",
        "provider_type": "ollama"
    }
}


# ============================================================================
# LLM PROVIDER
# ============================================================================

class LLMConfig:
    """Configuration for LLM backend."""
    
    def __init__(
        self,
        backend: str = "ollama_phi",
        base_url: Optional[str] = None,
        model_name: Optional[str] = None,
        max_tokens: int = 1000,
        temperature: float = 0.1
    ):
        """
        Initialize LLM configuration.
        
        Args:
            backend: Backend type ("ollama_phi" or "qwen_unsloth")
            base_url: Override base URL (None = use default for backend)
            model_name: Override model name (None = use default for backend)
            max_tokens: Maximum tokens per generation
            temperature: Generation temperature
        """
        self.backend = backend
        self.max_tokens = max_tokens
        self.temperature = temperature
        
        # Get default config for backend
        if backend not in DEFAULT_BACKENDS:
            raise ValueError(
                f"Unknown backend '{backend}'. "
                f"Supported: {list(DEFAULT_BACKENDS.keys())}"
            )
        
        default_config = DEFAULT_BACKENDS[backend]
        self.provider_type = default_config["provider_type"]
        self.base_url = base_url or default_config["base_url"]
        self.model_name = model_name or default_config["model_name"]
    
    @classmethod
    def from_env(cls) -> "LLMConfig":
        """
        Create configuration from environment variables.
        
        Environment variables:
            LLM_BACKEND: Backend type (default: "ollama_phi")
            LLM_BASE_URL: Base URL (optional, uses backend default if not set)
            LLM_MODEL_NAME: Model name (optional, uses backend default if not set)
            LLM_MAX_TOKENS: Max tokens (default: 1000)
            LLM_TEMPERATURE: Temperature (default: 0.1)
        """
        backend = os.getenv("LLM_BACKEND", "ollama_phi")
        base_url = os.getenv("LLM_BASE_URL")
        model_name = os.getenv("LLM_MODEL_NAME")
        max_tokens = int(os.getenv("LLM_MAX_TOKENS", "1000"))
        temperature = float(os.getenv("LLM_TEMPERATURE", "0.1"))
        
        return cls(
            backend=backend,
            base_url=base_url,
            model_name=model_name,
            max_tokens=max_tokens,
            temperature=temperature
        )
    
    def __str__(self) -> str:
        """String representation for logging."""
        return (
            f"LLMConfig(backend={self.backend}, "
            f"provider={self.provider_type}, "
            f"model={self.model_name}, "
            f"url={self.base_url})"
        )


def create_llm(config: LLMConfig) -> Any:
    """
    Create DSPy LLM instance from configuration.
    
    Args:
        config: LLM configuration
        
    Returns:
        DSPy LM object configured for the specified backend
        
    Raises:
        ValueError: If provider type is not supported
        Exception: If LLM initialization fails
    """
    try:
        if config.provider_type == "ollama":
            # Ollama backend (default: Phi-3.5-mini, optional: Qwen3-30B via Ollama)
            # DSPy LM expects model in "ollama/model-name" format for Ollama
            model_path = f"ollama/{config.model_name}"
            lm = dspy.LM(
                model=model_path,
                api_base=config.base_url,
                max_tokens=config.max_tokens,
                temperature=config.temperature
            )
            return lm
        
        elif config.provider_type == "openai_compatible":
            # OpenAI-compatible backend (e.g., llama.cpp, LM Studio, vLLM)
            # This works with any server that implements OpenAI's chat completion API
            lm = dspy.LM(
                model=config.model_name,
                api_base=config.base_url,
                api_key="dummy",  # Required by OpenAI client but not used for local servers
                max_tokens=config.max_tokens,
                temperature=config.temperature
            )
            return lm
        
        else:
            raise ValueError(f"Unsupported provider type: {config.provider_type}")
    
    except Exception as e:
        raise Exception(
            f"Failed to initialize LLM with config {config}. "
            f"Error: {str(e)}"
        )


# ============================================================================
# MAIN API
# ============================================================================

# Cache for singleton instance
_cached_llm = None
_cached_config = None


def get_llm_for_agent(config: Optional[LLMConfig] = None, force_reload: bool = False) -> Any:
    """
    Get the main LLM instance for the agent.
    
    This is the primary entry point for obtaining an LLM throughout the codebase.
    Uses caching to avoid recreating the LLM multiple times.
    
    Args:
        config: Optional LLM configuration. If None, reads from environment.
        force_reload: If True, bypass cache and create new instance.
        
    Returns:
        Configured DSPy LM instance
        
    Example:
        # Using default (phi3.5 via Ollama)
        lm = get_llm_for_agent()
        
        # Using Qwen3-30B-A3B (set env vars first)
        # export LLM_BACKEND=qwen_unsloth
        lm = get_llm_for_agent()
        
        # Using custom config
        config = LLMConfig(backend="qwen_unsloth")
        lm = get_llm_for_agent(config=config)
    """
    global _cached_llm, _cached_config
    
    # Determine config
    if config is None:
        config = LLMConfig.from_env()
    
    # Check if we can use cached instance
    if not force_reload and _cached_llm is not None:
        if _cached_config is not None and str(config) == str(_cached_config):
            return _cached_llm
    
    # Create new instance
    lm = create_llm(config)
    
    # Update cache
    _cached_llm = lm
    _cached_config = config
    
    return lm


def get_current_config() -> LLMConfig:
    """
    Get the current LLM configuration (from env or cached).
    
    Returns:
        Current LLMConfig instance
    """
    global _cached_config
    if _cached_config is not None:
        return _cached_config
    return LLMConfig.from_env()


def print_llm_info():
    """Print current LLM backend information for debugging."""
    config = get_current_config()
    print("=" * 60)
    print("LLM Backend Configuration")
    print("=" * 60)
    print(f"Backend:     {config.backend}")
    print(f"Provider:    {config.provider_type}")
    print(f"Model:       {config.model_name}")
    print(f"Base URL:    {config.base_url}")
    print(f"Max Tokens:  {config.max_tokens}")
    print(f"Temperature: {config.temperature}")
    print("=" * 60)


# ============================================================================
# BACKWARD COMPATIBILITY
# ============================================================================

def setup_dspy_lm(model_name: Optional[str] = None) -> Any:
    """
    Legacy function for backward compatibility.
    
    This wraps the new get_llm_for_agent() API while maintaining the old interface.
    
    Args:
        model_name: Ollama model name (e.g., "phi3.5:3.8b-mini-instruct-q4_K_M")
                   If None, uses environment configuration.
                   
    Returns:
        DSPy LM instance
        
    Note:
        This function is deprecated. Use get_llm_for_agent() directly.
    """
    if model_name is not None:
        # Legacy path: user passed explicit model name
        # Assume Ollama backend
        config = LLMConfig(
            backend="ollama_phi",
            model_name=model_name
        )
        return get_llm_for_agent(config=config)
    else:
        # New path: use environment configuration
        return get_llm_for_agent()

