"""Run only inside the selected sandbox, from verified in-memory source."""
import base64
import contextlib
import fcntl
import stat
import shutil
import tempfile
import time
import getpass
import io
import json
import os
from pathlib import Path
import re
import socket
import subprocess as sp
import sys
import uuid
import warnings

ROOT = Path("/sandbox/workspace")
DEFAULT_HOURS = 8
LIFETIMES = ("1", "8", "24")
PART = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}\Z")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def cache_hours(setting=None):
    """Persist only the sandbox user's chosen duration, never a credential."""
    path = Path.home() / ".aiw-github-hours"
    if setting is not None:
        require(setting in LIFETIMES, "Choose 1, 8 or 24 hours.")
        if os.path.lexists(path):
            require(stat.S_ISREG(path.lstat().st_mode), "Unexpected preference file.")
        with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as tmp:
            tmp.write(setting + "\n")
        os.replace(tmp.name, path)
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except FileNotFoundError:
        return DEFAULT_HOURS
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(fd)
        require(stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid()
                and not info.st_mode & 0o077, "Unsafe GitHub preference file.")
        value = stream.read(5)
    require(value in [f"{n}\n".encode() for n in LIFETIMES],
            "Invalid GitHub lifetime. Choose a duration in Advanced administration.")
    return int(value)


def git_settings():
    return (("credential.https://github.com.helper", ""),
            ("credential.https://github.com.helper", f"cache --timeout={cache_hours() * 3600}"),
            ("credential.https://github.com.useHttpPath", "true"))


def git_options():
    return [arg for key, value in git_settings() for arg in ("-c", key + "=" + value)]


def launch_session(repo, *command):
    # Command-scope settings override stale helpers in existing clones and
    # cover Git children of Codex, project shells and workspace sessions.
    if repo:
        os.chdir(checkout(repo))
    settings = git_settings()
    os.environ["GIT_CONFIG_COUNT"] = str(len(settings))
    for index, (key, value) in enumerate(settings):
        os.environ[f"GIT_CONFIG_KEY_{index}"] = key
        os.environ[f"GIT_CONFIG_VALUE_{index}"] = value
    os.execvp(command[0], command)


def location(repo):
    parts = repo.split("/")
    require(len(parts) == 2 and all(map(PART.fullmatch, parts))
            and not repo.lower().endswith(".git"), "Use OWNER/REPO without .git.")
    path = ROOT / repo
    require(not any(p.is_symlink() for p in (ROOT, path.parent, path)), "Refusing linked workspace.")
    return path


def url(repo):
    return "https://github.com/" + repo + ".git"


def run(*args, cwd=None, data=None, env=None, timeout=45, git_read=False):
    result = sp.run(args, cwd=cwd or ROOT, input=data or b"", stdout=sp.PIPE, stderr=sp.PIPE,
                    env=env, timeout=timeout, check=False)
    if result.returncode and git_read:
        error = result.stderr.lower()
        if b"authentication failed" in error or b"invalid username or token" in error:
            raise RejectedCredential("GitHub rejected this Git sign-in. Check expiry and repository access.")
        if b"terminal prompts disabled" in error or b"could not read username" in error:
            raise AuthenticationRequired("This repository requires a GitHub sign-in.")
        if b"returned error: 403" in error:
            raise GitHubError("Git access denied (HTTP 403). Check repository permissions and policy.")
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


def inventory(as_json=False, *, with_status=False):
    rows = []
    # Path.is_dir can hide permission and I/O errors. Only an absent
    # .git entry is an expected miss during an otherwise valid scan.
    for owner in sorted(ROOT.iterdir()):
        if not PART.fullmatch(owner.name) or not stat.S_ISDIR(owner.lstat().st_mode):
            continue
        for path in sorted(owner.iterdir()):
            if not PART.fullmatch(path.name) or not stat.S_ISDIR(path.lstat().st_mode):
                continue
            try:
                mode = (path / ".git").lstat().st_mode
            except FileNotFoundError:
                continue
            if stat.S_ISDIR(mode):
                rows.append(str(path.relative_to(ROOT)))
    if with_status:
        print(json.dumps({repo: github_status(repo) for repo in rows}))
    elif as_json:
        print(json.dumps(rows))
    else:
        for row in rows:
            print(row)


