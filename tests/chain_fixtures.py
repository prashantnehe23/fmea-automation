"""B-079 (c1): three invented repositories with labelled findings and the model's canned tagging answer for each.

Not real code: small files that carry the quotes the tags cite. `planted` names the tag whose evidence does not exist
(a negative control: the edge to it must be rejected). `ci_release` is the positive control modelled on the retagged-action
incident: a mutable action tag runs with the workflow token, the artifact is swapped, then signed and published."""
import json


def fid(n: int) -> str:
    return f"f_{n:016x}"


def node(n, title, s, o, d):
    return {"id": fid(n), "title": title, "summary": title, "severity": s, "occurrence": o, "detectability": d}


def tag(term, file, quote, confidence=0.9):
    return {"term": term, "file": file, "quote": quote, "confidence": confidence}


def answer(per_finding):
    return json.dumps({"findings": [{"id": fid(n), "preconditions": pre, "effects": eff} for n, pre, eff in per_finding]})


CI_FILES = {
    ".github/workflows/release.yml": (
        "name: release\non:\n  push:\n    tags: ['v*']\njobs:\n  build:\n    runs-on: ubuntu-latest\n    steps:\n"
        "      - uses: someorg/setup-tool@v1\n"
        "      - run: ./scripts/build.sh\n"
        "      - run: gh release upload \"$TAG\" dist/* --clobber\n"
        "      - run: ./scripts/sign.sh\n"
        "      - run: gh release edit \"$TAG\" --draft=false\n"),
    "scripts/build.sh": "#!/bin/sh\nmkdir -p dist\ntar czf dist/app.tar.gz src/\n",
    "scripts/sign.sh": "#!/bin/sh\ncosign sign-blob --yes dist/app.tar.gz\n",
}
CI_NODES = [node(1, "Release workflow uses a mutable action tag", 8, 8, 6), node(2, "Release assets are overwritten with the job token", 7, 8, 7),
            node(3, "The signing step signs whatever is in dist/", 9, 7, 5), node(4, "The release is published automatically after signing", 9, 9, 4),
            node(5, "A docs site deploys when a release is published", 3, 5, 5)]
CI_ANSWER = answer([
    (1, [], [tag("code-exec-with-token", ".github/workflows/release.yml", "uses: someorg/setup-tool@v1")]),
    (2, [tag("code-exec-with-token", ".github/workflows/release.yml", 'gh release upload "$TAG" dist/* --clobber')],
        [tag("artifact-swapped", ".github/workflows/release.yml", 'gh release upload "$TAG" dist/* --clobber')]),
    (3, [tag("artifact-swapped", "scripts/sign.sh", "cosign sign-blob --yes dist/app.tar.gz")],
        [tag("proof-signed", "scripts/sign.sh", "cosign sign-blob --yes dist/app.tar.gz")]),
    (4, [tag("proof-signed", ".github/workflows/release.yml", 'gh release edit "$TAG" --draft=false')],
        [tag("release-published", ".github/workflows/release.yml", 'gh release edit "$TAG" --draft=false')]),
    (5, [tag("release-published", ".github/workflows/docs.yml", "on: release published and deploy docs")], []),   # planted: no such file
])

WEB_FILES = {
    "app/admin.py": ("import os\nBASE = '/srv/app'\n\n"
                     "def download(name):\n    return open(os.path.join(BASE, name)).read()\n\n"
                     "def admin_api(request):\n    if request.headers.get('Authorization') == 'Bearer ' + SIGNING_SECRET:\n        return export_rows()\n\n"
                     "def export_rows():\n    return [dict(r) for r in db.execute('SELECT * FROM users')]\n"),
}
WEB_NODES = [node(1, "Download name is not normalised", 8, 6, 5), node(2, "Admin API accepts the signing secret as a bearer token", 9, 5, 6),
             node(3, "Admin export returns password hashes", 6, 7, 4), node(4, "Audit endpoint trusts the admin session", 5, 5, 5)]
WEB_ANSWER = answer([
    (1, [], [tag("secret-disclosed", "app/admin.py", "open(os.path.join(BASE, name)).read()")]),
    (2, [tag("secret-disclosed", "app/admin.py", "Bearer ' + SIGNING_SECRET")], [tag("trust-boundary", "app/admin.py", "return export_rows()")]),
    (3, [tag("trust-boundary", "app/admin.py", "db.execute('SELECT * FROM users')")], [tag("secret-disclosed", "app/admin.py", "db.execute('SELECT * FROM users')")]),
    (4, [tag("trust-boundary", "app/admin.py", "def audit_log(request): require_admin_session()")], []),            # planted: quote not in the file
])

DATA_FILES = {
    "etl/export.py": "import os, logging\n\ndef run():\n    dsn = os.environ['DATABASE_URL']\n    logging.info('connecting with %s', dsn)\n",
    "etl/upload.py": "def push(bucket, key, blob):\n    bucket.put_object(Key=key, Body=blob)  # any key, any prefix\n",
}
DATA_NODES = [node(1, "The connection string is written to the log", 6, 7, 5), node(2, "Uploads accept any key in the bucket", 8, 6, 6),
              node(3, "A cleanup task trusts keys read from the log", 4, 5, 5)]
DATA_ANSWER = answer([
    (1, [], [tag("secret-disclosed", "etl/export.py", "logging.info('connecting with %s', dsn)")]),
    (2, [tag("secret-disclosed", "etl/upload.py", "bucket.put_object(Key=key, Body=blob)")], []),
    (3, [tag("secret-disclosed", "etl/missing.py", "def clean(): trust(log_keys())")], []),                          # planted: file not in the repository
])

FIXTURES = {
    "ci_release": dict(files=CI_FILES, nodes=CI_NODES, answer=CI_ANSWER, chains=[[fid(1), fid(2), fid(3), fid(4)]], rpn={(fid(1), fid(2), fid(3), fid(4)): (9, 7, 7)},
                       considered=20, matched=4, rejected=1, planted=(fid(4), fid(5))),
    "web_admin": dict(files=WEB_FILES, nodes=WEB_NODES, answer=WEB_ANSWER, chains=[[fid(1), fid(2), fid(3)]], rpn={(fid(1), fid(2), fid(3)): (9, 5, 6)},
                      considered=12, matched=4, rejected=2, planted=(fid(2), fid(4))),
    "data_export": dict(files=DATA_FILES, nodes=DATA_NODES, answer=DATA_ANSWER, chains=[[fid(1), fid(2)]], rpn={(fid(1), fid(2)): (8, 6, 6)},
                        considered=6, matched=2, rejected=1, planted=(fid(1), fid(3))),
}
