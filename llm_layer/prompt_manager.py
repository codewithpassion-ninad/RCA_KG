# prompt_manager.py

class PromptManager:
    def __init__(self):
        self.prompts = {}

    def register(self, name, template: str):
        self.prompts[name] = template

    def build(self, name, **kwargs):
        if name not in self.prompts:
            raise ValueError(f"Prompt '{name}' not registered")

        template = self.prompts[name]

        # Fill missing values with empty strings
        safe_kwargs = {key: kwargs.get(key, "") for key in self._extract_placeholders(template)}

        return template.format(**safe_kwargs)

    def _extract_placeholders(self, template):
        import string
        formatter = string.Formatter()
        return [fname for _, fname, _, _ in formatter.parse(template) if fname]