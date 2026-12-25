"""Ayudas para pruebas de concurrencia con dos conexiones reales a MySQL.

La prueba deja abierta una transacción, lanza la otra en un hilo y solo sigue cuando MySQL lo
muestra detenido en una consulta: sin bloqueo, el hilo termina antes y la prueba falla.
"""

import threading
import time
from contextlib import contextmanager

import pytest
from django.db import connection

from apps.audit.models import AuditLog

TIMEOUT = 15  # segundos; la espera de MySQL es menor, para que un fallo no deje nada colgado
BLOCKED_FOR = 0.5  # segundos en la misma consulta para darla por detenida


class Worker(threading.Thread):
    """Ejecuta `action` con su propia conexión y guarda cómo terminó."""

    def __init__(self, action):
        super().__init__(daemon=True)
        self.action = action
        self.connection_id = None
        self.error = None

    def run(self):
        try:
            with connection.cursor() as cursor:
                cursor.execute("SET SESSION innodb_lock_wait_timeout = 10")
                cursor.execute("SELECT CONNECTION_ID()")
                self.connection_id = cursor.fetchone()[0]
            self.action()
        except BaseException as error:  # se revisa en el hilo de la prueba
            self.error = error
        finally:
            connection.close()


@contextmanager
def worker(action):
    """Lanza el hilo y, pase lo que pase, lo espera.

    Debe envolver a la transacción de la prueba: al salir de ella se sueltan sus bloqueos y el
    hilo puede terminar.
    """
    thread = Worker(action)
    try:
        yield thread
    finally:
        if thread.ident is not None:
            thread.join(TIMEOUT)
            assert not thread.is_alive(), "la segunda transacción no terminó"


def running_query(connection_id):
    """Consulta en curso de otra conexión del mismo usuario; verlas no pide permisos extra."""
    with connection.cursor() as cursor:
        cursor.execute("SHOW FULL PROCESSLIST")
        return next((row[7] for row in cursor.fetchall() if row[0] == connection_id), None)


def wait_until_blocked(thread):
    """Vuelve cuando el hilo lleva `BLOCKED_FOR` segundos en la misma consulta.

    Son consultas de pocas filas, que tardan milisegundos: si una sigue en curso, espera un bloqueo.
    """
    deadline = time.monotonic() + TIMEOUT
    query, since = None, time.monotonic()
    while time.monotonic() < deadline:
        current = running_query(thread.connection_id)
        if current is None or current != query:
            query, since = current, time.monotonic()
        elif time.monotonic() - since >= BLOCKED_FOR:
            return
        if not thread.is_alive():
            pytest.fail(
                f"la segunda transacción no esperó ningún bloqueo (error: {thread.error!r})"
            )
        time.sleep(0.02)
    pytest.fail("no se vio a la segunda transacción esperando un bloqueo")


def is_write(sql):
    return sql.startswith(("INSERT", "UPDATE", "DELETE"))


def is_employee_lock(sql):
    return "FROM `employees`" in sql and "FOR UPDATE" in sql


def is_audit_insert(sql):
    return sql.startswith(f"INSERT INTO `{AuditLog._meta.db_table}`")


@contextmanager
def paused_before(second, matches=is_write):
    """Antes de la primera consulta que cumple `matches`, lanza `second` y la ve parada."""
    paused = []

    def wrapper(execute, sql, params, many, context):
        if not paused and matches(sql):
            paused.append(sql)
            second.start()
            wait_until_blocked(second)
        return execute(sql, params, many, context)

    with connection.execute_wrapper(wrapper):
        yield
    assert paused, "la primera transacción no llegó a esa consulta"
