"""原创音效：三次起跳与落地、镜头左摇、四音收尾。无采样、无人声。"""
import wave

import numpy as np


def score(path):
    rate = 48000
    mix = np.zeros(8 * rate)

    def note(start, duration, hz, end, gain, decay=3):
        t = np.arange(round(duration*rate)) / rate
        phase = 2*np.pi*(hz*t + (end-hz)*t*t/(2*duration))
        env = np.minimum(1,t/.005) * np.minimum(1,(duration-t)/.025) * np.exp(-decay*t/duration)
        offset = round(start*rate)
        mix[offset:offset+len(t)] += gain*env*(np.sin(phase)+.17*np.sin(2*phase))

    for i, hit in enumerate([66,141,245]):
        note((75*i+10)/60,.28,365+i*40,970,.24)
        note(hit/60,.32,191,58,.48,5)
        note(hit/60+.042,.13,585,387,.13)
    for i, hz in enumerate([261.63,329.63,392,493.88,440,392]):
        note(.08+i*.625,.49,hz,hz,.11)
    note(4.58,.3,310,255,.18)
    for i,hz in enumerate([392,440,493.88,523.25,587.33,659.25,783.99,1046.50]):
        note(4.96+i*.116,.34,hz,hz,.17)
    for i,hz in enumerate([659.25,587.33,392,523.25]):
        note(6.13+i*.33,.82,hz,hz,.22)
    with wave.open(str(path),"wb") as w:
        w.setparams((1,2,rate,0,"NONE","not compressed"))
        w.writeframes((mix*32000).astype("<i2").tobytes())
