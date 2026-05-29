#!/usr/bin/env bash
# integrity_check.sh – verifies the checksum stored on each EmailVerification row
set -euo pipefail

python <<'PY'
import sys, hashlib, django, os
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from account.models import EmailVerification

bad = []
for ev in EmailVerification.objects.all():
    data = f"{ev.user_id}{ev.otp_hash}{ev.is_verified}{ev.created_at}{ev.is_used}"
    calc = hashlib.sha256(data.encode()).hexdigest()
    if calc != ev.checksum:
        bad.append(ev.id)

if bad:
    print(f"Integrity FAIL – rows {bad}")
    sys.exit(1)
else:
    print("Integrity OK")
PY