"""Check imports including lazy, option-dependent paths without starting a worker."""
import ast
from pathlib import Path
import re
import unittest


class ServerlessBundle(unittest.TestCase):
    def test_bootstrap_includes_local_dependencies(self):
        root = Path(__file__).resolve().parent
        script = (root/'serverless-start.sh').read_text()
        names = set(re.search(r'^for name in ([a-z_ ]+); do$',script,re.M)[1].split())
        local = {p.stem for p in root.glob('*.py')}
        self.assertTrue({'serverless','period_job'} <= names)
        self.assertFalse(names-local)
        for name in sorted(names):
            tree = ast.parse((root/(name+'.py')).read_text())
            imports = set()
            for node in ast.walk(tree):
                if isinstance(node,ast.ImportFrom) and node.module:
                    imports.add(node.module.split('.')[0])
                if isinstance(node,ast.Import):
                    imports.update(a.name.split('.')[0] for a in node.names)
            self.assertFalse((imports & local)-names, f'{name} needs {(imports & local)-names}')
