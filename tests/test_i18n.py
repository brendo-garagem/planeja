import ast
import unittest
from pathlib import Path

from planeja import i18n

ROOT = Path(__file__).resolve().parent.parent / "planeja"


def _sources():
    return [p for p in ROOT.rglob("*.py") if p.name != "i18n.py"]


class TranslationTest(unittest.TestCase):
    def test_every_ui_text_has_english(self):
        missing = []
        for path in _sources():
            for node in ast.walk(ast.parse(path.read_text())):
                if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "_"
                        and node.args and isinstance(node.args[0], ast.Constant)):
                    text = node.args[0].value
                    if text not in i18n.EN:
                        missing.append(f"{path.name}:{node.lineno}: {text!r}")
        self.assertEqual(missing, [], "textos sem tradução para inglês")

    def test_placeholders_match(self):
        import string

        def names(s):
            return sorted(f for _, f, _, _ in string.Formatter().parse(s) if f)

        wrong = [k for k, v in i18n.EN.items() if names(k) != names(v)]
        self.assertEqual(wrong, [])

    def test_underscore_not_shadowed_where_translation_is_used(self):
        """Um parâmetro chamado `_` esconde a função de tradução dentro da função."""
        bad = []
        for path in _sources():
            for node in ast.walk(ast.parse(path.read_text())):
                if isinstance(node, (ast.FunctionDef, ast.Lambda)):
                    args = node.args
                    params = [a.arg for a in args.args + args.kwonlyargs]
                    if args.vararg:
                        params.append(args.vararg.arg)
                    if "_" in params and any(
                        isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "_"
                        for n in ast.walk(node)
                    ):
                        bad.append(f"{path.name}:{node.lineno}")
        self.assertEqual(bad, [])

    def test_underscore_not_assigned_where_translation_is_used(self):
        """`save, _ = ...` torna `_` local na função inteira e quebra as traduções dela."""

        def own_nodes(fn):
            stack = list(fn.body)
            while stack:
                n = stack.pop()
                yield n
                if not isinstance(n, (ast.FunctionDef, ast.Lambda, ast.ListComp, ast.SetComp,
                                      ast.DictComp, ast.GeneratorExp, ast.ClassDef)):
                    stack.extend(ast.iter_child_nodes(n))

        bad = []
        for path in _sources():
            for fn in ast.walk(ast.parse(path.read_text())):
                if not isinstance(fn, ast.FunctionDef):
                    continue
                nodes = list(own_nodes(fn))
                assigns = any(isinstance(n, ast.Name) and n.id == "_" and isinstance(n.ctx, ast.Store) for n in nodes)
                calls = any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "_" for n in nodes)
                if assigns and calls:
                    bad.append(f"{path.name}:{fn.lineno} {fn.name}")
        self.assertEqual(bad, [])

    def test_language_detection(self):
        import os

        saved = {k: os.environ.get(k) for k in ("PLANEJA_LANG", "LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG")}
        try:
            for k in saved:
                os.environ.pop(k, None)
            os.environ["LANG"] = "pt_BR.UTF-8"
            self.assertEqual(i18n.detect_language(), "pt")
            os.environ["LANG"] = "pt_PT.UTF-8"
            self.assertEqual(i18n.detect_language(), "pt")
            os.environ["LANG"] = "fr_FR.UTF-8"
            self.assertEqual(i18n.detect_language(), "en")
            os.environ["LANGUAGE"] = "en_US:pt_BR"
            self.assertEqual(i18n.detect_language(), "en")
        finally:
            for k, v in saved.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v


if __name__ == "__main__":
    unittest.main()
