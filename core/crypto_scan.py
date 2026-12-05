"""core/crypto_scan.py — B-080 phase 1 (ADR-038, ADR-040): the deterministic crypto inventory.

No model calls and no network. Rules read lines the code index (ADR-025) reports as calls; dependency manifests are
parsed with the standard library. The result is plain JSON: `assets` (the inventory), `findings`, `drift`. The standards
and library tables are ontology TBox data (docs/ontology/fmea.vocab.json), never prompt text. Key bytes are never read
into a result: a hardcoded-key finding names a place only (ADR-021).
"""
from __future__ import annotations

import hashlib
import json
import logging
import re
import tomllib
import xml.etree.ElementTree as ET
from pathlib import PurePosixPath

from core import ontology
from core.code_index import _EXT, build_index

_log = logging.getLogger(__name__)

PBKDF2_MIN_ITERATIONS = 600_000          # OWASP guidance for PBKDF2-HMAC-SHA256
_COMMENT = re.compile(r"^\s*(#|//|\*|/\*)")


def _alg(pattern: str) -> re.Pattern:
    return re.compile(pattern, re.IGNORECASE)


_B = r"(?<![a-z0-9_])"      # a word start that also rejects names such as WithSHA1 or sha_md5
# (algorithm, pattern, purpose); purposes for rsa and the cipher modes are refined by _refine
_ALGORITHMS = [
    ("md5", _alg(_B + r"md5(?![0-9])"), "hash"),
    ("sha_1", _alg(_B + r"sha[-_]?1(?![0-9])"), "hash"),
    ("sha_2", _alg(_B + r"sha[-_]?(?:224|256|384|512)(?![0-9])"), "hash"),
    ("sha_3", _alg(_B + r"sha[-_]?3"), "hash"),
    ("3des", _alg(_B + r"(?:3des|tripledes|desede|des3)"), "encryption"),
    ("des", _alg(_B + r"des(?:cryptoserviceprovider)?(?![a-z0-9_])"), "encryption"),
    ("rc4", _alg(_B + r"(?:rc4|arc4|arcfour)(?![a-z0-9_])"), "encryption"),
    ("aes", _alg(_B + r"aes(?:gcm|ccm|managed|cryptoserviceprovider)?(?![a-z])"), "encryption"),
    ("chacha20_poly1305", _alg(r"chacha20"), "encryption"),
    ("rsa", _alg(_B + r"rsa(?:cryptoserviceprovider|cng)?(?![a-z0-9])"), "key-material"),
    ("ecdsa", _alg(_B + r"ecdsa"), "signature"),
    ("ecdh", _alg(_B + r"ecdh"), "key-exchange"),
    ("ed25519", _alg(_B + r"ed25519"), "signature"),
    ("x25519", _alg(_B + r"x25519"), "key-exchange"),
    ("dh", _alg(_B + r"(?:diffie[-_]?hellman|dhparameter)"), "key-exchange"),
    ("ml_kem", _alg(_B + r"(?:ml[-_]?kem|kyber)"), "key-exchange"),
    ("ml_dsa", _alg(_B + r"(?:ml[-_]?dsa|dilithium)"), "signature"),
    ("slh_dsa", _alg(_B + r"(?:slh[-_]?dsa|sphincs)"), "signature"),
    ("hpke", _alg(_B + r"hpke"), "key-exchange"),
    ("pbkdf2", _alg(r"pbkdf2|rfc2898derivebytes"), "kdf"),
    ("bcrypt", _alg(_B + r"bcrypt(?![a-z0-9])"), "kdf"),
    ("scrypt", _alg(_B + r"scrypt(?![a-z0-9])"), "kdf"),
    ("argon2", _alg(_B + r"argon2"), "kdf"),
]
_MODE = [("aes_ecb", _alg(r"(?<![a-z0-9])ecb(?![a-z0-9])")), ("aes_gcm", _alg(r"gcm")), ("aes_cbc", _alg(r"cbc"))]
_RSA_ENCRYPT = _alg(r"encrypt|decrypt|oaep|cipher")
_RSA_SIGN = _alg(r"sign|verify|pss")
_HASHES = {"md5", "sha_1", "sha_2", "sha_3"}

