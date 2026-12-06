# -*- coding: utf-8 -*-
"""Detecção de fala por volume (RMS) - portado de `core/voice/vad.py::VoiceFilterRMS`
(GAIA) em 2026-08-25, na migração do Intérprete/Tutora por voz pro ERIS. Cópia
deliberada (não import cruzado entre repositórios) - o original na GAIA
continua existindo, usado lá pro fallback de VAD do microfone local; esta
cópia é só pra decidir onde uma fala capturada numa call do Discord termina
(ver `eris/core/voz_captura.py`).

O RMS sai do `audioop` da biblioteca padrão (0.13.1): o numpy, usado antes só
nesta conta, custava uns 170 MB de memória fixa desde a partida do bot. A
escala é a mesma (amostras int16 sem normalizar); a única diferença é que o
`audioop.rms` devolve o valor truncado para inteiro, irrelevante para o
limiar de 500."""
import audioop


class VoiceFilterRMS:
    LIMIAR_RMS = 500

    def calcular_rms(self, audio_data):
        return audioop.rms(audio_data, 2)

    def is_human_voice(self, audio_data, rate=16000):
        return self.calcular_rms(audio_data) > self.LIMIAR_RMS
