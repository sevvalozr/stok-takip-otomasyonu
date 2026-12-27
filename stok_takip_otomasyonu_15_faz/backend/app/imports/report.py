from dataclasses import dataclass, field

MAX_REPORTED = 1000


@dataclass(frozen=True, order=True)
class Issue:
    line: int
    column: str
    message: str


@dataclass
class ImportReport:
    """Sayılar tamdır; listeler ilk MAX_REPORTED kayıtla sınırlıdır."""

    total_rows: int = 0
    created_count: int = 0
    updated_count: int = 0
    unchanged_count: int = 0
    error_count: int = 0
    warning_count: int = 0
    errors: list[Issue] = field(default_factory=list)
    warnings: list[Issue] = field(default_factory=list)

    def add_row_errors(self, issues: list[Issue]) -> None:
        """Bir satırın hataları; satır tek hatalı satır olarak sayılır."""
        self.error_count += 1
        if len(self.errors) < MAX_REPORTED:
            self.errors.extend(issues)

    def add_warnings(self, issues: list[Issue]) -> None:
        self.warning_count += len(issues)
        if len(self.warnings) < MAX_REPORTED:
            self.warnings.extend(issues)

    def finish(self) -> None:
        self.errors = sorted(self.errors)[:MAX_REPORTED]
        self.warnings = sorted(self.warnings)[:MAX_REPORTED]
