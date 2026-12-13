"""Utilidades de formato para mostrar precios en pesos colombianos."""


def cop(value: float | None) -> str:
    """Formatea un número como precio en COP: ``1234567`` → ``$1.234.567``."""
    if value is None:
        return "—"
    return "$" + f"{value:,.0f}".replace(",", ".")
