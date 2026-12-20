# UI research, part 2 (continuation of UI_RESEARCH.md; read both as one document)

## Round 38 - login, pass 3
- Passkeys mainstream (FIDO Passkey Index Oct 2026, 15 big consumer services): 36% of successful sign-ins use a passkey (26% in
  2025); passkey sign-ins succeed 93% vs 78% for passwords/OTP, 2.8x faster (~27 s saved). FIDO consumer survey May 2026: 90%
  aware, 75% enabled on some account (survey had no LatAm country). WebAuthn L3 W3C Recommendation (Aug 2026).
  -> Upgrade the plan: after the first email-code sign-in, offer "Crea tu llave de acceso (huella/cara)" via conditional create
  (Chrome 136/142, Safari 18) so returning users sign in with fingerprint/face; keep passkey autofill on the email field
  (autocomplete="username webauthn" + mediation conditional; only one WebAuthn ceremony pending; abort before modal).
  Passkeys work inside iOS Home Screen web apps and keep the flow on our origin -> best fix for the iOS Google-OAuth problem.
- Google: FedCM/One Tap is Chromium-only (Safari/Firefox no); on iOS the Sign in with Google button needs REDIRECT mode (ITP);
  One Tap on Android Chrome must show on page load, not on a tap. -> Android: One Tap prompt on the welcome screen; iOS: email code
  + passkey first, Google redirect only in Safari tab before install.
- Email: one-time CODE (not only magic link) so iOS web-app users finish inside the app (confirms round 24).
- Signal API (Chrome 132, Safari 26): tell the OS when a passkey is deleted/renamed so stale passkeys don't linger.
=> Changes: passkey upgrade after first login (conditional create), passkey autofill, One Tap only on Android load, Signal API. Not clean.
