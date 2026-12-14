from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

app = FastAPI(title="Лабораторная работа №3 — Вариант 25")


class NumberInput(BaseModel):
    """Модель входных данных для разложения числа на множители."""
    N: int = Field(..., description="Натуральное число для разложения на множители", ge=1)


def factorize(n: int) -> tuple[str, bool]:
    """
    Раскладывает натуральное число на простые множители.
    Возвращает кортеж (строка_разложения, является_ли_число_простым).
    """
    if n == 1:
        return "1", False

    original_n = n
    factors: dict[int, int] = {}
    d = 2

    while d * d <= n:
        while n % d == 0:
            factors[d] = factors.get(d, 0) + 1
            n //= d
        d += 1

    if n > 1:
        factors[n] = factors.get(n, 0) + 1

    # Если только один множитель со степенью 1 — число простое
    if len(factors) == 1 and list(factors.values())[0] == 1:
        return str(original_n), True

    # Формируем строку вида "360 = 2^3 * 3^2 * 5"
    parts = []
    for prime, power in sorted(factors.items()):
        if power == 1:
            parts.append(str(prime))
        else:
            parts.append(f"{prime}^{power}")

    return f"{original_n} = {' * '.join(parts)}", False


@app.get("/")
def root():
    """Корневой endpoint для проверки работы сервера."""
    return {
        "message": "Лабораторная работа №3 — Вариант 25. "
                   "Разложение числа на простые множители."
    }


@app.post("/api/v1/factorize")
def factorize_number(data: NumberInput):
    """
    Endpoint для разложения натурального числа на простые множители.
    Если число простое — возвращается соответствующее сообщение.
    """
    n_value = data.N

    # Проверка на слишком большое число (защита от долгих вычислений)
    if n_value > 10**12:
        raise HTTPException(
            status_code=400,
            detail="NUMBER_TOO_LARGE: Число слишком большое (максимум 10^12)"
        )

    # Вывод на экран сервера (в консоль)
    print(f"Получено число: {n_value}")

    # Раскладываем на множители
    factorization_str, is_prime = factorize(n_value)

    # Вывод на экран сервера
    if is_prime:
        print(f"Число {n_value} является простым")
    else:
        print(f"Разложение: {factorization_str}")

    # Формируем ответ клиенту
    response = {
        "input": n_value,
        "factorization": factorization_str,
        "isPrime": is_prime
    }

    if is_prime:
        response["message"] = "Число является простым"

    return response