"""Run only inside the selected sandbox, via python3 -I -c."""
import base64
import getpass
import json
import os
from pathlib import Path
import re
import shutil
import subprocess as sp
import sys
import uuid
import warnings

ROOT = Path("/sandbox/workspace")
CACHE = "cache --timeout=3600"
AUTH = ["-c", "credential.helper=", "-c", "credential.helper=" + CACHE,
        "-c", "credential.useHttpPath=true"]
PART = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}\Z")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def location(repo):
    parts = repo.split("/")
    require(len(parts) == 2 and all(map(PART.fullmatch, parts))
            and not repo.lower().endswith(".git"), "Use OWNER/REPO without .git.")
    path = ROOT / repo
    require(not any(p.is_symlink() for p in (ROOT, path.parent, path)), "Refusing linked workspace.")
    return path


def url(repo):
    return "https://github.com/" + repo + ".git"


def run(*args, cwd=None, data=None, env=None, timeout=45):
    result = sp.run(args, cwd=cwd or ROOT, input=data or b"", stdout=sp.PIPE, stderr=sp.PIPE,
                    env=env, timeout=timeout, check=False)
    require(result.returncode == 0, f"{args[0]} failed (exit {result.returncode}).")
    return result.stdout.decode(errors="replace").strip()


def git(path, *args):
    return run("git", *args, cwd=path)


def checkout(repo):
    path = location(repo)
    meta = path / ".git"
    require(meta.is_dir() and not meta.is_symlink(), "Expected a regular clone. Inspect in Shell.")
    require(git(path, "rev-parse", "--show-toplevel") == str(path)
            and git(path, "remote", "get-url", "--all", "origin") == url(repo)
            and git(path, "remote", "get-url", "--push", "--all", "origin") == url(repo),
            "Unexpected checkout or origin. Inspect in Shell.")
    return path


def inventory():
    for owner in sorted(ROOT.iterdir()):
        if PART.fullmatch(owner.name) and owner.is_dir() and not owner.is_symlink():
            for path in sorted(owner.iterdir()):
                if PART.fullmatch(path.name) and not path.is_symlink() and (path / ".git").is_dir():
                    print(path.relative_to(ROOT))


def token_for(repo):
    data = ("url=" + url(repo) + "\n\n").encode()
    try:
        reply = run("git", *AUTH, "credential", "fill", data=data)
    except ValueError:
        raise ValueError("Use GitHub sign-in for this repository. Cache may have expired.") from None
    token = dict(line.split("=", 1) for line in reply.splitlines() if "=" in line).get("password", "")
    require(re.fullmatch(r"github_pat_[A-Za-z0-9_]+", token), "Expected a fine-grained GitHub token.")
    return token


def api(token, endpoint):
    # No secrets in arguments, output, URLs, git config or logs.
    data = f'header = "Authorization: Bearer {token}"\n'.encode()
    return json.loads(run("/usr/bin/curl", "-qfsS", "--max-time", "25", "--config", "-",
                          "https://api.github.com/" + endpoint, data=data))


def identity(repo, token):
    user = api(token, "user")["login"]
    meta = api(token, "repos/" + repo)
    require(meta["full_name"].lower() == repo.lower(), "Repository identity changed.")
    print("Authenticated GitHub user", ascii(user), "for", repo)
    return meta


def authenticate(repo):
    location(repo)
    print("Open https://github.com/settings/personal-access-tokens/new in your browser.")
    print("Choose the resource owner and Only select repositories:", repo)
    print("Short expiry, Contents: Read, Actions: Read, Metadata: Read. No additional grants.")
    print("Only for a separately approved push use Contents: Read and write.")
    print("Git caches this credential in sandbox memory with a one-hour timeout.")
    print("All processes in this sandbox can access it. Never paste a host credential.")
    require(sys.stdin.isatty(), "Private terminal required.")
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        token = getpass.getpass("Fine-grained token (hidden, Enter cancels): ")
    require(re.fullmatch(r"github_pat_[A-Za-z0-9_]+", token), "Cancelled or invalid token type.")
    identity(repo, token)
    data = f"url={url(repo)}\nusername=x-access-token\npassword={token}\n\n".encode()
    run("git", *AUTH, "credential", "approve", data=data)
    require(token_for(repo) == token, "Cache unavailable. Check the sandbox Git installation.")
    print("GitHub credential ready for", repo)


def remote(repo, *args, path=None):
    token = token_for(repo)
    encoded = base64.b64encode(("x-access-token:" + token).encode()).decode()
    key = "http." + url(repo) + ".extraHeader"
    env = dict(os.environ, AIW_GIT_HEADER="Authorization: Basic " + encoded)
    return run("git", "-c", "credential.helper=", "-c", "http.followRedirects=false",
               "--config-env=" + key + "=AIW_GIT_HEADER", *args, cwd=path, env=env, timeout=180)


