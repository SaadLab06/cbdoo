"""PyInstaller entrypoint for the clarity sidecar binary.

This top-level script is what PyInstaller compiles. It imports
clarity_triage as a package (which PyInstaller bundles correctly
when --hidden-import clarity_triage.* flags are passed) and
delegates to the serve() loop.
"""
from clarity_triage.__main__ import serve

if __name__ == "__main__":
    serve()
