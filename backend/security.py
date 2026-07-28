# ================================================
# SECURITY.PY — Input validation + Protection
# ================================================

import re
from collections import defaultdict
from datetime import datetime, timedelta

class RateLimiter:
    def __init__(self, max_requests=20, window_minutes=1):
        self.max_requests = max_requests
        self.window = timedelta(minutes=window_minutes)
        self.requests = defaultdict(list)

    def is_allowed(self, client_ip: str) -> bool:
        now = datetime.now()
        self.requests[client_ip] = [
            t for t in self.requests[client_ip]
            if now - t < self.window
        ]
        if len(self.requests[client_ip]) >= self.max_requests:
            return False
        self.requests[client_ip].append(now)
        return True

class InputValidator:
    INJECTION_PATTERNS = [
        r"ignore (all |previous )?instructions",
        r"forget (everything|all)",
        r"you are now",
        r"system prompt",
        r"jailbreak",
        r"dan mode",
    ]

    def __init__(self):
        self.compiled = [
            re.compile(p, re.IGNORECASE)
            for p in self.INJECTION_PATTERNS
        ]

    def is_safe(self, text: str) -> tuple:
        for pattern in self.compiled:
            if pattern.search(text):
                return False, "Suspicious input detected"
        if len(text) > 2000:
            return False, "Input too long"
        if not text.strip():
            return False, "Empty input"
        return True, "OK"

rate_limiter = RateLimiter()
validator = InputValidator()