def clone(repo):
    path = location(repo)
    require(not path.exists(), "Destination already exists. Inspect it in Shell.")
    token_for(repo)
    path.parent.mkdir(mode=0o700, exist_ok=True)
    path.mkdir(mode=0o700)
    print("Cloning", repo, "using github.com:443. Inspect any interrupted clone in Shell.", flush=True)
    remote(repo, "clone", "--config", "credential.useHttpPath=true",
           "--config", "credential.helper=" + CACHE, "--", url(repo), str(path))
    path = checkout(repo)
    print("Cloned", repo, git(path, "rev-parse", "HEAD"))


def configure_identity(repo):
    path = checkout(repo)
    user = api(token_for(repo), "user")
    login = user["login"]
    require(re.fullmatch(r"[A-Za-z0-9-]+", login), "Unexpected GitHub login.")
    email = f"{int(user['id'])}+{login}@users.noreply.github.com"
    print("Set repository-local Git author:", login, email)
    require(input("Apply this identity to this repository? [y/N] ").lower() == "y", "Cancelled.")
    git(path, "config", "--local", "user.name", login)
    git(path, "config", "--local", "user.email", email)


def actions(repo):
    path = checkout(repo)
    head = git(path, "rev-parse", "HEAD")
    runs = api(token_for(repo), f"repos/{repo}/actions/runs?head_sha={head}&per_page=20")["workflow_runs"]
    print("GitHub Actions for", head)
    if not runs:
        print("No visible runs yet. No CI result inferred.")
    for row in runs:
        print(ascii(row["head_branch"]), ascii(row["name"]), ascii(row["status"]),
              ascii(row["conclusion"]), ascii(row["html_url"]))


def clean(path):
    require(not git(path, "status", "--porcelain=v1", "--untracked-files=all",
                    "--ignore-submodules=none"), "Local work detected. Commit or review it in Shell.")
    for state in ("MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "rebase-merge",
                  "rebase-apply", "sequencer", "BISECT_LOG", "index.lock"):
        require(not (path / ".git" / state).exists(), "Git operation in progress. Finish it in Shell.")


def update(repo):
    path = checkout(repo)
    clean(path)
    before = git(path, "rev-parse", "HEAD")
    branch = git(path, "symbolic-ref", "--short", "HEAD")
    upstream = git(path, "rev-parse", "--symbolic-full-name", "@{upstream}")
    require(upstream == "refs/remotes/origin/" + branch, "Expected matching origin tracking branch.")
    print("Fetching", repo, ascii(branch), flush=True)
    remote(repo, "fetch", "--no-tags", "--no-recurse-submodules", "origin",
           "refs/heads/" + branch + ":" + upstream, path=path)
    target = git(path, "rev-parse", upstream)
    require(git(path, "merge-base", before, target) == before, "Ahead or diverged. Review in Shell.")
    clean(path)
    require(git(path, "rev-parse", "HEAD") == before and
            git(path, "symbolic-ref", "--short", "HEAD") == branch, "Checkout changed. Retry.")
    git(path, "merge", "--ff-only", "--no-overwrite-ignore", target)
    print("Current commit", git(path, "rev-parse", "HEAD"))


def profiles(path):
    python = any((path / name).is_file() for name in ("pyproject.toml", "uv.lock", "requirements.txt", "setup.py"))
    node = (path / "package.json").is_file()
    return python, node


def tests(path):
    commands = []
    python, node = profiles(path)
    if python and (path / "uv.lock").is_file():
        commands.append(["uv", "sync", "--locked"])
    if (path / "tests/smoke/linux-contract.sh").is_file():
        commands.append(["bash", "tests/smoke/linux-contract.sh"])
    elif python and (path / "tests").is_dir():
        commands.append(["uv", "run", "--locked", "pytest"] if (path / "uv.lock").is_file()
                        else ["python3", "-m", "pytest"])
    if node and (path / "package-lock.json").is_file():
        if not os.path.lexists(path / "node_modules"):
            commands.append(["npm", "ci", "--ignore-scripts", "--no-audit", "--no-fund"])
        if "test" in json.loads((path / "package.json").read_text()).get("scripts", {}):
            commands.append(["npm", "test"])
    return commands


def isolation():
    for name in ("/mnt/c", "/var/run/docker.sock", "/run/podman/podman.sock",
                 f"/run/user/{os.getuid()}/podman/podman.sock"):
        require(not os.path.lexists(name), "Unexpected host path: " + name)
    require(not os.environ.get("SSH_AUTH_SOCK"), "Unexpected forwarded SSH agent.")
    probe = sp.run(["/usr/bin/curl", "-qsS", "--max-time", "12", "-o", "/dev/null",
                    "-w", "%{http_code}", "https://example.com/"], capture_output=True, timeout=15)
    require(probe.stdout == b"403" or b"CONNECT tunnel failed, response 403" in probe.stderr,
            "Denial unproven. Inspect gateway logs and policy. Reject any example.com request.")


