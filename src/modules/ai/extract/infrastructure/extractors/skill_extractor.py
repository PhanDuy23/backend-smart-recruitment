from modules.ai.extract.infrastructure.extractors.skills import SKILLS


def extract_skills(text: str) -> list[str]:
    text_lower = text.lower()

    return [skill for skill in SKILLS if skill.lower() in text_lower]
