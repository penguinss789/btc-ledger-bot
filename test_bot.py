import json
import subprocess
import sys
import unittest
from main import Bot, STEP_MS

class TestBot(unittest.TestCase):
    def test_fills(self):
        bot=Bot()
        choices=[bot.decide("ETH", STEP_MS*i, 10000+40*i, 10000+40*i) for i in range(28)]
        self.assertIn({"action":"buy","pct":20},choices)
        self.assertGreater(bot.pos["ETH"],0)
        self.assertEqual(bot.bal,800_000_000_000)
        self.assertEqual(bot.decide("ETH",28*STEP_MS,11000,10000),{"action":"sell","pct":100})
        self.assertEqual(bot.pos["ETH"]>0, True)
        bot.decide("ETH",29*STEP_MS,10000,10000)
        self.assertEqual(bot.pos["ETH"],0)
    def test_missing_next_bar_cancels(self):
        bot=Bot()
        for i in range(100):
            if bot.decide("RAY",i*STEP_MS,2000+10*i,2000+10*i)["action"]=="buy": break
        else: self.fail("never entered")
        bot.decide("RAY",(i+2)*STEP_MS,2100+10*i,2100+10*i)
        self.assertEqual(bot.pos["RAY"],0)
        self.assertEqual(bot.bal,1_000_000_000_000)
    def test_stream(self):
        rows=["{bad", "{}","null"]
        rows += [json.dumps({"asset":"ETH","t":i*STEP_MS,"open":str(10000+40*i),"close":str(10000+40*i)}) for i in range(100)]
        def run():
            return subprocess.run([sys.executable,"main.py"],input="\n".join(rows)+"\n",capture_output=True,text=True,check=True,timeout=4)
        a,b=run(),run()
        self.assertEqual(a.stdout,b.stdout)
        self.assertEqual(a.stderr,"")
        self.assertEqual(len(a.stdout.splitlines()),len(rows))
        self.assertEqual([json.loads(c) for c in a.stdout.splitlines()[:3]],[{"action":"hold"}]*3)

if __name__=="__main__":
    unittest.main()
