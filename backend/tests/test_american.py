"""One way of spelling for the whole game: the American one, as in the rulebooks."""

from __future__ import annotations

import ast
from pathlib import Path
import re

import pytest

GAME = Path(__file__).resolve().parents[1] / "dndllm26"
SCREENS = Path(__file__).resolve().parents[2] / "frontend" / "src"
BRITISH = re.compile(
    r"\b(?:armour|colour|harbour|rumour|(?:dis)?honour|favour|neighbour|behaviour|humour\b|parlour|vapour|labour|grey|theatre|centre|"
    r"defence|offence|travell(?:er|ed|ing)|paralyse|plough|jewell|mould|cancelled|sceptre|sabre|draught|quarrell|catalogue|"
    r"recognise|realise|apologise|organise|skilful|towards\b|afterwards\b|cosy|moustache|sulphur|woollen)\w*",
    re.I,
)

# Names of people and of things in the program.
NAMES = {"Grey", "Mould", "sabre_tooth"}


def _sentences(path: Path) -> list[tuple[int, str]]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    patterns: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and node.args:
            name = ast.unparse(node.func)
            if name.startswith("re.") or name.endswith(("CheckConstraint", "_signs", "Whisper")):
                patterns.update(id(one) for one in ast.walk(node))
        if isinstance(node, ast.Dict):  # keys: what people type is understood in both ways
            patterns.update(id(one) for one in node.keys)
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            if node.body and isinstance(node.body[0], ast.Expr):
                patterns.add(id(node.body[0].value))
    return [
        (node.lineno, node.value) for node in ast.walk(tree)
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in patterns and " " in node.value.strip()
        and not re.search(r"\\b|\(\?|\|", node.value)
    ]  # fmt: skip


@pytest.mark.parametrize("folder", sorted(one.name for one in GAME.iterdir() if one.is_dir() and one.name != "__pycache__"))  # fmt: skip
def test_what_people_read_is_spelled_the_american_way(folder) -> None:
    found = [
        f"{path.name}:{line}: {word[0]}"
        for path in sorted((GAME / folder).rglob("*.py"))
        for line, text in _sentences(path)
        for word in BRITISH.finditer(text)
        if word[0] not in NAMES
    ]
    assert found == []


@pytest.mark.skipif(not SCREENS.is_dir(), reason="only the game's code is here")
def test_and_so_is_what_the_screens_say() -> None:
    found = []
    for path in sorted([*SCREENS.rglob("*.tsx"), *SCREENS.rglob("*.ts")]):
        if ".test." in path.name or path.name == "diary.ts":
            continue
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if "className=" in line or ".replace(" in line:
                line = re.sub(r"className=\"[^\"]*\"|\.replace\([^)]*\)", "", line)
            for said in re.findall(r"\"([^\"]* [^\"]*)\"|>([^<>{}]+)<", line):
                words = [one[0] for one in BRITISH.finditer(" ".join(said))]
                found += [f"{path.name}:{number}: {one}" for one in words if one not in NAMES]
    assert found == []
