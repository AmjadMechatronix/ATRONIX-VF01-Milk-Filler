"""ATRONIX VF-01 Pro post-update documentation, Git/GitHub & Google Drive sync utility.

Usage examples:
  python tools/atronox_sync.py -m "Improve pour speed curve"
  python tools/atronox_sync.py -m "Release v6.5" --build --tag v6.5 --deploy-wifi 192.168.4.1
"""
import argparse
import datetime
import gzip
import hashlib
import json
import os
import py_compile
import re
import shutil
import subprocess
import sys
import zipfile

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_DRIVE_DIR = r"H:\ملفاتي\ATRONIX VF-01 Pro - مشروع ماكينة تعبئة الألبان\برمجة\atronox"
DRIVE_ZIP_MIRRORS = [
    r"H:\ملفاتي\ATRONIX VF-01 Pro - مشروع ماكينة تعبئة الألبان\برمجة\milk_filler.zip",
    os.path.join(os.path.expanduser("~"), "Desktop", "milk_filler.zip"),
]

SKIP_DIRS = {".git", "__pycache__", "build"}
SKIP_EXTS = (".pyc", ".pyo", ".tmp", ".up", ".bak", ".zip", ".log", ".old")
SKIP_FILES = {".DS_Store", "Thumbs.db", "config.json", "stats.json", "wifi.txt", "upd.txt"}

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fw_layout as L   # noqa: E402  — قائمة الوحدات وأعلام البناء في مكان واحد
import deploy as DEPLOY  # noqa: E402


def read_fw_version(root_dir):
    """Extract FW_VERSION from app_core.py if present."""
    path = os.path.join(root_dir, "firmware", "app_core.py")
    if not os.path.exists(path):
        return "unknown"
    text = open(path, "r", encoding="utf-8", errors="replace").read()
    m = re.search(r'FW_VERSION\s*=\s*"([^"]+)"', text)
    return m.group(1) if m else "unknown"


def run_cmd(cmd, cwd=ROOT_DIR, check=True):
    """Run subprocess command and return (returncode, stdout, stderr)."""
    proc = subprocess.run(cmd, cwd=cwd, text=True, capture_output=True, encoding="utf-8", errors="replace")
    if check and proc.returncode != 0:
        raise RuntimeError("Command failed (%s): %s\n%s" % (" ".join(cmd), proc.stdout, proc.stderr))
    return proc.returncode, proc.stdout.strip(), proc.stderr.strip()


def build_artifacts(root_dir):
    """تبني الوحدات عبر tools/deploy.py (مصدر واحد للأعلام) وتضغط admin.html."""
    built = [m + ".mpy" for m in DEPLOY.build()]
    for mod in L.MODULES:                      # فحص صحة على المضيف قبل mpy-cross
        src = L.module_src(mod)
        if os.path.exists(src):
            py_compile.compile(src, doraise=True)
    main_py = os.path.join(L.FIRMWARE, "main.py")
    if os.path.exists(main_py):
        py_compile.compile(main_py, doraise=True)
    html = os.path.join(L.ASSETS, "admin.html")
    if os.path.exists(html):
        with open(html, "rb") as f_in, open(os.path.join(L.ASSETS, "admin.html.gz"), "wb") as f_out:
            f_out.write(gzip.compress(f_in.read(), compresslevel=9))
        built.append("admin.html.gz")
    print("[BUILD] Compiled %d artifacts." % len(built))
    return built


def iter_project_files(root_dir):
    """Yield sorted relative POSIX paths for tracked clean project files."""
    files = []
    for dirpath, dirnames, filenames in os.walk(root_dir):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        for name in sorted(filenames):
            if name in SKIP_FILES or name.endswith(SKIP_EXTS):
                continue
            full = os.path.join(dirpath, name)
            rel = os.path.relpath(full, root_dir).replace("\\", "/")
            files.append(rel)
    return sorted(files)


def compute_manifest(root_dir, rel_paths):
    """Compute SHA-256 and byte size for every clean project file."""
    manifest = {}
    for rel in rel_paths:
        full = os.path.join(root_dir, rel.replace("/", os.sep))
        h = hashlib.sha256()
        sz = 0
        with open(full, "rb") as f:
            while True:
                chunk = f.read(65536)
                if not chunk:
                    break
                sz += len(chunk)
                h.update(chunk)
        manifest[rel] = {"sha256": h.hexdigest(), "size": sz}
    return manifest


def diff_manifests(prev_manifest, curr_manifest):
    """Return (added, modified, removed) relative paths compared to previous manifest."""
    prev_keys = set(prev_manifest)
    curr_keys = set(curr_manifest)
    added = sorted(curr_keys - prev_keys)
    removed = sorted(prev_keys - curr_keys)
    modified = sorted(
        k for k in (curr_keys & prev_keys)
        if curr_manifest[k]["sha256"] != prev_manifest[k].get("sha256")
    )
    return added, modified, removed


