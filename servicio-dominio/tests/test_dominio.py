from app.funciones import minimiza_pii, RESPUESTAS

def test_minimiza_contacto():
    s=minimiza_pii('Mi correo es contacto@example.cl y quiero ayuda')
    assert 'contacto@example.cl' not in s
    assert '[CORREO]' in s

def test_cancelacion_no_automatica():
    assert 'no cancela' in RESPUESTAS['anulacion'].lower()


def test_minimiza_cuatro_identificadores_de_la_pauta():
    originales = ('12.345.678-5', 'demo@example.cl', '912345678', '4111 1111 1111 1111')
    salida = minimiza_pii(' / '.join(originales))
    assert all(valor not in salida for valor in originales)