def cache_socket():
    directory = Path(os.environ["XDG_CACHE_HOME"]) / "git" / "credential"
    for path in (directory.parent.parent, directory.parent, directory):
        require(not path.is_symlink(), "Linked cache directory.")
        path.mkdir(mode=0o700, exist_ok=True)
        require(path.stat().st_uid == os.getuid() and not path.stat().st_mode & 0o022,
                "Unsafe cache directory.")
    require(not directory.stat().st_mode & 0o077, "Private cache directory required.")
    path = directory / "socket"
    require(not path.is_symlink(), "Linked cache socket.")
    return path


def cache_ready():
    with socket.socket(socket.AF_UNIX) as client:
        client.settimeout(2)
        client.connect(str(cache_socket()))


def serve_cache():
    # Keep the daemon in the foreground of a dedicated exec. A short-lived
    # login exec cannot guarantee survival of daemonized descendants.
    path = cache_socket()
    lock = os.open(path.parent, os.O_DIRECTORY | os.O_NOFOLLOW)
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    os.set_inheritable(lock, True)
    try:
        cache_ready()
        return
    except (ConnectionRefusedError, FileNotFoundError):
        os.execl("/usr/bin/git", "git", "credential-cache--daemon", str(path))


class AuthenticationRequired(ValueError):
    """The caller may offer one interactive sign-in, never an automatic retry."""

    resumable = True


class RejectedCredential(AuthenticationRequired):
    pass


class GitHubError(ValueError):
    """A sanitized diagnostic without remote response text."""


def cached_token(repo):
    # Read only the volatile helper. Never fall back to askpass or other helpers.
    location(repo)
    reply = run("/usr/bin/git", "credential-cache", "get",
                data=f"url={url(repo)}\nusername=x-access-token\n\n".encode())
    return next((line[9:] for line in reply.splitlines()
                 if re.fullmatch(r"password=github_pat_[A-Za-z0-9_]+", line)), None)


def signed_in(repo=""):
    if repo:
        return bool(cached_token(repo))
    # Host-only lookup is used solely for the sandbox-wide boolean. No
    # repository operation may use an entry returned without a path.
    reply = run("/usr/bin/git", "credential-cache", "get",
                data=b"protocol=https\nhost=github.com\nusername=x-access-token\n\n")
    return any(re.fullmatch(r"password=github_pat_[A-Za-z0-9_]+", line) for line in reply.splitlines())


def github_status(repo):
    # Only status leaves the sandbox. A cache error must not hide projects.
    try:
        return "cached" if signed_in(repo) else "missing"
    except (ValueError, OSError, sp.SubprocessError):
        return "unknown"


def token_for(repo):
    token = cached_token(repo)
    if not token:
        raise AuthenticationRequired("No saved sign-in for this repository. It may have expired or been cleared.")
    return token


def api_error(status, body, authenticated):
    # Only select fixed messages. Error responses can contain request data.
    try:
        response = json.loads(body)
    except (ValueError, UnicodeError):
        response = {}
    message = response.get("message") if isinstance(response, dict) else None
    message = message.lower() if isinstance(message, str) else ""
    if status == 401:
        if "expired" in message:
            raise RejectedCredential("GitHub reports an expired token (HTTP 401).")
        raise RejectedCredential("GitHub rejected the token (HTTP 401). Check expiry or revocation.")
    if status == 429 or status == 403 and "rate limit" in message:
        raise GitHubError("GitHub rate limit reached. Try again later.")
    if not authenticated and status in (403, 404):
        raise AuthenticationRequired("Public access unavailable. Check the repository name or sign in.")
    if status == 403:
        if "resource not accessible" in message or "insufficient permissions" in message:
            raise AuthenticationRequired("Insufficient GitHub permissions (HTTP 403). Check the token's existing grants.")
        raise GitHubError("GitHub access denied (HTTP 403). Check policy and repository permissions.")
    if status == 404:
        raise GitHubError("GitHub resource missing or inaccessible (HTTP 404). Check the name and token scope.")
    raise GitHubError(f"GitHub REST HTTP {status:03}.")