_RNG = re.compile(r"(?<![A-Za-z0-9_.])random\.(?:random|randint|randrange|choice|choices|getrandbits|sample)\s*\("
                  r"|\bMath\.random\s*\(|\bnew\s+(?:java\.util\.)?Random\s*\(")
_SECURITY_WORDS = {"token", "key", "nonce", "salt", "iv", "secret", "password", "session", "otp", "csrf", "auth", "pin"}
_PASSWORD_WORDS = {"password", "passwd", "pwd", "pass"}
_TLS = [
    (re.compile(r"\bverify\s*=\s*False\b|_create_unverified_context|\bCERT_NONE\b"), "certificate verification is switched off"),
    (re.compile(r"rejectUnauthorized\s*:\s*false"), "certificate verification is switched off"),
    (re.compile(r"ServerCertificateValidationCallback\s*=[^;]*\btrue\b|DangerousAcceptAnyServerCertificateValidator"
                r"|ALLOW_ALL_HOSTNAME_VERIFIER|NoopHostnameVerifier|TrustAllCerts"), "certificate verification is switched off"),
    (re.compile(r"\bSSLv[23]\b|\bPROTOCOL_(?:SSLv2|SSLv3|TLSv1|TLSv1_1)\b|\bTLSv1(?:\.[01])?\b(?!\.[23])"), "a TLS version below 1.2 is allowed"),
]
# constructors whose key (or IV) argument must not be a literal: name -> index of that argument
_KEY_ARGS = {"SecretKeySpec": 0, "IvParameterSpec": 0, "AES.new": 0, "DES.new": 0, "DES3.new": 0, "Fernet": 0,
             "hmac.new": 0, "createCipheriv": 1, "createDecipheriv": 1, "createHmac": 1}
_KEY_CALL = re.compile(r"(?<![A-Za-z0-9_])(" + "|".join(re.escape(k) for k in _KEY_ARGS) + r")\s*\(")
_LITERAL_ARG = re.compile(r"""^(?:[bu]|Buffer\.from\(\s*)?["']|^new\s+byte\s*\[\s*\]\s*\{""")
_PRIVATE_NAME = re.compile(r"(?i)(private|signing|encryption|encrypt|secret|master|aes|hmac|jwt|cipher|crypto)[_.-]?key")
_MIGRATION = {
    "deprecated": "Replace with an approved algorithm (for example SHA-256 or SHA-3 for hashing, AES-GCM for encryption) "
                  "and re-protect data produced with the old one.",
    "legacy-classical": "Quantum-vulnerable public-key algorithm: plan a hybrid construction (RFC 9180 HPKE, ML-KEM with a classical "
                        "KEM) during the transition, and PQC signatures (ML-DSA, SLH-DSA) for long-lived artifacts.",
}


# ── tables (ontology TBox data) ────────────────────────────────────────────────

def _table(vocab: dict | None) -> dict:
    return (vocab or ontology.load_vocab())["crypto_standards"]


def _status(table: dict, algorithm: str, purpose: str | None) -> str:
    spec = table["algorithms"][algorithm]
    return spec.get("purpose_status", {}).get(purpose, spec["status"])


def _words(text: str) -> set[str]:
    return {w.lower() for w in re.findall(r"[A-Z]?[a-z]+|[A-Z]+(?![a-z])|\d+", text)}


def _short(*parts: str) -> str:
    return hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()[:16]


# ── code rules ─────────────────────────────────────────────────────────────────

def _line_algorithms(line: str) -> list[tuple[str, str]]:
    """(algorithm, purpose) pairs a source line names."""
    found = []
    for algorithm, pattern, purpose in _ALGORITHMS:
        if not pattern.search(line):
            continue
        if algorithm == "aes":
            algorithm = next((name for name, p in _MODE if p.search(line)), "aes")
        elif algorithm == "rsa":
            purpose = "encryption" if _RSA_ENCRYPT.search(line) else "signature" if _RSA_SIGN.search(line) else "key-material"
        found.append((algorithm, purpose))
    return found


