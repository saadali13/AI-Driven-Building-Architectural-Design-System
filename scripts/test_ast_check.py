import ast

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
        # Scan comparison nodes like: plot_w <= 25, pw == 35, marla == 5
        if isinstance(test_node, ast.Compare):
            left_names = {n.id for n in ast.walk(test_node.left) if isinstance(n, ast.Name)}
            comp_names = {n.id for comp in test_node.comparators for n in ast.walk(comp) if isinstance(n, ast.Name)}
            all_names = left_names | comp_names

            if all_names & self.TARGET_VAR_NAMES:
                # Check if any comparator or left contains a forbidden literal
                constants = {n.value for n in ast.walk(test_node) if isinstance(n, ast.Constant)}
                bad_literals = constants & self.FORBIDDEN_LITERALS
                if bad_literals:
                    self.violations.append((test_node.lineno, f"Literal {bad_literals} compared with plot variable in conditional"))

# Test on bad code
bad_code = "if plot_w <= 25.5:\n    print('compact')"
tree = ast.parse(bad_code)
visitor = ConditionalPlotHardcodingVisitor()
visitor.visit(tree)
print("Violations found in bad example:", visitor.violations)