def api(token, endpoint, method="GET", payload=None):
    # No secrets in arguments, output, URLs, git config or logs.
    data = f'header = "Authorization: Bearer {token}"\n'.encode() if token else b""
    if payload is not None:
        data += b'header = "Content-Type: application/json"\n'
        data += ("data-raw = " + json.dumps(json.dumps(payload)) + "\n").encode()
    result = sp.run(["/usr/bin/curl", "-qsS", "--max-time", "25", "--config", "-",
                     "--write-out", "\n%{http_code}", "--request", method,
                     "https://api.github.com/" + endpoint], input=data, capture_output=True, timeout=30)
    body, _, code = result.stdout.rpartition(b"\n")
    status = int(code) if re.fullmatch(rb"\d{3}", code) else 0
    if result.returncode or not status:
        raise GitHubError(f"GitHub connection failed (curl exit {result.returncode}). Check the result before retrying.")
    if not 200 <= status < 300:
        api_error(status, body, bool(token))
    return json.loads(body)


def github(repo, method, resource):
    location(repo)
    patterns = {
        "GET": r"(issues|pulls)(/[1-9][0-9]*(/comments)?|/comments/[1-9][0-9]*)?",
        "POST": r"issues|pulls|issues/[1-9][0-9]*/comments",
        "PATCH": r"(issues|pulls)/[1-9][0-9]*|issues/comments/[1-9][0-9]*",
    }
    require(method in patterns and re.fullmatch(patterns[method], resource),
            "Use a repository issue, pull request or discussion comment endpoint.")
    token = cached_token(repo) if method == "GET" else token_for(repo)
    payload = None
    if method != "GET":
        print(method, repo, resource)
        payload = json.loads(input("JSON object on one line (no secrets): "))
        require(isinstance(payload, dict) and payload, "Expected a nonempty object.")
        require(input("Submit this change? [y/N] ").lower() == "y", "Cancelled.")
    try:
        result = api(token, f"repos/{repo}/{resource}", method, payload)
    except AuthenticationRequired as exc:
        exc.resumable = method == "GET"
        raise
    print(json.dumps(result))


def identity(repo, token):
    user = api(token, "user")["login"]
    meta = api(token, "repos/" + repo)
    require(meta["full_name"].lower() == repo.lower(), "Repository identity changed.")
    print("Authenticated GitHub user", ascii(user), "for", repo)
    return meta


def authenticate(repo):
    location(repo)
    hours = cache_hours()
    print("GitHub authentication")
    print(f"AIW remembers this sign-in for {repo} in this sandbox for {hours} hour{'s' if hours != 1 else ''}.")
    print("All processes in this sandbox can access it.")
    print("Enter the VALUE of your GitHub Personal Access Token.")
    print("It starts with github_pat_ and is hidden while typing. Do not enter the token name.")
    require(sys.stdin.isatty(), "Private terminal required.")
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        token = getpass.getpass("Token value (Enter cancels): ")
    require(token, "Sign-in cancelled.")
    require(re.fullmatch(r"github_pat_[A-Za-z0-9_]+", token), "Expected the value of a fine-grained token.")
    identity(repo, token)
    cache_ready()
    data = f"url={url(repo)}\nusername=x-access-token\npassword={token}\n\n".encode()
    run("git", *git_options(), "credential", "approve", data=data)
    require(token_for(repo) == token, "Cache unavailable. Check the sandbox Git installation.")


