import ast
import glob

class ConditionalPlotHardcodingVisitor(ast.NodeVisitor):
    FORBIDDEN_LITERALS = {25, 25.0, 25.5, 35, 35.0, 45, 45.0, 50, 50.0, 65, 65.0, 90, 90.0, 1125, 2250, 4500}
    TARGET_VAR_NAMES = {"plot_w", "plot_width", "plot_l", "plot_length", "pw", "pl", "marla", "plot_marla"}

    def __init__(self):
        self.violations = []

    def visit_If(self, node):
        self._check_test_expression(node.test)
        self.generic_visit(node)

    def visit_While(self, node):
        self._check_test_expression(node.test)
        self.generic_visit(node)

    def visit_IfExp(self, node):
        self._check_test_expression(node.test)
        self.generic_visit(node)

    def _check_test_expression(self, test_node):
        if isinstance(test_node, ast.Compare):
            left_names = {n.id for n in ast.walk(test_node.left) if isinstance(n, ast.Name)}
            comp_names = {n.id for comp in test_node.comparators for n in ast.walk(comp) if isinstance(n, ast.Name)}
            all_names = left_names | comp_names

            if all_names & self.TARGET_VAR_NAMES:
                constants = {n.value for n in ast.walk(test_node) if isinstance(n, ast.Constant)}
                bad_literals = constants & self.FORBIDDEN_LITERALS
                if bad_literals:
                    self.violations.append((test_node.lineno, f"Literal {bad_literals} compared with plot variable in conditional"))

target_files = glob.glob("generation/**/*.py", recursive=True) + ["api_server.py"]
all_violations = {}

for f in target_files:
    with open(f, "r", encoding="utf-8") as fp:
        try:
            tree = ast.parse(fp.read(), filename=f)
            visitor = ConditionalPlotHardcodingVisitor()
            visitor.visit(tree)
            if visitor.violations:
                all_violations[f] = visitor.violations
        except Exception as e:
            print(f"Error parsing {f}: {e}")

print("Total files scanned:", len(target_files))
print("Files with AST conditional hardcoding violations:", len(all_violations))
for f, viols in all_violations.items():
    print(f"  {f}: {viols}")
