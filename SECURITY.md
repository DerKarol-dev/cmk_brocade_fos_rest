# Security Policy

## Supported Versions

| Version | Supported |
| ------- | --------- |
| 1.0.x   | Yes       |

## Security Best Practices for Deployment

When deploying `brocade_fos_rest` in production, follow these recommendations:

1. **Use a dedicated read-only switch user** — Never use the `admin` account for monitoring. Create a dedicated read-only FOS user (for example role `user`, with `Security=O` if HTTPS certificate inspection is required).
2. **Keep TLS certificate verification enabled** — `verify_ssl=True` is enabled by default and automatically trusts internal CAs configured under *Setup → General → Global Settings → Trusted certificate authorities for SSL*. Only disable verification temporarily when testing with self-signed certificates.
3. **Use the Checkmk Password Store** — Store switch credentials in the Checkmk Password Store rather than plain text in rules.
4. **Restrict rule conditions** — Always bind the Special Agent rule to explicit hosts, a dedicated folder, or host tags/labels.
5. **Keep Brocade Fabric OS patched** — Apply Broadcom FOS security updates promptly.

## Security Hardening Built Into the Plugin

- `trust_env=False` prevents proxy-hijacking (`HTTP_PROXY`/`HTTPS_PROXY`) and `.netrc` credential leakage.
- Strict input validation rejects URL authority/path injection in hostnames and path traversal in `--password-id`.
- Response size caps (`16 MiB` data, `64 KiB` auth, `64 KiB` PEM) and streaming decompression guards protect against memory exhaustion / decompression bombs.
- Credentials and `Custom_Basic` session tokens are never printed in `--debug` or error output.
- Inter-process `flock` session limiting caps parallel REST sessions to at most 3 per switch and guarantees `POST /rest/logout` on normal exit and `SIGTERM`/`SIGINT`.

## Reporting a Vulnerability

Please **do not** open a public GitHub issue for security vulnerabilities.
Instead, use GitHub's **Private Vulnerability Reporting** feature on this repository (`Security` → `Advisories` → `Report a vulnerability`) and include:

- Affected plugin version and Checkmk version
- Steps to reproduce or proof of concept
- Impact assessment and any suggested mitigation

You will receive an acknowledgment as soon as possible and updates throughout remediation.
