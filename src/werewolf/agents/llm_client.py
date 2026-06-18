import os
import json
from typing import List, Dict, Any, Optional, Callable
from openai import OpenAI


DEFAULT_API_KEY_FILE = "LLM_API_KEY.md"


def load_api_config() -> Dict[str, str]:
    if os.path.exists(DEFAULT_API_KEY_FILE):
        with open(DEFAULT_API_KEY_FILE, "r", encoding="utf-8") as f:
            content = f.read()
            lines = content.strip().split("\n")
            config = {}
            for line in lines:
                if "sk-" in line:
                    config["api_key"] = line.strip()
                if "deepseek" in line.lower():
                    config["model"] = "deepseek-chat"
                if "base_url" in line.lower() or "https://" in line:
                    if "base_url" in line.lower():
                        config["base_url"] = line.split("\t")[-1].strip()
                    else:
                        parts = line.split()
                        for p in parts:
                            if p.startswith("https://"):
                                config["base_url"] = p
                                break
            return config
    return {}


class LLMClient:
    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        base_url: Optional[str] = None,
    ):
        config = load_api_config()
        self.client = OpenAI(
            api_key=api_key or config.get("api_key", ""),
            base_url=base_url or config.get("base_url", "https://api.deepseek.com"),
        )
        self.model = model or config.get("model", "deepseek-chat")

    def chat(
        self,
        messages: List[Dict[str, Any]],
        tools: Optional[List[Dict[str, Any]]] = None,
        temperature: float = 0.8,
        max_retries: int = 3,
    ) -> Dict[str, Any]:
        retry_count = 0
        while retry_count < max_retries:
            try:
                params = {
                    "model": self.model,
                    "messages": messages,
                    "temperature": temperature,
                }
                if tools:
                    params["tools"] = tools
                    params["tool_choice"] = "auto"

                response = self.client.chat.completions.create(**params)
                return {
                    "choices": [{"message": response.choices[0].message.model_dump()}]
                }
            except Exception as e:
                retry_count += 1
                if retry_count >= max_retries:
                    return {"error": str(e)}
        return {"error": "Max retries exceeded"}
