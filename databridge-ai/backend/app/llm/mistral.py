from langchain_core.outputs import ChatResult
from langchain_mistralai import ChatMistralAI


class MistralChat(ChatMistralAI):
    def _create_chat_result(self, response: dict) -> ChatResult:
        # A tool-only reply can have null content. LangChain's AIMessage requires text or blocks.
        for choice in response.get("choices", []):
            message = choice["message"]
            if message.get("content") is None and message.get("tool_calls"):
                message["content"] = ""
        return super()._create_chat_result(response)
