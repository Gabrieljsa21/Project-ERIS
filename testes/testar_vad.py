"""RMS da escuta por voz: o `audioop` tem de dar o mesmo valor que a conta
antiga com numpy (raiz da média dos quadrados das amostras int16, sem
normalizar), para o LIMIAR_RMS continuar valendo."""
import math
import struct

from eris.core.vad import VoiceFilterRMS


def _rms_antigo(amostras):
    # Mesma conta do numpy de antes da 0.13.1, em Python puro.
    return math.sqrt(sum(float(a) ** 2 for a in amostras) / len(amostras))


def _pcm(amostras):
    return struct.pack(f"<{len(amostras)}h", *amostras)


def testar_rms_igual_ao_calculo_antigo():
    amostras = [0, 1000, -1000, 32767, -32768, 250, -7, 12345, -23456, 600]
    rms = VoiceFilterRMS().calcular_rms(_pcm(amostras))
    assert rms == int(_rms_antigo(amostras))


def testar_rms_de_onda_conhecida():
    # Senoide de amplitude 1000: RMS teórico de 1000/sqrt(2), uns 707.
    amostras = [round(1000 * math.sin(2 * math.pi * i / 160)) for i in range(1600)]
    rms = VoiceFilterRMS().calcular_rms(_pcm(amostras))
    assert abs(rms - _rms_antigo(amostras)) < 1
    assert 700 <= rms <= 710


def testar_limiar_separa_silencio_de_fala():
    filtro = VoiceFilterRMS()
    assert not filtro.is_human_voice(_pcm([30, -40, 25, -10] * 400))
    assert filtro.is_human_voice(_pcm([3000, -3000] * 800))
