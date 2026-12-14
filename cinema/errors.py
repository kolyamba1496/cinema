class CinemaError(ValueError):
    pass

class AccessDenied(CinemaError):
    pass

class DatabaseError(CinemaError):
    def __init__(self):
        super().__init__("Ошибка обращения к базе данных")