"""Generate a TOTP secret for the SCEMS admin account."""

import base64
import secrets


secret = base64.b32encode(secrets.token_bytes(20)).decode("ascii").rstrip("=")
uri = f"otpauth://totp/SCEMS:admin?secret={secret}&issuer=SCEMS"
print("SCEMS_ADMIN_MFA_SECRET=" + secret)
print("Authenticator URI:")
print(uri)
print("PowerShell for the current session:")
print("$env:SCEMS_ADMIN_MFA_SECRET='" + secret + "'")
