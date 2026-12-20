# -*- coding: utf-8 -*-
"""Catlights · Noite de Natal. Espaço pausa, R reinicia, M alterna o som, Esc fecha."""
from math import pi, sin, cos, exp, atan2, sqrt, tau
from functools import lru_cache
from random import Random
import base64, io, time
import numpy as np
from PIL import Image, ImageDraw, ImageChops, ImageFilter
import pygame

W,H=640,360
LOOP_DUR=14.0
T_STAR,T_HIT=2.6,7.4
class SoundEngine:
    def __init__(self, sr=44100):
        self.sr = sr
        self.enabled = False
        self.muted = False
        self.music_channel = None
        try:
            pygame.mixer.init(frequency=sr, size=-16, channels=2, buffer=1024)
            self.enabled = True
        except pygame.error:
            return
        self.music = self._make_music_loop()
        self.sfx_chime = self._make_chime()
        self.sfx_bell = self._make_bell()
        self.sfx_meow = self._make_meow()

    def _to_sound(self, mono):
        peak = np.max(np.abs(mono))
        if peak > 1.0:
            mono = mono / peak
        pcm = (mono * 32767.0).astype(np.int16)
        return pygame.sndarray.make_sound(np.column_stack([pcm, pcm]))

    def _celesta_note(self, freq, dur, amp=0.22):
        t = np.linspace(0, dur, int(self.sr * dur), endpoint=False, dtype=np.float32)
        env = np.exp(-t * 4.5) * np.minimum(t / 0.008, 1.0)
        wave = (
            0.70 * np.sin(2 * np.pi * freq * t)
            + 0.22 * np.sin(2 * np.pi * freq * 2.0 * t) * np.exp(-t * 6.0)
            + 0.08 * np.sin(2 * np.pi * freq * 3.0 * t) * np.exp(-t * 9.0)
        )
        return wave * env * amp

    def _make_music_loop(self):
        """We Wish You a Merry Christmas, traditional. Eight bars in G, 3/4."""
        sr = self.sr
        mix = np.zeros((round(sr * LOOP_DUR), 2), dtype=np.float32)
        rng = np.random.default_rng(1225)

        # One pickup beat, a push towards the paw, then a slight ritardando.
        def seconds(beat):
            return float(np.interp(beat, [0, 1, 4, 6, 7, 10, 13, 16, 19, 20, 21, 22, 24],
                                  [0, .55, 2.28, 3.4, 3.96, 5.69, T_HIT, 9.12,
                                   10.84, 11.43, 12.06, 12.73, LOOP_DUR]))

        def place(at, audio, pan):
            start = round(sr * at) % len(mix)
            stereo = audio[:, None] * np.sqrt([1 - pan, 1 + pan])
            n = min(len(audio),len(mix) - start)
            mix[start:start+n] += stereo[:n]
            # Let the final chord resonate under the pickup in the next cycle.
            if len(audio) > n:
                mix[:len(audio)-n] += stereo[n:]

        def play(beat, midi, beats, velocity, pan, voice, delay=0):
            duration = seconds(beat+beats) - seconds(beat)
            f = 440 * 2**((midi-69)/12)
            t = np.arange(round(sr*(duration+1.35)),dtype=np.float32)/sr
            phase = tau*f*t
            off = np.maximum(0,t-duration)
            if voice == 'celesta':
                # A wooden attack, lightly detuned metal tines and octave bells.
                a = (.76*np.sin(phase) + .24*np.sin(phase*1.002)
                     + .38*np.sin(phase*2.001)*np.exp(-2.2*t)
                     + .10*np.sin(phase*3.012)*np.exp(-8*t)
                     + .135*np.sin(phase*5.406)*np.exp(-11*t)
                     + .038*np.sin(phase*8.87)*np.exp(-25*t))
                a *= (1-np.exp(-390*t))*np.exp(-2.45*t-5.2*off)
            elif voice == 'harp':
                a = (np.sin(phase)+.44*np.sin(2.001*phase)*np.exp(-2.3*t)
                     +.21*np.sin(phase*3.003)*np.exp(-4*t)+.08*np.sin(4*phase)*np.exp(-15*t))
                a *= (1-np.exp(-145*t))*np.exp(-3.7*t-7*off)
            elif voice == 'strings':
                a = np.zeros_like(t)
                for cents in (-6, 4):
                    bow = phase*2**(cents/1200)+.12*np.sin(31*t+pan)+rng.uniform(0,tau)
                    a += .5*np.sin(bow)+.14*np.sin(2*bow)+.072*np.sin(3*bow)+.026*np.sin(4*bow)
                a *= (1-np.exp(-6*t))*np.exp(-.29*t-5.9*off)
            elif voice == 'bell':
                a = (np.sin(phase)+.27*np.sin(2.003*phase)*np.exp(-3*t)
                     +.11*np.sin(3.94*phase)*np.exp(-9*t))
                a *= (1-np.exp(-280*t))*np.exp(-3.55*t-2*off)
            a[-600:] *= np.linspace(1,0,600)
            place(seconds(beat)+delay, a*velocity, pan)

        # "We wish you ..." rises one step on each repetition.
        tune = [
            (0,62,1), (1,67,1), (2,67,.5), (2.5,69,.5), (3,67,.5), (3.5,66,.5),
            (4,64,1), (5,64,1), (6,64,1),
            (7,69,1), (8,69,.5), (8.5,71,.5), (9,69,.5), (9.5,67,.5),
            (10,66,1), (11,62,1), (12,62,1),
            (13,71,1), (14,71,.5), (14.5,72,.5), (15,71,.5), (15.5,69,.5),
            (16,67,1), (17,64,1), (18,62,.5), (18.5,62,.5),
            (19,64,1), (20,69,1), (21,66,1), (22,67,2)
        ]
        for beat, note, length in tune:
            strong = beat%3 == 1
            v = .235 if strong else (.183 if length == .5 else .202)
            play(beat,note,length,v,-.055,'celesta')
            play(beat,note+12,length,v*(.39 if strong else .31),.18,'bell',.009)

        # Waltz bass, broken chords and softly bowed harmony.
        chords = [(1,43,(50,55,59)), (4,36,(52,55,60)),
                  (7,45,(49,55,57)), (10,38,(50,54,60)),
                  (13,35,(51,54,57)), (16,40,(47,52,55)),
                  (19,36,(48,52,55)), (20,38,(48,54,57)), (22,31,(50,55,59))]
        for i,(beat,bass,chord) in enumerate(chords):
            length = chords[i+1][0]-beat if i+1<len(chords) else 2
            play(beat,bass,1,.19,-.08,'harp')
            play(beat,bass+12,1,.066,.25,'harp',.022)
            for j,note in enumerate(chord):
                play(beat,note,length,.043,(-.57,.41,.64)[j],'strings')
            for k in range(1,length):
                for j,note in enumerate(chord):
                    play(beat+k,note,.65,.052 if k==1 else .04,
                         (-.38,.28,-.27)[j],'harp',.015+j*.019)
            if length==3:
                play(beat+2.5,chord[1]+12,.5,.037,.54,'harp')
        for j,note in enumerate([55,59,62,67,71,74,79]):
            play(22,note,1,.063-j*.005,-.6+.18*j,'bell',.056*j)

        # Gentle stereo reflections, circular so the loop has no hard cut.
        wet = mix.copy()
        for delay,gain in [(.032,.084),(.061,.07),(.097,.056),(.141,.045),
                           (.196,.041),(.254,.035),(.33,.029),(.411,.022),(.52,.015)]:
            for ch in range(2):
                wet[:,ch] += np.roll(mix[:,1-ch],round((delay+.005*ch)*sr))*gain
        wet *= .71 / np.max(np.abs(wet))
        return pygame.sndarray.make_sound((wet*32767).astype(np.int16))

    def _make_chime(self):
        dur = 1.4
        buf = np.zeros(int(self.sr * dur), dtype=np.float32)
        for idx, f in enumerate((1046.50, 1318.51, 1567.98, 2093.00, 2637.02)):
            seg = self._celesta_note(f, 0.8, amp=0.058)
            i0 = int(idx * 0.08 * self.sr)
            i1 = min(len(buf), i0 + len(seg))
            buf[i0:i1] += seg[: i1 - i0]
        return self._to_sound(buf)

    def _make_bell(self):
        dur = 0.75
        t = np.linspace(0, dur, int(self.sr * dur), endpoint=False, dtype=np.float32)
        env = np.exp(-t * 6.5) * np.minimum(t / 0.004, 1.0)
        wave = 0.55 * np.sin(2 * np.pi * 1479.98 * t) + 0.30 * np.sin(2 * np.pi * 2219.96 * t) + 0.15 * np.sin(2 * np.pi * 2959.96 * t)
        return self._to_sound(wave * env * 0.105)

    def _make_meow(self):
        dur = 0.38
        t = np.linspace(0, dur, int(self.sr * dur), endpoint=False, dtype=np.float32)
        freq = 640.0 + 260.0 * np.sin(np.pi * t / dur)
        phase = np.cumsum(2 * np.pi * freq / self.sr)
        env = np.sin(np.pi * t / dur) ** 1.3
        return self._to_sound((0.72 * np.sin(phase) + 0.22 * np.sin(2 * phase)) * env * 0.118)

    def start_music(self):
        if self.enabled:
            self.music_channel = self.music.play(loops=-1)

    def toggle_mute(self):
        self.muted = not self.muted
        if self.enabled:
            for sound in (self.music, self.sfx_chime, self.sfx_bell, self.sfx_meow):
                sound.set_volume(0.0 if self.muted else 1.0)

    def play(self, name):
        if not self.enabled or self.muted:
            return
        sfx = getattr(self, f"sfx_{name}", None)
        if sfx is not None:
            sfx.play()

