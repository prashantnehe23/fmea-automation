"""core/crypto_stubs.py — B-080 phase 2b (ADR-038 decision 5): test stubs for a post-quantum migration.

Deterministic templates, no model: a model would invent test vectors. For each use of a quantum-vulnerable public-key
algorithm the scan found, four stubs in the language of that file: a known-answer test (KAT) against NIST ACVP vectors,
an interoperability test, a downgrade-rejection test and a fuzz test. Every stub fails until a person fills it in, so a stub
can never pass as evidence that the migration was tested. No vector, key or ciphertext is written here.
"""
from __future__ import annotations

from pathlib import PurePosixPath

from core import ontology

KINDS = ("kat", "interop", "downgrade", "fuzz")
_TARGET = {"signature": "ML-DSA (FIPS 204) or SLH-DSA (FIPS 205)",
           "default": "ML-KEM (FIPS 203), in a hybrid with the classical algorithm during the transition (RFC 9180 HPKE)"}
_WHAT = {
    "kat": "Known-answer test for {target}: load the NIST ACVP vectors, which you obtain yourself, and check every case. Do not write vectors from memory.",
    "interop": "Interoperability: a round trip between this implementation and a second, independent one for {target}, in both directions.",
    "downgrade": "Downgrade rejection: a peer that offers only {old} must be refused when the policy requires {target}.",
    "fuzz": "Fuzz: truncated, bit-flipped and oversized keys, ciphertexts and signatures for {target} must fail closed, never crash and never succeed.",
}
_LANGS = {".py": "python", ".java": "java", ".cs": "csharp", ".ts": "typescript", ".tsx": "typescript",
          ".js": "typescript", ".jsx": "typescript", ".mjs": "typescript", ".cjs": "typescript"}


def _python(kind, what, asset):
    return (f'import pytest\n\n\ndef test_{kind}_{asset}():\n    """{what}"""\n'
            f'    pytest.fail("not implemented: {kind} test for the {asset} migration")\n')


def _java(kind, what, asset):
    return (f'import org.junit.jupiter.api.Test;\nimport static org.junit.jupiter.api.Assertions.fail;\n\nclass {kind.title()}Test_{asset} {{\n'
            f'    /** {what} */\n    @Test\n    void {kind}() {{\n        fail("not implemented: {kind} test for the {asset} migration");\n    }}\n}}\n')


def _csharp(kind, what, asset):
    return (f'using Xunit;\n\npublic class {kind.title()}Test_{asset}\n{{\n    /// <summary>{what}</summary>\n    [Fact]\n'
            f'    public void {kind.title()}()\n    {{\n        Assert.Fail("not implemented: {kind} test for the {asset} migration");\n    }}\n}}\n')


def _typescript(kind, what, asset):
    return (f"import {{ test }} from 'vitest';\n\n// {what}\ntest('{kind} {asset}', () => {{\n"
            f"  throw new Error('not implemented: {kind} test for the {asset} migration');\n}});\n")


_RENDER = {"python": _python, "java": _java, "csharp": _csharp, "typescript": _typescript}
_FRAMEWORK = {"python": "pytest", "java": "JUnit 5", "csharp": "xUnit", "typescript": "vitest"}
_SUFFIX = {"python": "py", "java": "java", "csharp": "cs", "typescript": "ts"}


def stubs_for(inventory: dict, vocab: dict | None = None) -> list[dict]:
    """One entry per quantum-vulnerable code asset: its four stubs. Same inventory, same output."""
    table = (vocab or ontology.load_vocab())["crypto_standards"]["algorithms"]
    out = []
    for asset in inventory.get("assets", []):
        language = _LANGS.get(PurePosixPath(asset["file"]).suffix.lower())
        if asset["source"] != "code" or language is None or not table[asset["algorithm"]]["quantum_vulnerable"]:
            continue
        target = _TARGET["signature" if asset["purpose"] == "signature" else "default"]
        name = f"{asset['algorithm']}_{asset['id'][:8]}"
        out.append({"asset": asset["id"], "file": asset["file"], "line": asset["line"], "algorithm": asset["algorithm"],
                    "language": language, "framework": _FRAMEWORK[language], "target": target,
                    "stubs": {kind: {"path": f"tests/pqc/{kind}_{name}.{_SUFFIX[language]}",
                                     "code": _RENDER[language](kind, _WHAT[kind].format(target=target, old=table[asset["algorithm"]]["label"]), name)}
                              for kind in KINDS}})
    return sorted(out, key=lambda s: (s["file"], s["line"], s["asset"]))
