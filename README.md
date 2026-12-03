# Code Search & Analysis Engine

A static code analysis and search engine for Python and Java repositories, indexing functions and classes for fast symbol search, reference tracing, duplicate-code detection, complexity analysis, dependency visualization and unused function detection.

## Quick start

Requires Python 3.10 or newer. Git is needed only for cloning remote repositories. No pip installation is needed. Run commands from this project's root directory.

```sh
python -m codesearch --repo examples/demo index
python -m codesearch --repo examples/demo search calc --prefix
python -m codesearch --repo examples/demo refs calculate_total
python -m codesearch --repo examples/demo duplicates --window 12
python -m codesearch --repo examples/demo metrics
python -m codesearch --repo examples/demo unused
python -m codesearch --repo examples/demo graph --dot dependencies.dot
python -m codesearch --repo examples/demo stats
```

On Windows, substitute `py` for `python` if necessary. Put `--repo` and `--json` before the subcommand. To analyze another local project, replace `examples/demo` with its path. Quote paths containing spaces.

## Analyze Flask from GitHub

```sh
python -m codesearch index https://github.com/pallets/flask --destination ../flask-source
python -m codesearch --repo ../flask-source stats
python -m codesearch --repo ../flask-source search route
python -m codesearch --repo ../flask-source metrics --min-complexity 5
```

Choose an unused destination outside this engine repository if you intend to publish the engine. If the destination already exists, index it directly instead of cloning again. Re-run `index` after editing files. The cache is saved in `.codesearch/index.json` inside the analyzed repository. Delete that directory to force a full rebuild. Cache files are not intended to be committed. Only analyze trusted repositories; the CLI reads source rather than executing it, but cloning and parsing untrusted repositories can consume disk and memory.

## Real-World Validation and Performance

The engine was evaluated against the Flask open-source GitHub repository to validate its ability to process a real-world codebase beyond the included demonstration files.

| Metric | Result |
|---|---:|
| Source files analyzed | 83 |
| Total symbols indexed | 1,622 |
| Functions extracted | 1,462 |
| Classes extracted | 160 |
| References detected | 3,904 |
| Reported parsing errors | 0 |
| Automated tests passed | 8/8 |
| Unit test execution time | 0.059 seconds |
| External Python dependencies | 0 |

### Incremental Caching

The persistent SHA-256-based caching system was evaluated by indexing the Flask repository twice without modifying its source files.

| Metric | Initial indexing | Repeated indexing |
|---|---:|---:|
| Total files | 83 | 83 |
| Files parsed | 83 | 0 |
| Cache hits | 0 | 83 |
| Cache hit rate | 0% | 100% |
| Symbols indexed | 1,622 | 1,622 |
| Reported parsing errors | 0 | 0 |

The second indexing run achieved a 100% cache hit rate, eliminating all 83 redundant file-parsing operations while preserving the indexed results. Source files are still read and hashed to determine whether their contents have changed.

The evaluation demonstrates successful repository-scale indexing and incremental caching without external Python dependencies. These results were obtained locally using Python 3.14.7 on Windows. Symbol and reference counts represent the engine's reported output rather than independently verified extraction accuracy.

## Architecture

- `parsers.py`: Python AST visitor, Java lexer and heuristic declaration parser; extracts call sites, imports, symbols, complexity and tokens.
- `algorithms.py`: inverted index (term to symbol IDs), trie (prefix traversal), polynomial rolling hash modulo 2^64 with exact verification, iterative DFS cycle detection, Kahn topological sort.
- `engine.py`: scans sources, hashes contents, atomically writes cache, builds symbol index and resolves internal dependencies.
- `__main__.py`: argparse CLI and JSON/DOT output.
- `tests/`: standard-library unittest suite.

The scanner reads source contents to compute SHA-256, but reuses parsed data for unchanged files. Search commands load cached records and rebuild the in-memory index; they do not re-parse source. Indexing costs roughly linear time in source size plus parser work. Rolling hashes update in constant time per window; repeated windows require additional verification. Graph traversal and topological sorting are linear in vertices plus edges, apart from sorting for deterministic output.

## Analysis semantics and limitations

- Search matches all query terms against names, qualified names and file paths; prefix mode expands terms via the trie. CamelCase and snake_case are split into words.
- References are syntactic call sites matched by simple name, not fully resolved bindings. Overloads, aliases, dynamic dispatch, reflection, callbacks and framework entry points are not resolved. Unused results are candidates, not safe deletion recommendations.
- Java parsing is deliberately lightweight, not a compiler or complete Java grammar. Complex generics, annotations, anonymous classes, modern syntax and unusual declarations may be missed or misclassified. Python parsing uses the running interpreter's AST grammar.
- Complexity starts at one and adds supported decision constructs and boolean operators. Java counts lexical decision tokens, so results are approximate and can differ from other tools.
- Duplicate detection reports exact token windows with zero-based token offsets (not source line numbers). Comments and whitespace are ignored; identifier renaming is not normalized. Long duplicates may generate multiple overlapping windows.
- Dependencies represent inferred internal imports and Java same-package references; external dependencies, dynamic imports and all build-system classpath rules are not resolved. Edges point from importer to dependency; topological output puts dependencies first. Reported cycles are DFS back-edge cycles, not an exhaustive enumeration of every possible cycle.
- Invalid Python files are reported and skipped. Java syntax is not fully validated.

## Tests

```sh
python -m unittest discover -s tests -v
```

The included demo contains Python and Java functions, references, duplicated code and unused candidates. GitHub Actions is configured to run the tests on Python 3.10–3.13.

All eight automated tests passed successfully during local validation.

```text
----------------------------------------------------------------------
Ran 8 tests in 0.059s

OK
```

The project requires no third-party Python packages.
