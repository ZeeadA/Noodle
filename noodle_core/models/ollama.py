import requests


class OllamaAdapter:

    def __init__(
        self,
        model="gpt-oss:20b",
        base_url="http://127.0.0.1:11434"
    ):
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.session = requests.Session()
        self.session.trust_env = False

    def available_models(self):
        response = self.session.get(
            f"{self.base_url}/api/tags",
            timeout=10
        )
        response.raise_for_status()

        return [
            model["name"]
            for model in response.json().get("models", [])
        ]

    def chat(self, messages, tools=None):
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "think": "low",
            "options": {
                "num_ctx": 4096,
                "num_predict": 512,
                "temperature": 0.1
            }
        }

        if tools:
            payload["tools"] = tools

        response = self.session.post(
            f"{self.base_url}/api/chat",
            json=payload,
            timeout=(5, 180)
        )

        response.raise_for_status()
        result = response.json()

        return {
            "model": self.model,
            "content": result["message"].get("content", ""),
            "tool_calls": result["message"].get("tool_calls", []),
            "prompt_tokens": result.get("prompt_eval_count", 0),
            "generated_tokens": result.get("eval_count", 0),
            "duration_ms": result.get("total_duration", 0) / 1e6
        }

    def close(self):
        self.session.close()
