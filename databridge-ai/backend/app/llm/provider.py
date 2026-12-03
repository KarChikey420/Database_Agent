from functools import cached_property
import json
from typing import Protocol, TypeVar

from httpx import Response
from langchain_core.messages import BaseMessage, SystemMessage
from langchain_core.output_parsers.openai_tools import PydanticToolsParser
from pydantic import BaseModel, Field

from app.config import Settings
from app.models.agent import SQLDraft
from app.utils.errors import AppError

T = TypeVar("T", bound=BaseModel)
BILLING_MESSAGES = {
    "mistral": "Mistral blocked chat because of API billing. Check your API budget and spending limits in Mistral.",
    "sambanova": "SambaNova returned Payment Required. Check API credits and billing in the SambaCloud dashboard.",
}


class Binding(BaseModel):
    name: str = Field(description="Named SQL parameter without the colon")
    value_json: str = Field(description="A single JSON scalar literal, such as 42, true, null or a quoted string")


class ProviderSQLDraft(BaseModel):
    sql: str
    bindings: list[Binding] = Field(description="Use an empty list when the statement has no placeholders")
    explanation: str


class Model(Protocol):
    def invoke(self, output: type[T], messages: list[BaseMessage]) -> T: ...


class LangChainModel:
    def __init__(self, settings: Settings):
        self.settings = settings

    @cached_property
    def client(self):
        settings = self.settings
        if not settings.llm_model:
            raise AppError(503, "model_unconfigured", "Set LLM_MODEL and configure a model provider key.")
        if settings.llm_provider == "sambanova":
            from langchain_openai import ChatOpenAI

            key = settings.sambanova_api_key.get_secret_value().strip() or settings.llm_api_key.get_secret_value().strip()
            if not key:
                raise AppError(503, "model_unconfigured", "Set SAMBANOVA_API_KEY or LLM_API_KEY in the local .env file.")
            return ChatOpenAI(
                model=settings.llm_model, api_key=key, base_url="https://api.sambanova.ai/v1",
                use_responses_api=False, timeout=30, max_retries=1,
            )
        if settings.llm_provider == "openai":
            from langchain_openai import ChatOpenAI

            key = settings.openai_api_key.get_secret_value()
            if key:
                return ChatOpenAI(model=settings.llm_model, api_key=key, timeout=30, max_retries=1)
        elif settings.llm_provider == "gemini":
            from langchain_google_genai import ChatGoogleGenerativeAI

            key = settings.google_api_key.get_secret_value()
            if key:
                return ChatGoogleGenerativeAI(model=settings.llm_model, google_api_key=key, timeout=30, max_retries=1)
        else:
            from app.llm.mistral import MistralChat

            key = settings.mistral_api_key.get_secret_value()
            if key:
                return MistralChat(model=settings.llm_model, api_key=key, timeout=30, max_retries=1)
        raise AppError(503, "model_unconfigured", "Configure the selected model provider API key.")

    def invoke(self, output: type[T], messages: list[BaseMessage]) -> T:
        client = self.client
        try:
            schema = ProviderSQLDraft if output is SQLDraft else output
            if self.settings.llm_provider == "sambanova":
                structured = client.bind_tools([schema], tool_choice="auto") | PydanticToolsParser(
                    tools=[schema], first_tool_only=True,
                )
                instruction = f"Return the structured answer by calling the {schema.__name__} function."
                if messages and isinstance(messages[0], SystemMessage):
                    messages = [messages[0].model_copy(update={"content": f"{messages[0].content}\n{instruction}"}),
                                *messages[1:]]
                else:
                    messages = [SystemMessage(content=instruction), *messages]
                result = structured.invoke(messages)
            elif self.settings.llm_provider == "gemini":
                # The pinned Gemini adapter leaves tool calls optional for Gemini 3 models.
                structured = client.bind_tools([schema], tool_choice=schema.__name__) | PydanticToolsParser(
                    tools=[schema], first_tool_only=True,
                )
                result = structured.invoke(messages)
            else:
                result = client.with_structured_output(schema, method="function_calling").invoke(messages)
            if isinstance(result, ProviderSQLDraft):
                parameters = {item.name: json.loads(item.value_json) for item in result.bindings}
                if len(parameters) != len(result.bindings):
                    raise ValueError("Duplicate parameter names")
                return output.model_validate({
                    "sql": result.sql, "parameters": parameters, "explanation": result.explanation,
                })
            return output.model_validate(result)
        except Exception as error:
            response = getattr(error, "response", None)
            status = response.status_code if isinstance(response, Response) else None
            if self.settings.llm_provider == "sambanova" and status == 401:
                raise AppError(502, "model_key_rejected",
                               "SambaNova rejected the API key. Check SAMBANOVA_API_KEY or LLM_API_KEY in the local .env file.") from None
            billing_message = BILLING_MESSAGES.get(self.settings.llm_provider)
            if status == 402 and billing_message:
                raise AppError(402, "model_billing_required", billing_message) from None
            raise AppError(502, "model_failed", "The model did not return a usable response.") from None