# Raster lettering so the title looks the same on every system.
WORDS=[
    (274,50,"iVBORw0KGgoAAAANSUhEUgAAAFoAAAAkCAAAAAAs63JvAAAEYklEQVR42q2WfUxWVRjAf/eFAAEFfWOKNSy/SEMxprI2RpPKFR+V6JpbFGyozdKWUwNbtD5sGGFu8Yfl1jQYFKktm8piylwONMKZICGmw8Z8MYYiYny9H09/nPt+ci+8W51/7nnO85zffe65z8fRjsTYnehD0wARJQy99TeBY83mMaX9sAWAJYcTube1EuNRfWFEDMfwo+ONMy/rymwAIhtFRPoXYTYWndLtB7elJCY9uXbXyQERkYFHDGzDapRpJgDPKOEDUzRLh5VJredlX7tM0KQ7fdCvq33fGmMtwDWbmne7FzsKS8zcsI35CHfVo98c7bg/brn0pAna/ZMBaLoDwAlztMFwlTo0Jh3d7zmAAz8ba0NNdp1rXTw5mv1X102pr3UGjY6fehWcDUuDQHP6tLnO4ECKvgBosmj8t2HgdbId4OLRESVGzI62997+X9DTl5wHuPEyAPM3Zi4I52bjVw3jDFMzXGpyvB1Y/rReLNBj6BJA2CUV+uV6ih3zbt/QK9L0fsWg2MsfAGDekCdl8kf1LC4AKAksFAfHe12IN3SLS+FM1hBna0K3h2wLMKw6s2c9AA6AcOD3uta+Yes3sQD2I+O8zhmVH92bcxwi8gIQ2iriyg7wGhaPiYhIHsA+cZZEAryjYMctvhFih6iCQ2EeOXZPCPQ1A46LoO2ODPzAOz5pHEX1x0NAvPo4R5nL90DSdj+04nEf+dXFQHcfwHUgeVVgRovDO492fQ7Am7MAqDvrFyFpaf4FNA+gxwHQC5B9YoJQs7a3ASRsUgfwqfihfzo6Nz09xCMuSQFQET0AsDzEaY62/eIE2Bqn4rHRP647KtGe+zLBE7eh3oo5CJBg7TVHF7oA5hYCMFYWkDKhIHXr66N1MQmAxwoAUgBiZk6AVunz9nQAjp03ysZzh7boM+X+6tUeVXjcZLm9MB+AkTLjRK/aogfkNHWGVR6N1jMZerva80OLMbr9pvqTmlL1FAdfkJJeAWC43KSo/nNZMcUOQMzU4NE7ogA4fNGsXl/T83EAgBnBo59QxXJor2m9rnhQPf9S2f6wLVj0zikAfNcKEBFmgO7sVM829VmpzUGSV+YCcF85XWG1mJv+qq4cWZ6FuIlbWlE4ADV/AFhzLROg238D4KlUXU5pyZqInJYDwD1VpdbO6LIAmsXw3B3VqjfuVT8ysdbZ4q1548hasWpDVZ0A1p3cAoixqer9fYB1bIdar0uGyHVdjmeBZXYREVHHGt8vIiL5ABlKcXc+gHZQb2svqSui2OYEsJ/Xu99gc32HyC6AArXykSpgCvcJEFKvFKUAM/eLuLKYvaLolrtTXtqUMmeaL/sNu7eN7rNARNqfuhcZkUStOqeEnqwoMl0iImJ/N29jUWW3iIyupMu/D4+U+/md26mv395hATZ4DYvZ7Ct8FtjQh+ZpL4b5XD41Tbt+wY8967U1iTEjNxoOtAEsWOZy37qutC1MdgvalctJie5riP6LR0/9C2YDZr+lR7SDAAAAAElFTkSuQmCC"),  # Feliz
    (270,93,"iVBORw0KGgoAAAANSUhEUgAAAGIAAAAkCAAAAABXz7CjAAAFBElEQVR42p2We0yVZRzHP+dwOSdugeYVDQ0doKZbhS5NFpZKZpqmdkErzXIrsZqp5KWLZta8JW3aaGyUaEquVs5So9TNsBRnw0jURDxMNHGI3PEI3/5433NDzxH9/fM+z+/yfN73eZ7f7/fyj0zZhlu+d+myuVOZaa7wh5WgqkFdDGXiqRKX/UJldDegLGfL+TtFVNcmhwKczxHEl5nAit4ej/Bc6XD3wKs8Ozug+SPXVwCpja6tsngceldrTmBCXO1PAe2PuhBW2LdK5mtN9zhUlFIWGLEisj6gvdZcFSuwvdmcfNrH4/EfLQFXmJDe0WOxAlYXr8daq9sQGEBXL9cOILA4zdnkmR0Ms6zpx20hQo7uMKcfx3csLGMGt4ewtMyvNL//s6CORI1edRspEgxAqGNBnnFjx7/6xU3u55B+Uc2X/i6tNeeDc8MA5P2qiUN6h9WfP37SeVNM4vVCyDOT43KiodymFNM87Ns6SVJb6bIYABJOGq7VRUVFGwyfZ/a1SpKaD80KNsMeaPOknoHocdZk7A7xRcyt18lZQ0euapB0bADAWnlkP4Btk/TrpOSxeZL0XbQ/BJNbzah5PoiprWoYDDBXkkq6AKmLvpIkFS9YmDkF4BOpNAwgV5Lyg/whyDYR1QO9EBGlUkMiQFSFJK0E4AlJ0jfmlgxqkkrsAMlOSZroi/BKoCWnjGdMVqhHOSwBwj6wArWnAaaGA9gAcF2+iXYY8AbA2WqA9JtcWkOq3rpuDEZleJRJAJOSAK4CxPW98boMAJgTDlyrBxgS5g/BzxvNwXtD3DoBhPYEaAMIjboRIYBukYDaACLsfhG8f9x4RmW5nYoBGr2KruVGxF8A5Vc8Lhb/iJp5ZvFLedulOrQZnCvOALT6S9+vj8DlJS1As/xmt0v2r880Bot3mQX++itbex4/AtiHJ/lDXBo72l74L9BpXOdbIlj5+EMARGyoMzXO3QAJU58b6L8KXckHLMkvTIn1WwY9Up/RaLbFMV7alK1HVnRfdyxQrbNNKyh8s+HjS37MZuoZssxdG1w16v4dTik3jp2SpBEAT0uS8j1RaYeklqWRtnOSVNnZJ/WC2/PWjHnEV/Hyms6weqEn026UkOXvBHNt1hZiLLfeKGjKqPWZz83pDIXLAjaEjZnBkL0lUEvyveXLvWcjV1uBTQE7+euzgaZNdBhBVoGXeYkdaCoKRLhnIUD5mcAIny10zqv29LsRAI117Zuct4yIBbjSAkh+ETYf3Yml7uG9EQB3hQPY28cGAanTSQDg7hDAGuoHYQvqFOmj/HKn9yoQlgKkD8ddDI2SHAsh69PMt4wfCGR2w/0tPkcwUc5hvuD4i2ZeDGiRJJ1LjZ9/zciWtMgYGNomSU0z+mddG8R0s8UOTtpojGpiu9thnCSp1AYQtVf6rV3qv2QibEeNKOdVFWyXJJ0ofheizxnqOq2H+2qNSUOjsoskSYVlj8HnkqSmB+GpD0sk6UJOuveZW7ab2f28K9d3RhvdVOWJwGJTezjG+3dhddBKY7A3uu8681eg+EWKL190OByOyqrffRK9V7mBsCyul6SKRTbsuyTpYBKALdspSb/0AQjf3CpJx6dB3GlJ1/OimVZV4XA4HA7HhVMW90G3Nfhs1YzcUQcAeHhKfM2fuxxApznJVw/mmyU4bXyvqoIfjJJvmfBk18oDe2qA/q/1P7/nRwjx3L//AW5MzFJ/7g17AAAAAElFTkSuQmCC"),  # Natal
    (282,43,"iVBORw0KGgoAAAANSUhEUgAAAEwAAAAlCAAAAADNB1BlAAADeklEQVR42qVWaUhVQRT+7rv3vZemZmYWaEWu2WLRQqKlGRQhYmIQUeEPEYqM/FdYUAmVtEEURSWVpFFU8LKNFiirV/0wKgONNuyVZotLpbm95fRj5s7cV1p2mz/nfOd+95tz58w9M8pVxUPQh1Vd/zT4RJBbRjRtzw0AQFD+6kQAQP2p0w04tjzhHbSjkW6fYKpalzYkZqzAaHQRSBsfLyNfGhh96uFkPD9f743NStledLdjWS8AWCLjrYL549VbIGTpZ2KjPW8YAMCeWscjnk0jGTP5A1F5KABYVzYTEbWNBQB10mXOpIpoxizmeIeYJdPLIlc4Dq8jehzIwXSXEAOiWhjTFcqfzvGxwAIhFsEpGzjeTURrxNO5nVIM1YxZBQAWAN/cAADqEPTu78y2MTMqD/DViKf3tsg1RSszX3UxYsUjWUPwIvFIWgTQK6fCoSfSJ4OxYBAjFYAtQOLuff3zBiUWB0BNMQSufNLMiinDAaBotGGhqoeYFlMBIO7MGBm61EYmxXydAID029kidHZas9k1czET46hM5BH3R49Zsfs6eYVzS9gfeIMSu9aqe2FbnSvVQYn1CK/Lf3mbyqSfWHE1dSAxw35RSltEXxvlz9qdmSTBwvSyze0DZje5hwYYBTplapNf/H6UePk8i5T/khled4mPj7f5z1e7+EyMAaZUZnX+OTNvsqKPkNe/ZAaMv+yXW0l/mRkL4BNU3+8zNuQWGffpuui/VFPpx5Ojb3/q0W6BQvPM7jM9uVXpVQJk28yJ2SJ0Vk1O7jPuJowxJzbr8TThO+YdZE5gtDkxe+RsCdrXbmTOcHNihLlGWOr4rx8dKSFGdIQMJ9e/i41LM6IXPwB0vTW9NQqMwOMG8PKdabFFxrYTHATgQl//YnbW7ixyG6r8kBRnpX2HXb4zwwq0lHMQaGBaAMTx1pEo1yic2SkiklYq588HsI2fCwEJzMbzT4x9xH/v+smcPtKhX7IyASCDiIj26mkWE9FxPr+9RL98FaoANpxrF82i42JJFOzrTjaKiPfOrolcjJw54YAtqYzIu9PGUjxQK5vSw72Fyntrn1csldWyxBn6IMwtzjGLVVt7NuPWpX3Tc2ba0eRyh02wknPPRdbcq2M94saq2NSvylD/gvR4lQD/BtTrmX8z3QltdlZawgh0v6lxXNcLGeC/F+gnwGfPYgql5O4AAAAASUVORK5CYII="),  # HSI
    (244,88,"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"),  # Systems
]