def _arg_is_literal(line: str, call: re.Match) -> bool:
    args, depth, quote, current = [], 0, "", ""
    for ch in line[call.end():]:
        if quote:
            current += ch
            quote = "" if ch == quote else quote
        elif ch in "\"'":
            quote, current = ch, current + ch
        elif ch in "([{":
            depth, current = depth + 1, current + ch
        elif ch in ")]}" and depth == 0:
            break
        elif ch in ")]}":
            depth, current = depth - 1, current + ch
        elif ch == "," and depth == 0:
            args.append(current)
            current = ""
        else:
            current += ch
    args.append(current)
    index = _KEY_ARGS[call.group(1)]
    return index < len(args) and bool(_LITERAL_ARG.match(args[index].strip()))


def _pbkdf2_iterations(line: str) -> int | None:
    """The largest integer literal after the call name: the iteration count (key lengths are small)."""
    numbers = [int(n) for n in re.findall(r"(?<![\w.])\d{2,9}(?![\w.])", re.split(r"(?i)pbkdf2|rfc2898derivebytes", line, maxsplit=1)[-1])]
    return max(numbers) if numbers else None


def _scan_code(files: dict[str, str], table: dict, assets: dict, findings: list) -> None:
    code = {p: t for p, t in files.items() if PurePosixPath(p).suffix.lower() in _EXT}
    index = build_index(code)
    caller_at = {}
    for call in index.calls:
        caller_at.setdefault((call.caller_file, call.line), call.caller)
    for path in sorted(code):
        for number, line in enumerate(code[path].splitlines(), 1):
            if _COMMENT.match(line):
                continue
            symbol = caller_at.get((path, number))
            where = {"file": path, "line": number, "symbol": symbol or ""}
            for pattern, why in _TLS:
                if pattern.search(line):
                    findings.append({**where, "kind": "tls-misconfig", "title": f"TLS configuration: {why}",
                                     "algorithm": None, "status": None, "cites": []})
            if symbol is None:                       # the rest apply to lines that call something
                continue
            for algorithm, purpose in _line_algorithms(line):
                _add_asset(assets, table, path, number, symbol, algorithm, purpose)
                status = _status(table, algorithm, purpose)
                spec = table["algorithms"][algorithm]
                if status == "deprecated":
                    findings.append({**where, "kind": "deprecated-primitive", "algorithm": algorithm, "purpose": purpose,
                                     "status": status, "cites": spec["cites"],
                                     "title": f"Deprecated primitive: {spec['label']} used for {purpose}",
                                     "migration": _MIGRATION["deprecated"]})
                if algorithm in _HASHES and _words(symbol) & _PASSWORD_WORDS:
                    findings.append({**where, "kind": "weak-kdf", "algorithm": algorithm, "status": status, "cites": [],
                                     "title": f"A bare {spec['label']} hash is used to protect a password: use a password KDF (Argon2, scrypt, bcrypt, PBKDF2)"})
                if algorithm == "pbkdf2":
                    iterations = _pbkdf2_iterations(line)
                    if iterations is not None and iterations < PBKDF2_MIN_ITERATIONS:
                        findings.append({**where, "kind": "weak-kdf", "algorithm": algorithm, "status": status, "cites": [],
                                         "title": f"PBKDF2 with {iterations} iterations (at least {PBKDF2_MIN_ITERATIONS} expected)"})
            if _RNG.search(line) and (_words(symbol) | _words(line.split("=")[0])) & _SECURITY_WORDS:
                findings.append({**where, "kind": "rng-misuse", "algorithm": None, "status": None, "cites": [],
                                 "title": "A non-cryptographic random generator is used for a security value: use a CSPRNG (secrets, SecureRandom, crypto.randomBytes)"})
            key_call = _KEY_CALL.search(line)
            if key_call and _arg_is_literal(line, key_call):
                findings.append({**where, "kind": "hardcoded-key", "algorithm": None, "status": None, "cites": [],
                                 "title": f"A literal is passed as the key or IV to {key_call.group(1)}"})


def _add_asset(assets: dict, table: dict, path: str, line: int, symbol: str, algorithm: str, purpose: str) -> None:
    asset_id = _short(path, algorithm, purpose, symbol)
    asset = assets.setdefault(asset_id, {
        "id": asset_id, "file": path, "symbol": symbol, "algorithm": algorithm, "purpose": purpose, "source": "code",
        "library": None, "status": _status(table, algorithm, purpose), "cites": table["algorithms"][algorithm]["cites"], "lines": []})
    if line not in asset["lines"]:
        asset["lines"] = sorted(asset["lines"] + [line])
    asset["line"] = asset["lines"][0]


