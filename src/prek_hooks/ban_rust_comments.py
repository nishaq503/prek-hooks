import argparse
from pathlib import Path
import tree_sitter_rust as tsrust
from tree_sitter import Language, Parser

RUST_LANGUAGE = Language(tsrust.language())
parser = Parser(RUST_LANGUAGE)


def is_allowed_comment(comment_text: str, *, ban_docs: bool, allow_safety: bool) -> bool:
    stripped = comment_text.lstrip()

    if not ban_docs and stripped.startswith(("///", "//!", "/**", "/*!")):
        return True

    allowed_prefixes = ["// rustfmt::skip", "// @generated"]
    if allow_safety:
        allowed_prefixes.append("// SAFETY:")

    return stripped.startswith(tuple(allowed_prefixes))


def is_doc_attribute(node, source: bytes) -> bool:
    if node.type not in ("attribute_item", "inner_attribute_item"):
        return False
    attr = next((child for child in node.children if child.type == "attribute"), None)
    if attr is None or len(attr.children) < 2:
        return False

    first_child = attr.children[0]
    ident = source[first_child.start_byte : first_child.end_byte].decode("utf-8", errors="replace")
    if ident != "doc":
        return False

    second_child = attr.children[1]
    if second_child.type == "token_tree":
        inner = source[second_child.start_byte : second_child.end_byte].decode("utf-8", errors="replace")
        arg = inner.strip("() \t\r\n")
        if arg == "hidden":
            return False

    return True


def check_file(path: Path, *, ban_docs: bool, allow_safety: bool) -> list[tuple[int, int, str]]:
    source = path.read_bytes()
    tree = parser.parse(source)
    violations: list[tuple[int, int, str]] = []

    cursor = tree.root_node.walk()
    while True:
        node = cursor.node
        if node.type in ("line_comment", "block_comment"):
            text = source[node.start_byte : node.end_byte].decode("utf-8", errors="replace")
            if not is_allowed_comment(text, ban_docs=ban_docs, allow_safety=allow_safety):
                line, col = node.start_point[0] + 1, node.start_point[1] + 1
                first_line = text.splitlines()[0]
                violations.append((line, col, f"disallowed comment: {first_line}"))

        elif ban_docs and is_doc_attribute(node, source):
            text = source[node.start_byte : node.end_byte].decode("utf-8", errors="replace")
            line, col = node.start_point[0] + 1, node.start_point[1] + 1
            first_line = text.splitlines()[0]
            violations.append((line, col, f"disallowed doc attribute: {first_line}"))

        if cursor.goto_first_child():
            continue
        while not cursor.goto_next_sibling():
            if not cursor.goto_parent():
                violations.sort(key=lambda v: (v[0], v[1]))
                return violations


def main() -> int:
    cli = argparse.ArgumentParser(description="Forbid Rust comments and doc attributes via Tree-sitter.")
    cli.add_argument(
        "--ban-docs",
        action="store_true",
        help="Also forbid doc comments (///, //!, /**, /*!) and #[doc] / #![doc] attributes.",
    )
    cli.add_argument(
        "--no-allow-safety",
        action="store_true",
        help="Also forbid // SAFETY: comments.",
    )
    cli.add_argument("filenames", nargs="*", help="Files passed by prek/pre-commit.")
    args = cli.parse_args()

    failed = False
    for name in args.filenames:
        path = Path(name)
        if not path.is_file():
            continue
        for line, col, message in check_file(
            path,
            ban_docs=args.ban_docs,
            allow_safety=not args.no_allow_safety,
        ):
            print(f"{path}:{line}:{col}: {message}")
            failed = True

    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())

