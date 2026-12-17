DATA = {
    "category": "mounts",
    "title": "Data Mounts",
    "description": "Mount types for connecting data sources. All mounts implement resolve(path) and list_children(path).",
    "entries": [
        {
            "name": "json_dir",
            "title": "JSON Directory Mount",
            "syntax": ':mount name "path/to/directory"',
            "description": "Mount a directory of JSON files. Each file is accessible by its name without the .json extension. Files are cached after first load.",
            "examples": [
                {"input": ':mount sm "data/sm"', "output": "sm.particles.electron.mass resolves through data/sm/particles.json"},
            ],
        },
        {
            "name": "json_file",
            "title": "JSON File Mount",
            "syntax": ':mount name "path/to/file.json"',
            "description": "Mount a single JSON file. Path segments walk directly into the JSON structure.",
            "examples": [
                {"input": ':mount config "config.json"', "output": "config.database.host resolves through config.json"},
            ],
        },
        {
            "name": "class_mount",
            "title": "Class Mount",
            "syntax": ":mount name class module.callable",
            "description": "Mount a Python callable as a data source. The callable receives path segments and returns values.",
        },
        {
            "name": "vdr_constants",
            "title": "VDR Constants Mount",
            "syntax": ":mount constants vdr_constants",
            "description": "Mount the vdr-math Q335 transcendental constants. Provides pi, e, sqrt2, zeta3 and 18 other constants at 100-digit precision.",
            "examples": [
                {"input": "?- vdr_constants.pi(Pi).", "output": "Pi bound to Q335 pi"},
            ],
        },
    ],
}
