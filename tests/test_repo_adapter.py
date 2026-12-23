import unittest

from refutal.repo_adapter import Command, Language, Recipe
from refutal.repo_tools import ToolSpec


class AdapterContractTests(unittest.TestCase):
    def test_commands_are_argument_vectors_and_tools_deduplicate_in_order(self):
        build = ToolSpec("compiler", "install the compiler")
        run = ToolSpec("tester", "install the tester")
        config = Command(build, ("configure", "argument with spaces"))
        build_step = Command(build, ("build",))
        test_step = Command(run, ("test",))
        recipe = Recipe(Language.C, ("Project.file",), (config, build_step), (test_step,))
        self.assertEqual(config.declared_argv(), ("compiler", "configure", "argument with spaces"))
        self.assertEqual(recipe.tools, (build, run))
        self.assertEqual(str(recipe.language), "C")