def preflight(repo):
    path = checkout(repo)
    python, node = profiles(path)
    failures = []

    def check(label, fn, hint):
        print("[..]", label, flush=True)
        try:
            value = fn()
            print("[OK]", label, ascii(value)[:150] if value else "")
        except (OSError, ValueError, KeyError, sp.SubprocessError) as exc:
            failures.append(label)
            print("[XX]", label, type(exc).__name__, "-", hint)

    check("Host paths and example.com denial", isolation, "Inspect effective policy and confirm 403 in dashboard.")
    check("ChatGPT", lambda: require("ChatGPT" in login_status(), "Login required."), "Use ChatGPT device login.")
    check("Git", lambda: run("git", "--version"), "Check image.")
    check("Git author", lambda: bool(git(path, "var", "GIT_AUTHOR_IDENT")), "Select Set Git author.")
    check("GitHub REST", lambda: identity(repo, token_for(repo))["default_branch"],
          "Sign in for this repository. Check api.github.com:443 for curl.")
    check("Authenticated Git", lambda: remote(repo, "ls-remote", "--exit-code", url(repo), "HEAD"),
          "Check Contents read, github.com:443 for git-remote-http and nonempty HEAD.")
    check("Actions visibility", lambda: api(token_for(repo), f"repos/{repo}/actions/runs?per_page=1")["total_count"],
          "Check Actions read and API access. Visibility alone does not prove green CI.")
    if python:
        check("Python", lambda: run("python3", "--version"), "Check development image.")
        check("uv", lambda: run("uv", "--version"), "Check development image.")
        if (path / ".python-version").is_file():
            check("Project interpreter", lambda: run("uv", "python", "find", "--no-python-downloads",
                                                     cwd=path), "Use the development image and check .python-version.")
        for host in ("pypi.org", "files.pythonhosted.org"):
            check(host, lambda: run("python3", "-I", "-c",
                  "import urllib.request; urllib.request.urlopen('https://" + host + "/',timeout=15).close()"),
                  "Inspect Python executable and exact HTTPS policy. Confirm uv downloads with locked tests.")
    if node:
        check("Node", lambda: run("node", "--version"), "Create a development sandbox with Node support.")
        check("npm registry", lambda: run("npm", "ping", "--registry=https://registry.npmjs.org",
                                          "--fetch-retries=0"), "Check /opt/node/bin/node to registry.npmjs.org:443.")
    steps = tests(path)
    print("Detected test steps:", steps or "none; use Shell for project-specific tests.")
    if node and not (path / "package-lock.json").is_file():
        print("[..] No package-lock.json. No automated npm install. Review project instructions.")
    print("Separate gates: trusted tests, authorized push, CI result, restart and isolation audit.")
    require(not failures, "Failed checks: " + ", ".join(failures))


def login_status():
    return sp.run(["codex", "login", "status"], stdout=sp.PIPE, stderr=sp.STDOUT,
                  text=True, timeout=20, check=True).stdout


def test_push(repo):
    path = checkout(repo)
    clean(path)
    head = git(path, "rev-parse", "HEAD")
    require(remote(repo, "ls-remote", "--exit-code", url(repo), "HEAD").split()[0] == head,
            "Only the unchanged remote default HEAD can be used for this probe.")
    ref = "refs/heads/aiw-test-" + uuid.uuid4().hex[:12]
    print("Creates a remote branch and may trigger CI. No cleanup or merge.", repo, head, ref)
    require(input("Type the full displayed ref to authorize: ").strip() == ref, "Cancelled.")
    remote(repo, "push", "--no-follow-tags", "--force-with-lease=" + ref + ":", url(repo), head + ":" + ref)
    print("Created", ref, "Check Actions for this branch. Owner controls removal.")


def main(action, repo=""):
    os.environ.update(GIT_TERMINAL_PROMPT="0", GIT_ASKPASS="/bin/false", UV_PYTHON_DOWNLOADS="never")
    os.environ.pop("UV_PYTHON", None)
    if action == "repos":
        return inventory()
    if action == "isolation":
        print("Checking host paths and example.com denial. Reject any pending example.com rule.", flush=True)
        isolation()
        print("No listed host paths detected. Confirm the 403 in gateway logs.")
        return
    location(repo)
    if action in ("auth", "clone", "update", "preflight", "test-push"):
        return {"auth": authenticate, "clone": clone, "update": update,
                "preflight": preflight, "test-push": test_push}[action](repo)
    path = checkout(repo)
    if action == "repo-status":
        print(ascii(git(path, "status", "--short", "--branch")))
        print("Commit", git(path, "rev-parse", "HEAD"))
    elif action == "actions":
        actions(repo)
    elif action == "author":
        configure_identity(repo)
    elif action == "tests":
        commands = tests(path)
        require(commands, "No supported test command detected. Use Shell.")
        print("Trusted projects only. Code can access sandbox credentials and modify files.")
        print("Steps:", commands)
        require(input("Run these steps? [y/N] ").lower() == "y", "Cancelled.")
        for command in commands:
            print("[..]", *command, flush=True)
            sp.run(command, cwd=path, check=True)
    elif action == "select":
        print(repo)
    else:
        raise ValueError("Unknown development action.")


if __name__ == "__main__":
    try:
        main(*sys.argv[1:])
    except (KeyError, ValueError, OSError, sp.SubprocessError, EOFError, getpass.GetPassWarning) as exc:
        print("[XX]", str(exc) if type(exc) is ValueError else type(exc).__name__,
              "Check sign-in, selected branch, policy and Shell. No automatic recovery.", file=sys.stderr)
        sys.exit(1)
