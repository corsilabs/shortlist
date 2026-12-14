"""The one boundary between Shortlist and the service that runs a language model.

Tailoring (Sonnet) and fit scoring (Haiku) both go through ``LanguageModel``.
Today one adapter calls the Claude API directly (D29); the deployed system will
call Bedrock. Tests use fakes, so they never spend money or need credentials.
"""

from shortlist.llm.model import LanguageModel, ModelError, ModelReply, ModelRequest

__all__ = ["LanguageModel", "ModelError", "ModelReply", "ModelRequest"]
