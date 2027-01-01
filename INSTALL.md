# Install Sezenu Brain with one prompt

**Codex** · Review project trust and new or changed commands in `/hooks` or Desktop **Settings → Hooks**. Open a fresh session. [Verify automatic recall](docs/HOOKS.md#codex-after-installation-or-an-update) before relying on it.

Paste this into an assistant that can download public files and run local commands.

> Help me install the latest stable Sezenu Brain from https://raw.githubusercontent.com/Sezenu/sezenu-brain/main/INSTALL.md. Follow its verification steps. Ask before running downloaded code or making changes to my workspace or client. Preserve my notes, settings and hooks. Show me how to check recall in a new session.

You need Python 3.11 or newer, and Claude Code needs 2.1.139 or later. No account, administrator access or third-party Python packages are required. If your assistant cannot download files, use [manual setup](docs/SETUP.md).

## Instructions for the assistant

1. Ask together for missing choices. Ask whether to connect one project or all repositories the user works in. Confirm the project name, client, a private staging location, a separate private workspace outside source control and the existing project folder where the user works. Identify existing installations before proposing a new one. Keep history import and unrelated client integrations out of scope, and global settings too unless the user chose all repositories.
2. Save [bootstrap.py](https://raw.githubusercontent.com/Sezenu/sezenu-brain/main/bootstrap.py) as a new file in a trusted private directory. Inspect it before execution. Show its origin, the exact command and destination, then obtain permission to run it. Never pipe a download into a shell. Replace the example folder with a new staging path under an existing private directory.

   ```sh
   python -I -B bootstrap.py "Sezenu release"
   ```

   The helper selects the latest stable [official release](https://github.com/Sezenu/sezenu-brain/releases/latest), fetches `sezenu-brain.zip` and `sezenu-brain.zip.sha256` from that same tag and checks SHA-256 before extraction. It rejects unsafe archive paths and checks the packaged version. It never launches the package. Report the tag, digest and extracted directory. Stop on any failure. A checksum from the same publisher catches changed bytes but cannot independently authenticate the publisher or the helper.

3. Read the extracted `GET-STARTED.md`, `docs/SETUP.md` and setup code. Explain what will run and obtain approval for the preview. From the extracted directory, substitute the approved absolute workspace path, project folder path, project name and client (`codex` or `claude`).

   ```sh
   python start.py onboard "WORKSPACE" --project "Atlas" --client codex --target "PROJECT_FOLDER"
   ```

4. Show the preview, including the exact paths and settings affected. Explain that Balanced can request an English lookup and retry a save. The client may send context to its provider. Offer `python start.py install "WORKSPACE"` for a new workspace without hooks. For an existing installation, follow the packaged update instructions only with explicit upgrade approval. Stop on conflicts. Preserve custom files and existing handlers.
5. Only after approval of the connected setup, run the approved commands and check their output.

   ```sh
   python start.py onboard "WORKSPACE" --project "Atlas" --client codex --target "PROJECT_FOLDER" --apply
   ```

   This connects the workspace and the project folder. Other handlers in the project folder stay. Leave trust prompts to the user. Then ask the user to open the project folder in a new session. To repeat the checks, run this command.

   ```sh
   python start.py verify-setup "WORKSPACE" --project "Atlas" --client codex --target "PROJECT_FOLDER"
   ```

   For all repositories, install the workspace without hooks and follow [Connect many repositories](docs/AUTOMATION.md#connect-many-repositories-without-adding-project-files): `link` each folder the user names, show the `global-hooks` preview for each client and repeat it with `--apply` only after approval.

6. Report installation, isolated readback and observed live hook activity separately. With permission, save a harmless decision for the project. In a fresh session in the project folder ask for its reason and source without giving away the answer. Open the cited note and check `python brain.py continuity --project "Atlas"`. State which checks remain unconfirmed.
