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

    # Experiment subcommands
    if command == "experiment" and len(args) >= 2:
        _cli_experiment(args[1:])
        return

    # Web server
    if command == "serve":
        port = 8080
        host = ""
        use_cdn = True
        debug = False
        startup_plf = None
        for i in range(1, len(args)):
            if args[i] == "--port" and i + 1 < len(args):
                try:
                    port = int(args[i + 1])
                except ValueError:
                    pass
            elif args[i] == "--host" and i + 1 < len(args):
                host = args[i + 1]
            elif args[i] == "--no-cdn":
                use_cdn = False
            elif args[i] == "--debug":
                debug = True
            elif args[i] == "--startup" and i + 1 < len(args):
                startup_plf = args[i + 1]
        if startup_plf is None:
            from prologify.mount.path_fallback import resolve_mount_path
            resolved, _tried = resolve_mount_path("server_start.plf")
            if resolved is not None:
                startup_plf = resolved
        try:
            from prologify.server.app import run_server
            run_server(port=port, host=host, use_cdn=use_cdn, debug=debug, startup_plf=startup_plf)
        except ImportError as e:
            sys.stderr.write("Server module error: %s\n" % e)
        return

    # Fall through to legacy CLI
    from prologify.prologify import main as _main
    _main()


def _cli_experiment(args):
    """Handle 'prologify experiment <subcommand>' from CLI."""
    subcmd = args[0]

    if subcmd == "run-once":
        experiment_path = args[1] if len(args) >= 2 else None
        if experiment_path is None:
            sys.stderr.write("Usage: prologify experiment run-once <experiment.json|.plf|.py> [input.json] [--output results.json]\n")
            sys.exit(1)
            return
        input_path = None
        output_path = None
        i = 2
        while i < len(args):
            if args[i] == "--output" and i + 1 < len(args):
                output_path = args[i + 1]
                i += 2
            elif input_path is None and not args[i].startswith("--"):
                input_path = args[i]
                i += 1
            else:
                i += 1
        from prologify.experiment.runner import run_once
        r = run_once(experiment_path, input_path=input_path, output_path=output_path)
        if r.success:
            for line in r.report_lines:
                print(line)
        else:
            sys.stderr.write("FAILED: %s\n" % r.error)
            sys.exit(1)
        return

    if subcmd == "run" and len(args) >= 2:
        exp_name = args[1]
        root_dirs = _experiment_root_dirs(args)
        from prologify.experiment.runner import run_experiment
        r = run_experiment(exp_name, root_dirs)
        if r.success:
            for line in r.report_lines:
                print(line)
        else:
            sys.stderr.write("FAILED: %s\n" % r.error)
            sys.exit(1)
        return

    if subcmd == "runall":
        root_dirs = _experiment_root_dirs(args)
        from prologify.experiment.runner import run_all
        results = run_all(root_dirs)
        failed = [r for r in results if not r.success]
        if len(failed) > 0:
            sys.exit(1)
        return

    if subcmd == "program" and len(args) >= 2:
        prog_name = args[1]
        root_dirs = _experiment_root_dirs(args)
        prog_path = None
        for root in root_dirs:
            candidate = os.path.join(root, "programs", prog_name + ".json")
            if os.path.isfile(candidate):
                prog_path = candidate
                break
            candidate = os.path.join(root, "programs", prog_name)
            if os.path.isfile(candidate):
                prog_path = candidate
                break
        if prog_path is None:
            sys.stderr.write("Program '%s' not found\n" % prog_name)
            sys.exit(1)
            return
        from prologify.experiment.runner import run_program
        run_program(prog_path, root_dirs)
        return

    if subcmd == "create" and len(args) >= 2:
        exp_name = args[1]
        root_dirs = _experiment_root_dirs(args)
        from prologify.mount.experiment_mount import ExperimentMount
        em = ExperimentMount("experiment", root_dirs)
        exp_dir = em.create_experiment(exp_name)
        if exp_dir is not None:
            print("Created experiment: %s" % exp_dir)
        else:
            sys.exit(1)
        return

    if subcmd == "list":
        root_dirs = _experiment_root_dirs(args)
        from prologify.mount.experiment_mount import ExperimentMount
        em = ExperimentMount("experiment", root_dirs)
        names = em._list_experiments()
        if len(names) == 0:
            print("No experiments found.")
            return
        max_name = max(len(n) for n in names)
        for name in names:
            status = em._experiment_status(name)
            print("  %-*s  [%s]" % (max_name, name, status))
        return

    if subcmd == "report" and len(args) >= 2:
        exp_name = args[1]
        root_dirs = _experiment_root_dirs(args)
        from prologify.experiment.runner import _find_experiment_dir, print_auto_report
        exp_dir = _find_experiment_dir(exp_name, root_dirs)
        if exp_dir is None:
            sys.stderr.write("Experiment '%s' not found\n" % exp_name)
            sys.exit(1)
            return
        print_auto_report(exp_name, exp_dir)
        return

    sys.stderr.write("Usage: prologify experiment <subcommand> [args]\n")
    sys.stderr.write("  Subcommands: run, run-once, runall, program, create, list, report\n")
    sys.stderr.write("  run-once: prologify experiment run-once <experiment.json|.plf|.py> [input.json] [--output results.json]\n")
    sys.stderr.write("  Options: --dir <experiments_path> (default: experiments)\n")
    sys.exit(1)


def _experiment_root_dirs(args):
    """Extract --dir option from args, default to ['experiments']."""
    dirs = []
    i = 0
    while i < len(args):
        if args[i] == "--dir" and i + 1 < len(args):
            dirs.append(args[i + 1])
            i += 2
        else:
            i += 1
    if len(dirs) == 0:
        # Default: try experiments/ in CWD, then in package
        from prologify.mount.path_fallback import resolve_mount_path
        resolved, tried = resolve_mount_path("experiments")
        if resolved is not None:
            dirs.append(resolved)
        else:
            dirs.append("experiments")
    return dirs


if __name__ == "__main__":
    main()