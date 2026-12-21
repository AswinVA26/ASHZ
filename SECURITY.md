# Security Policy

## Supported versions

ASHZ is currently an alpha / developer-preview project. Security fixes are applied to the current `main` branch; older commits and releases may not receive fixes.

## Reporting a vulnerability

Please do not publish exploitable details in a public issue. Use GitHub's private vulnerability reporting feature for this repository when it is enabled. If private reporting is unavailable, contact the repository maintainer privately through a verified channel and include:

- A concise description and affected commit or version.
- Reproduction steps using a harmless local test case.
- The impact and any known mitigations.

Do not include real credentials, private data, or destructive proof-of-concept payloads.

## Security boundaries

- Treat ASHZ source files and third-party local packages as untrusted input.
- The package manager copies local directories; review package contents before running them.
- The HTTP server is experimental, single-threaded, localhost-oriented, and not suitable for public production exposure.
- The interpreter and VM execute program code with the permissions of the current operating-system user. They are not sandboxes.
- Do not run untrusted ASHZ programs on a machine containing sensitive data.
- Import-root checks are path protections, not a complete operating-system security boundary; symlink and platform behavior must be considered.

## Response

A fix should include a regression test where practical, document affected versions and limitations, and avoid disclosing exploit details before users have a reasonable opportunity to update.
