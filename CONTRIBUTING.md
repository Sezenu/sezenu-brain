# Contributing to Sezenu Brain

Improving an example, explaining a confusing command, or reporting a broken link is a useful contribution.

## Your first case

Start with a situation you have seen, then invent a new example from scratch. Change all names, dates, IDs and wording. Keep just the behavior you want to test. Never share a vault, a real prompt, an export or a client log. Suspected data exposure belongs in [private reporting](SECURITY.md).

1. [Describe a fictional case](https://github.com/Sezenu/sezenu-brain/issues/new?template=case.yml) or go straight to a pull request. An issue is optional.
2. Fork this repository and create a branch. Copy the small example in [test_community.py](tests/test_community.py). Give it a new name, change the question and assert both what should appear and what must stay out.
3. Run `python -B -m unittest -v tests.test_community`. If you found a failure, include a focused fix or share the reproducer in an issue. A passing example that protects an overlooked case is welcome too.
4. Open a pull request against main. Explain the behavior and checks. A fixture, documentation improvement or regression test can stand on its own.

For rank comparisons, see [local benchmarks](docs/BENCHMARK.md). Share only reviewed aggregate counts if useful. Small groups can reveal private patterns.

## Pick a path

- [Questions and workflows](https://github.com/Sezenu/sezenu-brain/discussions)
- [Reproducible bugs](https://github.com/Sezenu/sezenu-brain/issues/new?template=bug.yml)
- [Feature proposals](https://github.com/Sezenu/sezenu-brain/issues/new?template=feature.yml)
- [Private security concerns](SECURITY.md)

For a large change, first describe the job a user is trying to finish and one concrete case. Discuss any new dependency, external connection or format change before building it.

## Repository map

The root launchers delegate to app/. Runtime code lives there. Edit the [guides](docs/README.md) in docs/, visual examples in assets/, workspace instructions in skills/ and browser sources in ui/. The developer suite in tests/ stays out of the release ZIP.

## Work locally

Use Python 3.11 or newer. No package install is required. Work in a fork and a short-lived branch. From the repository root run the relevant local checks.

```sh
python -B -m unittest -v tests.test_brain tests.test_setup tests.test_clients tests.test_integrations tests.test_server
```

The test runner is quicker than unittest and picks the files for you.

```sh
python -B -X utf8 tools/run_tests.py
python -B -X utf8 tools/run_tests.py --all
python -B -X utf8 tools/run_tests.py --release
```

While working, the first runs the test files related to your uncommitted changes. That selection matches names, so it can miss one. Run `--all` before a pull request and `--release` once before publishing. Only `--release` starts real processes for every engine command. [fast_engine.py](tools/fast_engine.py) lists what the faster mode does not reproduce.

Use disposable folders for workspace operations. Never run migration experiments against a real notebook. For an Explorer change, open Explorer.html locally, navigate from Blue ink to Map first, switch to Neighbors, and load a small synthetic directory. Check keyboard navigation and a narrow screen.

Keep the installed engine self-contained. Preserve old notes and user-authored instructions. Make new output readable in English, include an example and update the matching guide. Use fictional fixtures. Add a regression case for a bug. Keep a pull request focused on one outcome and state what you actually verified.

Edit skills at `skills/<name>/SKILL.md`. The installer copies those sources into client-specific folders. Keep discovery descriptions concrete and preserve the user's ability to opt out of memory. Test changes with synthetic projects, including an empty project and a different project's similarly named note. Never commit generated hook settings, private paths, workstation instructions or checkpoint data.

## Release maintenance

Use `python tools/package_release.py NEW_OUTPUT_DIRECTORY` on the reviewed commit. It reads the Git tree, so uncommitted work is excluded. Verify the ZIP in a disposable folder before publishing. Run developer tests from the source checkout.

Keep VERSION and brain.py aligned. Register the prior engine's normalized digest in start.py so an official installation can update. Build the distribution from tracked release files only. Verify a fresh install and a restore into an empty destination. Publish the ZIP with its SHA-256 file and a matching standalone Explorer. Record platform coverage and known limitations in the release notes.

Contributions use the project's [MIT license](LICENSE).

## Explorer sources

Edit the files in ui/, then run python ui/build.py from the checkout. The generated Explorer.html remains standalone. Use ui/shared/choice.js for every select, ui/shared/controls.css for system-control styling and ui/shared/confirm.js for cancellable confirmations. Mount new dynamic selects with choices.mount after insertion. When assigning a value programmatically, call choices.sync. Use theme variables and never insert note text as HTML. Use python ui/build.py --check to detect drift. The parser fixtures in test_format.py use Node for development only. The dashboard injects its session config via the sezenu-config meta element. Preserve standalone network restrictions and the explicit write scope.

Fonts come from [Geist 1.10.0](https://github.com/vercel/geist-font) and icon paths from [Lucide Static 1.94.0](https://lucide.dev/license). The original notices are in [geist-LICENSE.txt](ui/geist-LICENSE.txt) and [lucide-LICENSE.txt](ui/lucide-LICENSE.txt). They are included in the generated file.
