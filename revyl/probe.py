#!/usr/bin/env python3
"""Revyl native XCTest probe via public API (no CLI install, no spend
beyond free minutes). Runs on an ubuntu GitHub runner with
REVYL_API_KEY from the repo secret; the key is never printed.

Flow: usage-before -> list/create iOS app -> OpenAPI schema discovery
(abort before spending if the remote-build contract does not match) ->
git archive HEAD -> presigned source upload -> POST /api/v1/apps/remote
(clean_build, image ios-macos-26-xcode-27.2, one build step running
revyl/native-probe.sh = CircleCI assembly + ONE targeted XCTest class)
-> poll status/logs -> usage-after + numeric delta.

No Revyl computer (Pro/card), no device session, no fingerprint reuse,
no full suite. --discover-only stops after app + schema checks.
"""
import argparse, json, os, subprocess, sys, time, urllib.request, urllib.error, uuid

BASE = "https://backend.revyl.ai"
IMAGE = "ios-macos-26-xcode-27.2"  # Xcode 27.2: localSize SDK floor
KEY = os.environ.get("REVYL_API_KEY", "")

def scrub(text):
    return text.replace(KEY, "<redacted>") if KEY else text

def call(method, path, body=None, timeout=60):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method, headers={
        "Accept": "application/json", "User-Agent": "muse-revyl-native-probe/1.0",
        "Authorization": "Bearer " + KEY,
        **({"Content-Type": "application/json"} if data else {})})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read()
            return r.status, json.loads(raw or b"{}")
    except urllib.error.HTTPError as e:
        raw = e.read()[:2000].decode("utf-8", "replace")
        raise SystemExit(f"{method} {path} HTTP {e.code}: {scrub(raw)}")

def numbers(obj, prefix=""):
    out = {}
    if isinstance(obj, dict):
        for k, v in obj.items():
            out.update(numbers(v, prefix + k + "."))
    elif isinstance(obj, (int, float)) and not isinstance(obj, bool):
        out[prefix[:-1]] = obj
    return out

def usage(label):
    _, body = call("GET", "/api/v1/execution/billing/usage/current-period")
    nums = numbers(body)
    for k in sorted(nums):
        print(f"usage[{label}] {k} = {nums[k]}")
    return nums

def find_apps(body):
    if isinstance(body, list):
        return body
    if isinstance(body, dict):
        for v in body.values():
            if isinstance(v, list) and v and isinstance(v[0], dict):
                return v
    return []

def app_id_of(app):
    for k in ("id", "app_id", "uuid"):
        if app.get(k):
            return str(app[k])
    return ""

def ensure_app():
    _, body = call("GET", "/api/v1/apps/")
    apps = find_apps(body)
    print("apps_listed:", len(apps))
    for a in apps:
        print(" app:", a.get("name"), a.get("platform"), app_id_of(a))
        if str(a.get("platform", "")).lower() == "ios" and \
           str(a.get("name", "")).lower() == "primuse" and app_id_of(a):
            print("reusing existing iOS app_id:", app_id_of(a))
            return app_id_of(a)
    _, created = call("POST", "/api/v1/apps/", {"name": "Primuse", "platform": "iOS"})
    aid = app_id_of(created) or app_id_of(created.get("app", {})) if isinstance(created, dict) else ""
    if not aid:
        raise SystemExit(f"create app: no id in response keys {sorted(created) if isinstance(created, dict) else type(created)}")
    print("created iOS app_id:", aid)
    return aid

def discover_schemas():
    """Fetch the published OpenAPI contract; return {schema: {prop: spec}}.
    Empty dict if unreachable (caller then uses documented snake_case)."""
    for path in ("/openapi.json", "/api/v1/openapi.json", "/docs/openapi.json"):
        try:
            req = urllib.request.Request(BASE + path, headers={
                "Accept": "application/json", "User-Agent": "muse-revyl-native-probe/1.0",
                "Authorization": "Bearer " + KEY})
            with urllib.request.urlopen(req, timeout=30) as r:
                spec = json.loads(r.read() or b"{}")
            schemas = spec.get("components", {}).get("schemas", {})
            if schemas:
                print(f"openapi: {path} schemas={len(schemas)}")
                wanted = {}
                for name in ("RemoteBuildRequest", "BuildRecipe", "RecipeStep",
                             "BuildArtifact", "RemoteBuildArchiveSource",
                             "RemoteBuildSourceUploadRequest",
                             "RemoteBuildSourceUploadResponse",
                             "RemoteBuildTriggerResponse", "RemoteBuildStatusResponse"):
                    if name in schemas:
                        props = schemas[name].get("properties", {})
                        wanted[name] = props
                        print(f" schema {name}: {sorted(props)}")
                return wanted
        except Exception as e:  # discovery is best-effort, never fatal here
            print(f"openapi: {path} unavailable ({type(e).__name__})")
    return {}