# ── dependency manifests ───────────────────────────────────────────────────────

def _line_of(text: str, needle: str) -> int:
    return next((n for n, line in enumerate(text.splitlines(), 1) if needle.lower() in line.lower()), 1)


def _xml(text: str):
    if "<!DOCTYPE" in text.upper() or "<!ENTITY" in text.upper():
        return None                                        # no external entities, no entity expansion
    try:
        return ET.fromstring(text)
    except ET.ParseError:
        return None


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


_EXACT = re.compile(r"v?\d+(?:\.\d+){0,3}(?:[-+.\w]*)?")


def _exact(version) -> str | None:
    """A version that names one release (no range, wildcard or variable), without a leading v; else None."""
    text = str(version or "").strip()
    return text.lstrip("v") if text and _EXACT.fullmatch(text) and not re.search(r"[\^~<>*|,\[\]$]", text) else None


def _manifest_deps(path: str, text: str) -> tuple[str, list[tuple[str, int, str | None]]] | None:
    """(ecosystem, [(dependency name, line, exact version or None)]) of a manifest, or None when the file is not a
    manifest or cannot be read. A range is not a version: it is None, and the dependency is listed as unpinned."""
    name = PurePosixPath(path).name.lower()
    lines = text.splitlines()
    if re.fullmatch(r"requirements.*\.txt", name):
        return "pypi", [(m.group(1).lower().replace("_", "-"), n, _exact(v.group(1)) if (v := re.search(r"===?\s*([^\s;,#]+)", l)) else None)
                        for n, l in enumerate(lines, 1)
                        if (m := re.match(r"\s*([A-Za-z0-9][A-Za-z0-9._-]*)", l)) and not l.lstrip().startswith("-")]
    if name == "pyproject.toml":
        data = tomllib.loads(text)
        specs = list(data.get("project", {}).get("dependencies", []))
        for group in data.get("project", {}).get("optional-dependencies", {}).values():
            specs += list(group)
        out = [(re.match(r"[A-Za-z0-9._-]+", d).group(0), _exact(v.group(1)) if (v := re.search(r"===?\s*([^\s;,]+)", d)) else None) for d in specs]
        out += [(k, _exact(v) if isinstance(v, str) else None) for k, v in data.get("tool", {}).get("poetry", {}).get("dependencies", {}).items() if k != "python"]
        return "pypi", [(n.lower().replace("_", "-"), _line_of(text, n), v) for n, v in out]
    if name == "package.json":
        data = json.loads(text)
        return "npm", [(n.lower(), _line_of(text, f'"{n}"'), _exact(v) if isinstance(v, str) else None)
                       for section in ("dependencies", "devDependencies", "peerDependencies") for n, v in data.get(section, {}).items()]
    if name == "pom.xml":
        root = _xml(text)
        if root is None:
            return None
        deps = []
        for dep in root.iter():
            if _local(dep.tag) == "dependency":
                parts = {_local(c.tag): (c.text or "").strip() for c in dep}
                if parts.get("groupId") and parts.get("artifactId"):
                    deps.append((f"{parts['groupId']}:{parts['artifactId']}".lower(), _line_of(text, parts["artifactId"]), _exact(parts.get("version"))))
        return "maven", deps
    if name.startswith("build.gradle"):
        return "maven", [(f"{m.group(1)}:{m.group(2)}".lower(), n, _exact(m.group(3)))
                         for n, l in enumerate(lines, 1)
                         for m in re.finditer(r"""['"]([\w.-]+):([\w.-]+)(?::([^'"]*))?['"]""", l)]
    if name.endswith(".csproj"):
        root = _xml(text)
        if root is None:
            return None
        return "nuget", [(e.get("Include", "").lower(), _line_of(text, e.get("Include", "")), _exact(e.get("Version"))) for e in root.iter()
                         if _local(e.tag) == "PackageReference" and e.get("Include")]
    if name == "go.mod":
        return "go", [(m.group(1).lower(), n, _exact(m.group(2))) for n, l in enumerate(lines, 1)
                      if (m := re.match(r"\s*(?:require\s+)?([A-Za-z0-9][\w./~-]*\.[\w./~-]+)\s+(v\d\S*)", l))]
    return None


