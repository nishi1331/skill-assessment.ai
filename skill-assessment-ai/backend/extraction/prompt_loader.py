"""Utility to load prompt templates from YAML files."""
import yaml
from pathlib import Path
from typing import Dict, Any


class PromptLoader:
    """Loads and formats prompt templates."""

    def __init__(self, prompts_dir: str | None = None):
        """
        Initialize prompt loader.

        Args:
            prompts_dir: Directory containing prompt YAML files
        """
        if prompts_dir is None:
            self.prompts_dir = Path(__file__).resolve().parents[1] / "prompts"
        else:
            self.prompts_dir = Path(prompts_dir)

    def load(self, template_name: str) -> Dict[str, str]:
        """
        Load a prompt template.

        Args:
            template_name: Name of the template file (without .yaml extension)

        Returns:
            Dictionary with 'system_prompt' and 'user_prompt' keys
        """
        file_path = self.prompts_dir / f"{template_name}.yaml"

        if not file_path.exists():
            raise FileNotFoundError(f"Prompt template not found: {file_path}")

        with open(file_path, "r", encoding="utf-8") as f:
            template = yaml.safe_load(f)

        return template

    def format(self, template_name: str, **kwargs) -> str:
        """
        Load and format a prompt template.

        Args:
            template_name: Name of the template file
            **kwargs: Variables to substitute in the template

        Returns:
            Formatted prompt string (system + user combined)
        """
        template = self.load(template_name)

        system_prompt = template.get("system_prompt", "").strip()
        user_prompt = template.get("user_prompt", "").strip()

        # Format user prompt with kwargs
        formatted_user = user_prompt.format(**kwargs)

        # Combine system and user prompts
        if system_prompt:
            return f"{system_prompt}\n\n{formatted_user}"
        return formatted_user

    def format_parts(self, template_name: str, **kwargs) -> Dict[str, str]:
        """
        Load and format a prompt template, returning system and user parts separately.

        Args:
            template_name: Name of the template file
            **kwargs: Variables to substitute in the template

        Returns:
            Dictionary with 'system' and 'user' keys
        """
        template = self.load(template_name)

        system_prompt = template.get("system_prompt", "").strip()
        user_prompt = template.get("user_prompt", "").strip()

        # Format user prompt with kwargs
        formatted_user = user_prompt.format(**kwargs)

        return {
            "system": system_prompt,
            "user": formatted_user
        }
