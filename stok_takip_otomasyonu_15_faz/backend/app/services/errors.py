class NotFoundError(Exception):
    """Kayıt yok veya başka bir firmaya ait; mesaj kullanıcıya gösterilir."""


class ConflictError(Exception):
    """İşlem mevcut durumla çelişiyor; mesaj kullanıcıya gösterilir."""
