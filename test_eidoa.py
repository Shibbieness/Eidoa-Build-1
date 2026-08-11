"""Eidoa — first test suite. Takes the module from G0 (licensed) to G1 (runs
standalone, its own tests pass).

The suite exists because of one defect, and most of it guards that defect's
whole class rather than its single instance.

`zip_to_pdf.py` guarded `import reportlab` with try/except and set
HAS_REPORTLAB = False on failure — correct, and it never ran. The dataclass
below the guard used `letter` as a field default, and a dataclass default is
evaluated at class-definition time, so the module raised NameError on import
before any degradation logic could execute. `import eidoa_main` failed
outright on any machine without reportlab.

Nothing broke. It worked wherever reportlab happened to be installed.

So the rule these tests enforce is broader than the bug:

    every module must import with no third-party package present, and
    every optional dependency must degrade at CALL time, not import time.

Run: python -m unittest test_eidoa -v
"""

import builtins
import importlib
import io
import sys
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

MODULES = ["eidoa_core", "runic_engine", "adhd_cognition", "zip_to_pdf", "eidoa_main"]

# Everything Eidoa treats as optional. Each must be absent-safe at import.
OPTIONAL = ["reportlab", "flask", "numpy", "requests", "PIL", "yaml"]


class _HideModules:
    """Make named top-level packages unimportable inside the block.

    Import-time degradation cannot be tested on a machine where the package
    happens to be installed — which is exactly how this bug survived. This
    reproduces the machine that does not have it."""

    def __init__(self, names):
        self.names = set(names)
        self._real = builtins.__import__

    def __enter__(self):
        hidden, real = self.names, self._real

        def guard(name, *a, **kw):
            if name.split(".")[0] in hidden:
                raise ImportError(f"hidden for test: {name}")
            return real(name, *a, **kw)

        builtins.__import__ = guard
        self._saved = {k: v for k, v in sys.modules.items()
                       if k.split(".")[0] in hidden}
        for k in self._saved:
            del sys.modules[k]
        return self

    def __exit__(self, *exc):
        builtins.__import__ = self._real
        sys.modules.update(self._saved)
        return False


def _fresh(name):
    sys.modules.pop(name, None)
    return importlib.import_module(name)


class TestImportsWithoutOptionalDependencies(unittest.TestCase):
    """The regression, and its whole class."""

    def test_zip_to_pdf_imports_without_reportlab(self):
        """The exact bug. NameError: name 'letter' is not defined."""
        with _HideModules(["reportlab"]):
            mod = _fresh("zip_to_pdf")
            self.assertFalse(mod.HAS_REPORTLAB)

    def test_conversion_options_is_constructible_without_reportlab(self):
        """The dataclass default was the thing that actually blew up, so
        constructing it is the assertion that matters, not just importing."""
        with _HideModules(["reportlab"]):
            mod = _fresh("zip_to_pdf")
            opts = mod.ConversionOptions()
            self.assertEqual(len(opts.page_size), 2)
            self.assertTrue(all(isinstance(v, (int, float)) for v in opts.page_size))

    def test_the_fallback_page_size_matches_real_us_letter(self):
        """A fallback that silently differs from the real value produces
        correct-looking output that is subtly wrong, which is worse than the
        crash it replaced."""
        with _HideModules(["reportlab"]):
            mod = _fresh("zip_to_pdf")
            self.assertEqual(tuple(mod.ConversionOptions().page_size), (612.0, 792.0))

    def test_every_module_imports_with_no_optional_package_present(self):
        """The general rule. A new optional dependency introduced the same way
        breaks this test rather than breaking a user's install."""
        for name in MODULES:
            with self.subTest(module=name):
                with _HideModules(OPTIONAL):
                    for m in MODULES:
                        sys.modules.pop(m, None)
                    try:
                        importlib.import_module(name)
                    except ImportError as e:
                        if "hidden for test" in str(e):
                            self.fail(f"{name} imports an optional package at "
                                      f"module level: {e}")
                        raise

    def test_degradation_happens_at_call_time_with_a_usable_message(self):
        """Refusing is fine. Refusing without saying what to install is the
        second way a guard can be decorative."""
        with _HideModules(["reportlab"]):
            mod = _fresh("zip_to_pdf")
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w") as z:
                z.writestr("a.txt", "hello")
            result = mod.convert_zip_to_pdf(buf.getvalue())
            self.assertEqual(result.status, mod.ConversionStatus.FAILURE)
            self.assertTrue(result.errors)
            self.assertIn("reportlab", " ".join(result.errors).lower())
            self.assertIn("install", " ".join(result.errors).lower())