def update_docs(root_dir, message, tag, fw_version, now_iso):
    """Update VERSION_HISTORY.json and CHANGELOG.md before taking snapshots."""
    hist_path = os.path.join(root_dir, "VERSION_HISTORY.json")
    changelog_path = os.path.join(root_dir, "CHANGELOG.md")

    history = []
    if os.path.exists(hist_path):
        try:
            history = json.loads(open(hist_path, "r", encoding="utf-8").read())
        except Exception:
            history = []

    rel_paths = [p for p in iter_project_files(root_dir) if p not in ("VERSION_HISTORY.json", "CHANGELOG.md")]
    curr_manifest = compute_manifest(root_dir, rel_paths)
    prev_manifest = history[0].get("files", {}) if history else {}
    added, modified, removed = diff_manifests(prev_manifest, curr_manifest)

    entry = {
        "timestamp": now_iso,
        "fw_version": fw_version,
        "tag": tag or "",
        "message": message,
        "summary": {
            "total_files": len(curr_manifest),
            "added": added,
            "modified": modified,
            "removed": removed,
        },
        "files": curr_manifest,
    }
    history.insert(0, entry)
    with open(hist_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(history, f, ensure_ascii=False, indent=2)

    lines = [
        "# سجل التحديثات والتوثيق — ATRONIX VF-01 Pro",
        "",
        "يُحدَّث هذا الملف تلقائياً بعد كل تعديل عبر أداة `tools/atronox_sync.py` لتتبع التغييرات والرجوع لأي نسخة سابقة.",
        "",
    ]
    for item in history:
        hdr_tag = (" — `" + item["tag"] + "`") if item.get("tag") else ""
        lines.append("## %s | v%s%s" % (item["timestamp"], item.get("fw_version", "?"), hdr_tag))
        lines.append("- **الوصف:** %s" % item["message"])
        s = item.get("summary", {})
        lines.append("- **إجمالي الملفات:** %d" % s.get("total_files", 0))
        if s.get("added"):
            lines.append("- **ملفات مضافة (%d):** %s" % (len(s["added"]), ", ".join("`" + x + "`" for x in s["added"][:20])))
        if s.get("modified"):
            lines.append("- **ملفات معدّلة (%d):** %s" % (len(s["modified"]), ", ".join("`" + x + "`" for x in s["modified"][:20])))
        if s.get("removed"):
            lines.append("- **ملفات محذوفة (%d):** %s" % (len(s["removed"]), ", ".join("`" + x + "`" for x in s["removed"][:20])))
        lines.append("")

    with open(changelog_path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines))

    print("[DOCS] Updated CHANGELOG.md & VERSION_HISTORY.json (+%d / ~%d / -%d files)" % (
        len(added), len(modified), len(removed)
    ))
    return added, modified, removed


def sync_git(root_dir, message, tag):
    """Ensure Git repo initialized, commit changes, tag if requested, and push if origin exists."""
    git_dir = os.path.join(root_dir, ".git")
    if not os.path.isdir(git_dir):
        run_cmd(["git", "init"], cwd=root_dir)
        run_cmd(["git", "branch", "-M", "main"], cwd=root_dir)
        print("[GIT] Initialized Git repository on branch 'main'.")

    run_cmd(["git", "add", "-A"], cwd=root_dir)
    _, status_out, _ = run_cmd(["git", "status", "--porcelain"], cwd=root_dir)
    committed = False
    if status_out:
        run_cmd(["git", "commit", "-m", message], cwd=root_dir)
        committed = True
        _, sha, _ = run_cmd(["git", "rev-parse", "--short", "HEAD"], cwd=root_dir)
        print("[GIT] Committed snapshot %s: %s" % (sha, message))
    else:
        _, sha, _ = run_cmd(["git", "rev-parse", "--short", "HEAD"], cwd=root_dir, check=False)
        print("[GIT] Working tree clean at %s (no new commit needed)." % (sha or "HEAD"))

    if tag:
        run_cmd(["git", "tag", "-f", "-a", tag, "-m", message], cwd=root_dir)
        print("[GIT] Tagged %s" % tag)

    rc, remote_url, _ = run_cmd(["git", "remote", "get-url", "origin"], cwd=root_dir, check=False)
    pushed = False
    if rc == 0 and remote_url:
        push_cmd = ["git", "push", "-u", "origin", "main"]
        if tag:
            push_cmd.append("--tags")
        p_rc, p_out, p_err = run_cmd(push_cmd, cwd=root_dir, check=False)
        if p_rc == 0:
            pushed = True
            print("[GITHUB] Pushed to %s" % remote_url)
        else:
            print("[GITHUB] Push failed (check 'gh auth login'): %s" % (p_err or p_out))
    else:
        print("[GITHUB] Local Git ready (no 'origin' remote linked yet).")
        print("         To enable auto-push to GitHub, run once:")
        print("           gh auth login")
        print("           gh repo create atronox-vf01-pro --private --source=. --push")
    return committed, pushed


