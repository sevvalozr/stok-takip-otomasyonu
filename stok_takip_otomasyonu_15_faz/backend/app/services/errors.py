class NotFoundError(Exception):
    """Kayıt yok veya başka bir firmaya ait; mesaj kullanıcıya gösterilir."""


class ConflictError(Exception):
    """İşlem mevcut durumla çelişiyor; mesaj kullanıcıya gösterilir."""


class UnavailableError(Exception):
    """Gerekli bir hizmet geçici olarak kapalı; mesaj kullanıcıya gösterilir."""
