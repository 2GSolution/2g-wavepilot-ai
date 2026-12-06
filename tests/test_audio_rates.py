import copy,unittest
from fractions import Fraction
import numpy as np
from engine import Demod,DEFAULT,RATES,MODES

class AudioRates(unittest.TestCase):
 def test_all_supported_rates_and_modes_use_exact_small_ratios(self):
  for rate in RATES:
   for mode in MODES:
    with self.subTest(rate=rate,mode=mode):
     channel=copy.deepcopy(DEFAULT['channels'][0]);channel.update(mode=mode,bandwidth=180000 if mode=='WFM'else 10000,squelch_enabled=False,audio_agc=False)
     demod=Demod(channel,rate)
     self.assertEqual(Fraction(demod.audio_up,demod.audio_down),Fraction(48000*demod.down,rate))
     self.assertLessEqual(max(demod.audio_up,demod.audio_down),1000)
     t=np.arange(32768)/rate;iq=(.4*np.exp(2j*np.pi*1000*t)).astype(np.complex64)
     audio,_=demod.run(iq,channel['frequency'])
     self.assertTrue(np.isfinite(audio).all());self.assertLessEqual(abs(len(audio)-len(iq)*48000/rate),2)
 def test_1024k_am_uses_63_over_64_instead_of_truncated_rate(self):
  c=copy.deepcopy(DEFAULT['channels'][0]);c.update(mode='AM',bandwidth=10000)
  demod=Demod(c,1024000);self.assertEqual((demod.audio_up,demod.audio_down),(63,64))

if __name__=='__main__':unittest.main()