def field(props, target):
    """Actual property name matching target ignoring case/underscores."""
    if not props:
        return target
    norm = lambda s: s.lower().replace("_", "")
    for p in props:
        if norm(p) == norm(target):
            return p
    return None

def build_payload(schemas, app_id, source_key, commit_sha):
    def req(schema, pairs):
        props = schemas.get(schema, {})
        out = {}
        for target, value in pairs:
            name = field(props, target)
            if name is None:
                if value is not None:
                    print(f"warn: {schema} has no field like {target}; omitting")
                continue
            if value is not None:
                out[name] = value
        return out
    # Discriminator is REQUIRED, not schema-discovery-dependent:
    # RemoteBuildRequest.source is a oneOf union discriminated on "type"
    # (mapping archive->RemoteBuildArchiveSource, git->RemoteBuildGitSource)
    # and RemoteBuildArchiveSource requires ["type", "key"] with
    # type const "archive" (RevylAI/revyl-cli openapi.json). Omitting it
    # when OpenAPI discovery is unavailable returns HTTP 422.
    source = req("RemoteBuildArchiveSource",
                 [("type", "archive"), ("key", source_key),
                  ("commit_sha", commit_sha)])
    if source.get("type") != "archive" or not source.get("key"):
        raise SystemExit("source discriminator/key missing; aborting pre-spend")
    step = req("RecipeStep", [("type", "run"),
                              ("name", "Native XCTest probe (one class)"),
                              ("command", "bash revyl/native-probe.sh")])
    artifact = req("BuildArtifact", [("name", "app"),
                                     ("path", "build/Primuse.app"),
                                     ("type", "app")])
    recipe = req("BuildRecipe", [
        ("app_id", app_id), ("platform", "ios"), ("profile", "native-test"),
        ("framework", "ios"), ("image", IMAGE),
        ("build_steps", [step]), ("artifacts", [artifact]),
        ("env", {"PYTHONUTF8": "1", "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8"})])
    payload = req("RemoteBuildRequest", [
        ("source", source), ("recipe", recipe), ("clean_build", True),
        ("image", IMAGE), ("git_branch_name", "primuse-p17-repair"),
        ("version", "native-probe-" + commit_sha[:12]),
        ("timeout_seconds", 3600)])
    # Hard gates before spending any minutes.
    if schemas:
        for schema, must in (("RemoteBuildRequest", ("source", "recipe")),
                             ("BuildRecipe", ("app_id", "build_steps"))):
            props = schemas.get(schema, {})
            if props and any(field(props, m) is None for m in must):
                raise SystemExit(f"schema {schema} missing {must}; aborting pre-spend")
    if not source or not recipe:
        raise SystemExit("empty source/recipe payload; aborting pre-spend")
    print("trigger payload keys:", sorted(payload), "recipe keys:", sorted(recipe),
          "source:", {k: source[k] for k in sorted(source) if k != "key"})
    return payload