def peak(t,at,width):
    return exp(-((t-at)/width)**2)

def soft(a):
    a=max(0,min(1,a))
    return a*a*(3-2*a)

def mix(a,b,k):
    return tuple(round(i+(j-i)*k) for i,j in zip(a,b))

def paste(im,layer,x,y):
    im.paste(layer,(round(x),round(y)),layer)

@lru_cache(512)
def spot(rx,ry):
    y,x=np.ogrid[-ry:ry+1,-rx:rx+1]
    return Image.fromarray(np.uint8(255*np.exp(-4*((x/rx)**2+(y/ry)**2))))

def haze(im,x,y,rx,ry,col,amount=1):
    mask=spot(rx,ry)
    if amount<1:mask=mask.point(lambda a:a*amount)
    im.paste(col,(round(x)-rx,round(y)-ry,round(x)+rx+1,round(y)+ry+1),mask)

@lru_cache(768)
def flare(r,col,n):
    a=np.asarray(spot(r,r)).astype('float32')[:,:,None]
    return Image.fromarray(np.uint8(np.minimum(255,a*np.array(col)*(n/15/255))))

def glow(im,x,y,r,col,k=1):
    x,y=round(x),round(y)
    f=flare(r,col,round(max(0,min(1.5,k))*15))
    box=(x-r,y-r,x+r+1,y+r+1)
    im.paste(ImageChops.add(im.crop(box),f),box)

