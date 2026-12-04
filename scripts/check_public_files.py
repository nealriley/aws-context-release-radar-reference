"""Check the staged Git snapshot without printing private values."""

import subprocess

RULES = {
    "AWS access key ID": r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b",
    "private key material": r"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----",
    "AWS account ID": (
        # Package locks can contain digit runs inside integrity hashes.
        r'(?:sha256:[a-f0-9]{64}(?=")|files[.]pythonhosted[.]org/packages/'
        r'[a-f0-9]{2}/[a-f0-9]{2}/[a-f0-9]{60}/)(*SKIP)(*FAIL)|'
        r"(?<![0-9])(?!123456789012(?![0-9]))[0-9]{12}(?![0-9])"
    ),
    "AWS SSO start URL": r"awsapps[.]com/start",
    "email address": r"[a-z0-9.!#$%&'*+/=?^_`{|}~-]+@[a-z0-9.-]+[.][a-z]{2,}",
}


def main():
    failed = False
    for label, pattern in RULES.items():
        result = subprocess.run(
            ["git", "grep", "--cached", "-i", "-P", "-l", "-e", pattern],
            capture_output=True,
            check=False,
        )
        if result.returncode == 1:
            continue
        if result.returncode != 0:
            raise SystemExit(result.stderr.decode(errors="replace"))
        print(f"{label} found in:\n{result.stdout.decode(errors='replace')}", end="")
        failed = True
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
