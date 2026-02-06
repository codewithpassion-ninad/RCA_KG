# llm_client.py
from llm_layer.prompt_manager import PromptManager
from groq import Groq
import os
from dotenv import load_dotenv
load_dotenv()

api_key = os.getenv("GROQ_API_KEY")

class LLMClient:
    def __init__(self, model: str = "openai/gpt-oss-20b"):
        self.client = Groq(api_key=api_key)
        self.model = model
        self.prompts = PromptManager()

    def register_prompt(self, name: str, template: str):
        self.prompts.register(name, template)

    def run(self, prompt_name: str, nl_prompt: str = None, **kwargs):
        """
        Build the prompt dynamically and execute the LLM call.
        """
        full_prompt = self.prompts.build(prompt_name, nl_prompt=nl_prompt, **kwargs)

        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": full_prompt},
                {"role": "user", "content": nl_prompt or ""}
            ],
            temperature=0.2
        )

        return response.choices[0].message.content.strip()