def sparkle(im,x,y,size,k=1,colour=(255,181,61),cross=True):
    x,y=round(x),round(y)
    r=max(1,round(size*k))
    if k<=.02 or x-r<0 or x+r>=im.width or y-r<0 or y+r>=im.height:
        return
    glow(im,x,y,int(2.1*size),colour,.35*k)
    d=ImageDraw.Draw(im)
    if cross and r>5:
        for a in (-1,1):
            for b in (-1,1):
                d.line((x+a*r//2,y+b*r//2,x,y),mix((67,43,26),colour,.75*k))
    for side in [1,-1]:
        for j in range(r+1):
            c=mix((255,255,213),colour,j/r)
            c=mix(im.getpixel((x,y+side*j)),c,min(1,k*(1.5-j/r)))
            d.point((x,y+side*j),c)
            d.point((x+side*round(j*.85),y),c)
            if j<r*.34 and r>=5:
                d.line((x-1,y+side*j,x+1,y+side*j),c)
                d.line((x+side*j,y-1,x+side*j,y+1),c)
    if k>.55:d.point((x,y),(255,255,226))

def room():
    rng=Random(17)
    im=Image.new("RGB",(W,H),(2,3,4))
    haze(im,320,260,210,210,(42,29,17),.85)
    haze(im,518,238,186,252,(32,27,12))
    haze(im,105,143,151,183,(17,22,30),.55)
    d=ImageDraw.Draw(im)
    for i in range(30):
        y=306+i
        d.line((0,y,W,y),mix((65,42,29),(32,19,13),i/30))
    for j,c in [(306,'#5b4231'),(307,'#493325'),(318,'#25180f'),(319,'#805837')]:
        d.line((0,j,639,j),c)
    yy,xx=np.mgrid[0:H,0:W]
    data=np.asarray(im).astype(float)
    rng2=np.random.default_rng(7)
    # A single vanishing point holds the seams and the wood grain together.
    z=1+(yy-320)/54
    u=(xx-307)/np.maximum(z,1)+312
    plank=np.floor(u/32).astype(int)
    grain=(np.sin(2.8*u+.07*yy+np.sin(.71*u+.24*yy))*.45+np.cos(.87*u+.04*yy)*.42)
    m=yy>=320
    a=(.61+.24*np.exp(-((xx-320)/184)**2)+.13*np.cos((xx-517)*.008)
       +.08*np.sin(plank*18.33)+.04*grain+.025*rng2.normal(size=xx.shape)
       -.37*(u%32<1)+.12*((u%32>=1)&(u%32<1.8))-.09*((xx+yy)%2))
    data[m]=(np.array([113,78,51])[None,None,:]*a[:,:,None])[m]
    im=Image.fromarray(data.clip(0,255).astype('uint8'))
    haze(im,316,335,195,41,(195,135,73),.35)
    haze(im,525,335,174,32,(158,93,29),.22)
    haze(im,517,336,176,29,(11,8,6),.95)
    haze(im,322,334,126,24,(12,8,6))
    haze(im,325,336,107,13,(10,6,4))
    return im

def window():
    # The frame masks the falling snow, the roofs and the moving chimney smoke.
    rng=Random(81)
    frame=Image.new('RGBA',(205,244)); d=ImageDraw.Draw(frame)
    d.rectangle((21,3,184,232),'#190f0a')
    for i,col in enumerate(['#29180f','#6a3f2b','#593523','#603b27','#714731','#77503a','#886046','#926343','#bd8653','#502e20','#41271d','#603b2c','#916346','#b88861','#49352a']):
        d.rectangle((22+i,4+i,182-i,230-i),outline=col)
    for _ in range(125):
        x=rng.choice([rng.randint(25,32),rng.randint(171,180)])
        y=rng.randint(18,209)
        d.line((x,y,x,min(y+rng.randint(4,30),218)),rng.choice(['#633724','#84573a','#75452f']))
    for a,b in [(22,4),(182,4),(22,230),(182,230)]:
        d.line((a,b,a+(14 if a==22 else -14),b+(14 if b==4 else -14)),'#321e18')
    d.rectangle((36,18,168,219),(0,0,0,0))
    for i,c in enumerate(['#b69273','#7f5437','#603725','#795036','#9b6f54','#493229']):
        d.line((99+i,17,99+i,220),c)
        for y in (81,151):d.line((36,y+i,168,y+i),c)
    for i,c in enumerate(['#3b2316','#986543','#b8875b','#875639','#73452c','#643c22','#5e371f','#432519','#322018','#25150d']):
        d.line((17,228+i,188,228+i),c)
    sky=Image.new('RGB',(133,202)); d=ImageDraw.Draw(sky)
    for i in range(202):
        d.line((0,i,132,i),mix((22,45,82),(86,98,133),(i/201)**1.2))
    for _ in range(51):
        x,y=rng.randrange(133),rng.randrange(145)
        d.point((x,y),rng.choice(['#8698b1','#ccd8e8','#7787a1']))
    for x in range(0,133,2):
        h=int(167+6*sin(x/7)+rng.uniform(0,6))
        d.line((x,h,x,201),'#394769',2)
    lamps=[]
    def cottage(x,y,w,h,roof,wall,lit,chim=False):
        d.rectangle((x,y,x+w,y+h),wall)
        d.rectangle((x+2,y+1,x+w-2,y+h),'#655460')
        d.polygon([(x-1,y),(x+w//2,y-roof),(x+w+1,y)],wall)
        if chim:
            d.rectangle((x+w-9,y-roof-1,x+w-5,y-2),'#534050')
            d.line((x+w-10,y-roof-1,x+w-4,y-roof-1),'#c0cbd9',2)
        for a,c in [(3,'#3d3545'),(1,'#96a3bc'),(-1,'#d4dbea')]:
            d.line([(x-3,y+a),(x+w//2,y-roof+a),(x+w+3,y+a)],c,2)
        if roof>10:d.rectangle((x+w//2-1,y-6,x+w//2+1,y-3),'#ffc681')
        for j in range(y+5,min(199,y+h-1),9):
            for k in range(x+4,x+w-2,7):
                d.rectangle((k-1,j-1,k+3,j+4),'#43394e')
                if rng.random()<lit:
                    d.rectangle((k,j,k+2,j+3),'#ffc46b')
                    d.line((k,j,k+2,j),'#fff1a7')
                    lamps.append((k+1,j+1,rng.random()*tau))
        d.line((x,y+h,x+w,y+h),'#b5c2db',2)
    for x in range(-10,150,20):
        cottage(x,rng.randint(165,174),18,19,8,'#555872',.61)
    cottage(-5,177,32,24,11,'#514556',.8,True)
    cottage(21,170,35,28,15,'#665468',.95,True)
    cottage(71,176,32,23,16,'#483a4c',.7,True)
    cottage(95,184,30,17,14,'#4e4050',.65)
    cottage(116,179,27,22,9,'#52404b',.8)
    for i in range(133):
        top=197+round(sin(i*.15)*2)
        d.line((i,top,i,202),'#a6b5ce')
        d.point((i,top),'#e4edf4')
    for y in (63,133,201):
        for lo,hi in ((0,63),(69,132)):
            for x in range(lo,hi+1):
                h=round(6*exp(-min(x-lo,hi-x)/8)+rng.random()*1.3)
                d.line((x,y-h,x,y),'#a3b5d1')
                d.point((x,y-h),'#e0e1dd')
    return sky,frame,lamps

def night(im,s,t):
    sky=s.sky.copy()
    for x,y,p in s.lamps:
        glow(sky,x,y,7,(255,164,61),.22+.1*sin(s.phase*3+p))
    d=ImageDraw.Draw(sky,'RGBA')
    for x,y,v,p,r in s.flakes:
        a=int((x+sin(s.phase*2+p)*4+sin(s.phase)*2)%133)
        b=int((y+202*v*t/14)%202)
        k=round(100+52*sin(s.phase*3+p)+r*24)
        d.rectangle((a,b,a+r,b+r),(235,246,255,k))
    for x,y in [(20,164),(49,154),(96,159)]:
        for n in range(7):
            q=(t/7+n/7)%1
            a=x+q*9+3*sin(q*6.28+n)
            b=y-26*q
            r=1+3*q
            d.ellipse((a-r,b-r,a+r,b+r),(219,226,244,round(64*(1-q))))
    im.paste(sky,(48,47))
    paste(im,s.frame,12,29)

def bauble(d,x,y,r,pal):
    dark,base,bright=pal
    d.rectangle((x-2,y-r-2,x+1,y-r),'#96662b')
    d.line((x-1,y-r-2,x+1,y-r-2),'#f0c661')
    d.ellipse((x-r,y-r,x+r,y+r),dark)
    d.ellipse((x-r+1,y-r+1,x+r-1,y+r-2),base)
    d.ellipse((x-r+2,y-r+1,x+r//3,y+1),bright)
    d.rectangle((x-r//3-1,y-r//2,x-r//3,y-r//2+1),'#ffe8bd')

red=('#52111a','#b01e21','#f04a37')
gold=('#77420f','#c58327','#ffce62')
purple=('#50143d','#a82f76','#f364a2')
blue=('#103b53','#007898','#56dce8')

def fir(im):
    # Draw each tier from the back to the front. The narrow crown starts
    # below the star and each branch has an upswept, tapered tip.
    rng=Random(113)
    x0=520
    d=ImageDraw.Draw(im)
    d.rectangle((512,283,529,332),'#362012')
    d.rectangle((516,280,519,331),'#53331c')
    d.line((520,44,520,62),'#876120',2)
    def branch(x,y,X,Y,width,light):
        length=max(1,((X-x)**2+(Y-y)**2)**.5)
        dx,dy=(X-x)/length,(Y-y)/length
        bend=abs(dx)*min(length*.24,8)
        def pos(f,side=0):
            return (round(x+(X-x)*f-dy*side),
                    round(y+(Y-y)*f+dx*side+4*bend*f*(1-f)))
        def green(base,k):
            return tuple(round(c*light*k) for c in base)
        for bias,base,w in [(3,(6,20,13),1.1),(1,(12,43,22),1),(0,(24,67,31),.76)]:
            d.polygon([(a,b+bias) for side in (-1,1) for j in range(9)
                       for f in [(j if side==-1 else 8-j)/8]
                       for a,b in [pos(f,side*w*width*(1-.85*f**2))]],green(base,1))
        n=max(4,round(length/3.4))
        for i in range(n):
            f=i/n
            for side in (-1,1):
                w=side*width*(1-.81*f*f)*rng.uniform(.68,1.12)
                k=rng.choice([.77,.87,.98,1.06])*(.66+.49*f)
                sun=dx*side<0
                tip=pos(min(1,f+7/length),w)
                d.line((pos(f),tip),green((37,86,39) if sun else (20,56,29),k),3)
                if sun or rng.random()<.4:
                    d.line((pos(f+.025,w*.64),tip),green((67,120,49) if sun else (42,86,36),k),2)
        for j in range(0,n,2):
            f=j/n
            k=rng.choice([.61,.76,.93,1])*(.65+.53*f)
            d.line((pos(f),pos(min(1,f+4/n))),green((52,102,41),k),2)
        if light>.77:
            d.line((pos(.9),pos(1)),green((84,128,52),.91),2)
    # Heights and half widths of the outermost tips.
    for i,(bottom,width) in enumerate([(301,90),(288,83),(270,77),(251,70),(230,65),
                                       (208,56),(187,50),(165,44),(145,37),(126,31),
                                       (110,23),(89,17),(74,10)]):
        top=max(55,bottom-24-width*.35)
        drop=width*.092
        d.polygon([(520,top),(520-width+4,bottom-2),(520,bottom+drop),(520+width-4,bottom-2)],'#0a2114')
        for side in (-1,1):
            branch(520+side*width*.27,top+7,520+side*width*.91,bottom-9,4+width*.038,.76)
        count=max(2,round(width/13))
        for j in range(count,-1,-1):
            for side in (-1,1):
                if j==0 and side==1:continue
                f=j/count
                end=520+side*(width*f+rng.uniform(-3,3))
                y=bottom+drop*(1-f*f)+rng.uniform(-5,3)
                start=520+side*(width*.4*f)+rng.uniform(-1,1)
                b=top+f*8
                w=min(10,3+width*.105)*(1-.33*f)
                light=rng.uniform(.84,1.08)*(.82+.18*f)
                branch(start,b,end,y,w,light)
                if f>.46 and width>16:
                    # Short side shoots break up the outer silhouette.
                    x,y0=round(end),round(y)
                    a=round(x-side*(6+5*f))
                    d.line((a,y0-5,x,y0-2,x+3*side,y0-3),'#254b21',3)
                    d.line((a,y0-6,x-side*4,y0-4,x+3*side,y0-4),'#447237',2)
                    d.line((x-side*2,y0-5,x+side,y0-5),'#739043')
    branch(520,51,520,73,4,1.15)

    # Drape individual loops of golden beads from branch to branch.
    garlands=[
        [(505,74),(522,79),(534,71)],
        [(496,102),(512,108),(535,102)],
        [(490,134),(511,138),(535,139),(553,134)],
        [(482,163),(504,170),(519,169),(541,173),(560,166)],
        [(467,194),(491,200),(511,202),(536,202),(554,196),(569,200)],
        [(458,226),(489,232),(508,236),(534,232),(557,229),(579,234)],
        [(455,256),(482,264),(503,270),(535,265),(559,263),(585,250)]]
    reserved=[]
    for line in garlands:
        points=[]
        for (x,y),(u,v) in zip(line,line[1:]):
            for a in range(x,u):
                f=(a-x)/(u-x)
                z=round(y+(v-y)*f+4*f*(1-f)*min(5,(u-x)*.18))
                points.append((a,z))
        reserved.extend(points[::3])
        d.line([(x,z+2) for x,z in points],'#302517',3)
        d.line(points,'#955e27',3)
        d.line([(x,z-1) for x,z in points],'#d59738',2)
        for j,(x,z) in enumerate(points):
            if j%3==0:
                d.rectangle((x,z-2,x+1,z-1),rng.choice(['#f8cf6b','#ffe398','#f0b244']))
            if j%9==0:glow(im,x,z,8,(248,177,54),.21)
    for x,y in [(504,170),(519,169),(508,236),(557,229)]:
        bauble(d,x,y+2,3,gold)
    ornaments=[(517,74,3,red),(524,91,4,red),(520,125,4,red),(535,120,3,blue),
               (532,158,5,red),(514,150,3,purple),(556,175,3,purple),
               (528,189,3,gold),(479,191,3,red),(547,208,3,purple),
               (473,212,4,blue),(555,221,4,gold),(489,222,4,red),
               (527,244,5,red),(536,252,5,red),(493,249,5,red),(476,256,4,red),
               (491,262,5,red),(470,271,5,red),(575,251,4,blue),(550,272,3,purple)]
    for x,y,r,pal in ornaments:
        d.line((x,y-r-5,x,y-r-1),'#ac8847')
        bauble(d,x,y,r,pal)
    # Keep twinkling bulbs clear of the baubles, wires and swinging ornament.
    colors=[(255,70,48),(255,201,63),(77,212,255),(246,78,186),(103,250,112)]
    bulbs=[]
    for _ in range(1500):
        y=rng.randrange(66,292)
        x=520+round(rng.uniform(-1,1)*(y-38)*.31)
        if (x-517)**2+(y-75)**2<12**2:continue
        if (x-461)**2+(y-284)**2<17**2:continue
        if any((x-u)**2+(y-v)**2<(r+5)**2 for u,v,r,_ in ornaments):continue
        if any((x-u)**2+(y-v)**2<23 for u,v in reserved):continue
        if any((x-u)**2+(y-v)**2<100 for u,v,*_ in bulbs):continue
        bulbs.append((x,y,rng.choice(colors),rng.random()*tau,rng.choice([1,1,1,2])))
        if len(bulbs)==88:break
    return bulbs

def gift(d,x,b,w,h,col):
    y=b-h
    a,m,l=col
    d.ellipse((x-9,b-2,x+w+10,b+4),'#281712')
    d.polygon([(x,y),(x+w-6,y),(x+w,y-3),(x+w,b-3),(x+w-6,b),(x,b)],a)
    d.rectangle((x,y,x+w-7,b-1),m)
    d.rectangle((x-1,y-2,x+w-6,y+3),l)
    d.polygon([(x-1,y-2),(x+6,y-6),(x+w+1,y-6),(x+w-6,y-2)],m)
    d.line((x,y+4,x+w-6,y+4),a)
    mid=x+w//2-3
    d.rectangle((mid-1,y-2,mid+2,b-1),'#b38c42')
    d.line((mid,y-2,mid,b-1),'#eac46a')
    d.line((mid,y-2,mid+7,y-6),'#ce9547',2)
    for side in (-1,1):
        d.line([(mid,y-3),(mid+side*4,y-10),(mid+side*9,y-9),(mid+side*8,y-5),(mid,y-3)],'#d39b41',2)
        d.line((mid+side*5,y-10,mid+side*8,y-10),'#ffdf7c')
    d.rectangle((mid-1,y-6,mid+2,y-3),'#edb947')

def decorate(im):
    d=ImageDraw.Draw(im)
    gift(d,522,337,23,15,('#4a0f12','#75191d','#942523'))
    gift(d,483,342,28,17,('#411116','#7e211f','#af2b22'))
    gift(d,555,339,24,12,('#541215','#8f3021','#b8422c'))
    bauble(d,541,336,7,red)
    d.ellipse((451,331,469,336),'#2b1810')
    bauble(d,459,329,7,('#674019','#956127','#c18d3a'))

def lights(im,s,t):
    p=s.phase
    d=ImageDraw.Draw(im)
    flash=peak(t,T_STAR,.43)
    for x,y,c,offset,r in s.bulbs:
        h=(.5+.5*sin(p*5+offset))**2
        k=.26+.55*h+.42*peak(t,T_STAR+(y-40)/235,.28)
        glow(im,x,y,4+r*4,c,k*.43)
        d.ellipse((x-r,y-r,x+r,y+r),mix((13,35,19),c,min(1,k+.24)))
        if k>.52:d.rectangle((x-1,y-1,x,y),mix(c,(255,255,227),k*.85))
        if k>.76 and r>1:sparkle(im,x,y,r+2,k,c,False)
    for x,y,c,i in [(482,202,(82,202,255),0),(567,241,(255,197,63),1),(506,154,(255,190,64),2),(535,112,(99,225,255),3),(484,229,(99,224,255),4)]:
        sparkle(im,x,y,7,.73+.23*sin(p*5+i*2),c)
    # Star of Bethlehem.
    x,y=520,40
    glow(im,x,y,50,(251,165,47),.26+.08*sin(3*p)+flash*.29)
    glow(im,x,y,27,(255,163,51),.29+flash*.2)
    glow(im,x,y,12,(255,228,120),.31)
    for j in range(8):
        a=j*pi/4
        r=round((16 if j%2==0 else 11)*(1+flash*.15))
        for n in range(1,r+1):
            xx,yy=round(x+n*cos(a)),round(y+n*sin(a))
            w=int((3.4 if j%2==0 else 1.5)*(1-n/r)**2)
            d.rectangle((xx-w,yy-w,xx+w,yy+w),mix((255,255,196),(255,185,46),n/r))
    d.rectangle((x-2,y-2,x+2,y+2),'#ffffcc')
    if flash>.04:
        for j in range(12):
            a=tau*j/12
            r=19+max(t-T_STAR,0)*(27+7*(j%3))
            sparkle(im,round(x+r*cos(a)),max(4,round(y+r*sin(a))),3,flash*.48)
    # A weighted ornament swinging on a thread.
    q=max(0,t-T_HIT-.35)
    a=.11*sin(p*5)+.67*exp(-q*1.35)*sin(q*6)
    x,y=461+round(23*sin(a)),261+round(23*cos(a))
    d.line((461,258,x,y),'#bd8535')
    glow(im,x,y,17,(197,70,15),.23)
    bauble(d,x,y,10,red)
    d.line((x-9,y-1,x+9,y-1),'#f5bc54',2)
    d.line((x-9,y+3,x+9,y+3),'#be8130')
    for i in [-6,-3,0,3,6]:d.point((x+i,y+1),'#ffeda3')
    d.line((x-6,y-5,x-3,y-7),'#ffe3ac',2)

GREETING_TIME = 5.0
RISE_TIME = .53
LANDING = 6.26  # Beat of the next repeated note in the music.

def title_motion(t):
    """Return the active pair of words, displacement and ripple strength."""
    if t < GREETING_TIME + RISE_TIME:
        u = min(t, GREETING_TIME)
        sway = sin(tau*u/2.5)
        lift = max(0, (t-GREETING_TIME)/RISE_TIME)
        return 0, 4*sway, -5*sin(tau*u/(5/3))-166*lift**2, 2.1*(1-lift)
    elapsed = t-LANDING
    if elapsed < 0:
        flight = LANDING-GREETING_TIME-RISE_TIME
        y = 164*((1+elapsed/flight)**2-1)
    elif elapsed < .36:
        y = -12*4*(elapsed/.36)*(1-elapsed/.36)
    elif elapsed < .56:
        q = (elapsed-.36)/.20
        y = -3*4*q*(1-q)
    else:
        y = 0
    float_in = soft((elapsed-.56)/.7)
    return 2, 0, y+1.6*float_in*sin(elapsed*3), .55*float_in


def lettering(im,s,t):
    first,dx,dy,ripple = title_motion(t)
    for line in (first,first+1):
        x,y,mask = s.words[line]
        w,h = mask.size
        if y+h+dy < -25:
            continue
        # Render the original gold fill and its halos on a transparent layer.
        layer=Image.new('RGBA',(w+48,h+48))
        for j,col in enumerate([(132,77,19),(245,156,49),(250,173,70)]):
            halo=Image.new('RGBA',layer.size,col)
            halo.putalpha(s.shine[line,j])
            layer.alpha_composite(halo)
        layer.paste((127,69,23,255),(25,26,25+w,26+h),mask)
        xx,yy=np.meshgrid(np.arange(w),np.arange(h))
        sweep=(165+(t%7)*70) if not first else (175+((t-LANDING+.4)%3.55)*124)
        hot=np.exp(-((xx+x+yy*.52-sweep)/14)**2)
        a=np.array([255,211,115])+np.cos(yy[:,:,None]*.28)*[4,12,29]+((xx+yy)[:,:,None]%2)*[-2,-6,-15]+hot[:,:,None]*[21,52,136]
        ink=Image.fromarray(a.clip(0,255).astype('uint8'))
        ink.putalpha(mask)
        layer.alpha_composite(ink,(24,24))

        # Subpixel motion with shared edges keeps the glyphs and glow together.
        def shift(i):
            return dy-round(dy)+ripple*sin(4.6*t-(i-24)*.038+(line%2)*.61)
        mesh=[]
        for l in range(0,layer.width,10):
            r=min(l+10,layer.width)
            b=layer.height
            u,v=l-dx,r-dx
            p,q=-shift(l),-shift(r)
            mesh.append(((l,0,r,b),(u,p,u,b+p,v,b+q,v,q)))
        moving=layer.transform(layer.size,Image.Transform.MESH,mesh,Image.Resampling.BILINEAR)
        paste(im,moving,x-24,y-24+round(dy))

    # Small points of gold follow the greeting and scatter at the landing.
    if GREETING_TIME < t < GREETING_TIME+1:
        for i in range(22):
            u=(t-GREETING_TIME-.018*i)/.57
            if 0<u<1:
                x=320+sin(i*3.87)*(48+20*u)
                sparkle(im,x,110-124*u+16*cos(i*2),2+i%3,sin(pi*u)*.88)
    if 0 <= t-LANDING < .78:
        u=(t-LANDING)/.78
        for i in range(18):
            x=320+(-1)**i*(85+12*u+7*sin(i*2.3))
            y=99+26*cos(i*1.72)-u*(89+30*sin(i))+94*u*u
            sparkle(im,x,y,2+i%4,(1-u)**.75*.86)
    for i,(x,y,sz) in enumerate([(245,76,8),(394,82,9),(385,51,4),(238,60,3),(209,70,2),(395,141,4),(406,93,2),(279,139,2)]):
        if first:
            x,y=[(251,61),(390,67),(378,43),(236,49),(216,79),(407,137),(411,91),(250,140)][i]
        sparkle(im,x+dx,y+dy,sz,.84+.23*sin(s.phase*4+i*1.4))

# Tabby sprites. Coordinates are relative to the bridge of the nose.
INK='#302e30'
DEEP='#424246'
FUR='#82817d'
SILVER='#b2afa6'
WHITE='#eee5d5'
class Painter:
    def __init__(self,im,x=96,y=58,sign=1):
        self.d=ImageDraw.Draw(im)
        self.x=x;self.y=y;self.s=sign
    def pt(self,a,b):
        return (self.x+self.s*round(a),self.y+round(b))
    def points(self,pts):
        return [self.pt(a,b) for a,b in zip(pts[::2],pts[1::2])]
    def shape(self,col,*pts,edge=None):
        self.d.polygon(self.points(pts),col,edge)
    def line(self,col,*pts,w=1):
        self.d.line(self.points(pts),col,w,joint='curve')
    def oval(self,c,x,y,w,h,edge=None):
        a,b=self.pt(x,y)
        self.d.ellipse((a-w,b-h,a+w,b+h),c,edge)
    def dot(self,c,x,y,r=1):
        a,b=self.pt(x,y)
        self.d.rectangle((a-r+1,b-r+1,a+r,b+r),c)
    def mirror(self):
        self.s*=-1

def paw(g,x,y):
    g.oval(INK,x,y,10,7)
    g.oval('#797773',x,y-1,9,6)
    g.oval('#aaa89e',x,y-2,8,5)
    for u in (-5,0,5):
        g.oval('#656461',x+u,y+1,3,4)
        g.oval('#bab8af',x+u,y,2,3)
        g.line('#e0d7c7',x+u-1,y-2,x+u,y-3)

def bow(g):
    g.line('#4a1b21',-28,26,-25,37,-10,42,10,42,25,37,28,26,w=5)
    g.line('#af2b2b',-28,25,-24,34,-7,39,7,39,24,34,28,25,w=2)
    for _ in range(2):
        g.shape('#5a151b',2,38,14,33,19,33,20,37,19,50,16,52,11,51,2,46,edge='#351c1d')
        g.shape('#a42c27',3,39,15,34,18,34,17,40,18,46,16,50,12,49,5,45)
        g.shape('#da4937',4,40,13,35,17,35,14,38,10,39,7,41)
        g.shape('#74151d',4,43,14,40,11,42,17,46,14,47,5,44)
        g.line('#eb6450',6,45,14,49,16,48)
        g.line('#ff8a61',12,36,16,35)
        g.mirror()
    g.oval('#4a151c',0,42,6,6)
    g.oval('#c63629',0,41,4,4)
    g.line('#fa7053',-3,41,-2,38,1,38,w=2)
    g.line('#79171d',-2,46,3,45,4,42,w=2)

def chest(g,breathe):
    for _ in range(2):
        # rounded hind legs, dark hocks, white back toes
        g.oval(INK,30,94,19,28)
        g.oval('#535355',30,94,17,26)
        g.oval('#777673',31,90,14,20)
        g.shape('#99978f',32,73,40,78,44,87,45,98,38,89,35,99,28,85)
        for j in range(3):
            g.shape('#4a4848',46,88+j*9,46,93+j*9,35,87+j*9,39,88+j*9)
        g.oval('#353231',31,118,12,7)
        g.oval('#787572',31,117,11,6)
        for n in range(3):g.oval('#a6a299',37-4*n,118,2,3)
        g.mirror()
    g.shape(INK,-25,25,-31,45,-38,73,-33,110,-22,120,22,120,33,110,38,73,31,45,25,25)
    g.oval('#5a5a5d',0,79,32,39)
    g.oval('#797976',0,82,25,32)
    for _ in range(2):
        g.shape('#908f89',0,32,26,28,30,48,36,68,30,94,17,114,3,98,0,102)
        g.shape('#b0aea4',0,34,19,35,26,46,23,57,31,55,23,66,27,65,17,82,17,76,9,92,5,89,0,100)
        g.shape('#d0cabb',0,32,15,38,17,46,13,53,17,53,13,61,17,59,11,70,10,67,5,79,0,85)
        g.shape('#e8dfcd',0,38,10,46,7,54,11,54,6,64,4,63,0,72)
        for j in range(3):
            x,y=31+j*2,43+10*j
            g.shape('#525252',x,y,x+1,y+5,x-9,y+9,x-6,y+5,x-14,y+8)
            g.line('#d2cbbc',x-2,y+5,x-12,y+11)
        g.line('#d5cebb',26,35,29,48,32,52,31,55,36,68)
        g.mirror()

def foreleg(g,lift):
    # The elbow flexes as the paw lifts, with a fixed shoulder.
    x=14+round(60*lift); y=126-round(53*lift)
    ex=21+round(16*lift);ey=92-round(5*lift)
    g.shape('#4b4948',34,56,37,71,31,88,22,100,13,92,13,80,24,67)
    g.line('#474646',25,72,ex,ey,x,y,w=22)
    g.line('#8d8c86',25,71,ex,ey,x,y,w=18)
    g.line('#aaa89e',20,76,ex-4,ey,x-4,y,w=6)
    g.line('#646360',32,70,ex+6,ey+2,x+5,y,w=4)
    for j in range(2):
        g.shape('#515153',35,65+j*11,34,71+j*11,19,79+j*10,22,75+j*10,14,79+j*10)
        g.line('#d2cdc0',30,73+j*10,21,79+j*10)
    for f in (.14,.39,.64):
        a=ex+(x-ex)*f;b=ey+(y-ey)*f
        q=atan2(y-ey,x-ex)
        u,v=cos(q),sin(q)
        g.shape('#515051',a+v*10,b-u*10,a+v*9+u*5,b-u*9+v*5,a-v*6+u*2,b+u*6+v*2,a+v*4,b-u*4)
    paw(g,x,y)
    if lift>.6:
        g.oval('#534145',x,y,5,4)
        g.oval('#e59389',x,y,4,3)
        for m in (-1,0,1):g.oval('#ffa399',x+m*5,y-5+abs(m),1,1)

def tail(g,p):
    # Distal joints move more than the base; bands travel with the tail.
    pts=[]
    for i in range(65):
        f=i/64
        a=f*3.58-1.64
        x=47+30*cos(a)+f*f*(5*sin(2*p)+3*sin(p*4))
        y=116+11*sin(a)+3*f*f*sin(p*3+.8)
        pts.append((x,y))
    for x,y in pts:g.oval(INK,x,y,8,8)
    for i,(x,y) in enumerate(pts):
        band=(i+2)%10
        g.oval('#4c4c4d' if band<=3 or i>=59 else '#747473',x,y,6,6)
        g.oval('#636362' if band<=3 or i>=59 else '#9b9890',x,y-3,4,2)
    g.line('#858480',*sum(([x-1,y-3] for x,y in pts[-5:]),[]))

def ear(g,offset):
    x=34+offset
    g.shape(INK,33,0,37,-21,x+2,-40,x,-44,x-4,-43,10,-21)
    g.shape('#a7a399',31,-5,x+1,-34,x-1,-41,30,-40,11,-21)
    g.shape('#e4d9c6',32,-10,x,-39,30,-37,15,-21)
    g.shape('#b36861',30,-9,x-1,-36,30,-36,16,-21)
    g.shape('#ee9a8b',31,-15,x-2,-34,29,-33,18,-22)
    g.shape('#ffc0a5',x-4,-31,30,-29,28,-22,22,-24)
    g.line('#f9e5d3',34+offset,-38,32+offset,-40,29+offset,-37,17,-25)
    for x1,y1 in [(33,-23),(31,-19),(29,-16),(24,-19),(20,-21)]:
        g.shape('#e0d2be',x1+1,y1-2,x1-6,y1+1,x1-2,y1+5)

def head(g,t,p):
    flick=round(5*(peak(t,2.22,.1)+peak(t,9.81,.08)))
    ear(g,flick);g.mirror();ear(g,round(5*peak(t,4.94,.12)));g.mirror()
    g.oval('#413f3e',0,2,36,32)
    g.oval('#878683',0,0,35,29)
    g.oval('#b4b1a9',0,6,32,24)
    g.oval('#989790',0,-7,29,20)
    g.oval('#e4dece',0,17,28,14)
    g.oval('#cec7ba',0,25,15,9)
    g.oval('#e3dfd4',0,24,12,8)
    for _ in range(2):
        g.shape('#544f4b',29,-15,35,-6,34,-4,39,1,35,1,41,8,36,8,39,12,35,12,32,20,22,26,15,30,25,12)
        g.shape('#99988e',27,-17,32,-10,34,-3,36,0,32,0,38,6,34,6,36,11,30,17,25,10,19,7)
        g.shape('#b9b8ae',2,-18,11,-12,17,-15,23,-14,28,-8,20,-8,14,-7,8,-1,5,10,1,11)
        g.shape('#d5d2c7',6,-7,12,-11,24,-9,11,-7,6,3)
        g.shape('#e6e1d3',4,4,14,10,31,5,26,10,35,9,30,15,34,14,24,24,15,27,2,22)
        # M on the forehead and the broken temple stripes.
        g.shape('#454545',1,-26,6,-26,5,-19,7,-10,4,-12,2,-8,3,-16)
        g.shape('#53504c',7,-24,11,-25,13,-18,11,-12,10,-17)
        g.shape('#464545',14,-22,22,-19,18,-17,16,-13,15,-17)
        g.line('#dad3c0',7,-23,8,-17,9,-13,w=2)
        g.line('#c7c0ae',14,-22,15,-18)
        g.line('#dad4c6',0,-21,1,-13,0,-9,w=2)
        g.shape('#484744',27,-17,32,-13,21,-10,26,-14,19,-14)
        g.shape('#393b3b',32,-10,34,-5,23,-1,25,-5)
        g.shape('#434444',35,-1,37,4,25,5,19,8,23,3)
        g.shape('#696762',35,8,32,12,24,10,17,12,24,8)
        g.line('#e0d9bf',24,-20,30,-17,33,-12)
        g.line('#ebe1cc',34,1,38,6,35,7)
        g.line('#c2bfb5',21,-4,29,-7)
        g.line('#bbb6a9',13,30,24,26,31,19,35,17)
        g.mirror()
    g.shape('#ebe5d9',0,-7,-2,0,-8,10,-6,16,6,16,8,10,2,0)
    # Lid position is independent of gaze. The pupils follow the moving star.
    look=round(2*peak(t,2.45,.82)+2.7*peak(t,7.13,1.33)-1.6*peak(t,11.3,.52))
    rise=round(-2*peak(t,2.45,.82)+1.5*peak(t,7.22,1.2))
    for side in [1,-1]:
        g.s=side
        shut=max(peak(t,a,.112) for a in (1.15,4.17,8.34,12.65))
        if side==1:shut=max(shut,peak(t,10.45,.21))
        if shut>.75:
            g.line('#473b33',7,3,12,0,18,0,23,3,w=2)
        else:
            h=round(7*(1-shut))
            g.oval('#d6cfb9',15,2,10,h+2)
            g.oval('#242322',15,0,9,h+1)
            g.oval('#35652f',15,1,7,h)
            g.oval('#86c959',15,2,6,max(1,h-2))
            g.oval('#b4e872',15,3,5,max(1,h-3))
            g.oval('#101c18',15+look*side,rise,4,max(1,h-1))
            g.line('#17261c',7,0,10,-h+1,15,-h-1,20,-h+1,24,-2,25,-3,w=2)
            g.dot('#ffffee',15+look*side-2*side,rise-2)
            g.dot('#f4f9c8',18+look*side,3)
            g.line('#fffae9',10,h,14,h+2,21,h-1)
    g.s=1
    for _ in range(2):
        g.oval('#faf6e9',8,15,10,6)
        g.oval('#fffcef',3,13,6,5)
        for a,b in [(11,13),(14,16),(9,17)]:g.d.point(g.pt(a,b),'#88796e')
        for i,(a,b) in enumerate([(39,9),(46,16),(42,24),(35,32)]):
            g.line('#77716a',13,12+i*2,26,11+i*4,a,b+1)
            g.line('#e5e1ce',13,11+i*2,26,10+i*4,a,b)
        g.mirror()
    m=round(6*max(peak(t,3.49,.119),peak(t,7.49,.15)))
    if m:
        g.oval('#542e30',0,20+m//2,5,m)
        g.oval('#e88181',0,20+m,3,m//2)
    g.line('#70524b',-9,19,-7,21,-3,21,0,18,3,21,7,21,9,19)
    g.line('#75544d',0,14,0,18,w=2)
    g.shape('#8e4d49',-6,11,-4,9,4,9,6,11,0,16)
    g.shape('#e18680',-5,11,-3,10,4,10,0,14)
    g.line('#ffc8b6',-4,10,2,10)
    g.line('#fff8e4',-6,25,1,26,7,24)

def drawcat(im,t,p):
    lift=soft((t-6.3)/1.07)*soft((8.36-t)/.87)
    body=Image.new('RGBA',(216,205))
    g=Painter(body)
    tail(g,p)
    b=round(1.3*sin(p*4))
    chest(g,b)
    foreleg(g,lift)
    g.mirror()
    foreleg(g,0)
    g.mirror()
    g.y+=b
    bow(g)
    j=round(2*sin(p*4-.6)+5*lift)
    g.line('#7e4b20',0,47,j,56,w=2)
    g.oval('#6e3a1b',j,62,8,8)
    g.oval('#e8b44e',j,61,7,7)
    g.oval('#8a2723',j,62,6,5)
    g.line('#e3a749',j-6,62,j+6,62,w=2)
    g.dot('#ffef9c',j-2,59)
    g.dot('#4c2922',j,65)
    face=Image.new('RGBA',body.size)
    head(Painter(face),t,p)
    tilt=-7*peak(t,2.8,1.12)+5*peak(t,4.9,.8)-9*lift+6*peak(t,10.5,1.21)
    face=face.rotate(tilt,resample=Image.Resampling.NEAREST,center=(96,80))
    body.alpha_composite(face,(round(3*lift),b+round(2*lift)))
    paste(im,body,223,151)


def firefly(im,t):
    # The spark touches the raised paw, then flies back to the ornament.
    if not 5.52 < t < 8.25:
        return
    def path(u):
        f=soft((u-5.52)/(T_HIT-5.52))*soft((T_HIT+.35-u)/.35)
        return 461-65*f,284-9*f-44*sin(pi*f)
    for j in range(9,-1,-1):
        u=t-.019*j
        x,y=path(u)
        k=soft((u-5.52)/.26)*soft((7.82-u)/.19)
        if k>0:
            sparkle(im,x,y,7 if j==0 else 2,k*(1-j/10))
    q=t-T_HIT
    if q>0:
        for j in range(10):
            a=tau*j/10
            r=3+q*(38+18*(j%3))
            sparkle(im,396+r*cos(a),275+r*sin(a)+q*q*50,3,soft(1-q/.84))


class Scene:
    def __init__(self):
        self.background=room()
        self.sky,self.frame,self.lamps=window()
        r=Random(38)
        self.flakes=[(r.randrange(132),r.randrange(202),r.choice([1,2,3]),r.random()*tau,r.choice([0,0,1,1,1,2])) for i in range(182)]
        self.dust=[(r.randrange(8,631),r.randrange(305),r.random()*tau,r.choice([0,1,1])) for _ in range(72)]
        self.bulbs=fir(self.background)
        decorate(self.background)
        self.shine={}
        self.words=[]
        for line,(x,y,raw) in enumerate(WORDS):
            m=Image.open(io.BytesIO(base64.b64decode(raw))).convert('L')
            self.words.append((x,y,m))
            b=Image.new('L',(m.width+48,m.height+48))
            b.paste(m,(24,24))
            for j,radius in enumerate([10,4,1.3]):
                self.shine[line,j]=b.filter(ImageFilter.GaussianBlur(radius)).point(lambda v:v*[.93,.59,.7][j])

    def render(self,t):
        t%=LOOP_DUR
        self.phase=t*tau/LOOP_DUR
        im=self.background.copy()
        d=ImageDraw.Draw(im,'RGBA')
        for x,y,offset,r in self.dust:
            a=round(x+4*sin(self.phase+offset))
            b=round((y+305*t/LOOP_DUR)%305)
            if sum(im.getpixel((a,b)))>98:
                continue
            k=round((115+85*cos(offset+3*self.phase))*soft(min(b,305-b)/15))
            d.rectangle((a,b,a+r,b+r),(223,236,255,k))
        night(im,self,t)
        lights(im,self,t)
        lettering(im,self,t)
        drawcat(im,t,self.phase)
        firefly(im,t)
        coarse=im.resize((W//2,H//2),Image.Resampling.BOX).resize((W,H),Image.Resampling.NEAREST)
        return Image.blend(im,coarse,.52)


CUES=((T_STAR,'chime'),(3.4,'meow'),(T_HIT,'bell'),(T_HIT,'meow'))


def main():
    pygame.mixer.pre_init(44100,-16,2,1024)
    pygame.init()
    try:
        available=pygame.display.get_desktop_sizes()[0]
        scale=2 if available[0]>=1280 and available[1]>=780 else 1
        screen=pygame.display.set_mode((W*scale,H*scale))
        pygame.display.set_caption('Catlights  |  Noite de Natal')
        clock=pygame.time.Clock()
        scene=Scene()
        sound=SoundEngine()
        paused=False
        t=0.0
        sound.start_music()
        previous=time.perf_counter()
        while True:
            for event in pygame.event.get():
                if event.type==pygame.QUIT:
                    return
                if event.type!=pygame.KEYDOWN:
                    continue
                if event.key==pygame.K_ESCAPE:
                    return
                if event.key==pygame.K_SPACE:
                    paused=not paused
                    if sound.enabled:
                        (pygame.mixer.pause if paused else pygame.mixer.unpause)()
                    previous=time.perf_counter()
                elif event.key==pygame.K_m:
                    sound.toggle_mute()
                elif event.key==pygame.K_r:
                    if sound.enabled:
                        pygame.mixer.stop()
                    sound.start_music()
                    paused=False
                    t=0
                    previous=time.perf_counter()
            if paused:
                clock.tick(30)
                continue
            now=time.perf_counter()
            last=t
            t=(t+now-previous)%LOOP_DUR
            previous=now
            for cue,name in CUES:
                if last<cue<=t or (last>t and (cue>last or cue<=t)):
                    sound.play(name)
            pixels=scene.render(t).tobytes()
            frame=pygame.image.frombuffer(pixels,(W,H),'RGB')
            pygame.transform.scale(frame.convert(screen),screen.get_size(),screen)
            pygame.display.flip()
            clock.tick(60)
    finally:
        pygame.quit()


if __name__=='__main__':
    main()
