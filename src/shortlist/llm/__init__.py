"""The one boundary between Shortlist and the service that runs a language model.

Tailoring (Sonnet) and fit scoring (Haiku) both go through ``LanguageModel``.
``ClaudeApiModel`` calls the Claude API directly (D29), for local runs and evals;
``BedrockModel`` calls Bedrock, for the deployed system. Both send the same
request body. Tests use fakes, so they never spend money or need credentials.
"""

from shortlist.llm.model import LanguageModel, ModelError, ModelReply, ModelRequest

__all__ = ["LanguageModel", "ModelError", "ModelReply", "ModelRequest"]
