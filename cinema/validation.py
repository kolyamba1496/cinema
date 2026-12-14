from decimal import Decimal, InvalidOperation
from .errors import CinemaError

def positive_int(value, label, maximum=2147483647):
    try:
        number = int(str(value).strip())
    except (ValueError):
        raise CinemaError(label + ": введите целое число.")
    if not 1 <= number <= maximum:
        raise CinemaError(f"{label}: допустимы значения от 1 до {maximum}.")
    return number

def ticket_price(value):
    try:
        price = Decimal(str(value).strip().replace(",", "."))
        if (
            not price.is_finite()
            or not 0 < price <= Decimal("9999.99")
            or price != price.quantize(Decimal(".01"))
        ):
            raise ValueError()
        return price.quantize(Decimal(".01"))
    except (ValueError, InvalidOperation):
        raise CinemaError(
            "Введите положительную стоимость, не более 9 999,99 руб., до двух знаков после запятой."
        )

def money(value):
    return f"{Decimal(value):.2f}".replace(".", ",") + " ₽"