"""Tests for Magik Text Cleanup (MagikTextCleanup). Run from the pack folder:

    python -m unittest discover -s tests -v

Node tests use the real comfy_api when it is importable (inside ComfyUI or the
dev environment) and otherwise fall back to the bundled stub in tests/stubs/,
so they also run with a bare Python interpreter (no ComfyUI, no torch — the
node only needs `re` plus io.Schema/types/NodeOutput).
"""
import asyncio
import importlib.util
import os
import sys
import unittest


PKG_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STUBS_DIR = os.path.join(PKG_DIR, "tests", "stubs")

try:
    import comfy_api.latest.io  # noqa: F401
except ImportError:
    # appended (not prepended) so a real installed comfy_api always wins
    sys.path.append(STUBS_DIR)


def _load(name, path, package_dir=None):
    spec = importlib.util.spec_from_file_location(
        name, path,
        submodule_search_locations=[package_dir] if package_dir else None,
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


pkg = _load("comfyui_magik_text_cleanup", os.path.join(PKG_DIR, "__init__.py"), PKG_DIR)

Node = pkg.MagikTextCleanup

# every stage explicitly OFF; each test enables only what it exercises
_OFF = dict(
    cleanup_commas=False,
    cleanup_newlines="false",
    remove_empty_lines=False,
    cleanup_whitespace=False,
    remove_lora_tags=False,
    fix_brackets="false",
    remove_duplicates=False,
)


def run(string, **overrides):
    """Execute the node with all stages off except the overridden ones."""
    kwargs = dict(_OFF)
    kwargs.update(overrides)
    return Node.execute(string=string, **kwargs).result[0]


class SchemaTests(unittest.TestCase):
    def test_identity(self):
        schema = Node.define_schema()
        self.assertEqual(schema.node_id, "MagikTextCleanup")
        self.assertEqual(schema.display_name, "Magik Text Cleanup")
        self.assertEqual(schema.category, "adaptiveprompts/processing")

    def test_single_string_output(self):
        schema = Node.define_schema()
        self.assertEqual(len(schema.outputs), 1)
        self.assertEqual(schema.outputs[0].display_name, "STRING")

    def test_input_order_is_v1_compatible(self):
        # Saved V1 workflows bind widget values positionally: new inputs must
        # stay at the END of the list (see the NOTE in magik_text_cleanup.py).
        expected = [
            "string",
            "cleanup_commas",
            "cleanup_whitespace",
            "remove_lora_tags",
            "cleanup_newlines",
            "remove_empty_lines",
            "fix_brackets",
            "remove_duplicates",
        ]
        schema = Node.define_schema()
        self.assertEqual([i.id for i in schema.inputs], expected)
        self.assertEqual(schema.inputs[-1].id, "remove_duplicates")

    def test_defaults_match_documentation(self):
        defaults = {i.id: getattr(i, "default", None) for i in Node.define_schema().inputs}
        self.assertEqual(defaults, {
            "string": None,
            "cleanup_commas": True,
            "cleanup_whitespace": True,
            "remove_lora_tags": False,
            "cleanup_newlines": "false",
            "remove_empty_lines": False,
            "fix_brackets": "([both])",
            "remove_duplicates": False,
        })

    def test_combo_options(self):
        combos = {i.id: i.options for i in Node.define_schema().inputs if i.id.endswith(("newlines", "brackets"))}
        self.assertEqual(combos["cleanup_newlines"], ["false", "space", "comma"])
        self.assertEqual(combos["fix_brackets"], ["false", "(parenthesis)", "[brackets]", "([both])"])


class RemoveUnmatchedTests(unittest.TestCase):
    def test_balanced_unchanged(self):
        self.assertEqual(Node._remove_unmatched("(a) [b] ((c))", "(", ")"), "(a) [b] ((c))")

    def test_unmatched_close_removed(self):
        self.assertEqual(Node._remove_unmatched("a)b", "(", ")"), "ab")

    def test_unmatched_open_removed(self):
        self.assertEqual(Node._remove_unmatched("(ab", "(", ")"), "ab")

    def test_nested_pairs_kept(self):
        self.assertEqual(Node._remove_unmatched("((good)) x)y", "(", ")"), "((good)) xy")

    def test_only_one_type_processed(self):
        # parenthesis mode: the '(' in "(a]" is unmatched as a parenthesis -> removed
        self.assertEqual(Node._remove_unmatched("(a]", "(", ")"), "a]")
        # bracket mode: the ']' is unmatched -> removed, the '(' is left alone
        self.assertEqual(Node._remove_unmatched("(a]", "[", "]"), "(a")


class SplitTopLevelCommasTests(unittest.TestCase):
    def test_roundtrip(self):
        for s in ["a,b", "(a, b),c", "a\\,b,c", "a),b", "", "a,,b", "[x, y], [z]"]:
            parts = Node._split_top_level_commas(s)
            self.assertEqual(",".join(parts), s, msg=repr(s))

    def test_commas_inside_brackets_do_not_split(self):
        self.assertEqual(Node._split_top_level_commas("(a, b), c"), ["(a, b)", " c"])
        self.assertEqual(Node._split_top_level_commas("[a, b], c"), ["[a, b]", " c"])

    def test_escaped_comma_does_not_split(self):
        self.assertEqual(Node._split_top_level_commas("a\\,b, c"), ["a\\,b", " c"])

    def test_unmatched_close_does_not_go_negative(self):
        self.assertEqual(Node._split_top_level_commas("a), b("), ["a)", " b("])


class WrapsWholeTests(unittest.TestCase):
    def test_wrapped(self):
        self.assertTrue(Node._wraps_whole("(a)", "(", ")"))
        self.assertTrue(Node._wraps_whole("(a, b)", "(", ")"))
        self.assertTrue(Node._wraps_whole("()", "(", ")"))

    def test_not_wrapped(self):
        self.assertFalse(Node._wraps_whole("(a)(b)", "(", ")"))
        self.assertFalse(Node._wraps_whole("(a", "(", ")"))
        self.assertFalse(Node._wraps_whole("a)", "(", ")"))
        self.assertFalse(Node._wraps_whole("(a]:3", "(", ")"))
        self.assertFalse(Node._wraps_whole("x", "(", ")"))

    def test_escaped_brackets_ignored(self):
        self.assertFalse(Node._wraps_whole("\\(a\\)", "(", ")"))


class ParseTagTests(unittest.TestCase):
    def test_weights(self):
        self.assertEqual(Node._parse_tag("x"), ("x", 1.0))
        self.assertEqual(Node._parse_tag("(x)"), ("x", 1.1))
        self.assertEqual(Node._parse_tag("(x:1.2)"), ("x", 1.2))
        self.assertEqual(Node._parse_tag("(x:2)"), ("x", 2.0))
        self.assertEqual(Node._parse_tag("[x]"), ("x", round(1 / 1.1, 4)))
        self.assertEqual(Node._parse_tag("((x))"), ("x", 1.21))
        self.assertEqual(Node._parse_tag("(x:0.5)"), ("x", 0.5))

    def test_normalization(self):
        self.assertEqual(Node._parse_tag("  ( Big   Eyes )  "), ("big eyes", 1.1))

    def test_empty_wrap_stays_literal(self):
        self.assertEqual(Node._parse_tag("()"), ("()", 1.0))
        self.assertEqual(Node._parse_tag("[]"), ("[]", 1.0))


class StageTests(unittest.TestCase):
    def test_remove_lora_tags(self):
        self.assertEqual(run("cat<lora:x:0.5> dog", remove_lora_tags=True), "cat dog")
        self.assertEqual(run("<lora:a> <lora:b> x", remove_lora_tags=True), "  x")

    def test_newlines_to_space(self):
        self.assertEqual(run("a\nb\nc", cleanup_newlines="space"), "a b c")

    def test_newlines_to_comma(self):
        self.assertEqual(run("a\nb", cleanup_newlines="comma"), "a, b")

    def test_remove_empty_lines(self):
        self.assertEqual(run("a\n\nb\n  \nc", remove_empty_lines=True), "a\nb\nc")

    def test_cleanup_commas(self):
        self.assertEqual(run(",a,,b,, ", cleanup_commas=True), "a,b")
        self.assertEqual(run(",,", cleanup_commas=True), "")

    def test_fix_brackets_parenthesis_only(self):
        self.assertEqual(run("x) y (z", fix_brackets="(parenthesis)"), "x y z")
        self.assertEqual(run("x] y [z", fix_brackets="(parenthesis)"), "x] y [z")

    def test_fix_brackets_brackets_only(self):
        self.assertEqual(run("x) y (z", fix_brackets="[brackets]"), "x) y (z")
        self.assertEqual(run("x] y [z", fix_brackets="[brackets]"), "x y z")

    def test_fix_brackets_both(self):
        self.assertEqual(run("x) y ]z (w", fix_brackets="([both])"), "x y z w")

    def test_fix_brackets_false_keeps_strays(self):
        self.assertEqual(run("x) y", fix_brackets="false"), "x) y")

    def test_cleanup_whitespace(self):
        self.assertEqual(run("  a   b\t c  ", cleanup_whitespace=True), "a b c")

    def test_cleanup_whitespace_normalizes_comma_spacing(self):
        self.assertEqual(run("a ,b", cleanup_whitespace=True), "a, b")

    def test_no_stages_changes_nothing(self):
        s = "  a,, b )  "
        self.assertEqual(run(s), s)


class StageOrderTests(unittest.TestCase):
    def test_lora_removed_before_commas(self):
        # "<lora:x> , b" -> " , b" -> leading comma section removed -> "b"
        self.assertEqual(run("<lora:x> , b", remove_lora_tags=True, cleanup_commas=True), "b")

    def test_newlines_before_commas(self):
        # "a,\nb, c" -> "a,, , b, c" -> empty comma sections collapse -> "a, b, c"
        self.assertEqual(
            run("a,\nb, c", cleanup_newlines="comma", cleanup_commas=True),
            "a, b, c",
        )

    def test_brackets_before_duplicates(self):
        # stray ")" removed first so "cat" becomes a clean top-level tag
        self.assertEqual(
            run("cat, dog, cat)", fix_brackets="([both])", remove_duplicates=True),
            "cat, dog",
        )

    def test_commas_before_duplicates(self):
        # "a,,a" -> "a,a" -> dedup -> "a" (dedup alone would leave "a,")
        self.assertEqual(run("a,,a", cleanup_commas=True, remove_duplicates=True), "a")

    def test_whitespace_last(self):
        # comma-spacing normalization survives even with cleanup_commas off
        self.assertEqual(run("a ,  b", cleanup_whitespace=True), "a, b")


class DuplicateTests(unittest.TestCase):
    def test_first_position_kept_best_weight_content(self):
        self.assertEqual(
            run("cat, dog, cat, (dog:1.4), [cat]", remove_duplicates=True),
            "cat, (dog:1.4)",
        )

    def test_highest_weight_wins_regardless_of_position(self):
        self.assertEqual(run("cat, (cat:2), cat", remove_duplicates=True), "(cat:2)")

    def test_tie_keeps_earliest_variant(self):
        self.assertEqual(run("cat, (cat), cat", remove_duplicates=True), "(cat)")

    def test_case_and_inner_whitespace_insensitive(self):
        self.assertEqual(
            run("Big  Eyes, big eyes, BIG EYES", remove_duplicates=True),
            "Big  Eyes",
        )

    def test_commas_inside_parens_do_not_split(self):
        self.assertEqual(run("(a, b), (a, b)", remove_duplicates=True), "(a, b)")

    def test_escaped_comma_does_not_split(self):
        self.assertEqual(run("a\\,b, a\\,b", remove_duplicates=True), "a\\,b")

    def test_nested_weights(self):
        self.assertEqual(
            run("x, ((x)), (x:1.05), [x]", remove_duplicates=True),
            "((x))",
        )

    def test_negative_weight_loses(self):
        self.assertEqual(run("(x:-0.5), x", remove_duplicates=True), "x")

    def test_disabled_keeps_duplicates(self):
        self.assertEqual(run("cat, cat", remove_duplicates=False), "cat, cat")


class IdempotencyTests(unittest.TestCase):
    def test_running_twice_is_stable(self):
        samples = [
            "  Cat,, (cat:1.2), dog ) [cat ",
            "<lora:x:0.5> a\n\nb,, a , , c",
            "(a, b), (a, b), ((c)), (c:2), [c]",
            "x) y ]z (w, x",
        ]
        for s in samples:
            once = run(s, cleanup_commas=True, cleanup_whitespace=True,
                       remove_lora_tags=True, remove_duplicates=True)
            twice = run(once, cleanup_commas=True, cleanup_whitespace=True,
                        remove_lora_tags=True, remove_duplicates=True)
            self.assertEqual(once, twice, msg=repr(s))


class EntryPointTests(unittest.TestCase):
    def test_exports_entrypoint(self):
        self.assertEqual(pkg.__all__, ["comfy_entrypoint"])

    def test_entrypoint_returns_extension_with_node(self):
        ext = asyncio.run(pkg.comfy_entrypoint())
        self.assertIsInstance(ext, pkg.MagikTextCleanupExtension)
        nodes = asyncio.run(ext.get_node_list())
        self.assertEqual(len(nodes), 1)
        self.assertIs(nodes[0], pkg.MagikTextCleanup)


if __name__ == "__main__":
    unittest.main()