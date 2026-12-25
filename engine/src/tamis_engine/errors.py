class FileRejected(Exception):
    """Fichier refusé. Le message s'adresse à l'utilisateur : ce qui se passe et quoi faire."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class SheetRequired(Exception):
    """Le classeur contient plusieurs feuilles remplies : l'utilisateur doit en choisir une."""

    def __init__(self, sheets: list[str]) -> None:
        super().__init__("Choisissez la feuille à analyser.")
        self.sheets = sheets
