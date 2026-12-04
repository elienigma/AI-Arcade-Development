import os
from tempfile import mkdtemp

os.environ.update(LLM_PROVIDER="fake", ARCADE_DATA=mkdtemp(prefix="arcade-tests-"),
                  ARCADE_INTERNAL_SECRET="test-only-internal-key", OTEL_SDK_DISABLED="true",
                  CREWAI_DISABLE_TELEMETRY="true", SECURE_COOKIES="0",
                  ARCADE_JWT_SECRET="test-only-signing-key-longer-than-32-bytes")
for name in ("DATABASE_URL", "REDIS_URL", "SMTP_HOST"):
    os.environ.pop(name, None)