def upload_source(app_id, schemas):
    sha = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    archive = "/tmp/revyl-source.tar.gz"
    subprocess.run(["git", "archive", "--format=tar.gz", "-o", archive, "HEAD"],
                   check=True)
    size = os.path.getsize(archive)
    print(f"source archive: {size/1e6:.1f} MB commit={sha}")
    if size > 1024 * 1024 * 1024:
        raise SystemExit("source archive > 1 GiB Revyl limit")
    props = schemas.get("RemoteBuildSourceUploadRequest", {})
    body = {}
    for target, value in (("app_id", app_id), ("filename", "source.tar.gz"),
                          ("file_size", size)):
        name = field(props, target) or target
        body[name] = value
    _, resp = call("POST", "/api/v1/apps/remote/upload-url", body)
    def pick(*names):
        for n in names:
            for k, v in resp.items():
                if k.lower().replace("_", "") == n.lower().replace("_", "") and v:
                    return v
        return None
    upload_url, source_key = pick("upload_url"), pick("source_key", "key")
    fields = pick("upload_fields", "fields") or {}
    if not upload_url or not source_key:
        raise SystemExit(f"upload-url response missing url/key; keys={sorted(resp)}")
    # Presigned S3 POST: form fields first, file last. Never print the URL.
    boundary = "----revyl" + uuid.uuid4().hex
    parts = []
    for k, v in fields.items():
        parts.append(f"--{boundary}\r\nContent-Disposition: form-data; "
                     f'name="{k}"\r\n\r\n{v}\r\n'.encode())
    parts.append(f"--{boundary}\r\nContent-Disposition: form-data; "
                 f'name="file"; filename="source.tar.gz"\r\n'
                 f"Content-Type: application/gzip\r\n\r\n".encode())
    payload = b"".join(parts) + open(archive, "rb").read() + \
        f"\r\n--{boundary}--\r\n".encode()
    req = urllib.request.Request(upload_url, data=payload, method="POST", headers={
        "Content-Type": f"multipart/form-data; boundary={boundary}",
        "User-Agent": "muse-revyl-native-probe/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=600) as r:
            print("source upload HTTP", r.status)
    except urllib.error.HTTPError as e:
        raise SystemExit(f"source upload HTTP {e.code}: "
                         f"{e.read()[:1000].decode('utf-8', 'replace')}")
    return source_key, sha

def poll(job_id, deadline_s=3300):
    start, cursor, seen = time.time(), "", 0
    while time.time() - start < deadline_s:
        _, status = call("GET", f"/api/v1/apps/remote/{job_id}/status")
        state = str(status.get("status", "")).lower()
        print(f"[{int(time.time()-start)}s] status={state} "
              f"phase={status.get('phase')} version_id={status.get('version_id')}")
        try:
            q = f"?after={cursor}" if cursor else ""
            _, logs = call("GET", f"/api/v1/apps/remote/{job_id}/logs{q}")
            events = logs.get("events") or logs.get("logs") or []
            if isinstance(events, list):
                for ev in events:
                    msg = ev.get("message") or ev.get("text") or str(ev) \
                        if isinstance(ev, dict) else str(ev)
                    print(" log:", scrub(str(msg))[:500])
                    seen += 1
                    if isinstance(ev, dict) and ev.get("id"):
                        cursor = str(ev["id"])
            if logs.get("next_cursor"):
                cursor = str(logs["next_cursor"])
        except SystemExit as e:
            print("logs unavailable:", e)
        if state in ("success", "succeeded", "completed", "complete"):
            print("remote build SUCCESS", json.dumps(
                {k: status.get(k) for k in
                 ("status", "version_id", "version", "duration_ms", "artifact_type")}))
            return True
        if state in ("failed", "failure", "error", "cancelled", "canceled", "timeout"):
            print("remote build FAILED", scrub(json.dumps(status)[:2000]))
            return False
        time.sleep(30)
    print("poll deadline reached; cancelling job to stop minute burn")
    try:
        call("DELETE", f"/api/v1/apps/remote/{job_id}")
    except SystemExit as e:
        print("cancel failed:", e)
    return False

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--discover-only", action="store_true")
    args = ap.parse_args()
    if not KEY:
        sys.exit("REVYL_API_KEY secret is empty/missing")
    print("secret_present: True secret_length:", len(KEY))
    _, me = call("GET", "/api/v1/me")
    print("me_top_level_keys:", sorted(me) if isinstance(me, dict) else type(me).__name__)
    before = usage("before")
    app_id = ensure_app()
    schemas = discover_schemas()
    if args.discover_only:
        print("DISCOVER_ONLY_OK app_id:", app_id, "image:", IMAGE)
        return
    source_key, sha = upload_source(app_id, schemas)
    payload = build_payload(schemas, app_id, source_key, sha)
    t0 = time.time()
    _, resp = call("POST", "/api/v1/apps/remote", payload)
    job_id = None
    for k, v in resp.items():
        if k.lower().replace("_", "") in ("buildjobid", "jobid", "id") and v:
            job_id = str(v); break
    if not job_id:
        raise SystemExit(f"trigger response has no job id; keys={sorted(resp)}")
    print("build_job_id:", job_id)
    ok = poll(job_id)
    print(f"remote_build_wall_seconds: {int(time.time()-t0)}")
    after = usage("after")
    for k in sorted(set(before) | set(after)):
        if k in before and k in after and before[k] != after[k]:
            print(f"usage_delta {k}: {before[k]} -> {after[k]} "
                  f"(delta {after[k]-before[k]})")
    sys.exit(0 if ok else 1)

if __name__ == "__main__":
    main()