def remote(repo, *args, path=None):
    token = token_for(repo)
    encoded = base64.b64encode(("x-access-token:" + token).encode()).decode()
    key = "http." + url(repo) + ".extraHeader"
    env = dict(os.environ, AIW_GIT_HEADER="Authorization: Basic " + encoded)
    return run("git", "-c", "credential.helper=", "-c", "http.followRedirects=false",
               "--config-env=" + key + "=AIW_GIT_HEADER", *args, cwd=path, env=env, timeout=180,
               git_read=args[0] in ("ls-remote", "clone"))


def clone(repo, public=False):
    path = location(repo)
    require(not path.exists(), "Destination already exists. Inspect it in Shell.")
    if not public:
        token_for(repo)
    path.parent.mkdir(mode=0o700, exist_ok=True)
    if not public:
        path.mkdir(mode=0o700)
    # Let Git create the public destination under the launcher's private
    # umask. Only offer authenticated continuation if Git left no checkout.
    print("Cloning", repo, "using github.com:443. Inspect any interrupted clone in Shell.", flush=True)
    args = ("clone", "--config", "credential.useHttpPath=true", "--", url(repo), str(path))
    if public:
        run("git", "-c", "credential.helper=", "-c", "http.followRedirects=false", *args,
            timeout=180, git_read=True)
    else:
        remote(repo, *args)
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
    runs = api(cached_token(repo), f"repos/{repo}/actions/runs?head_sha={head}&per_page=20")["workflow_runs"]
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
    run("git", *git_options(), "-c", "http.followRedirects=false", "fetch", "--no-tags",
        "--no-recurse-submodules", "origin", "refs/heads/" + branch + ":" + upstream,
        cwd=path, timeout=180, git_read=True)
    target = git(path, "rev-parse", upstream)
    require(git(path, "merge-base", before, target) == before, "Ahead or diverged. Review in Shell.")
    clean(path)
    require(git(path, "rev-parse", "HEAD") == before and
            git(path, "symbolic-ref", "--short", "HEAD") == branch, "Checkout changed. Retry.")
    git(path, "merge", "--ff-only", "--no-overwrite-ignore", target)
    print("Current commit", git(path, "rev-parse", "HEAD"))


def switch(path):
    clean(path)
    refs = git(path, "for-each-ref", "--format=%(refname)", "refs/heads", "refs/remotes/origin").splitlines()
    choices = []
    for ref in refs:
        local = ref.startswith("refs/heads/")
        name = ref.split("/", 2 if local else 3)[-1]
        if not local and (name == "HEAD" or "refs/heads/" + name in refs):
            continue
        choices.append((local, name))
        print(f"{len(choices)})", ascii(name), "local" if local else "origin")
    answer = input("Branch number (0 cancels): ").strip()
    require(answer.isascii() and answer.isdecimal() and 0 < int(answer) <= len(choices), "Cancelled.")
    local, name = choices[int(answer) - 1]
    require(not name.startswith("-"), "Invalid branch.")
    clean(path)
    if local:
        git(path, "switch", "--no-guess", "--no-overwrite-ignore", "--", name)
    else:
        git(path, "switch", "--no-overwrite-ignore", "--track", "-c", name, "refs/remotes/origin/" + name)


GIT = "/usr/bin/git"
PYTHON = "/opt/aiw-python/bin/python3.14"
UV = "/usr/local/bin/uv"
NODE = "/opt/node/bin/node"
NPM = "/opt/node/lib/node_modules/npm/bin/npm-cli.js"
TOOL_PATH = "/opt/aiw-python/bin:/opt/node/bin:/usr/local/bin:/usr/bin:/bin"