def sync_google_drive(root_dir, drive_dir, stamp_label, write_zip=True):
    """Mirror clean tree into Google Drive 'atronox/latest' + timestamped 'releases/*.zip'."""
    if not os.path.isdir(os.path.splitdrive(drive_dir)[0] + os.sep):
        print("[DRIVE] Drive root %s not mounted; skipping Google Drive sync." % os.path.splitdrive(drive_dir)[0])
        return None

    latest_dir = os.path.join(drive_dir, "latest")
    releases_dir = os.path.join(drive_dir, "releases")
    os.makedirs(latest_dir, exist_ok=True)
    os.makedirs(releases_dir, exist_ok=True)

    rel_paths = iter_project_files(root_dir)
    expected = set(rel_paths)

    # Mirror files cleanly into latest/ and remove stale deleted files
    copied = 0
    for rel in rel_paths:
        src = os.path.join(root_dir, rel.replace("/", os.sep))
        dst = os.path.join(latest_dir, rel.replace("/", os.sep))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst)
        copied += 1

    for dirpath, dirnames, filenames in os.walk(latest_dir, topdown=False):
        for name in filenames:
            full = os.path.join(dirpath, name)
            rel = os.path.relpath(full, latest_dir).replace("\\", "/")
            if rel not in expected:
                os.remove(full)
        if dirpath != latest_dir and not os.listdir(dirpath):
            os.rmdir(dirpath)

    # Surface readable project docs right at atronox/ root
    for doc_name in ("README.md", "BRAND_IDENTITY.md", "CHANGELOG.md", "VERSION_HISTORY.json"):
        src_doc = os.path.join(root_dir, doc_name)
        if os.path.exists(src_doc):
            shutil.copy2(src_doc, os.path.join(drive_dir, doc_name))

    print("[DRIVE] Mirrored %d files to %s" % (copied, latest_dir))

    zip_path = None
    if write_zip:
        zip_name = "ATRONIX_VF01_Pro_%s.zip" % stamp_label
        zip_path = os.path.join(releases_dir, zip_name)
        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for rel in rel_paths:
                src = os.path.join(root_dir, rel.replace("/", os.sep))
                zf.write(src, arcname=os.path.join("atronox", rel.replace("/", os.sep)))
        sz = os.path.getsize(zip_path)
        print("[DRIVE] Saved rollback archive: %s (%d bytes)" % (zip_path, sz))

        for mirror_zip in DRIVE_ZIP_MIRRORS:
            mirror_parent = os.path.dirname(mirror_zip)
            if os.path.isdir(mirror_parent):
                shutil.copy2(zip_path, mirror_zip)
                print("[ZIP] Updated mirror: %s" % mirror_zip)

    return zip_path


def deploy_wifi(root_dir, host, pin, files_to_push):
    """Optionally invoke tools/wifi_deploy.py on changed firmware/web files."""
    if not files_to_push:
        print("[WIFI] No firmware/web artifacts selected for OTA upload.")
        return
    script = os.path.join(root_dir, "tools", "wifi_deploy.py")
    cmd = [sys.executable, script, "--host", host, "--pin", pin] + files_to_push
    print("[WIFI] Deploying %s to %s ..." % (", ".join(files_to_push), host))
    subprocess.run(cmd, cwd=root_dir, check=True)


def main():
    ap = argparse.ArgumentParser(description="ATRONIX VF-01 Pro Documentation, Git/GitHub & Google Drive Sync")
    ap.add_argument("-m", "--message", default="Update ATRONIX VF-01 Pro project", help="Changelog & commit description")
    ap.add_argument("--tag", default="", help="Optional release tag (e.g. v6.4)")
    ap.add_argument("--build", action="store_true", help="Compile firmware .py -> .mpy and gzip admin.html")
    ap.add_argument("--deploy-wifi", default="", help="Optional ESP32 host for Wi-Fi OTA upload before archiving")
    ap.add_argument("--pin", default="4826", help="Engineer PIN for Wi-Fi OTA (default: 4826)")
    ap.add_argument("--drive-dir", default=DEFAULT_DRIVE_DIR, help="Target 'atronox' folder on Google Drive")
    ap.add_argument("--no-zip", action="store_true", help="Skip ZIP snapshot creation")
    args = ap.parse_args()

    now = datetime.datetime.now()
    now_iso = now.strftime("%Y-%m-%d %H:%M:%S")
    fw_version = read_fw_version(ROOT_DIR)
    tag_part = re.sub(r"[^A-Za-z0-9._-]+", "_", args.tag.strip()) if args.tag.strip() else ("v" + fw_version)
    stamp_label = "%s_%s" % (tag_part, now.strftime("%Y%m%d_%H%M%S"))

    if args.build:
        build_artifacts(ROOT_DIR)

    added, modified, removed = update_docs(ROOT_DIR, args.message, args.tag.strip(), fw_version, now_iso)

    if args.deploy_wifi:
        deployable = [
            f for f in sorted(set(added + modified))
            if f.endswith((".mpy", ".bin", ".html.gz")) or f == "main.py"
        ]
        deploy_wifi(ROOT_DIR, args.deploy_wifi, args.pin, deployable)

    sync_git(ROOT_DIR, args.message, args.tag.strip())
    sync_google_drive(ROOT_DIR, args.drive_dir, stamp_label, write_zip=not args.no_zip)
    print("[DONE] ATRONIX VF-01 Pro sync complete.")


if __name__ == "__main__":
    main()
