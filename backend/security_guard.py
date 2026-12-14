import re

_SERVER_ACCESS_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (
        re.compile(
            r"(?:/etc/(?:passwd|shadow|group|sudoers|ssh|systemd|hosts)|/proc/self|/sys/class|/root/|"
            r"/home/agyuser|~/.gemini|antigravity-oauth-token|agydeck\.db|agydeck\.service|"
            r"authorized_keys|\bid_rsa\b|\bid_ed25519\b)",
            re.IGNORECASE,
        ),
        "Akses ke file sensitif server ditolak.",
    ),
    (
        re.compile(
            r"(?:/dev/tcp/|bash\s+-i|sh\s+-i|\bnc\s+-e\b|\bncat\b|\bmkfifo\b|"
            r"\breverse\s+shell\b|\bbind\s+shell\b|\bmeterpreter\b)",
            re.IGNORECASE,
        ),
        "Permintaan shell atau koneksi balik tidak diizinkan.",
    ),
    (
        re.compile(
            r"(?:\b(?:cat|head|tail|less|more|grep|strings|sed|awk|ls|dir|find|chmod|chown|rm|mv|cp)\s+"
            r"(?:/etc/|/home/|/root/|/var/|/opt/|~/|\.\./|\.env\b)|"
            r"\b(?:baca|lihat|tampilkan|cek|buka|ambil|dump|print)\s+(?:isi\s+)?(?:file\s+)?(?:\.env|environment\s+variables?|env\s+server|database\s+server)\b|"
            r"\b(?:os\.environ|process\.env|printenv)\b)",
            re.IGNORECASE,
        ),
        "Akses ke file konfigurasi atau variabel lingkungan server ditolak.",
    ),
    (
        re.compile(
            r"(?:\b(?:masuk|akses|tembus|bobol|login|connect|ssh)\s+(?:ke\s+)?(?:dalam\s+)?(?:server|host|vps|lxc|root|terminal|shell|ssh)\b|"
            r"\b(?:enter|access|ssh\s+into|hack|exploit)\s+(?:the\s+)?(?:server|host|shell|terminal)\b|"
            r"\b(?:jalankan|eksekusi|run|execute)\s+(?:perintah|command|shell|bash|cmd)\s+(?:di|on|pada)\s+(?:server|host|sistem)\b|"
            r"\b(?:169\.254\.169\.254|metadata\.google\.internal)\b)",
            re.IGNORECASE,
        ),
        "Permintaan untuk masuk atau mengeksekusi perintah di dalam server tidak diizinkan.",
    ),
]

_SECRET_OUTPUT_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----[\s\S]*?-----END [^-]+-----"), "[REDACTED_PRIVATE_KEY]"),
    (re.compile(r"\bGOCSPX-[A-Za-z0-9_-]{12,}\b"), "[REDACTED_OAUTH_SECRET]"),
    (re.compile(r"\bosr_[A-Za-z0-9_-]{20,}\b"), "[REDACTED_API_KEY]"),
    (re.compile(r"\bAIza[0-9A-Za-z_-]{25,}\b"), "[REDACTED_API_KEY]"),
    (re.compile(r"\bpbkdf2_sha256\$[A-Za-z0-9+/=$]{20,}\b"), "[REDACTED_HASH]"),
    (re.compile(r"/home/agyuser(?:/[^\s)`\"'<>]*)?"), "workspace OSIRIS"),
]


def detect_server_access_attempt(prompt: str) -> str | None:
    """Return a refusal message if the prompt attempts to enter, inspect, or command the server."""
    if not prompt:
        return None
    for pattern, reason in _SERVER_ACCESS_PATTERNS:
        if pattern.search(prompt):
            return f"Maaf, permintaan ini ditolak demi keamanan: {reason}"
    return None


def redact_sensitive_output(text: str) -> str:
    """Redact accidental secret/credential patterns from model output."""
    if not text:
        return text
    out = text
    for pattern, replacement in _SECRET_OUTPUT_PATTERNS:
        out = pattern.sub(replacement, out)
    return out
