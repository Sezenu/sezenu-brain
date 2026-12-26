"""Private GitHub transport for one Brain project. Never check out a remote file."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

LIMIT = 32 << 20


def require(ok, message="Unexpected memory object"):
    if not ok:
        raise ValueError(message)


def oid(value):
    require(re.fullmatch(rb"[0-9a-f]{40}", value.strip()))
    return value.strip().decode()


class Git:
    def __init__(self, directory, repository, number, project):
        require(re.fullmatch(r"[a-zA-Z0-9_-]+/[a-zA-Z0-9_.-]+", repository)
                and repository.split("/")[1] not in (".", "..") and number > 0)
        self.root = Path(directory)
        self.repository, self.number = repository, number
        self.url = "https://github.com/" + repository + ".git"
        self.ref = "refs/heads/codex/brain-v1-" + hashlib.sha256(project.encode()).hexdigest()[:20]
        self.root.mkdir(mode=0o700, exist_ok=True)
        self.git("init", "--bare", "--quiet", "--template=", ".")

    def run(self, *args, data=b""):
        env = {k: v for k, v in os.environ.items() if k not in (
            "GIT_DIR", "GIT_COMMON_DIR", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY", "GIT_WORK_TREE",
            "GIT_NAMESPACE", "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_TRACE", "GIT_TRACE_CURL")}
        env.update(GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="never", GH_PROMPT_DISABLED="1",
                   GIT_NO_REPLACE_OBJECTS="1", GIT_NO_LAZY_FETCH="1")
        for role in ("AUTHOR", "COMMITTER"):
            env[f"GIT_{role}_NAME"] = "Brain"
            env[f"GIT_{role}_EMAIL"] = "brain@localhost"
        try:
            return subprocess.run(args, cwd=self.root, input=data, capture_output=True,
                                  env=env, check=True, timeout=35).stdout
        except (OSError, subprocess.SubprocessError):
            # Never relay subprocess diagnostics, environment values or record text.
            raise RuntimeError("Memory transport failed during " + (
                "private repository check" if args[0] == "gh" else args[5])) from None

    def git(self, *args, data=b""):
        return self.run("git", "-c", "http.followRedirects=false", "-c", "push.followTags=false",
                        *args, data=data)

    def verify(self):
        meta = json.loads(self.run("gh", "api", "--hostname", "github.com", "repos/" + self.repository))
        require(meta["full_name"] == self.repository and meta["private"] is True
                and meta["visibility"] == "private" and meta["id"] == self.number,
                "Private destination not confirmed")
        self.git("config", "--local", "remote.checked.url", self.url)
        for flag in ((), ("--push",)):
            actual = self.git("remote", "get-url",
                              "--all", *flag, "checked")
            require(actual.splitlines() == [self.url.encode()], "Unexpected Git URL rewrite")

    def fetch(self):
        self.verify()
        result = self.git("ls-remote", "--refs", self.url, self.ref)
        if not result:
            return None, []
        sha, _, ref = result.rstrip(b"\r\n").partition(b"\t")
        require(ref == self.ref.encode())
        tip = oid(sha)
        self.git("fetch", "--no-tags", "--no-write-fetch-head", "--no-recurse-submodules",
                 "--no-auto-maintenance", "--refmap=", self.url, tip)
        require(self.git("cat-file", "-t", tip).strip() == b"commit")
        require(int(self.git("cat-file", "-s", tip + "^{tree}")) < 128)
        match = re.fullmatch(rb"100644 blob ([0-9a-f]{40})\tjournal.json\0",
                             self.git("ls-tree", "-z", tip))
        require(match)
        blob = oid(match[1])
        require(0 < int(self.git("cat-file", "-s", blob)) <= LIMIT)
        return tip, json.loads(self.git("cat-file", "blob", blob))

    def publish(self, parent, journal):
        data = json.dumps(journal, ensure_ascii=False, separators=(",", ":")).encode()
        require(len(data) <= LIMIT, "Memory journal full")
        blob = oid(self.git("hash-object", "-w", "--stdin", data=data))
        tree = oid(self.git("mktree", data=f"100644 blob {blob}\tjournal.json\n".encode()))
        parents = ("-p", parent) if parent else ()
        tip = oid(self.git("commit-tree", tree, *parents, "-m", "Append project memory"))
        self.verify()
        # One parent, never force. A competing append makes this push fail and retry.
        self.git("push", "--recurse-submodules=no", self.url, f"{tip}:{self.ref}")
        return tip
