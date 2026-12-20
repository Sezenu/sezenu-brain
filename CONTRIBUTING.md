# Contributing to Sezenu Brain

Improving an example, explaining a confusing command, or reporting a broken link is a useful contribution.

## Pick a path

- [Questions and workflows](https://github.com/Sezenu/sezenu-brain/discussions)
- [Reproducible bugs](https://github.com/Sezenu/sezenu-brain/issues/new?template=bug.yml)
- [Feature proposals](https://github.com/Sezenu/sezenu-brain/issues/new?template=feature.yml)
- [Private security concerns](SECURITY.md)

For a large change, first describe the job a user is trying to finish and one concrete case. Discuss any new dependency, external connection or format change before building it.

## Work locally

Use Python 3.11 or newer. No package install is required. Work in a fork and a short-lived branch. From the repository root run the relevant local checks.

```sh
python -B -m unittest -v test_brain test_setup test_clients test_integrations test_server
```

Use disposable folders for workspace operations. Never run migration experiments against a real notebook. For an Explorer change, open Explorer.html locally, navigate from Blue ink to Map first, switch to Neighbors, and load a small synthetic directory. Check keyboard navigation and a narrow screen.

Keep the installed engine self-contained. Preserve old notes and user-authored instructions. Make new output readable in English, include an example and update the matching guide. Use fictional fixtures. Add a regression case for a bug. Keep a pull request focused on one outcome and state what you actually verified.

Edit skills at `skills/<name>/SKILL.md`. The installer copies those sources into client-specific folders. Keep discovery descriptions concrete and preserve the user's ability to opt out of memory. Test changes with synthetic projects, including an empty project and a different project's similarly named note. Never commit generated hook settings, private paths, workstation instructions or checkpoint data.

## Release maintenance

Keep VERSION and brain.py aligned. Register the prior engine's normalized digest in start.py so an official installation can update. Build the distribution from tracked release files only. Verify a fresh install and a restore into an empty destination. Publish the ZIP with its SHA-256 file and a matching standalone Explorer. Record platform coverage and known limitations in the release notes.

Contributions use the project's [MIT license](LICENSE).

## Explorer sources

Edit the files in ui/, then run python ui/build.py from the checkout. The generated Explorer.html remains standalone. Use ui/shared/choice.js for every select, ui/shared/controls.css for system-control styling and ui/shared/confirm.js for cancellable confirmations. Mount new dynamic selects with choices.mount after insertion. When assigning a value programmatically, call choices.sync. Use theme variables and never insert note text as HTML. Use python ui/build.py --check to detect drift. The parser fixtures in test_format.py use Node for development only. The dashboard injects its session config via the sezenu-config meta element. Preserve standalone network restrictions and the explicit write scope.

Fonts come from [Geist 1.10.0](https://github.com/vercel/geist-font) and icon paths from [Lucide Static 1.94.0](https://lucide.dev/license). The original notices are in [geist-LICENSE.txt](ui/geist-LICENSE.txt) and [lucide-LICENSE.txt](ui/lucide-LICENSE.txt). They are included in the generated file.