class TestModulesLoad(unittest.TestCase):
    """G1's actual requirement: it runs standalone."""

    def test_all_modules_import(self):
        for name in MODULES:
            with self.subTest(module=name):
                self.assertIsNotNone(_fresh(name))

    def test_package_init_is_valid_and_its_exports_resolve(self):
        """`__init__.py` uses relative imports, which is correct for a package
        and means it cannot be imported as a top-level module — and the repo
        directory name contains hyphens, so it cannot be imported by name
        either. Both are fine: when vendored it lands in a properly named
        directory.

        So this parses it instead of importing it, and checks every name it
        re-exports actually exists on the module it claims to come from. A
        stale name in __init__ breaks consumers at import and nothing else
        here would catch it."""
        import ast
        tree = ast.parse((ROOT / "__init__.py").read_text())
        checked = 0
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.level == 1 and node.module:
                mod = _fresh(node.module)
                for alias in node.names:
                    if alias.name == "*":
                        continue
                    self.assertTrue(
                        hasattr(mod, alias.name),
                        f"__init__.py re-exports {alias.name!r} from "
                        f"{node.module!r}, which does not define it")
                    checked += 1
        self.assertGreater(checked, 0, "__init__.py re-exports nothing")


class TestRunicEngine(unittest.TestCase):
    def setUp(self):
        self.mod = _fresh("runic_engine")

    def test_module_has_public_surface(self):
        public = [n for n in dir(self.mod) if not n.startswith("_")]
        self.assertTrue(public, "runic_engine exposes nothing")

    def test_no_import_side_effect_writes_to_disk(self):
        """Importing must not create files. A module that writes on import
        cannot be safely inspected, and inspection is how everything else
        here works."""
        before = {p.name for p in ROOT.iterdir()}
        _fresh("runic_engine")
        self.assertEqual({p.name for p in ROOT.iterdir()} - before, set())


class TestEidoaCore(unittest.TestCase):
    def setUp(self):
        self.mod = _fresh("eidoa_core")

    def test_module_has_public_surface(self):
        public = [n for n in dir(self.mod) if not n.startswith("_")]
        self.assertTrue(public, "eidoa_core exposes nothing")


class TestZipToPdfWithReportlabIfPresent(unittest.TestCase):
    """Runs the real path when reportlab is installed, and skips honestly when
    it is not — rather than asserting nothing and reporting green."""

    def setUp(self):
        self.mod = _fresh("zip_to_pdf")
        if not self.mod.HAS_REPORTLAB:
            self.skipTest("reportlab not installed; the degraded path is "
                          "covered by TestImportsWithoutOptionalDependencies")

    def test_a_simple_zip_converts(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("a.txt", "hello world")
        result = self.mod.convert_zip_to_pdf(buf.getvalue())
        self.assertEqual(result.status, self.mod.ConversionStatus.SUCCESS,
                         getattr(result, "errors", None))

    def test_a_non_zip_input_fails_cleanly(self):
        result = self.mod.convert_zip_to_pdf(b"not a zip file at all")
        self.assertEqual(result.status, self.mod.ConversionStatus.FAILURE)
        self.assertTrue(result.errors)


if __name__ == "__main__":
    unittest.main()
