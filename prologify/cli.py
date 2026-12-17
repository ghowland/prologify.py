"""CLI entry point for prologify."""

import sys
import os

# Add package root so internal imports work
_pkg_dir = os.path.dirname(os.path.abspath(__file__))
if _pkg_dir not in sys.path:
    sys.path.insert(0, os.path.dirname(_pkg_dir))


def main():
    """Entry point for the prologify console script.
    No args or 'repl' -> PLF REPL.
    'shell' -> legacy JSON-style shell.
    'run <file.plf>' -> execute PLF file.
    'query <plf text>' -> one-shot query.
    'serve' -> web server.
    Other args -> legacy CLI."""
    args = sys.argv[1:]

    # No args: PLF REPL
    if len(args) == 0:
        from prologify.plf.repl import run_repl
        run_repl()
        return

    command = args[0]

    # PLF REPL explicit
    if command == "repl":
        from prologify.plf.repl import run_repl
        run_repl()
        return

    # Execute PLF file
    if command == "run" and len(args) >= 2:
        path = args[1]
        if path.endswith(".plf"):
            from prologify.plf.runner import run_plf_file
            run_plf_file(path)
            return

    # One-shot PLF query
    if command == "query" and len(args) >= 2:
        query_text = " ".join(args[1:])
        if "?-" in query_text or any(op in query_text for op in ["==", "!=", ">=", "<=", ":-"]):
            from prologify.plf.runner import run_plf_string
            run_plf_string(query_text, label="cli")
            return
        
    # Web server
    if command == "serve":
        port = 8080
        for i in range(1, len(args)):
            if args[i] == "--port" and i + 1 < len(args):
                try:
                    port = int(args[i + 1])
                except ValueError:
                    pass
        try:
            from prologify.server.server import run_server
            run_server(port)
        except ImportError:
            sys.stderr.write("Server module not yet available.\n")
        return

    # Fall through to legacy CLI
    from prologify.prologify import main as _main
    _main()


if __name__ == "__main__":
    main()
