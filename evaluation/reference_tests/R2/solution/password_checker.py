def check_password(password: str) -> list[str]:
    failed = []
    if len(password) < 8:
        failed.append("length")
    if not any(c.isdigit() for c in password):
        failed.append("digit")
    if not any(c.isupper() for c in password):
        failed.append("upper")
    if not any(not c.isalnum() and not c.isspace() for c in password):
        failed.append("symbol")
    return failed


def is_strong(password: str) -> bool:
    return not check_password(password)