_MANIFEST_NAME = re.compile(r"(?i)^(requirements.*\.txt|pyproject\.toml|package\.json|pom\.xml|build\.gradle(\.kts)?|.*\.csproj|go\.mod)$")


def _scan_manifests(files: dict[str, str], table: dict, assets: dict) -> list[str]:
    known = {(lib["ecosystem"], lib["name"]) for lib in table["libraries"]}
    unreadable = []
    for path in sorted(files):
        if not _MANIFEST_NAME.match(PurePosixPath(path).name):
            continue
        try:
            parsed = _manifest_deps(path, files[path])
        except (ValueError, AttributeError, tomllib.TOMLDecodeError):
            parsed = None
        if parsed is None:
            unreadable.append(path)
            continue
        ecosystem, deps = parsed
        for dep, line, version in deps:
            if (ecosystem, dep) in known:
                asset_id = _short(path, dep, "dependency")
                assets.setdefault(asset_id, {"id": asset_id, "file": path, "line": line, "lines": [line], "symbol": "", "algorithm": None,
                                             "purpose": None, "source": "dependency", "library": dep, "ecosystem": ecosystem, "version": version,
                                             "status": None, "cites": []})
    return unreadable


# ── hardcoded keys found by the secret scanner ─────────────────────────────────

def _secret_findings(secrets: list[dict] | None) -> list[dict]:
    return [{"kind": "hardcoded-key", "file": s["path"], "line": s["line"], "symbol": "", "algorithm": None, "status": None,
             "cites": [], "title": "A cryptographic key is stored in the source"}
            for s in secrets or []
            if s.get("kind") == "private-key" or (s.get("kind") in ("hardcoded-secret", "env-value") and _PRIVATE_NAME.search(s.get("name", "")))]


# ── public API ─────────────────────────────────────────────────────────────────

def scan(files: dict[str, str], secrets: list[dict] | None = None, previous: dict | None = None, vocab: dict | None = None,
         policy: dict | None = None) -> dict:
    """Inventory of `files` ({path: text}). `previous` is the project's last inventory, for drift; `policy` the project's
    agility policy (B-080 phase 2b), whose violations are added to the findings."""
    vocab = vocab or ontology.load_vocab()
    table = vocab["crypto_standards"]
    assets: dict[str, dict] = {}
    findings: list[dict] = []
    _scan_code(files, table, assets, findings)
    unreadable = _scan_manifests(files, table, assets)
    findings += _secret_findings(secrets)
    seen, unique = set(), []
    for f in sorted(findings, key=lambda f: (f["file"], f["line"], f["kind"], f.get("algorithm") or "", f["title"])):
        key = (f["kind"], f["file"], f["line"], f.get("algorithm"), f["title"])
        if key not in seen:
            seen.add(key)
            unique.append(f)
    current = {"vocab_version": vocab["version"], "assets": sorted(assets.values(), key=lambda a: a["id"]),
               "findings": unique, "unreadable_manifests": unreadable}
    current["drift"] = drift(previous, current)
    if policy:
        from core import crypto_policy
        current["policy"] = policy
        current["findings"] = sorted(unique + crypto_policy.findings(current, policy, vocab), key=lambda f: (f["file"], f["line"], f["kind"], f["title"]))
    return current


def drift(previous: dict | None, current: dict) -> list[dict]:
    """What changed since the last scan. No earlier inventory means no baseline, so no drift."""
    if not previous or "assets" not in previous:
        return []
    before = {a["id"]: a for a in previous["assets"]}
    after = {a["id"]: a for a in current["assets"]}
    added = [after[i] for i in sorted(after.keys() - before.keys())]
    removed = [before[i] for i in sorted(before.keys() - after.keys())]
    out = []
    for new in list(added):
        old = next((r for r in removed if (r["file"], r["symbol"], r["purpose"], r["source"]) == (new["file"], new["symbol"], new["purpose"], new["source"])
                    and r["source"] == "code"), None)
        if old:
            added.remove(new)
            removed.remove(old)
            out.append(_drift("algorithm_changed", new, previous_algorithm=old["algorithm"]))
    out += [_drift("deprecated_appeared" if a["status"] == "deprecated" else "added", a) for a in added]
    out += [_drift("removed", a) for a in removed]
    return sorted(out, key=lambda d: (d["file"], d["line"], d["change"]))


