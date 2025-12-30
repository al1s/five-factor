import ast
import os
import re
from typing import Dict, List, Literal, TypedDict

Question = TypedDict(
    "Question",
    {
        "id": str,
        "text": str,
        "keyed": Literal["plus", "minus"],
        "domain": Literal["N", "E", "O", "A", "C"],
        "facet": int,
        "num": int,
        "choices": List[Dict[str, int | str]],
    },
)

Choice = TypedDict("Choice", {"text": str, "score": int, "color": int})

LanguageCode = Literal[
    "en",
    "zh-cn",
    "zh-hk",
    "hi",
    "es",
    "fr",
    "ru",
    "id",
    "ur",
    "de",
    "ja",
    "it",
    "th",
    "uk",
    "da",
    "no",
    "is",
    "fi",
    "nl",
    "ro",
    "sq",
    "sv",
    "hr",
    "et",
    "pt-br",
    "ar",
    "he",
    "pl",
    "ko",
    "hu",
    "fa",
]

LANGUAGES = [
    {"code": "en", "name": "English"},
    {"code": "zh-cn", "name": "Chinese (PRC)"},
    {"code": "zh-hk", "name": "Chinese (Hong Kong)"},
    {"code": "hi", "name": "Hindi"},
    {"code": "es", "name": "Spanish"},
    {"code": "fr", "name": "French"},
    {"code": "ru", "name": "Russian"},
    {"code": "id", "name": "Indonesian"},
    {"code": "ur", "name": "Urdu"},
    {"code": "de", "name": "Deutsch"},
    {"code": "ja", "name": "Japanese"},
    {"code": "it", "name": "Italian"},
    {"code": "th", "name": "Thai"},
    {"code": "uk", "name": "Ukrainian"},
    {"code": "da", "name": "Danish"},
    {"code": "no", "name": "Norwegian"},
    {"code": "is", "name": "Icelandic"},
    {"code": "fi", "name": "Finnish"},
    {"code": "nl", "name": "Dutch"},
    {"code": "ro", "name": "Romanian"},
    {"code": "sq", "name": "Albanian"},
    {"code": "sv", "name": "Swedish"},
    {"code": "hr", "name": "Croatian"},
    {"code": "et", "name": "Estonian"},
    {"code": "pt-br", "name": "Brazilian Portuguese"},
    {"code": "ar", "name": "Arabic"},
    {"code": "he", "name": "Hebrew"},
    {"code": "pl", "name": "Polish"},
    {"code": "ko", "name": "Korean"},
    {"code": "hu", "name": "Hungarian"},
    {"code": "fa", "name": "Persian"},
]


def _read(path: str) -> str:
    with open(path, "r", encoding="utf-8") as fh:
        return fh.read()


def load_questions_from_ts(path: str) -> List[dict]:
    """
    Parse questions.ts (const questions = [...] export default questions)
    into a Python list of dicts.
    """
    ts = _read(path)
    m = re.search(r"const\s+questions\s*=\s*(\[\s*[\s\S]*?\]\s*)\s*export\s+default", ts)
    if not m:
        raise ValueError(f"Could not find questions array in {path}")
    arr = m.group(1)
    arr_py = re.sub(r"(\b[a-zA-Z_]\w*\b)\s*:", r"'\1':", arr)
    arr_py = arr_py.replace("true", "True").replace("false", "False").replace("null", "None")
    arr_py = re.sub(r",\s*([}\]])", r"\1", arr_py)
    questions = ast.literal_eval(arr_py)
    return questions


def load_choices_from_ts(path: str) -> Dict[str, List[Choice]]:
    """
    Parse choices.ts (const choices = { plus: [...], minus: [...] } export default choices)
    into a Python dict.
    """
    ts = _read(path)
    m = re.search(r"const\s+choices\s*=\s*(\{\s*[\s\S]*?\}\s*)\s*export\s+default", ts)
    if not m:
        raise ValueError(f"Could not find choices object in {path}")
    obj = m.group(1)
    obj_py = re.sub(r"(\b[a-zA-Z_]\w*\b)\s*:", r"'\1':", obj)
    obj_py = obj_py.replace("true", "True").replace("false", "False").replace("null", "None")
    obj_py = re.sub(r",\s*([}\]])", r"\1", obj_py)
    return ast.literal_eval(obj_py)


def get_items(
    language: LanguageCode = "en",
    base_dir: str = os.path.join("questions", "src", "data"),
) -> List[Question]:
    """
    Mirror of JS getItems: loads questions + choices for a language and
    attaches choices and sequential num.
    """
    q_path = os.path.join(base_dir, language, "questions.ts")
    c_path = os.path.join(base_dir, language, "choices.ts")
    questions = load_questions_from_ts(q_path)
    choices = load_choices_from_ts(c_path)

    result: List[Question] = []
    for i, q in enumerate(questions, start=1):
        keyed = str(q["keyed"])
        q_with_choices: Question = {
            "id": str(q["id"]),
            "text": str(q["text"]),
            "keyed": "plus" if keyed == "plus" else "minus",
            "domain": str(q["domain"]),
            "facet": int(q["facet"]),
            "num": i,
            "choices": choices[keyed],
        }
        result.append(q_with_choices)
    return result


def get_info():
    """
    Mirror of JS getInfo.
    """
    return {
        "name": "Johnson's IPIP NEO-PI-R",
        "id": "johnson-120-ipip-neo-pi-r",
        "shortId": "b5-120",
        "time": 10,
        "questions": 120,
        "languages": LANGUAGES,
    }
