from dataclasses import dataclass

# Rollen aus ADR und Spezifikation. Unbekannte Rollen aus dem Token werden ignoriert.
KNOWN_ROLES: frozenset[str] = frozenset(
    {"owner", "admin", "filialleiter", "mitarbeiter", "auditor"}
)


@dataclass(frozen=True, slots=True)
class AuthenticatedUser:
    """Ein geprüfter Nutzer. `subject` ist die pseudonyme OIDC-Subject-ID, keine E-Mail."""

    subject: str
    roles: frozenset[str]