def _drift(change: str, asset: dict, previous_algorithm: str | None = None) -> dict:
    what = asset["algorithm"] or asset["library"]
    title = {"added": f"New cryptographic use: {what}", "removed": f"Cryptographic use no longer present: {what}",
             "deprecated_appeared": f"A deprecated primitive appeared: {what}",
             "algorithm_changed": f"Algorithm changed from {previous_algorithm} to {what}"}[change]
    return {"kind": "drift", "change": change, "file": asset["file"], "line": asset["line"], "asset": asset["id"],
            "algorithm": asset["algorithm"], "previous_algorithm": previous_algorithm, "status": asset["status"],
            "cites": asset["cites"], "title": title}


def files_from_code(code: str, scope: dict | None) -> dict[str, str]:
    """The scanned code split back into {path: text}, using the scope's examined paths."""
    from core.chat import split_code_blob
    known = [m["path"] for m in (scope or {}).get("manifest", []) if m.get("status") == "examined"] or None
    return split_code_blob(code, known)


def scan_for_pipeline(code: str, scope: dict | None, workspace_id: int | None, persist: bool, extra: dict | None = None) -> dict:
    """The deterministic inventory for `run_fmea`'s result: split the scanned code, compare with the project's last stored
    inventory. `extra` carries what the model-assisted `crypto` stage added (only its `context` and `enrichment` are taken;
    they never change the assets). Never raises: a failure here must not break the scan."""
    try:
        previous, policy = None, None
        if workspace_id:
            import memory.db as db
            policy = db.crypto_policy_for_workspace(workspace_id)
        if persist and workspace_id:
            import memory.db as db
            snapshot = db.get_latest_snapshot(workspace_id)
            previous = ((snapshot or {}).get("findings") or {}).get("crypto_inventory")
        inventory = scan(files_from_code(code, scope), (scope or {}).get("secrets"), previous, policy=policy)
        from core import crypto_stubs
        inventory["stubs"] = crypto_stubs.stubs_for(inventory)
        merged = {**inventory, **{k: v for k, v in (extra or {}).items() if k in ("context", "enrichment")}}
        from core import crypto_exposure
        merged["quantum_exposure"] = crypto_exposure.rate(merged)       # a separate rating; the register is untouched (B-080 2c)
        return merged
    except Exception:
        _log.warning("crypto scan failed", exc_info=True)
        return {"error": "The crypto inventory could not be built for this scan."}


# ── ontology instances ─────────────────────────────────────────────────────────

def to_triples(inventory: dict, vocab: dict | None = None) -> list:
    """The inventory as `fmea:` triples (Algorithm, CryptoAsset and CodeLocation instances)."""
    vocab = vocab or ontology.load_vocab()
    table = vocab["crypto_standards"]["algorithms"]
    out = []
    rated = {r["asset"]: r["rating"] for r in inventory.get("quantum_exposure", [])}
    for asset in inventory["assets"]:
        uri = ontology.entity_uri("CryptoAsset", asset["id"], vocab)
        if asset["id"] in rated:
            out.append((uri, "quantumExposure", rated[asset["id"]]))
        name = asset["algorithm"] or asset["library"]
        out += [(uri, "label", f"{name} in {asset['symbol'] or asset['file']}"), (uri, "source", asset["source"])]
        if asset["purpose"]:
            out.append((uri, "purpose", asset["purpose"]))
        if asset["library"]:
            out.append((uri, "library", asset["library"]))
        if asset["status"]:
            out.append((uri, "standardStatus", asset["status"]))
        out += [(uri, "cites", c) for c in asset["cites"]]
        for line in asset["lines"]:
            loc = ontology.entity_uri("CodeLocation", _short(asset["file"], str(line)), vocab)
            out += [(uri, "foundAt", loc), (loc, "file", asset["file"]), (loc, "line", line)]
        if asset["algorithm"]:
            alg = ontology.entity_uri("Algorithm", asset["algorithm"], vocab)
            spec = table[asset["algorithm"]]
            out += [(uri, "usesAlgorithm", alg), (alg, "label", spec["label"]), (alg, "standardStatus", spec["status"])]
            out += [(alg, "cites", c) for c in spec["cites"]]
    return out