def cleanup_fixture(path, identity):
    """Only this invocation's private, generated fixture is disposable."""
    if not shutil.rmtree.avoids_symlink_attacks:
        return False
    for delay in (0, .05, .15, .35):
        time.sleep(delay)
        try:
            current = path.lstat()
            if path.is_symlink() or (current.st_dev, current.st_ino) != identity:
                return False
            shutil.rmtree(path)
            return True
        except FileNotFoundError:
            if not os.path.lexists(path):
                return True
        except OSError:
            pass
    return False


@contextlib.contextmanager
def fixture():
    path = Path(tempfile.mkdtemp(prefix="aiw-check-"))
    info = path.lstat()
    env = dict(HOME=str(path), TMPDIR=str(path), PATH=TOOL_PATH, LANG="C.UTF-8",
               GIT_CONFIG_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0", UV_PYTHON_DOWNLOADS="never")
    try:
        yield path, env
    finally:
        if not cleanup_fixture(path, (info.st_dev, info.st_ino)):
            print("[BLOCKED] Private check scratch retained:", path, file=sys.stderr)


class Blocked(Exception):
    """A probe could not establish the requested property."""


def measure(fn):
    try:
        return "PASS", fn() or ""
    except AuthenticationRequired:
        raise
    except GitHubError as exc:
        return "FAIL", str(exc)
    except Blocked as exc:
        return "BLOCKED", str(exc)
    except (OSError, sp.SubprocessError, ValueError, KeyError) as exc:
        # Only fixed diagnostics from our own checks, never tool stderr.
        return "FAIL", str(exc) if type(exc) is ValueError else type(exc).__name__


def check(label, fn):
    print("[..]", label, flush=True)
    status, detail = measure(fn)
    print(f"[{status}]", label, detail)
    return status == "PASS"


def git_fixture(path, env):
    def local(*args):
        return run(GIT, *args, cwd=path, env=env)
    local("init", "--template=", "-b", "fixture")
    (path / "sample").write_text("local reference\n")
    local("add", "sample")
    local("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
          "commit", "-m", "local reference")
    require(local("show", "HEAD:sample") == "local reference" and not local("status", "--porcelain"),
            "Git round trip failed.")
    return local("--version")


def python_fixture(path, env):
    script = path / "reference.py"
    script.write_text("import sys, pathlib\n"
                      "assert pathlib.Path(sys.executable).resolve() == pathlib.Path(" + repr(PYTHON) + ")\n"
                      "assert sum(range(5)) == 10\nprint('ok')\n")
    require(run(PYTHON, "-I", str(script), cwd=path, env=env) == "ok", "Python fixture failed.")
    require(run(UV, "--no-config", "--no-cache", "--offline", "run", "--no-project",
                "--isolated", "--python", PYTHON, "python", "-I", str(script),
                cwd=path, env=env) == "ok", "uv fixture failed.")
    return run(PYTHON, "--version", cwd=path, env=env) + " / " + run(UV, "--version", cwd=path, env=env)


def node_fixture(path, env):
    (path / "package.json").write_text('{"private":true,"scripts":{"test":"node reference.js"}}')
    (path / "reference.js").write_text("if (process.execPath !== '" + NODE + "') process.exit(1);\n"
                                      "console.log(6 * 7);\n")
    require(run(NODE, NPM, "--offline", "--silent", "test", cwd=path, env=env) == "42",
            "npm fixture failed.")
    return run(NODE, "--version", cwd=path, env=env) + " / npm " + run(NODE, NPM, "--version", cwd=path, env=env)


def tools(selection="all"):
    require(selection in ("all", "git", "python", "node"), "Select git, python, node or all.")
    ok = True
    for name, fn, binaries in (("git", git_fixture, [GIT]), ("python", python_fixture, [PYTHON, UV]),
                               ("node", node_fixture, [NODE, NPM])):
        if name not in ("git", selection) and selection != "all":
            print("[SKIPPED]", name, "not selected")
            continue
        for binary in binaries:
            command = "npm" if binary == NPM else Path(binary).name.split(".")[0]
            if binary == PYTHON:
                command = "python3"
            resolved = shutil.which(command)
            print(command, "PATH:", ascii(os.path.realpath(resolved)) if resolved else "missing",
                  "fixture:", binary)
        with fixture() as (path, env):
            ok &= check(name, lambda: fn(path, env))
    require(ok, "Local reference checks failed.")


def isolation():
    for name in ("/mnt/c", "/var/run/docker.sock", "/run/podman/podman.sock",
                 f"/run/user/{os.getuid()}/podman/podman.sock"):
        require(not os.path.lexists(name), "Unexpected host path: " + name)
    require(not os.environ.get("SSH_AUTH_SOCK"), "Unexpected forwarded SSH agent.")
    return "No listed host paths or forwarded agent visible. Verify mounts separately."


def http_probe(host, negative=False, evidence=None):
    args = ["/usr/bin/curl", "-qsS", "--max-time", "12", "-o", "/dev/null",
            "-w", "%{http_code} %{http_connect}", "https://" + host + "/"]
    if evidence is None:
        result = sp.run(args, capture_output=True, timeout=15)
    else:
        start = time.time_ns() // 1_000_000
        with sp.Popen(args, stdout=sp.PIPE, stderr=sp.DEVNULL) as proc:
            try:
                output, _ = proc.communicate(timeout=15)
            except BaseException:
                proc.kill()
                raise
            result = sp.CompletedProcess(args, proc.returncode, output)
            evidence.update(pid=proc.pid, start=start, end=time.time_ns() // 1_000_000)
    match = re.fullmatch(rb"(\d{3}) (\d{3})", result.stdout)
    status, tunnel = map(int, match.groups()) if match else (0, 0)
    detail = f"curl exit {result.returncode}, HTTP {status:03}, CONNECT {tunnel:03}"
    if negative:
        if evidence is not None and match:
            evidence["eligible"] = status == 0 and result.returncode in (7, 56)
        if status in (403, 0):
            raise Blocked(detail + ". Denial unproven. Inspect gateway logs and policy.")
        raise ValueError(detail + ". Unexpected response from denial target.")
    require(result.returncode == 0 and 200 <= status < 400, detail)
    return detail


def python_network(path, env):
    script = """
import hashlib, sys, urllib.error, urllib.request
try:
    with urllib.request.urlopen(sys.argv[1], timeout=12) as response:
        digest = hashlib.sha256(response.read(1048576)).hexdigest()
        print(response.status, digest)
except urllib.error.HTTPError as error:
    print(error.code, 'unavailable')
except OSError:
    print('000 unavailable')
"""
    targets = [
        ("pypi.org", "/simple/idna/", None),
        ("files.pythonhosted.org",
         "/packages/76/c6/c88e154df9c4e1a2a66ccf0005a88dfb2650c1dffb6f5ce603dfbd452ce3/idna-3.10-py3-none-any.whl",
         "946d195a0d259cbba61165e88e65941f16e9b36ea6ddb97f00452bae8b1287d3"),
    ]
    for host, resource, expected in targets:
        output = run(PYTHON, "-I", "-c", script, "https://" + host + resource,
                     cwd=path, env=env, timeout=20)
        require(re.fullmatch(r"[0-9]{3} ([0-9a-f]{64}|unavailable)", output), "Invalid probe response.")
        status, digest = output.split()
        print(host, "HTTP", status)
        require(status == "200", host + " unreachable or unexpected HTTP result.")
        require(not expected or digest == expected, "Reference wheel checksum mismatch.")
    return PYTHON + " verified idna 3.10 wheel without installation"


def uv_network(path, env):
    run(UV, "--no-config", "--no-cache", "--offline", "venv", "--python", PYTHON,
        "reference", cwd=path, env=env)
    run(UV, "--no-config", "--no-cache", "pip", "install", "--dry-run",
        "--python", str(path / "reference/bin/python"), "--only-binary", ":all:", "--no-deps",
        "--index-url", "https://pypi.org/simple", "idna==3.10", cwd=path, env=env)
    return UV + " PyPI wheel resolution only"


def npm_network(path, env):
    run(NODE, NPM, "ping", "--registry=https://registry.npmjs.org", "--fetch-retries=0",
        "--fetch-timeout=12000", cwd=path, env=env, timeout=20)
    return NODE + " npm registry ping"


def network_checks(selection):
    require(selection in ("github", "python", "node"), "Select github, python or node.")
    if selection == "github":
        ok = check("GitHub HTTPS", lambda: http_probe("github.com"))
        return check("GitHub API", lambda: http_probe("api.github.com")) and ok
    with fixture() as (path, env):
        for key in ("HTTP_PROXY", "HTTPS_PROXY", "NO_PROXY", "http_proxy", "https_proxy", "no_proxy",
                    "SSL_CERT_FILE", "SSL_CERT_DIR", "NODE_EXTRA_CA_CERTS"):
            if key in os.environ:
                env[key] = os.environ[key]
        if selection == "python":
            ok = check("Python HTTPS", lambda: python_network(path, env))
            return check("uv HTTPS", lambda: uv_network(path, env)) and ok
        return check("npm HTTPS", lambda: npm_network(path, env))


def network(selection):
    require(network_checks(selection), "Network check incomplete. Inspect effective policy. No grants changed.")


def installed_tools():
    for name, binary in (("git", GIT), ("python3", PYTHON), ("uv", UV), ("node", NODE),
                         ("npm", NPM), ("curl", "/usr/bin/curl"), ("jq", "/usr/bin/jq"),
                         ("shellcheck", "/usr/bin/shellcheck")):
        resolved = shutil.which(name)
        command = [NODE, NPM] if binary == NPM else [binary]
        with fixture() as (path, env):
            status, version = measure(lambda: run(*command, "--version", cwd=path, env=env).split("\n")[0])
        print(f"{name}: {version if status == 'PASS' else 'unavailable'} ({binary})")
        if not resolved or os.path.realpath(resolved) != binary:
            print("  PATH:", ascii(os.path.realpath(resolved)) if resolved else "missing")


def probe(key):
    evidence = {}
    local = {"git": git_fixture, "python": python_fixture, "node": node_fixture}
    online = {"github": "github", "pypi": "python", "npm": "node"}

    def execute():
        if key in local:
            with fixture() as (path, env):
                return local[key](path, env)
        if key in online:
            return network(online[key])
        if key == "host":
            return isolation()
        if key == "denial":
            return http_probe("example.com", negative=True, evidence=evidence)
        raise ValueError("Unknown check.")

    with contextlib.redirect_stdout(io.StringIO()) as details:
        status, detail = measure(execute)
    return {"status": status, "detail": (details.getvalue() + detail).strip(), "evidence": evidence}


def access(repo):
    location(repo)
    try:
        token = token_for(repo)
    except ValueError:
        print("[BLOCKED] No usable repository credential. Use GitHub sign-in.")
        print("[SKIPPED] Repository REST, Git, Issues, Pull requests and Actions")
        raise AuthenticationRequired("Sign in to verify repository access.") from None
    if not check("GitHub identity", lambda: identity(repo, token)["full_name"]):
        print("[SKIPPED] Git, Issues, Pull requests and Actions")
        raise ValueError("Check token expiry and repository selection.")
    ok = check("Git HTTPS", lambda: remote(repo, "ls-remote", url(repo), "HEAD") and "HEAD visible")
    for label, resource in (("Issues", "issues"), ("Pull requests", "pulls"), ("Actions", "actions/runs")):
        ok &= check(label, lambda: api(token, f"repos/{repo}/{resource}?per_page=1") is not None)
    require(ok, "Some repository reads failed. Check selected permissions and policy.")
    print("[SKIPPED] Write probes require separate authorization.")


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


def main(action, repo="", *args):
    os.environ.update(GIT_TERMINAL_PROMPT="0", GIT_ASKPASS="/bin/false", UV_PYTHON_DOWNLOADS="never")
    os.environ.pop("UV_PYTHON", None)
    if action == "github-status":
        print(github_status(repo))
        return
    if action == "lifetime":
        if repo:
            cache_hours(repo)
        else:
            print(cache_hours())
        return
    if action == "session":
        return launch_session(repo, *args)
    if action == "probe":
        print(json.dumps({key: probe(key) for key in repo.split(",")}))
        return
    if action == "installed":
        return installed_tools()
    if action == "github":
        require(len(args) == 2, "Specify method and resource.")
        return github(repo, *args)
    if action == "cache-warm":
        # An empty Git daemon exits quickly. Keep it available during the
        # hidden prompt and both REST probes, even on a slow connection.
        cache_ready()
        run("git", "credential-cache", "--timeout=300", "store",
            data=b"protocol=aiw\nhost=warmup.invalid\nusername=timer\npassword=timer\n\n")
        return
    if action == "cache-serve":
        return serve_cache()
    if action == "cache-ready":
        return cache_ready()
    if action == "logout":
        run("git", "credential-cache", "exit")
        return
    if action == "cache-check":
        token_for(repo)
        print("GitHub credential retrieved in a separate exec for", repo)
        return
    if action in ("tools", "preflight"):
        return tools(repo or "all")
    if action == "public-clone":
        return clone(repo, public=True)
    if action == "projects-json":
        return inventory(with_status=True)
    if action in ("repos", "repos-json"):
        return inventory(as_json=action == "repos-json")
    if action == "network":
        return network(repo or "github")
    if action == "isolation":
        require(check("Host exposure", isolation), "Inspect sandbox mounts and forwarded agents.")
        return
    if action == "denial":
        print("Reject any pending example.com rule. Do not grant access.", flush=True)
        require(check("Negative egress", lambda: http_probe("example.com", negative=True)),
                "Gateway denial not established.")
        return
    location(repo)
    if action in ("auth", "clone", "update", "access", "test-push"):
        return {"auth": authenticate, "clone": clone, "update": update,
                "access": access, "test-push": test_push}[action](repo)
    path = checkout(repo)
    if action == "repo-status":
        print(ascii(git(path, "status", "--short", "--branch")))
        print("Commit", git(path, "rev-parse", "HEAD"))
    elif action == "actions":
        actions(repo)
    elif action == "author":
        configure_identity(repo)
    elif action == "branch":
        print(git(path, "branch", "--show-current") or "detached HEAD")
    elif action == "switch":
        switch(path)
    elif action == "select":
        print(repo)
    else:
        raise ValueError("Unknown development action.")


if __name__ == "__main__":
    try:
        main(*sys.argv[1:])
    except AuthenticationRequired as exc:
        action, repo = sys.argv[1:3]
        if isinstance(exc, RejectedCredential) and action not in ("auth", "public-clone"):
            with contextlib.suppress(OSError, ValueError, sp.SubprocessError):
                location(repo)
                run("/usr/bin/git", "credential-cache", "erase",
                    data=f"url={url(repo)}\nusername=x-access-token\n\n".encode())
        print(str(exc), file=sys.stderr)
        if action in ("clone", "public-clone") and os.path.lexists(location(repo)):
            exc.resumable = False
        sys.exit(77 if exc.resumable else 78)
    except GitHubError as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(1)
    except (KeyError, ValueError, OSError, sp.SubprocessError, EOFError, getpass.GetPassWarning) as exc:
        print("[XX]", str(exc) if type(exc) is ValueError else type(exc).__name__,
              file=sys.stderr)
        sys.exit(1)
