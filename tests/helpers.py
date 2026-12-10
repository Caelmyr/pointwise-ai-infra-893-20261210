from contextlib import ExitStack
import unittest

from steeppanel.scenarios import example, load
from steeppanel.workbench import open_room


class RoomTest(unittest.TestCase):
    def setUp(self):
        self.resources = ExitStack()
        self.addCleanup(self.resources.close)
        self.call = self.resources.enter_context(open_room(':memory:'))

    def flight(self,name='check',mode='normal',trial='orchard'):
        return self.call('/flight/submit',dict(name=name,trial=trial,**example(mode)))

    def approve(self,flight='check'):
        return self.call('/blend/approve',dict(name='orchard',flight=flight))

    def available(self):
        load(self.call)
        self.flight()
        self.approve()

    def pack(self,name='shop-hot',blend='orchard',water='hot',count=2,**settings):
        return self.call('/packing/pack',dict(name=name,blend=blend,water=water,count=count,**settings))
